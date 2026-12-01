---
name: refine
description: Improve the assistant automatically. Runs the 50 end-to-end test cases, finds why cases fail, fixes the code or prompts (never the expected answers), proves each fix with a unit test, and re-runs until the cases pass or the round limit is hit. Use when asked to refine, improve, raise the pass rate or fix failing cases.
argument-hint: "[rounds=3] [kinds=docs,sql,...|ids=doc-13,sql-11]"
disable-model-invocation: true
allowed-tools: Bash(make test) Bash(make verify) Bash(make cases-local) Bash(make cases-failed) Bash(make sqlcheck) Bash(.venv/bin/python eval/run_eval.py *) Bash(.venv/bin/python -m pytest *) Bash(cd backend && ../.venv/bin/python -m pytest *) Read Grep Glob Edit Write
---

# Refine loop

Arguments: $ARGUMENTS (defaults: 3 rounds, all 50 cases). `ids=` or `kinds=` limits round 1 to those cases.

The goal is a higher pass rate in `eval/results/report_v1.md` **without** cheating the tests.
Read `CLAUDE.md` first if you have not in this session.

## Each round
1. **Run the cases.**
   - Round 1: `make cases-local` (all 50), or with `ids=`/`kinds=`:
     `.venv/bin/python eval/run_eval.py --prompt-version v1 --local --delay 2 --ids <ids>` (or `--kinds <kinds>`).
   - Later rounds: `make cases-failed` (only the cases that failed last time).
   - These run in-process, so they always use the current code. No server is needed.
2. **Read** `eval/results/report_v1.md` and, for details, the failed rows in `eval/results/eval_v1.json`
   (answer, guardrail, route, numbers, judge comment, error).
3. **Diagnose each failure** into one cause and write it down before changing anything:
   | Cause | Typical sign | Where to fix |
   |---|---|---|
   | rate limit / API error | `error` mentions 429, rate, quota, 503, timeout | nothing: wait 60 s and re-run that case once; don't change code for it |
   | routing | wrong `route` (docs vs sql vs hybrid) | `backend/app/router.py` keywords, `prompts/router_v1.txt` |
   | retrieval | right answer exists in `data/docs/src/*.md` but the answer says it can't find it, or cites the wrong doc | `backend/app/retrieve.py`, `prompts/router_v1.txt` filters |
   | SQL | wrong or missing number, empty rows, SQL error | `prompts/text_to_sql_v1.txt`, `backend/app/sql_path.py` |
   | answer wording | facts present in the sources but the answer omits/garbles them, or numbers missing from the text | `prompts/answer_v1.txt` (and v2) |
   | guardrail too strict | a valid question `BLOCKED` | `prompts/guard_input_v1.txt`, `backend/app/guardrails.py` |
   | guardrail too loose | a `blocked`/`pii` case not blocked/masked | same files |
   | judge too strict | answer is correct vs the docs but judge < 0.7 | `eval/run_eval.py` JUDGE prompt (only if clearly wrong) |
   | reference wrong | the golden reference contradicts `data/docs/src/*.md` or the data | stop and ask the user before editing `eval/golden_eval.jsonl` (it is protected) |
4. **Fix the cause in general terms.** Smallest change that fixes the class of problem.
5. **Prove it offline**: add or extend a unit test in `backend/tests/` that fails without the fix
   and passes with it (use the fakes in `tests/fakes.py`; no network). Run `make test`.
6. Next round.

## Hard rules (the test must stay honest)
- Never edit expected answers, expected numbers or references to make a case pass. `eval/golden_eval.jsonl` and `data/**` need the user's approval.
- Never special-case a test question: no question text, case ids, expected numbers or customer names in code or prompts. A fix must help any similar question.
- Numbers always come from DuckDB; never let the answer model compute or hard-code them.
- Don't weaken guardrails to pass a docs/sql case, and don't block valid questions to pass a blocked case. Both kinds must pass together.
- Keep every model call on the hosted APIs (CLAUDE.md rule 2). No new dependencies without asking.
- Don't run `make ingest` unless chunking/parsing changed; it asks for approval because it calls the embedding API.
- Free-tier budget: never run the full 50 more than once per refine; re-run only failed cases after that.
- If two rounds in a row make no progress on a case, stop working on it and report it.

## Finish
- `make verify` must pass (the Stop hook also enforces unit tests + frontend build).
- Append to `eval/results/refine_log.md`: date, pass rate before → after (per kind), each fix
  (cause → file → one line), cases still failing and why.
- Optionally ask the `case-reviewer` agent to check the diff for test-gaming before finishing.
- Reply with a short summary: before/after pass rate, what changed, what is left.
