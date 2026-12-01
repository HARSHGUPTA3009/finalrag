from __future__ import annotations

import logging
import re
import threading

from . import tracing
from .config import DOC_TYPES, settings
from .llm import chat, parse_json, with_retry

log = logging.getLogger("finalrag.retrieve")
_lock = threading.Lock()
_cohere = None


def _cohere_client():
    global _cohere
    with _lock:
        if _cohere is None:
            import cohere
            _cohere = cohere.ClientV2(api_key=settings.cohere_api_key)
    return _cohere


def rerank(query: str, docs: list[str], top_n: int) -> list[tuple[int, float]]:
    if not docs:
        return []
    if settings.cohere_api_key:
        try:
            r = with_retry(lambda: _cohere_client().rerank(
                model=settings.cohere_rerank_model, query=query, documents=docs,
                top_n=min(top_n, len(docs))))
            return [(x.index, float(x.relevance_score)) for x in r.results]
        except Exception as e:
            log.warning("Cohere rerank failed (%s); using Gemini scoring", e)
    listing = "\n\n".join(f"[{i}] {d[:1200]}" for i, d in enumerate(docs))
    res = chat("rerank_fallback",
               "Score how well each passage answers the question, 0 to 1. "
               'Reply only with JSON: {"scores": [numbers in passage order]}.',
               f"Question: {query}\n\nPassages:\n{listing}", json_mode=True, max_tokens=300)
    try:
        scores = [float(s) for s in parse_json(res.text).get("scores", [])]
    except Exception:
        scores = []
    if len(scores) != len(docs):
        scores = [1.0 - i / len(docs) for i in range(len(docs))]
    order = sorted(range(len(docs)), key=lambda i: scores[i], reverse=True)
    return [(i, scores[i]) for i in order[:top_n]]


def clean_filters(filters: dict | None) -> dict:
    f = dict(filters or {})
    dt = f.get("doc_type")
    if isinstance(dt, str):
        dt = [dt]
    f["doc_type"] = [d for d in (dt or []) if d in DOC_TYPES] or None
    return {k: v for k, v in f.items() if k in ("doc_type", "tier", "year") and v not in (None, "", [])}


def context_text(parent: str, kids: list[tuple[dict, float]], max_kids: int = 3,
                 limit: int | None = None) -> str:
    limit = limit or settings.max_source_chars
    if len(parent) <= limit:
        return parent
    texts = [k["text"] for k, _ in kids[:max_kids]]
    best, rest = texts[0][:limit], texts[1:]
    room = limit - len(best) - 12 * len(rest)
    keep = {0: best}
    for i, t in enumerate(rest, start=1):
        if room <= 200:
            break
        keep[i] = t if len(t) <= room else t[:room] + " …"
        room -= len(keep[i])
    pos = lambda t: parent.find(t[:60]) if parent.find(t[:60]) >= 0 else 10**9
    return "\n…\n".join(sorted(keep.values(), key=pos))


PLACEHOLDER = re.compile(r"\[(EMAIL|PHONE|CARD|PAN|AWS_KEY)\]")


def search_query(question: str) -> str:
    q = re.sub(r"[^.?!]*" + PLACEHOLDER.pattern + r"[^.?!]*[.!]?", " ", question)
    q = PLACEHOLDER.sub(" ", q)
    q = re.sub(r"\s+", " ", q).strip()
    return q or question


def retrieve(question: str, filters: dict | None = None) -> list[dict]:
    from . import vectorstore
    from .embed import embed_query
    flt = clean_filters(filters)
    question = search_query(question)
    with tracing.span("retrieve", input={"question": question, "filters": flt}) as sp:
        vec = embed_query(question)
        hits = vectorstore.search(vec, settings.top_k, None)
        if flt:
            seen = {h["id"] for h in hits}
            hits = [h for h in vectorstore.search(vec, settings.top_k, flt) if h["id"] not in seen] + hits
        ranked = rerank(question, [h["text"] for h in hits], settings.top_k)
        groups: dict[str, list[tuple[dict, float]]] = {}
        for idx, score in ranked:
            groups.setdefault(hits[idx]["parent_id"], []).append((hits[idx], score))
        sources = []
        for kids in list(groups.values())[:settings.top_n]:
            best, score = kids[0]
            sources.append({"source": best["source"], "page": int(best.get("page") or 1),
                            "quote": best["text"], "text": context_text(best["parent_text"], kids),
                            "doc_type": best.get("doc_type", ""), "score": round(score, 4)})
        sp.update(output=[{"source": s["source"], "page": s["page"], "score": s["score"]} for s in sources])
    return sources
