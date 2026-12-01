from app import llm


class RateLimited(Exception):
    status_code = 429


def test_groq_switches_model_on_rate_limit(monkeypatch):
    tried = []

    def fake_call(model, *a, **k):
        tried.append(model)
        if model == "m1":
            raise RateLimited("429 too many tokens")
        return llm.LLMResult("ok", model, "groq", 1, 1)

    monkeypatch.setattr(llm, "groq_candidates", lambda role: ["m1", "m2"])
    monkeypatch.setattr(llm, "_groq_call", fake_call)
    res = llm._groq_chain("answer", "s", "u", False, 0.1, 100)
    assert res.model == "m2" and tried == ["m1", "m2"]


def test_strip_think_and_parse_json():
    assert llm.parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert llm.parse_json('sure: {"route": "sql"} thanks') == {"route": "sql"}
