from __future__ import annotations

import re

from . import prompts
from .config import settings
from .llm import chat
from .sql_path import rows_markdown


def trim_source(parent: str, quote: str, limit: int | None = None) -> str:
    limit = limit or settings.max_source_chars
    if len(parent) <= limit:
        return parent
    i = parent.find(quote[:80]) if quote else -1
    if i < 0:
        return parent[:limit] + " …"
    start = max(0, min(i - (limit - len(quote)) // 2, len(parent) - limit))
    return ("… " if start else "") + parent[start:start + limit] + (" …" if start + limit < len(parent) else "")

NOT_FOUND = "NOT_FOUND"


def build_sources(docs: list[dict], sql: dict | None) -> list[dict]:
    sources = []
    for d in docs:
        sources.append({"n": len(sources) + 1, "kind": "doc", "source": d["source"], "page": d["page"],
                        "quote": d["quote"], "text": trim_source(d["text"], d["quote"]),
                        "doc_type": d.get("doc_type", "")})
    if sql and sql.get("rows") and not sql.get("error"):
        table = rows_markdown(sql["columns"], sql["rows"])
        sources.append({"n": len(sources) + 1, "kind": "sql", "source": "sales database (SQL)",
                        "page": None, "quote": sql["sql"],
                        "text": f"SQL query:\n{sql['sql']}\n\nResult:\n{table}"})
    return sources


def sources_block(sources: list[dict]) -> str:
    parts = []
    for s in sources:
        where = f"{s['source']}, page {s['page']}" if s["kind"] == "doc" else s["source"]
        parts.append(f"[{s['n']}] ({where})\n{s['text']}")
    return "\n\n---\n\n".join(parts)


def generate(question: str, sources: list[dict], history: str = "",
             prompt_version: str | None = None, sql_note: str = "") -> dict:
    ver = prompts.version("answer", prompt_version)
    res = chat("answer", prompts.render("answer", ver, not_found=NOT_FOUND),
               prompts.render("answer_user", question=question, sources=sources_block(sources),
                              history=history or "(none)", sql_note=sql_note or "(none)"),
               temperature=0.1, max_tokens=1200)
    if res.blocked:
        return {"answer": "", "citations": [], "not_found": False, "blocked": True,
                "block_reason": res.block_reason, "prompt_version": ver}
    text = re.sub(r"[【\[]\s*(\d+)\s*[】\]]", r"[\1]", res.text.strip())
    if text.startswith(NOT_FOUND) or text == "":
        return {"answer": "", "citations": [], "not_found": True, "blocked": False,
                "block_reason": "", "prompt_version": ver}
    text = re.sub(rf"\b{NOT_FOUND}\b", "The sources I have don't cover this part.", text).strip()
    used = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text)})
    by_n = {s["n"]: s for s in sources}
    citations = [{"n": n, "kind": by_n[n]["kind"], "source": by_n[n]["source"],
                  "page": by_n[n]["page"], "quote": by_n[n]["quote"][:600]}
                 for n in used if n in by_n]
    return {"answer": text, "citations": citations, "not_found": False, "blocked": False,
            "block_reason": "", "prompt_version": ver}
