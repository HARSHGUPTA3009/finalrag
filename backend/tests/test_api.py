import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)
H = {"X-Demo-Passcode": "test-pass"}


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_chat_needs_passcode():
    assert client.post("/chat", json={"question": "hi"}).status_code == 401


def test_chat_ok(monkeypatch):
    monkeypatch.setattr(main, "run", lambda q, **kw: {
        "answer": "ok", "route": "docs", "citations": [], "sql": "", "rows": [],
        "guardrail": {"action": "NONE", "policy": "", "reason": ""},
        "scores": {"grounding": 1, "relevance": 1}, "latency_ms": 1, "tokens": {"in": 1, "out": 1},
        "trace_url": "", "session_id": kw.get("session_id") or "s1"})
    monkeypatch.setattr(main.sessions, "save_turn", lambda *a: None)
    monkeypatch.setattr(main.sessions, "history", lambda s: "")
    r = client.post("/chat", json={"question": "What is the SLA?"}, headers=H)
    assert r.status_code == 200 and r.json()["answer"] == "ok"


def test_bad_mode_rejected():
    assert client.post("/chat", json={"question": "x", "mode": "evil"}, headers=H).status_code == 422


def test_file_traversal_rejected():
    assert client.get("/files/..%2F..%2Fetc%2Fpasswd", headers=H).status_code in (400, 404)
    assert client.get("/files/nope.pdf", headers=H).status_code == 404
