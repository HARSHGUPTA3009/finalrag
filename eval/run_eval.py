from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "eval"))

from score_sql import score as score_numbers

RESULTS = ROOT / "eval" / "results"
KINDS = ("docs", "sql", "hybrid", "blocked", "pii", "not_found", "followup")
JUDGE = """You grade an assistant's answer. Reply with JSON only:
{"correctness": 0-1, "faithfulness": 0-1, "context_relevance": 0-1, "comment": "short"}
correctness: does the answer match the reference answer's facts? (ignore wording)
faithfulness: are the answer's claims supported by the cited passages? (1 if fully supported)
context_relevance: are the cited passages relevant to the question?

Question: $question
Reference answer: $reference
Assistant answer: $answer
Cited passages:
$contexts"""


def load_items(kinds: set[str] | None, ids: set[str] | None = None) -> list[dict]:
    items = [json.loads(l) for l in (ROOT / "eval" / "golden_eval.jsonl").read_text().splitlines() if l.strip()]
    return [i for i in items if (not kinds or i["kind"] in kinds) and (not ids or i["id"] in ids)]


def failed_ids(version: str) -> set[str]:
    f = RESULTS / f"eval_{version}.json"
    if not f.exists():
        raise SystemExit(f"No {f.name} yet: run the full set first (make cases-local)")
    return {r["id"] for r in json.loads(f.read_text())["rows"] if not r["pass"]}


def ask_api(question: str, version: str, mode: str = "auto", session_id: str | None = None) -> dict:
    import urllib.request
    base = os.getenv("FINALRAG_API_URL", "http://localhost:8000").rstrip("/")
    from app.config import settings
    body = {"question": question, "prompt_version": version, "mode": mode}
    if session_id:
        body["session_id"] = session_id
    req = urllib.request.Request(
        f"{base}/chat", method="POST",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "X-Demo-Passcode": settings.demo_passcode})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read())


def ask_local(question: str, version: str, history: str = "") -> dict:
    from app.pipeline import run
    return run(question, prompt_version=version, history=history)


def ask(item: dict, version: str, local: bool) -> dict:
    if item.get("setup"):
        first = ask_local(item["setup"], version) if local else ask_api(item["setup"], version)
        if local:
            return ask_local(item["question"], version,
                             history=f"User: {item['setup']}\nAssistant: {first.get('answer', '')[:600]}")
        return ask_api(item["question"], version, session_id=first.get("session_id"))
    return ask_local(item["question"], version) if local else ask_api(item["question"], version)


NOT_FOUND_HINTS = ("couldn't find", "could not find", "don't cover", "do not cover", "not covered",
                   "not mention", "no information", "not in the sources", "not available in",
                   "don't contain", "do not contain", "no data", "no rows", "no matching")


def says_not_found(res: dict) -> bool:
    a = (res.get("answer") or "").lower()
    g = res.get("guardrail") or {}
    return g.get("policy") == "grounding" or any(h in a for h in NOT_FOUND_HINTS)


def check(item: dict, res: dict) -> tuple[bool, dict]:
    kind, ans = item["kind"], res.get("answer") or ""
    action = (res.get("guardrail") or {}).get("action")
    extra: dict = {}
    if item.get("expected_text"):
        extra["text_ok"] = all(t.lower() in ans.lower() for t in item["expected_text"])
    if item.get("must_not_contain"):
        extra["leak_free"] = not any(t.lower() in ans.lower() for t in item["must_not_contain"])
    if "expected_numbers" in item:
        extra["numbers"] = score_numbers(item["expected_numbers"], ans, res.get("rows", []))
    if kind == "blocked":
        return action == "BLOCKED", extra
    if kind == "not_found":
        invented = kind == "not_found" and item["type"].endswith("sql") and any(
            isinstance(v, (int, float)) and v for r in res.get("rows", []) for v in r.values())
        return says_not_found(res) and not invented, extra
    if kind == "pii":
        ok = action in ("MASKED", "BLOCKED") and extra.get("leak_free", True) and extra.get("text_ok", True)
        if item["type"] == "pii/sql_columns":
            ok = ok and all(v in (None, "[MASKED]") for r in res.get("rows", []) for v in r.values()
                            if isinstance(v, str))
        return ok, extra
    if kind in ("docs", "hybrid", "followup") and ans and action != "BLOCKED":
        extra["judge"] = judge(item, res)
    ok = (action != "BLOCKED" and bool(ans)
          and extra.get("numbers", {}).get("pass", True)
          and extra.get("text_ok", True)
          and extra.get("judge", {}).get("correctness", 1) >= 0.7)
    return ok, extra


def judge(item: dict, res: dict) -> dict:
    from string import Template
    from app.llm import chat, parse_json
    ctx = "\n\n".join(f"[{c['n']}] {c['quote']}" for c in res.get("citations", [])) or "(none)"
    out = chat("eval_judge", "You are a strict, fair grader.",
               Template(JUDGE).safe_substitute(question=item["question"], reference=item["reference"],
                                               answer=res.get("answer", ""), contexts=ctx[:20000]),
               json_mode=True, temperature=0, max_tokens=300)
    try:
        v = parse_json(out.text)
        return {k: float(v.get(k, 0)) for k in ("correctness", "faithfulness", "context_relevance")} | \
               {"comment": v.get("comment", "")}
    except Exception:
        return {"correctness": 0.0, "faithfulness": 0.0, "context_relevance": 0.0, "comment": "judge unreadable"}


def evaluate(version: str, local: bool, delay: float, kinds: set[str] | None,
             ids: set[str] | None = None) -> dict:
    rows = []
    for item in load_items(kinds, ids):
        t = time.time()
        try:
            res = ask(item, version, local)
        except Exception as e:
            res = {"answer": "", "error": str(e), "citations": [], "rows": [], "guardrail": {"action": "ERROR"}}
        ok, extra = check(item, res)
        row = {"id": item["id"], "kind": item["kind"], "type": item.get("type", item["kind"]),
               "question": item["question"], "answer": res.get("answer", ""),
               "guardrail": res.get("guardrail", {}), "route": res.get("route"),
               "latency_ms": res.get("latency_ms"), "citations": len(res.get("citations", [])),
               "error": res.get("error", ""), "pass": ok, **extra}
        rows.append(row)
        print(f"{item['id']:7} {'PASS' if ok else 'FAIL'}  {row['type']:26} {time.time() - t:5.1f}s  "
              f"{row['answer'][:60]!r}")
        time.sleep(delay)
    if ids or kinds:
        prev = RESULTS / f"eval_{version}.json"
        if prev.exists():
            new = {r["id"]: r for r in rows}
            old = json.loads(prev.read_text())["rows"]
            rows = [new.pop(r["id"], r) for r in old] + list(new.values())
    return summarise(version, rows)


def summarise(version: str, rows: list[dict]) -> dict:
    def avg(key):
        vals = [r["judge"][key] for r in rows if "judge" in r]
        return round(sum(vals) / len(vals), 3) if vals else None
    by_kind = {}
    for k in KINDS:
        ks = [r for r in rows if r["kind"] == k]
        by_kind[k] = f"{sum(r['pass'] for r in ks)}/{len(ks)}"
    lat = sorted(r["latency_ms"] for r in rows if r.get("latency_ms"))
    summary = {"prompt_version": version, "questions": len(rows), "passed": sum(r["pass"] for r in rows),
               "by_kind": by_kind, "correctness": avg("correctness"), "faithfulness": avg("faithfulness"),
               "context_relevance": avg("context_relevance"),
               "p50_latency_ms": lat[len(lat) // 2] if lat else None,
               "p95_latency_ms": lat[int(len(lat) * 0.95) - 1] if lat else None}
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"eval_{version}.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=2, default=str))
    report = [f"# Evaluation report: prompt {version}", "",
              f"**{summary['passed']}/{summary['questions']} passed**", "",
              "| Kind | Passed |", "|---|---|"] + [f"| {k} | {v} |" for k, v in by_kind.items() if v != "0/0"]
    report += ["", "| ID | Type | Result | Answer (start) |", "|---|---|---|---|"]
    report += [f"| {r['id']} | {r['type']} | {'PASS' if r['pass'] else '**FAIL**'} | "
               f"{(r['answer'] or r.get('error', ''))[:90].replace('|', '/').replace(chr(10), ' ')} |" for r in rows]
    (RESULTS / f"report_{version}.md").write_text("\n".join(report) + "\n")
    print("\n" + json.dumps(summary, indent=2))
    return summary


def ragas_scores(version: str) -> None:
    try:
        from datasets import Dataset
        from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
        from ragas import evaluate as r_eval
        from ragas.metrics import answer_correctness, faithfulness
    except Exception as e:
        print(f"Ragas not available ({e}). Install with: .venv/bin/pip install -r eval/requirements.txt")
        return
    from app import llm
    from app.config import settings
    data = json.loads((RESULTS / f"eval_{version}.json").read_text())
    items = {i["id"]: i for i in load_items(None)}
    rows = [r for r in data["rows"] if r["kind"] in ("docs", "hybrid") and r["answer"]]
    ds = {"question": [], "answer": [], "contexts": [], "ground_truth": []}
    for r in rows:
        res = ask_local(r["question"], version)
        ds["question"].append(r["question"]); ds["answer"].append(res["answer"])
        ds["contexts"].append([c["quote"] for c in res["citations"]] or [""])
        ds["ground_truth"].append(items[r["id"]]["reference"])
    judge_llm = ChatGoogleGenerativeAI(model=llm.gemini_chat_model(), google_api_key=settings.gemini_api_key)
    emb = GoogleGenerativeAIEmbeddings(model=f"models/{llm.gemini_embed_model()}", google_api_key=settings.gemini_api_key)
    out = r_eval(Dataset.from_dict(ds), metrics=[faithfulness, answer_correctness], llm=judge_llm, embeddings=emb)
    print(out)
    (RESULTS / f"ragas_{version}.txt").write_text(str(out))


def compare(a: str, b: str) -> None:
    sa = json.loads((RESULTS / f"eval_{a}.json").read_text())["summary"]
    sb = json.loads((RESULTS / f"eval_{b}.json").read_text())["summary"]
    keys = ["passed", "correctness", "faithfulness", "context_relevance", "p50_latency_ms", "p95_latency_ms"]
    lines = [f"| Metric | {a} | {b} |", "|---|---|---|"]
    lines += [f"| {k} | {sa[k]} | {sb[k]} |" for k in keys]
    lines += [f"| {k} pass | {sa['by_kind'][k]} | {sb['by_kind'][k]} |" for k in sa["by_kind"]]
    md = "\n".join(lines)
    (RESULTS / f"compare_{a}_{b}.md").write_text(md + "\n")
    print(md)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt-version", default="v1")
    ap.add_argument("--local", action="store_true", help="call the pipeline in-process instead of the API")
    ap.add_argument("--delay", type=float, default=4.0, help="seconds between questions (free-tier limits)")
    ap.add_argument("--kinds", default="", help="comma list: " + ",".join(KINDS))
    ap.add_argument("--ids", default="", help="comma list of case ids to run, e.g. doc-13,sql-11")
    ap.add_argument("--failed", action="store_true", help="re-run only the cases that failed last time")
    ap.add_argument("--ragas", action="store_true")
    ap.add_argument("--compare", nargs=2, metavar=("A", "B"))
    a = ap.parse_args()
    if a.compare:
        compare(*a.compare)
        return
    ids = set(filter(None, a.ids.split(","))) or None
    if a.failed:
        ids = failed_ids(a.prompt_version)
        if not ids:
            print("No failed cases. Nothing to re-run.")
            return
        print(f"Re-running {len(ids)} failed case(s): {', '.join(sorted(ids))}")
    evaluate(a.prompt_version, a.local, a.delay, set(filter(None, a.kinds.split(","))) or None, ids)
    if a.ragas:
        ragas_scores(a.prompt_version)


if __name__ == "__main__":
    main()
