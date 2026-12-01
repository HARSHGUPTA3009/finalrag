import pytest

from app.sql_path import SQLError, mask_rows, rows_markdown, validate


def test_select_gets_limit():
    s = validate("SELECT region, SUM(sales) FROM saas_sales GROUP BY region")
    assert s.rstrip().endswith("LIMIT 200")


def test_existing_limit_kept_and_fences_removed():
    s = validate("```sql\nSELECT * FROM discount_tiers LIMIT 5;\n```")
    assert s == "SELECT * FROM discount_tiers LIMIT 5"


def test_cte_allowed():
    validate("WITH q AS (SELECT * FROM saas_sales) SELECT COUNT(*) FROM q")


def test_string_values_do_not_trigger_keywords():
    validate("SELECT * FROM saas_sales WHERE product = 'Delete Create Drop'")


@pytest.mark.parametrize("bad", [
    "DROP TABLE saas_sales",
    "SELECT 1; DROP TABLE saas_sales",
    "SELECT * FROM read_csv('/etc/passwd')",
    "SELECT * FROM secrets_table",
    "COPY saas_sales TO 'x.csv'",
    "SELECT * FROM saas_sales JOIN users ON 1=1",
    "SELECT getenv('HOME')",
])
def test_rejected(bad):
    with pytest.raises(SQLError):
        validate(bad)


def test_mask_rows_hides_pii_columns():
    rows, masked = mask_rows([{"contact_name": "Ann Lee", "customer_id": 7, "sales": 12.345678}])
    assert masked and rows[0]["contact_name"] == "[MASKED]" and rows[0]["customer_id"] == "[MASKED]"
    assert rows[0]["sales"] == 12.3457


def test_rows_markdown():
    md = rows_markdown(["a", "b"], [{"a": 1, "b": 2}])
    assert "| a | b |" in md and "| 1 | 2 |" in md
