from __future__ import annotations

import contextvars
import logging
import re
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from . import tracing, usage
from .answer import build_sources, generate, sources_block
from .config import settings
from .guardrails import NONE, blocked, check_grounding, check_input, mask_pii
from .retrieve import retrieve
from .router import route
from .sql_path import answer_sql

log = logging.getLogger("finalrag.pipeline")
SMALL_TALK = re.compile(r"^\s*(hi|hii+|hello|hey|hey there|yo|good (morning|afternoon|evening)|thanks|thank you|"
                        r"thx|ok|okay|cool|great|bye|goodbye)[\s!.,]*$", re.I)
SMALL_TALK_REPLY = ("Hello! I answer presales questions from Northbeam's documents (SLAs, security, "
                    "compliance, past RFPs) and sales data (revenue, profit, orders, discounts). "
                    "Try: \"What uptime does the Enterprise tier guarantee?\" or "
                    "\"What was total revenue for EMEA in Q2 2023?\"")
_pool = ThreadPoolExecutor(max_workers=8)

NOT_FOUND_MSG = ("I couldn't find this in the approved sales documents or sales data, "
                 "so I won't guess. Try rephrasing, or upload the relevant document.")
BLOCK_MSG = {
    "prompt_attack": "I can't help with that request: it looks like an attempt to change my instructions.",
    "harmful_content": "I can't help with that request.",
    "grounding": "I couldn't give a well-supported answer from the sources I found, so I've held it back "
                 "rather than risk a wrong answer.",
}


def _submit(fn, *args, **kwargs):
    ctx = contextvars.copy_context()
    return _pool.submit(ctx.run, fn, *args, **kwargs)


def _message_for(policy: str) -> str:
    if policy.startswith("denied_topic"):
        return ("I can't help with that: it's outside what this assistant is allowed to do "
                "(for example committing discounts, criticising competitors or pricing unreleased products). "
                "Please contact the deal desk.")
    return BLOCK_MSG.get(policy, "I can't help with that request.")


def run(question: str, session_id: str | None = None, mode: str = "auto",
        history: str = "", prompt_version: str | None = None) -> dict:
    t0 = time.perf_counter()
    u = usage.start()
    session_id = session_id or uuid.uuid4().hex
    out = {"answer": "", "route": None, "citations": [], "sql": "", "rows": [],
           "guardrail": dict(NONE), "scores": {"grounding": None, "relevance": None},
           "latency_ms": 0, "tokens": {"in": 0, "out": 0}, "trace_url": "",
           "session_id": session_id, "prompt_version": None, "notes": [], "retrieved": []}

    with tracing.span("chat", input={"question": question, "mode": mode}, session_id=session_id) as root:
        try:
            root.update_trace(session_id=session_id, input=question)
        except Exception:
            pass
        q, pii_in = mask_pii(question)
        if pii_in:
            out["notes"].append(f"Personal data in the question was masked before processing: {', '.join(pii_in)}")

        if SMALL_TALK.match(q):
            out.update(answer=SMALL_TALK_REPLY, route="chat")
            return _finish(out, u, t0, root)

        f_guard, f_route = _submit(check_input, q), _submit(route, q, mode, history)
        guard = f_guard.result()
        if guard["action"] == "BLOCKED":
            f_route.cancel()
            out.update(answer=_message_for(guard["policy"]), guardrail=guard)
            return _finish(out, u, t0, root)
        r = f_route.result()
        out["route"] = r["route"]

        docs, sql = [], None
        f_docs = _submit(retrieve, r["doc_question"], r["doc_filters"]) if r["route"] in ("docs", "hybrid") else None
        f_sql = _submit(answer_sql, r["sql_question"]) if r["route"] in ("sql", "hybrid") else None
        if f_docs:
            try:
                docs = f_docs.result()
                out["retrieved"] = [{"source": d["source"], "page": d["page"], "score": d["score"],
                                     "doc_type": d.get("doc_type", "")} for d in docs]
            except Exception as e:
                log.exception("retrieval failed")
                out["notes"].append(f"Document search failed: {e}")
        if f_sql:
            try:
                sql = f_sql.result()
            except Exception as e:
                log.exception("SQL path failed")
                sql = {"sql": "", "columns": [], "rows": [], "masked": False, "error": str(e)}
            out.update(sql=sql.get("sql", ""), rows=sql.get("rows", [])[:200])
            if sql.get("error"):
                out["notes"].append(f"The SQL query could not be run: {sql['error']}")

        if sql and sql.get("pii_only") and not docs:
            n = sql.get("pii_count") or 0
            out.update(
                answer=(f"Contact names and customer IDs are personal data, so I don't list them. "
                        f"The query matched {n:,} distinct value(s). I can give counts, revenue or "
                        f"other figures for these customers by region, segment or industry instead."),
                rows=sql["rows"][:20],
                guardrail={"action": "MASKED", "policy": "pii",
                           "reason": "Personal-data columns (contact_name, customer_id) are not shown"})
            return _finish(out, u, t0, root)

        sources = build_sources(docs, sql)
        if not sources:
            out["answer"] = NOT_FOUND_MSG
            return _finish(out, u, t0, root)
        sql_note = f"The SQL part failed: {sql['error']}" if sql and sql.get("error") else ""
        gen = generate(r["standalone_question"], sources, history, prompt_version, sql_note)
        out["prompt_version"] = gen["prompt_version"]
        if gen["blocked"]:
            out.update(answer=BLOCK_MSG["harmful_content"], guardrail=blocked("harmful_content", gen["block_reason"]))
            return _finish(out, u, t0, root)
        if gen["not_found"]:
            out["answer"] = NOT_FOUND_MSG
            return _finish(out, u, t0, root)

        judge = check_grounding(r["standalone_question"], gen["answer"], sources_block(sources))
        out["scores"] = {"grounding": judge["grounding"], "relevance": judge["relevance"]}
        if not judge["ok"]:
            reason = (f"grounding {judge['grounding']} (min {settings.grounding_threshold}), "
                      f"relevance {judge['relevance']} (min {settings.relevance_threshold})"
                      + (f"; unsupported: {'; '.join(map(str, judge['unsupported_claims']))}"
                         if judge["unsupported_claims"] else ""))
            out.update(answer=BLOCK_MSG["grounding"], guardrail=blocked("grounding", reason),
                       citations=gen["citations"])
            return _finish(out, u, t0, root)

        answer, pii_out = mask_pii(gen["answer"])
        out.update(answer=answer, citations=gen["citations"])
        masked_kinds = pii_in + pii_out + (["SQL personal-data columns"] if sql and sql.get("masked") else [])
        if masked_kinds:
            out["guardrail"] = {"action": "MASKED", "policy": "pii",
                                "reason": "Masked: " + ", ".join(dict.fromkeys(masked_kinds))}
        return _finish(out, u, t0, root)


def _finish(out: dict, u: usage.Usage, t0: float, root) -> dict:
    out["latency_ms"] = int((time.perf_counter() - t0) * 1000)
    out["tokens"] = {"in": u.input, "out": u.output}
    out["trace_url"] = tracing.trace_url()
    try:
        root.update(output={"answer": out["answer"][:2000], "route": out["route"],
                            "guardrail": out["guardrail"], "scores": out["scores"]})
        root.update_trace(output=out["answer"][:2000],
                          metadata={"route": out["route"], "guardrail": out["guardrail"]["action"]})
    except Exception:
        pass
    return out
