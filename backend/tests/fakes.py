from app.llm import LLMResult


def fake_chat(replies):
    calls = []

    def _chat(step, system, user, **kw):
        calls.append((step, user))
        r = replies.get(step, "")
        text = r(user) if callable(r) else r
        if isinstance(text, LLMResult):
            return text
        return LLMResult(text=text, model="fake", provider="fake", tokens_in=10, tokens_out=5)

    _chat.calls = calls
    return _chat
