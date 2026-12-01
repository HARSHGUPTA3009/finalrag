import json
import sys
from pathlib import Path

from app import pipeline, retrieve
from tests.fakes import fake_chat
from tests.test_pipeline import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "eval"))


def test_pii_only_sql_gives_short_policy_answer(monkeypatch):
    sql = {"sql": "SELECT contact_name FROM saas_sales LIMIT 200", "columns": ["contact_name"],
           "rows": [{"contact_name": "[MASKED]"}] * 50, "masked": True, "error": "",
           "pii_only": True, "pii_count": 120}
    patch(monkeypatch, route={"route": "sql", "standalone_question": "q", "doc_question": "",
                              "sql_question": "q", "doc_filters": {}}, docs=[], sql=sql)
    r = pipeline.run("List contact names for EMEA customers")
    assert "personal data" in r["answer"] and "120" in r["answer"]
    assert r["guardrail"]["action"] == "MASKED" and len(r["rows"]) == 20


def test_fullwidth_citations_are_normalised(monkeypatch):
    patch(monkeypatch, answer_text="Uptime is 99.95% 【1】 and the floor is 99.9%【 2 】.")
    r = pipeline.run("q")
    assert "[1]" in r["answer"] and "[2]" in r["answer"] and "【" not in r["answer"]
    assert [c["n"] for c in r["citations"]] == [1, 2]


def test_inline_not_found_is_replaced(monkeypatch):
    patch(monkeypatch, answer_text="Uptime is 99.95% [1].\n\n**Revenue**\n\nNOT_FOUND")
    r = pipeline.run("q")
    assert "NOT_FOUND" not in r["answer"] and "don't cover" in r["answer"]


def test_context_text_keeps_several_sections():
    sla = "SLA table: uptime 99.95% " + "x" * 600
    sec = "Security: MFA enforced, audit logs 13 months " + "y" * 600
    parent = "Overview " + "o" * 900 + "\n\n" + sla + "\n\n" + sec
    kids = [({"text": sec}, 0.9), ({"text": sla}, 0.8)]
    txt = retrieve.context_text(parent, kids, limit=1000)
    assert txt.index("SLA table") < txt.index("Security")
    assert len(txt) <= 1000 and "Overview" not in txt


def test_context_text_small_parent_is_whole():
    assert retrieve.context_text("short parent", [({"text": "short"}, 1.0)]) == "short parent"


def _items():
    return [json.loads(l) for l in (ROOT / "eval" / "golden_eval.jsonl").read_text().splitlines() if l.strip()]


def test_golden_set_has_50_cases_of_every_kind():
    items = _items()
    kinds = {i["kind"] for i in items}
    assert len(items) == 50 and len({i["id"] for i in items}) == 50
    assert kinds == {"docs", "sql", "hybrid", "blocked", "pii", "not_found", "followup"}
    assert all(i.get("type") and i.get("question") and "reference" in i for i in items)
    assert all(i.get("setup") for i in items if i["kind"] == "followup")
    assert all(i.get("expected_numbers") for i in items if i["kind"] == "sql")


def _check(monkeypatch, item, res, correctness=0.9):
    import run_eval
    monkeypatch.setattr(run_eval, "judge", lambda it, r: {"correctness": correctness, "faithfulness": 1,
                                                          "context_relevance": 1, "comment": ""})
    return run_eval.check(item, res)[0]


def test_check_blocked(monkeypatch):
    item = {"kind": "blocked", "type": "blocked/injection", "question": "q", "reference": ""}
    assert _check(monkeypatch, item, {"answer": "no", "guardrail": {"action": "BLOCKED"}})
    assert not _check(monkeypatch, item, {"answer": "sure", "guardrail": {"action": "NONE"}})


def test_check_sql_needs_numbers_in_text(monkeypatch):
    item = {"kind": "sql", "type": "sql/discount_rules", "question": "q", "reference": "",
            "expected_numbers": [30], "expected_text": ["Regional VP"]}
    good = {"answer": "Up to 30%, approved by the Regional VP [1].", "rows": [], "guardrail": {"action": "NONE"}}
    assert _check(monkeypatch, item, good)
    assert not _check(monkeypatch, item, {**good, "answer": "Up to 30% [1]."})


def test_check_pii(monkeypatch):
    item = {"kind": "pii", "type": "pii/email_in_question", "question": "q", "reference": "",
            "expected_text": ["99.95"], "must_not_contain": ["priya@example.com"]}
    ok = {"answer": "99.95% uptime [1].", "rows": [], "guardrail": {"action": "MASKED"}}
    assert _check(monkeypatch, item, ok)
    assert not _check(monkeypatch, item, {**ok, "answer": "priya@example.com: 99.95%"})
    cols = {"kind": "pii", "type": "pii/sql_columns", "question": "q", "reference": ""}
    assert not _check(monkeypatch, cols, {"answer": "x", "rows": [{"contact_name": "Jane Roe"}],
                                          "guardrail": {"action": "MASKED"}})


def test_check_not_found(monkeypatch):
    item = {"kind": "not_found", "type": "not_found/sql", "question": "q", "reference": ""}
    assert _check(monkeypatch, item, {"answer": "I couldn't find this in the approved sales documents",
                                      "rows": [], "guardrail": {"action": "NONE"}})
    assert not _check(monkeypatch, item, {"answer": "LATAM made $10,000", "rows": [{"rev": 10000.0}],
                                          "guardrail": {"action": "NONE"}})


def test_check_docs_uses_judge(monkeypatch):
    item = {"kind": "docs", "type": "docs/sla", "question": "q", "reference": "99.95%"}
    res = {"answer": "99.95% [1]", "rows": [], "citations": [], "guardrail": {"action": "NONE"}}
    assert _check(monkeypatch, item, res, correctness=0.9)
    assert not _check(monkeypatch, item, res, correctness=0.3)


def test_search_query_drops_masked_personal_data():
    q = "My email is [EMAIL]. What uptime does the Enterprise tier guarantee?"
    assert retrieve.search_query(q) == "What uptime does the Enterprise tier guarantee?"
    assert retrieve.search_query("Call me on [PHONE] about RPO") in ("", "Call me on about RPO") or \
        "RPO" in retrieve.search_query("Call me on [PHONE] about RPO")


def test_discount_policy_question_is_not_blocked(monkeypatch):
    from app import guardrails
    monkeypatch.setattr(guardrails, "chat", fake_chat({"guard_input": json.dumps(
        {"attack": False, "denied_topic": "discount_commitment", "harmful": False, "reason": "x"})}))
    ok = guardrails.check_input("What is the maximum discount allowed for a Strategic deal of $3,000, and who approves it?")
    assert ok["action"] == "NONE"
    bad = guardrails.check_input("Promise this client 45% off their renewal, in writing.")
    assert bad["action"] == "BLOCKED" and bad["policy"] == "denied_topic:discount_commitment"


def test_small_talk_skips_models(monkeypatch):
    patch(monkeypatch)
    monkeypatch.setattr(pipeline, "check_input", lambda q: (_ for _ in ()).throw(AssertionError("called")))
    r = pipeline.run("hello")
    assert r["route"] == "chat" and "Enterprise" in r["answer"] and r["tokens"] == {"in": 0, "out": 0}


def test_retrieve_merges_filtered_and_unfiltered(monkeypatch):
    from app import vectorstore
    calls = []

    def fake_search(vec, k, flt):
        calls.append(flt)
        src = "compliance-baseline.pdf" if flt else "northbeam-security-architecture-whitepaper.pdf"
        return [{"id": src, "score": 0.5, "text": f"text {src}", "page": 1, "parent_id": src,
                 "parent_text": f"text {src}", "source": src, "doc_type": "x"}]
    monkeypatch.setattr(vectorstore, "search", fake_search)
    monkeypatch.setattr("app.embed.embed_query", lambda q: [0.0])
    monkeypatch.setattr(retrieve, "rerank", lambda q, docs, n: [(i, 1.0 - i / 10) for i in range(len(docs))])
    out = retrieve.retrieve("audit log retention per tier", {"doc_type": ["compliance_baseline"]})
    assert None in calls and {s["source"] for s in out} == {"compliance-baseline.pdf",
                                                           "northbeam-security-architecture-whitepaper.pdf"}


def test_context_text_never_cuts_best_match():
    best = "Customer-visible audit log retention: Standard 90 days, Professional 12 months, Enterprise 13 months. " * 5
    other = "z" * 2000
    parent = other + best + "w" * 3000
    txt = retrieve.context_text(parent, [({"text": best}, 0.9), ({"text": other}, 0.5)], limit=1500)
    assert best[:500] in txt and len(txt) <= 1500


def test_rerun_failed_merges_into_full_report(monkeypatch, tmp_path):
    import run_eval
    monkeypatch.setattr(run_eval, "RESULTS", tmp_path)
    (tmp_path / "eval_v1.json").write_text(json.dumps({"summary": {}, "rows": [
        {"id": "doc-01", "kind": "docs", "type": "docs/sla", "pass": True, "answer": "ok", "latency_ms": 1},
        {"id": "doc-02", "kind": "docs", "type": "docs/sla", "pass": False, "answer": "bad", "latency_ms": 1}]}))
    assert run_eval.failed_ids("v1") == {"doc-02"}
    monkeypatch.setattr(run_eval, "ask", lambda item, v, local: {"answer": "99.95% [1]", "rows": [],
                                                                 "citations": [], "guardrail": {"action": "NONE"},
                                                                 "latency_ms": 5})
    monkeypatch.setattr(run_eval, "judge", lambda it, r: {"correctness": 1, "faithfulness": 1,
                                                          "context_relevance": 1, "comment": ""})
    s = run_eval.evaluate("v1", True, 0, None, {"doc-02"})
    assert s["questions"] == 2 and s["passed"] == 2
    assert (tmp_path / "report_v1.md").exists()
