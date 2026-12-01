from app import sql_path
from tests.fakes import fake_chat


def test_retry_after_bad_sql(monkeypatch):
    replies = iter(["DROP TABLE saas_sales", "SELECT 60811.68 AS total_revenue_usd FROM saas_sales"])
    monkeypatch.setattr(sql_path, "chat", fake_chat({"text_to_sql": lambda u: next(replies)}))
    monkeypatch.setattr(sql_path, "schema_card", lambda: "TABLE saas_sales (1 rows)")
    monkeypatch.setattr(sql_path, "run", lambda sql: (["total_revenue_usd"], [{"total_revenue_usd": 60811.68}]))
    r = sql_path.answer_sql("EMEA Q2 revenue")
    assert r["error"] == "" and r["rows"] == [{"total_revenue_usd": 60811.68}]
    assert r["sql"].endswith("LIMIT 200")


def test_gives_up_after_two_failures(monkeypatch):
    monkeypatch.setattr(sql_path, "chat", fake_chat({"text_to_sql": "DELETE FROM saas_sales"}))
    monkeypatch.setattr(sql_path, "schema_card", lambda: "")
    r = sql_path.answer_sql("x")
    assert r["rows"] == [] and "SELECT" in r["error"]


def test_empty_result_retries_with_year_hint(monkeypatch):
    replies = iter(["SELECT SUM(sales) AS s FROM saas_sales WHERE fiscal_year = 2024",
                    "SELECT SUM(sales) AS s FROM saas_sales WHERE fiscal_year = 2023"])
    prompts_seen = []

    def reply(u):
        prompts_seen.append(u)
        return next(replies)
    monkeypatch.setattr(sql_path, "chat", fake_chat({"text_to_sql": reply}))
    monkeypatch.setattr(sql_path, "schema_card", lambda: "")
    monkeypatch.setattr(sql_path, "year_range", lambda: (2020, 2023))
    monkeypatch.setattr(sql_path, "run", lambda sql: (["s"], [{"s": 1.0}] if "2023" in sql else []))
    r = sql_path.answer_sql("Q2 EMEA revenue")
    assert r["rows"] == [{"s": 1.0}]
    assert "only covers 2020-2023" in prompts_seen[1]


def test_pii_only_result_is_flagged(monkeypatch):
    monkeypatch.setattr(sql_path, "chat", fake_chat({"text_to_sql": "SELECT contact_name FROM saas_sales"}))
    monkeypatch.setattr(sql_path, "schema_card", lambda: "")
    monkeypatch.setattr(sql_path, "run", lambda sql: (["contact_name"], [{"contact_name": "A B"}]))
    monkeypatch.setattr(sql_path, "count_distinct", lambda sql, cols: 42)
    r = sql_path.answer_sql("List contact names for EMEA")
    assert r["pii_only"] and r["pii_count"] == 42 and r["rows"] == [{"contact_name": "[MASKED]"}]
