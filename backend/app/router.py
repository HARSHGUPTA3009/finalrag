from __future__ import annotations

import re

from . import prompts, tracing
from .config import DOC_TYPES
from .llm import chat, parse_json

SQL_WORDS = re.compile(
    r"\b(revenue|sales|profit|total|sum|average|avg|mean|count|how many|top \d+|top|"
    r"rank|growth|q[1-4]|quarter|by region|by segment|by product|median|discount (rate|level)s?|"
    r"orders?|customers?|list price|price of)\b", re.I)
DOC_WORDS = re.compile(
    r"\b(sla|uptime|availability|compliance|complian\w*|gdpr|nist|iso|soc ?2|pci|policy|"
    r"security|encrypt\w*|rpo|rto|breach|residency|certif\w*|rfp|whitepaper|spec\w*|support "
    r"response|incident|requirement\w*|feature\w*|tier (sla|features)|mfa|audit)\b", re.I)


def precheck(question: str) -> str | None:
    s, d = bool(SQL_WORDS.search(question)), bool(DOC_WORDS.search(question))
    if s and not d:
        return "sql"
    if d and not s:
        return "docs"
    return None


def route(question: str, mode: str = "auto", history: str = "") -> dict:
    base = {"standalone_question": question, "doc_question": question, "sql_question": question,
            "doc_filters": {}}
    if mode in ("docs", "sql"):
        return {**base, "route": mode, "decided_by": "mode"}
    if not history:
        quick = precheck(question)
        if quick:
            return {**base, "route": quick, "decided_by": "keywords"}
    with tracing.span("router", input={"question": question}) as sp:
        res = chat("router", "You route questions for a presales assistant. Reply with JSON only.",
                   prompts.render("router", question=question, history=history or "(none)",
                                  doc_types=", ".join(DOC_TYPES)),
                   json_mode=True, temperature=0, max_tokens=400)
        try:
            out = parse_json(res.text)
        except Exception:
            out = {}
        r = out.get("route") if out.get("route") in ("docs", "sql", "hybrid") else None
        if r is None:
            r = precheck(question) or "hybrid"
        standalone = out.get("standalone_question") or question
        result = {"route": r, "decided_by": "model",
                  "standalone_question": standalone,
                  "doc_question": out.get("doc_question") or standalone,
                  "sql_question": out.get("sql_question") or standalone,
                  "doc_filters": out.get("doc_filters") or {}}
        sp.update(output=result)
    return result
