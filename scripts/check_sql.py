import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "eval"))

from app.sql_path import answer_sql
from score_sql import close

golden = [json.loads(l) for l in (ROOT / "eval" / "golden_eval.jsonl").read_text().splitlines() if l.strip()]
items = [g for g in golden if g["kind"] == "sql"]
hybrid_q = next(g for g in golden if g.get("expected_id") == "sql-01")
items.insert(0, {"id": "sql-01", "question": "What was total revenue for the EMEA region in Q2 of the latest year?",
                 "expected_numbers": hybrid_q["expected_numbers"]})
passed = 0
for it in items:
    r = answer_sql(it["question"])
    vals = [float(v) for row in r["rows"] for v in row.values() if isinstance(v, (int, float))]
    ok = not r["error"] and all(any(close(v, e) for v in vals) for e in it["expected_numbers"])
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'}  {it['id']}  {it['question']}")
    if not ok:
        print(f"      expected {it['expected_numbers']}\n      got {r['rows'][:5]}\n      sql {r['sql']!r}\n      error {r['error']}")
    time.sleep(2)
print(f"\n{passed}/{len(items)} correct")
