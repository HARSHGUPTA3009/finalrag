import json
import re
import unicodedata
from html import escape
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

DOCS = Path(__file__).parent / "docs"
SRC = DOCS / "src"
DOC_TYPES = {"product_spec", "security_whitepaper", "rfp_response", "compliance_baseline"}
LABEL = "Sample document – fictional vendor"
REPLACE = {"≤": "<=", "≥": ">=", " ": " ", "‘": "'", "’": "'", "“": '"', "”": '"'}


def clean(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    for a, b in REPLACE.items():
        text = text.replace(a, b)
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip() + "\n"


def split_front_matter(text: str) -> tuple[dict, str]:
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        raise ValueError("missing front matter")
    meta = dict(ln.split(": ", 1) for ln in m.group(1).splitlines())
    return meta, text[m.end():]


def sidecar(meta: dict) -> dict:
    if meta["doc_type"] not in DOC_TYPES:
        raise ValueError(f"doc_type {meta['doc_type']!r} not in {sorted(DOC_TYPES)}")
    return {"metadataAttributes": {"title": meta["title"], "doc_type": meta["doc_type"],
                                   "tier": meta["tier"], "year": int(meta["year"]),
                                   "vendor": "Northbeam Cloud", "fictional": True}}


ST = getSampleStyleSheet()
S = {
    "h1": ParagraphStyle("h1", parent=ST["Heading1"], fontSize=16, spaceAfter=8),
    "h2": ParagraphStyle("h2", parent=ST["Heading2"], fontSize=13, spaceBefore=8),
    "h3": ParagraphStyle("h3", parent=ST["Heading3"], fontSize=11),
    "p": ParagraphStyle("p", parent=ST["BodyText"], fontSize=10, leading=13.5),
    "q": ParagraphStyle("q", parent=ST["BodyText"], fontSize=9.5, leading=13, leftIndent=12,
                        textColor=colors.HexColor("#333333"), fontName="Helvetica-Oblique"),
    "td": ParagraphStyle("td", parent=ST["BodyText"], fontSize=8.5, leading=11),
}


def inline(s: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(s, quote=False))


def table(rows: list[str]) -> Table:
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    cells = [r for r in cells if not all(re.fullmatch(r":?-+:?", c) for c in r)]
    data = [[Paragraph(("<b>%s</b>" if i == 0 else "%s") % inline(c), S["td"]) for c in r]
            for i, r in enumerate(cells)]
    t = Table(data, repeatRows=1, hAlign="LEFT", colWidths=[170 * mm / len(cells[0])] * len(cells[0]))
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF4")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t


def flowables(body: str) -> list:
    out, lines, i = [], body.split("\n"), 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
        elif ln.strip() == "<<<PAGEBREAK>>>":
            out.append(PageBreak()); i += 1
        elif m := re.match(r"(#{1,3}) (.*)", ln):
            out.append(Paragraph(inline(m.group(2)), S[f"h{len(m.group(1))}"])); i += 1
        elif ln.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i]); i += 1
            out += [table(block), Spacer(1, 6)]
        elif re.match(r"(- |\d+\. )", ln):
            numbered, items = ln[0].isdigit(), []
            while i < len(lines) and re.match(r"(- |\d+\. )", lines[i]):
                items.append(ListItem(Paragraph(inline(re.sub(r"^(- |\d+\. )", "", lines[i])), S["p"])))
                i += 1
            out.append(ListFlowable(items, bulletType="1" if numbered else "bullet", leftIndent=14))
        elif ln.startswith("> "):
            out.append(Paragraph(inline(ln[2:]), S["q"])); i += 1
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not re.match(r"(#|\||- |\d+\. |> |<<<)", lines[i]):
                para.append(lines[i]); i += 1
            out.append(Paragraph(inline(" ".join(para)), S["p"]))
    return out


def build_pdf(meta: dict, body: str, path: Path) -> int:
    pages = []

    def footer(c, d):
        c.saveState(); c.setFont("Helvetica", 7.5); c.setFillColor(colors.grey)
        c.drawString(20 * mm, 10 * mm, f"{LABEL}  |  {meta['title']}")
        c.drawRightString(190 * mm, 10 * mm, f"Page {d.page}")
        c.restoreState(); pages.append(d.page)

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=20 * mm, title=meta["title"],
                            author="Northbeam Cloud (fictional)", subject=LABEL)
    doc.build(flowables(body), onFirstPage=footer, onLaterPages=footer)
    return max(pages)


def main() -> None:
    for src in sorted(SRC.glob("*.md")):
        text = clean(src.read_text(encoding="utf-8"))
        src.write_text(text, encoding="utf-8")
        meta, body = split_front_matter(text)
        sc = sidecar(meta)
        pdf = DOCS / f"{src.stem}.pdf"
        n = build_pdf(meta, body, pdf)
        (DOCS / f"{pdf.name}.metadata.json").write_text(json.dumps(sc, indent=2) + "\n")
        print(f"{pdf.name:48s} {n} pages  doc_type={meta['doc_type']:20s} tier={meta['tier']}")


if __name__ == "__main__":
    main()
