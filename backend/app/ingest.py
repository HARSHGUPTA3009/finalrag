from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
import unicodedata
import uuid
from collections import Counter
from functools import lru_cache
from pathlib import Path

from .config import DOC_TYPES, settings

log = logging.getLogger("finalrag.ingest")
NAMESPACE = uuid.UUID("6f1c2a7e-0b7d-4c55-9a51-3d9c1f0e2b44")


@lru_cache(maxsize=1)
def _encoder():
    try:
        import tiktoken
        return tiktoken.get_encoding("cl100k_base")
    except Exception:
        return None


def count_tokens(text: str) -> int:
    enc = _encoder()
    return len(enc.encode(text)) if enc else max(1, len(text) // 4)


def split_tokens(text: str, size: int, overlap: int) -> list[str]:
    enc = _encoder()
    if enc:
        ids = enc.encode(text)
        step = max(1, size - overlap)
        return [enc.decode(ids[i:i + size]) for i in range(0, max(1, len(ids) - overlap), step)]
    words = text.split()
    w, o = max(1, int(size * 0.75)), int(overlap * 0.75)
    step = max(1, w - o)
    return [" ".join(words[i:i + w]) for i in range(0, max(1, len(words) - o), step)]


def read_pages(pdf: Path) -> list[str]:
    import pymupdf
    pages = []
    with pymupdf.open(pdf) as doc:
        for page in doc:
            tables_md, boxes = [], []
            try:
                for t in page.find_tables().tables:
                    md = t.to_markdown().strip()
                    if md:
                        tables_md.append(md)
                        boxes.append(pymupdf.Rect(t.bbox))
            except Exception as e:
                log.warning("table detection failed on %s p.%d: %s", pdf.name, page.number + 1, e)
            blocks = []
            for x0, y0, x1, y1, text, *_ in page.get_text("blocks", sort=True):
                r = pymupdf.Rect(x0, y0, x1, y1)
                if any(r.intersects(b) for b in boxes):
                    continue
                if text.strip():
                    blocks.append(text.strip())
            pages.append("\n\n".join(blocks + tables_md))
    return pages


def clean_pages(pages: list[str]) -> list[str]:
    norm = [unicodedata.normalize("NFKC", p) for p in pages]
    line_sets = [set(l.strip() for l in p.splitlines() if l.strip()) for p in norm]
    counts = Counter(l for s in line_sets for l in s)
    repeated = {l for l, c in counts.items() if len(pages) >= 3 and c / len(pages) > 0.6 and len(l) < 120}
    out = []
    for p in norm:
        lines = [l for l in p.splitlines() if l.strip() not in repeated]
        t = "\n".join(lines)
        t = re.sub(r"(\w)-\n(\w)", r"\1\2", t)
        t = re.sub(r"[ \t]+", " ", t)
        t = re.sub(r"\n{3,}", "\n\n", t)
        out.append(t.strip())
    return out


def read_metadata(pdf: Path) -> dict:
    side = pdf.with_name(pdf.name + ".metadata.json")
    meta = {}
    if side.exists():
        data = json.loads(side.read_text())
        meta = data.get("metadataAttributes", data)
    doc_type = meta.get("doc_type", "rfp_response")
    if doc_type not in DOC_TYPES:
        raise ValueError(f"{side.name}: doc_type {doc_type!r} not in {DOC_TYPES}")
    year = meta.get("year")
    return {"doc_type": doc_type, "tier": str(meta.get("tier", "")).lower(),
            "year": int(year) if str(year or "").isdigit() else None,
            "title": meta.get("title", pdf.stem)}


def paragraphs(pages: list[str]) -> list[tuple[str, int]]:
    out = []
    for pno, text in enumerate(pages, start=1):
        for block in re.split(r"\n\s*\n", text):
            b = block.strip()
            if b:
                out.append((b, pno))
    return out


def _group(paras: list[tuple[str, int]], limit: int, overlap: int,
           break_on_page: bool = False) -> list[tuple[str, int]]:
    groups, cur, cur_tok, cur_page = [], [], 0, None
    for text, page in paras:
        t = count_tokens(text)
        if t > limit:
            if cur:
                groups.append(("\n\n".join(cur), cur_page))
                cur, cur_tok, cur_page = [], 0, None
            groups += [(w, page) for w in split_tokens(text, limit, overlap)]
            continue
        if cur and break_on_page and page != cur_page:
            groups.append(("\n\n".join(cur), cur_page))
            cur, cur_tok, cur_page = [], 0, None
        if cur and cur_tok + t > limit:
            groups.append(("\n\n".join(cur), cur_page))
            tail = split_tokens(cur[-1], overlap, 0)[-1] if overlap else ""
            cur, cur_tok, cur_page = ([tail], count_tokens(tail), page) if tail else ([], 0, None)
        if cur_page is None:
            cur_page = page
        cur.append(text)
        cur_tok += t
    if cur:
        groups.append(("\n\n".join(cur), cur_page))
    return groups


def chunk_document(pages: list[str], source: str) -> list[dict]:
    s = settings
    paras = paragraphs(pages)
    parents = _group(paras, s.parent_tokens, 0)
    chunks = []
    for pi, (ptext, _) in enumerate(parents):
        parent_id = hashlib.sha256(f"{source}|{pi}|{ptext}".encode()).hexdigest()[:16]
        ppars = [(t, pg) for t, pg in paras if t in ptext] or [(ptext, parents[pi][1])]
        for ci, (ctext, cpage) in enumerate(_group(ppars, s.child_tokens, s.overlap_tokens, break_on_page=True)):
            h = hashlib.sha256(f"{source}|{ctext}".encode()).hexdigest()
            chunks.append({"id": str(uuid.uuid5(NAMESPACE, h)), "text": ctext, "page": cpage or 1,
                           "parent_id": parent_id, "parent_text": ptext, "chunk_hash": h})
    uniq = {}
    for c in chunks:
        uniq.setdefault(c["id"], c)
    return list(uniq.values())


def ingest_file(pdf: Path, meta_override: dict | None = None) -> dict:
    from . import vectorstore
    from .embed import embed_texts
    meta = read_metadata(pdf)
    if meta_override:
        meta.update({k: v for k, v in meta_override.items() if v not in (None, "")})
    pages = clean_pages(read_pages(pdf))
    chunks = chunk_document(pages, pdf.name)
    vectorstore.ensure_collection()
    ids = [c["id"] for c in chunks]
    have = vectorstore.existing_ids(ids)
    new = [c for c in chunks if c["id"] not in have]
    if new:
        vectors = embed_texts([c["text"] for c in new], task="RETRIEVAL_DOCUMENT")
        vectorstore.upsert([{
            "id": c["id"], "vector": v,
            "payload": {"text": c["text"], "page": c["page"], "parent_id": c["parent_id"],
                        "parent_text": c["parent_text"], "chunk_hash": c["chunk_hash"],
                        "source": pdf.name, "doc_type": meta["doc_type"], "tier": meta["tier"],
                        "year": meta["year"], "title": meta["title"]}}
            for c, v in zip(new, vectors)])
    removed = vectorstore.delete_stale(pdf.name, set(ids))
    return {"file": pdf.name, "pages": len(pages), "chunks": len(chunks),
            "embedded": len(new), "unchanged": len(chunks) - len(new), "removed": removed}


def ingest_dir(folder: Path) -> list[dict]:
    pdfs = sorted(folder.glob("*.pdf")) + sorted((folder / "uploads").glob("*.pdf"))
    results = []
    for pdf in pdfs:
        r = ingest_file(pdf)
        print(f"{r['file']}: {r['pages']} pages, {r['chunks']} chunks "
              f"({r['embedded']} embedded, {r['unchanged']} unchanged, {r['removed']} removed)")
        results.append(r)
    return results


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description="Ingest PDFs into Qdrant")
    ap.add_argument("folder", nargs="?", default=str(settings.docs_dir))
    ap.add_argument("--check", default="Enterprise tier uptime SLA",
                    help="after ingesting, run this test query")
    args = ap.parse_args()
    res = ingest_dir(Path(args.folder))
    print(f"\n{len(res)} files, {sum(r['chunks'] for r in res)} chunks in "
          f"collection {settings.qdrant_collection!r}")
    if args.check:
        from . import vectorstore
        from .embed import embed_query
        hits = vectorstore.search(embed_query(args.check), 3, {"doc_type": "product_spec"})
        print(f"\nTest query: {args.check!r} (doc_type=product_spec)")
        for h in hits:
            print(f"  {h['score']:.3f}  {h['source']}  page {h['page']}")


if __name__ == "__main__":
    main()
