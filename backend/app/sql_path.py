from __future__ import annotations

import re
import threading

from . import prompts, tracing
from .config import PII_COLUMNS, TABLES, settings
from .llm import chat

_lock = threading.Lock()
_con = None
FORBIDDEN = re.compile(
    r"\b(insert|update|delete|merge|drop|create|alter|attach|detach|copy|export|import|install|load|"
    r"pragma|call|checkpoint|vacuum|truncate|"
    r"read_csv\w*|read_parquet|read_json\w*|read_text|read_blob|parquet_scan|glob|getenv)\b",
    re.I)


class SQLError(ValueError):
    pass


def connection():
    global _con
    with _lock:
        if _con is None:
            import duckdb
            con = duckdb.connect(":memory:")
            for t in TABLES:
                files = sorted((settings.tables_dir / t).glob("*.parquet"))
                if not files:
                    raise FileNotFoundError(f"No Parquet files in {settings.tables_dir / t}")
                paths = ", ".join(f"'{p.as_posix()}'" for p in files)
                con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_parquet([{paths}])")
            con.execute("SET enable_external_access = false")
            con.execute("SET lock_configuration = true")
            _con = con
    return _con


def schema_card() -> str:
    con = connection().cursor()
    lines = []
    for t in TABLES:
        n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        lines.append(f"TABLE {t} ({n} rows)")
        for col, typ, *_ in con.execute(f"DESCRIBE {t}").fetchall():
            if col in PII_COLUMNS:
                ex = "(personal data, masked in answers)"
            else:
                vals = con.execute(
                    f'SELECT DISTINCT "{col}" FROM {t} WHERE "{col}" IS NOT NULL LIMIT 4').fetchall()
                ex = ", ".join(str(v[0])[:30] for v in vals)
            lines.append(f"  {col} {typ}  e.g. {ex}")
    lo, hi = year_range()
    if hi:
        lines.append(f"\nsaas_sales covers fiscal_year {lo} to {hi}. The latest year in the data is {hi}.")
    return "\n".join(lines)


def year_range() -> tuple[int | None, int | None]:
    try:
        lo, hi = connection().cursor().execute(
            "SELECT MIN(fiscal_year), MAX(fiscal_year) FROM saas_sales").fetchone()
        return (int(lo), int(hi)) if hi is not None else (None, None)
    except Exception:
        return None, None


def validate(sql: str) -> str:
    s = re.sub(r"^```(?:sql)?\s*|\s*```$", "", sql.strip(), flags=re.I | re.S).strip().rstrip(";").strip()
    no_strings = re.sub(r"'(?:[^']|'')*'", "''", s)
    no_comments = re.sub(r"--[^\n]*|/\*.*?\*/", " ", no_strings, flags=re.S)
    if not re.match(r"^\s*(select|with)\b", no_comments, re.I):
        raise SQLError("Only SELECT/WITH queries are allowed")
    if ";" in no_comments:
        raise SQLError("Only one statement is allowed")
    bad = FORBIDDEN.search(no_comments)
    if bad:
        raise SQLError(f"Keyword not allowed: {bad.group(0)}")
    refs = {m.lower() for m in re.findall(r"\b(?:from|join)\s+([a-zA-Z_][\w.]*)", no_comments, re.I)}
    ctes = {m.lower() for m in re.findall(r"\b([a-zA-Z_]\w*)\s+as\s*\(", no_comments, re.I)}
    unknown = {r.split(".")[-1] for r in refs} - set(TABLES) - ctes
    if unknown:
        raise SQLError(f"Unknown table(s): {', '.join(sorted(unknown))}")
    if not re.search(r"\blimit\s+\d+\s*$", no_comments, re.I):
        s = f"{s}\nLIMIT 200"
    return s


def run(sql: str) -> tuple[list[str], list[dict]]:
    cur = connection().cursor()
    res = cur.execute(sql)
    cols = [d[0] for d in res.description]
    rows = [dict(zip(cols, r)) for r in res.fetchall()]
    return cols, rows


def mask_rows(rows: list[dict]) -> tuple[list[dict], bool]:
    masked = False
    out = []
    for r in rows:
        r2 = {}
        for k, v in r.items():
            if k.lower() in PII_COLUMNS and v is not None:
                r2[k], masked = "[MASKED]", True
            elif isinstance(v, float):
                r2[k] = round(v, 4)
            elif hasattr(v, "isoformat"):
                r2[k] = v.isoformat()
            else:
                r2[k] = v
        out.append(r2)
    return out, masked


def answer_sql(question: str) -> dict:
    with tracing.span("sql_path", input={"question": question}) as sp:
        user = prompts.render("text_to_sql", schema=schema_card(), question=question)
        sql, error = "", ""
        for attempt in range(2):
            res = chat("text_to_sql", "You write DuckDB SQL. Reply with SQL only.", user,
                       temperature=0, max_tokens=600)
            try:
                sql = validate(res.text)
                cols, rows = run(sql)
                if not rows and attempt == 0:
                    raise SQLError(empty_hint(sql))
                pii_only = bool(cols) and all(c.lower() in PII_COLUMNS for c in cols)
                rows, masked = mask_rows(rows)
                sp.update(output={"sql": sql, "rows": len(rows), "pii_only": pii_only})
                return {"sql": sql, "columns": cols, "rows": rows, "masked": masked, "error": "",
                        "pii_only": pii_only, "pii_count": count_distinct(sql, cols) if pii_only else 0}
            except Exception as e:
                error = str(e)
                sql = sql or res.text
                user += (f"\n\nYour previous SQL failed.\nSQL:\n{res.text}\nError: {error}\n"
                         "Write a corrected query.")
        sp.update(output={"error": error})
        return {"sql": sql, "columns": [], "rows": [], "masked": False, "error": error}


def count_distinct(sql: str, cols: list[str]) -> int:
    inner = re.sub(r"\blimit\s+\d+\s*$", "", sql.strip(), flags=re.I)
    col = cols[0].replace('"', '""')
    try:
        return int(connection().cursor().execute(
            f'SELECT COUNT(DISTINCT "{col}") FROM ({inner}) AS q').fetchone()[0])
    except Exception:
        return 0


def empty_hint(sql: str) -> str:
    lo, hi = year_range()
    years = {int(y) for y in re.findall(r"\b(19\d\d|20\d\d)\b", sql)}
    msg = "The query returned 0 rows."
    if hi and any(y < lo or y > hi for y in years):
        msg += (f" It filters on year(s) {sorted(years)}, but the data only covers {lo}-{hi}. "
                f"If the question gave no year, use the latest year: {hi}.")
    else:
        msg += " Check the filter values against the examples in the schema (they are case-sensitive)."
    return msg


def rows_markdown(cols: list[str], rows: list[dict], limit: int = 50) -> str:
    if not rows:
        return "(no rows)"
    head = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols)
    body = "\n".join("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |" for r in rows[:limit])
    more = f"\n({len(rows) - limit} more rows not shown)" if len(rows) > limit else ""
    return f"{head}\n{body}{more}"
