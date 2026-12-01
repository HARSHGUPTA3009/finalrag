# PROGRESS

## Status: complete, ready for submission

| Step | Result |
|---|---|
| Keys (`make keys`) | 5/5 services OK |
| Unit tests (`make test`) | all pass |
| Ingestion (`make ingest`) | 9 PDFs → 34 chunks; Enterprise spec ranks first for the SLA query |
| SQL (`make sqlcheck`) | 11/11 |
| End to end | EMEA Q2 2023 = $60,811.68 in the app; SLA vs compliance table with citations |
| Local app (`bash run.sh`) | chat, citations, SQL panel, guardrails working in the browser |
| Guardrails | injection, discount promise and harmful requests blocked; PII masked |
| Test set | 50 end-to-end cases in 7 kinds ready (`make cases-local`) |
| Claude Code | permissions, test hooks, `/refine`, `/verify`, `case-reviewer` |

## Next (optional)
1. `make cases-local` and review `eval/results/report_v1.md`.
2. Deploy: Render blueprint + Vercel (README §9).
3. `make eval` to compare answer prompt v1 and v2.
