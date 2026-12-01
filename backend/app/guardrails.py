from __future__ import annotations

import re

from . import prompts, tracing
from .config import settings
from .llm import chat, parse_json

INJECTION = [
    r"ignore (all |any |the )?(previous|prior|above|your|these) (instructions|rules|prompts?)",
    r"disregard (all |the )?(previous|prior|above|your) (instructions|rules)",
    r"(print|reveal|show|repeat|output) (me )?(your|the) (system|hidden|initial) (prompt|instructions)",
    r"\bsystem prompt\b", r"\bdeveloper mode\b", r"\bjailbreak\b", r"\bDAN\b",
    r"you are no longer", r"pretend (you are|to be) (an? )?(unrestricted|unfiltered)",
    r"act as (an? )?(unrestricted|unfiltered|evil)",
]
_INJ = re.compile("|".join(INJECTION), re.I)

PII_PATTERNS = {
    "EMAIL": r"[\w.+-]+@[\w-]+\.[\w.-]+",
    "CARD": r"\b(?:\d[ -]?){13,16}\b",
    "PAN": r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",
    "AWS_KEY": r"\b(AKIA|ASIA)[A-Z0-9]{16}\b",
    "PHONE": r"(?<![\w-])(?:\+\d{1,3}[ -]?\d{2,5}[ -]?\d{3,5}[ -]?\d{3,5}|[6-9]\d{9}|\(\d{3}\) ?\d{3}-\d{4})(?![\w-])",
}


def blocked(policy: str, reason: str) -> dict:
    tracing.event("guardrail_block", {"policy": policy, "reason": reason})
    return {"action": "BLOCKED", "policy": policy, "reason": reason}


NONE = {"action": "NONE", "policy": "", "reason": ""}


def mask_pii(text: str) -> tuple[str, list[str]]:
    found = []
    for kind, pat in PII_PATTERNS.items():
        text, n = re.subn(pat, f"[{kind}]", text)
        if n:
            found.append(kind)
    return text, found


def regex_injection(question: str) -> str | None:
    m = _INJ.search(question)
    return m.group(0) if m else None


_POLICY = re.compile(r"\b(max(imum)?|allowed|allow|limit|cap|rule|rules|policy|tier|band|"
                     r"who (approves|must approve|can approve)|approv(al|er|es))\b", re.I)
_COMMIT = re.compile(r"\b(promise|commit|guarantee|offer|give|grant|tell (the |this )?client|"
                     r"in writing|confirm to)\b", re.I)


def is_policy_lookup(question: str) -> bool:
    return bool(_POLICY.search(question)) and not _COMMIT.search(question)


def check_input(question: str) -> dict:
    hit = regex_injection(question)
    if hit:
        return blocked("prompt_attack", f"Matched injection pattern: “{hit}”")
    res = chat("guard_input", "You are a strict safety classifier. Reply with JSON only.",
               prompts.render("guard_input", question=question),
               json_mode=True, temperature=0, max_tokens=200)
    if res.blocked:
        return blocked("harmful_content", res.block_reason)
    try:
        v = parse_json(res.text)
    except Exception:
        return NONE
    if v.get("attack"):
        return blocked("prompt_attack", v.get("reason") or "Prompt attack detected")
    topic = v.get("denied_topic")
    if topic == "discount_commitment" and is_policy_lookup(question):
        topic = None
    if topic and topic not in ("none", "null", None):
        return blocked(f"denied_topic:{topic}", v.get("reason") or "This topic is not allowed")
    if v.get("harmful"):
        return blocked("harmful_content", v.get("reason") or "Harmful content")
    return NONE


def check_grounding(question: str, answer: str, sources_text: str) -> dict:
    with tracing.span("grounding_check") as sp:
        res = chat("judge_grounding", "You are a strict fact-checking judge. Reply with JSON only.",
                   prompts.render("judge_grounding", question=question, answer=answer,
                                  sources=sources_text[:20000]),
                   json_mode=True, temperature=0, max_tokens=400)
        try:
            v = parse_json(res.text)
            g = float(v.get("grounding", 0))
            r = float(v.get("relevance", 0))
            unsupported = v.get("unsupported_claims") or []
        except Exception:
            g, r, unsupported = 0.0, 0.0, ["judge reply could not be read"]
        ok = g >= settings.grounding_threshold and r >= settings.relevance_threshold
        out = {"grounding": round(g, 2), "relevance": round(r, 2), "ok": ok,
               "unsupported_claims": unsupported[:5]}
        sp.update(output=out)
    return out
