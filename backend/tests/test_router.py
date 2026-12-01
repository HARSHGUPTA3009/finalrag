import json

from app import router
from tests.fakes import fake_chat


def test_precheck():
    assert router.precheck("Total revenue by region in 2023") == "sql"
    assert router.precheck("What is the Enterprise uptime SLA?") == "docs"
    assert router.precheck("Compare our Enterprise tier SLA against compliance requirements "
                           "and calculate total Q2 revenue for EMEA") is None


def test_mode_overrides(monkeypatch):
    monkeypatch.setattr(router, "chat", fake_chat({}))
    assert router.route("anything", mode="sql")["route"] == "sql"


def test_model_splits_hybrid(monkeypatch):
    reply = {"route": "hybrid", "standalone_question": "q", "doc_question": "SLA vs compliance",
             "sql_question": "Q2 EMEA revenue", "doc_filters": {"doc_type": ["product_spec"]}}
    monkeypatch.setattr(router, "chat", fake_chat({"router": json.dumps(reply)}))
    r = router.route("Compare our Enterprise tier SLA against compliance and total Q2 revenue for EMEA")
    assert r["route"] == "hybrid" and r["sql_question"] == "Q2 EMEA revenue"


def test_bad_model_reply_falls_back(monkeypatch):
    monkeypatch.setattr(router, "chat", fake_chat({"router": "not json"}))
    assert router.route("SLA and revenue together please")["route"] in ("docs", "sql", "hybrid")
