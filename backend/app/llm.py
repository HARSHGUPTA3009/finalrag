from __future__ import annotations

import json
import logging
import random
import re
import threading
import time
from dataclasses import dataclass

from . import tracing, usage
from .config import settings

log = logging.getLogger("finalrag.llm")
_lock = threading.Lock()
_gemini = None
_groq = None
_models: dict[str, str] = {}


class LLMError(RuntimeError):
    pass


@dataclass
class LLMResult:
    text: str
    model: str
    provider: str
    tokens_in: int = 0
    tokens_out: int = 0
    blocked: bool = False
    block_reason: str = ""


def gemini_client():
    global _gemini
    with _lock:
        if _gemini is None:
            if not settings.gemini_api_key:
                raise LLMError("GEMINI_API_KEY is empty in .env")
            from google import genai
            _gemini = genai.Client(api_key=settings.gemini_api_key)
    return _gemini


def groq_client():
    global _groq
    with _lock:
        if _groq is None:
            if not settings.groq_api_key:
                raise LLMError("GROQ_API_KEY is empty in .env")
            from groq import Groq
            _groq = Groq(api_key=settings.groq_api_key)
    return _groq


def _version(name: str) -> tuple:
    nums = tuple(int(x) for x in re.findall(r"\d+", name.split("/")[-1])[:3])
    worse = sum(w in name for w in ("lite", "preview", "exp", "omni", "latest"))
    return (-worse, nums)


def _not_available(e: Exception) -> bool:
    t = str(e).lower()
    return _status(e) in (400, 403, 404) or "not found" in t or "no longer available" in t or "not supported" in t


def _probe_first(cands: list[str], probe, what: str) -> str:
    errors = []
    for m in cands:
        try:
            probe(m)
            log.info("Gemini %s model: %s", what, m)
            return m
        except Exception as e:
            if not (_not_available(e) or retryable(e)):
                raise
            errors.append(f"{m}: {str(e)[:80]}")
    raise LLMError(f"No usable Gemini {what} model. Tried: " + "; ".join(errors))


def gemini_chat_candidates() -> list[str]:
    names = [m.name.removeprefix("models/") for m in gemini_client().models.list()]
    skip = ("image", "tts", "live", "audio", "thinking", "native", "computer")
    flash = [n for n in names if "flash" in n and not any(x in n for x in skip)]
    return sorted(flash, key=_version, reverse=True)


def gemini_embed_candidates() -> list[str]:
    names = [m.name.removeprefix("models/") for m in gemini_client().models.list()]
    return sorted([n for n in names if "embedding" in n and "exp" not in n], key=_version, reverse=True)


def gemini_chat_model() -> str:
    if settings.gemini_chat_model:
        return settings.gemini_chat_model.removeprefix("models/")
    if "gemini_chat" not in _models:
        _models["gemini_chat"] = _probe_first(
            gemini_chat_candidates(),
            lambda m: gemini_client().models.generate_content(model=m, contents="ok"), "chat")
    return _models["gemini_chat"]


def gemini_embed_model() -> str:
    if settings.gemini_embed_model:
        return settings.gemini_embed_model.removeprefix("models/")
    if "gemini_embed" not in _models:
        from google.genai import types
        cfg = types.EmbedContentConfig(output_dimensionality=settings.embed_dims)
        _models["gemini_embed"] = _probe_first(
            gemini_embed_candidates(),
            lambda m: gemini_client().models.embed_content(model=m, contents="ok", config=cfg), "embedding")
    return _models["gemini_embed"]


ROLE_OF_STEP = {"answer": "answer", "text_to_sql": "sql", "judge_grounding": "judge",
                "eval_judge": "judge", "router": "fast", "guard_input": "fast",
                "rerank_fallback": "fast"}
PREFER = {
    "answer": ["llama-3.3-70b-versatile", "llama-4-maverick", "gpt-oss-120b", "70b"],
    "sql":    ["gpt-oss-120b", "llama-4-maverick", "llama-3.3-70b-versatile", "qwen3"],
    "judge":  ["qwen3", "gpt-oss-20b", "llama-4-scout", "gpt-oss-120b"],
    "fast":   ["llama-3.1-8b-instant", "llama-4-scout", "gpt-oss-20b", "8b"],
}
_SKIP = ("whisper", "tts", "guard", "prompt-guard", "compound", "playai", "orpheus", "distil",
         "vision", "safeguard", "allam")


def groq_candidates(role: str) -> list[str]:
    key = f"groq_{role}"
    if key not in _models:
        ids = sorted(m.id for m in groq_client().models.list().data)
        chat_ids = [i for i in ids if not any(x in i.lower() for x in _SKIP)]
        ordered = []
        for p in PREFER[role]:
            ordered += [i for i in chat_ids if p in i and i not in ordered]
        ordered += [i for i in chat_ids if i not in ordered]
        override = getattr(settings, f"groq_model_{role}", "")
        if override:
            ordered = [override] + [i for i in ordered if i != override]
        if not ordered:
            raise LLMError("No Groq chat models available for this key")
        _models[key] = ordered
        log.info("Groq models for %s: %s", role, ", ".join(ordered[:3]))
    return _models[key]


def _status(e: Exception) -> int:
    for attr in ("code", "status_code", "status"):
        v = getattr(e, attr, None)
        if isinstance(v, int):
            return v
    resp = getattr(e, "response", None)
    v = getattr(resp, "status_code", None)
    if isinstance(v, int):
        return v
    m = re.search(r"\b(429|500|502|503|504)\b", str(e))
    return int(m.group(1)) if m else 0


def retryable(e: Exception) -> bool:
    s = _status(e)
    return s == 429 or s >= 500 or "timeout" in str(e).lower() or "RESOURCE_EXHAUSTED" in str(e)


def with_retry(fn, attempts: int = 4, base: float = 1.5):
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:
            if i == attempts - 1 or not retryable(e):
                raise
            wait = base * (2 ** i) + random.uniform(0, 0.5)
            log.warning("retryable error (%s), waiting %.1fs", _status(e) or type(e).__name__, wait)
            time.sleep(wait)


def _gemini_call(system: str, user: str, json_mode: bool, temperature: float,
                 max_tokens: int) -> LLMResult:
    from google.genai import types
    model = gemini_chat_model()
    safety = [types.SafetySetting(category=c, threshold=types.HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE)
              for c in (types.HarmCategory.HARM_CATEGORY_HARASSMENT,
                        types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
                        types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
                        types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT)]
    extra = {}
    if "2.5-flash" in model:
        extra["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
    cfg = types.GenerateContentConfig(
        system_instruction=system or None, temperature=temperature,
        max_output_tokens=max(max_tokens, 2048), safety_settings=safety,
        response_mime_type="application/json" if json_mode else None, **extra)
    resp = with_retry(lambda: gemini_client().models.generate_content(
        model=model, contents=user, config=cfg))
    um = getattr(resp, "usage_metadata", None)
    tin = getattr(um, "prompt_token_count", 0) or 0
    tout = getattr(um, "candidates_token_count", 0) or 0
    fb = getattr(resp, "prompt_feedback", None)
    if fb is not None and getattr(fb, "block_reason", None):
        return LLMResult("", model, "gemini", tin, tout, True, f"prompt blocked: {fb.block_reason}")
    cands = getattr(resp, "candidates", None) or []
    finish = str(getattr(cands[0], "finish_reason", "")) if cands else ""
    text = resp.text if cands else None
    if not text and "SAFETY" in finish.upper():
        return LLMResult("", model, "gemini", tin, tout, True, "response blocked by safety filter")
    return LLMResult(text or "", model, "gemini", tin, tout)


def _reasoning_opts(model: str) -> dict:
    m = model.lower()
    if "gpt-oss" in m:
        return {"reasoning_effort": "low", "include_reasoning": False}
    if "qwen" in m:
        return {"reasoning_effort": "none"}
    return {}


def _groq_call(model: str, system: str, user: str, json_mode: bool, temperature: float,
               max_tokens: int, attempts: int = 1) -> LLMResult:
    extra = _reasoning_opts(model)
    reasoning = bool(extra)
    kwargs = dict(model=model, temperature=temperature,
                  max_tokens=max(max_tokens, 2048) if reasoning else max_tokens,
                  messages=[{"role": "system", "content": system or "You are a helpful assistant."},
                            {"role": "user", "content": user}])
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    def call(kw):
        return with_retry(lambda: groq_client().chat.completions.create(**kw), attempts=attempts)

    try:
        resp = call({**kwargs, **extra})
    except Exception as e:
        if extra and _status(e) == 400:
            resp = call(kwargs)
        else:
            raise
    choice = resp.choices[0]
    text = re.sub(r"<think>.*?</think>", "", choice.message.content or "", flags=re.S).strip()
    if not text and getattr(choice, "finish_reason", "") == "length":
        resp = call({**kwargs, "max_tokens": kwargs["max_tokens"] * 3})
        choice = resp.choices[0]
        text = re.sub(r"<think>.*?</think>", "", choice.message.content or "", flags=re.S).strip()
    u = getattr(resp, "usage", None)
    return LLMResult(text, model, "groq",
                     getattr(u, "prompt_tokens", 0) or 0, getattr(u, "completion_tokens", 0) or 0)


def _groq_chain(step: str, system: str, user: str, json_mode: bool, temperature: float,
                max_tokens: int) -> LLMResult:
    cands = groq_candidates(ROLE_OF_STEP.get(step, "fast"))[:4]
    last: Exception | None = None
    for rnd in range(2):
        for model in cands:
            try:
                return _groq_call(model, system, user, json_mode, temperature, max_tokens)
            except Exception as e:
                if not retryable(e) and "json" not in str(e).lower():
                    raise
                last = e
                log.warning("Groq %s unavailable for %s (%s); trying next model", model, step,
                            str(e)[:120])
        time.sleep(4 + 4 * rnd)
    raise last or LLMError("All Groq models failed")


def chat(step: str, system: str, user: str, *, json_mode: bool = False,
         temperature: float = 0.1, max_tokens: int = 1024) -> LLMResult:
    groq_first = settings.llm_provider != "gemini" and bool(settings.groq_api_key)
    try:
        if groq_first:
            res = _groq_chain(step, system, user, json_mode, temperature, max_tokens)
        else:
            res = _gemini_call(system, user, json_mode, temperature, max_tokens)
    except Exception as e:
        backup_ok = settings.gemini_api_key if groq_first else settings.groq_api_key
        if not (retryable(e) and backup_ok):
            raise
        log.warning("%s unavailable for %s (%s); using %s", "Groq" if groq_first else "Gemini",
                    step, str(e)[:120], "Gemini" if groq_first else "Groq")
        res = (_gemini_call(system, user, json_mode, temperature, max_tokens) if groq_first
               else _groq_chain(step, system, user, json_mode, temperature, max_tokens))
    usage.record(step, res.model, res.tokens_in, res.tokens_out)
    tracing.generation(step, res.model, {"system": system[:2000], "user": user[:6000]},
                       res.text[:4000], res.tokens_in, res.tokens_out)
    return res


def parse_json(text: str) -> dict:
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", t, flags=re.S)
        if m:
            return json.loads(m.group(0))
        raise
