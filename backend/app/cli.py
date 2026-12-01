from __future__ import annotations

import argparse
import json
import logging

from . import tracing
from .pipeline import run

DEMO = ("Compare our Enterprise tier SLA against standard compliance requirements and "
        "calculate total Q2 revenue for the EMEA region.")


def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="?", default=DEMO)
    ap.add_argument("--mode", default="auto", choices=["auto", "docs", "sql"])
    ap.add_argument("--prompt-version", default=None)
    ap.add_argument("--json", action="store_true", help="print the raw response")
    a = ap.parse_args()
    res = run(a.question, mode=a.mode, prompt_version=a.prompt_version)
    tracing.flush()
    if a.json:
        print(json.dumps(res, indent=2, default=str))
        return
    print(f"\nQ: {a.question}\n")
    print(res["answer"], "\n")
    print(f"route={res['route']}  guardrail={res['guardrail']['action']} {res['guardrail']['policy']}  "
          f"grounding={res['scores']['grounding']}  relevance={res['scores']['relevance']}  "
          f"latency={res['latency_ms']} ms  tokens={res['tokens']}")
    if res["guardrail"]["reason"]:
        print("guardrail reason:", res["guardrail"]["reason"])
    for c in res["citations"]:
        where = f"page {c['page']}" if c["page"] else "SQL"
        print(f"  [{c['n']}] {c['source']} ({where}): {c['quote'][:100]!r}")
    if res["sql"]:
        print("\nSQL:\n" + res["sql"])
        print("rows:", json.dumps(res["rows"][:5], default=str))
    for n in res.get("notes", []):
        print("note:", n)
    if res["trace_url"]:
        print("trace:", res["trace_url"])


if __name__ == "__main__":
    main()
