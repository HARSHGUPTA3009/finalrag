---
name: verify
description: Full health check of the project before a demo or commit - unit tests, frontend build, SQL accuracy and the demo question. Use when asked to verify, check everything or make sure it still works.
disable-model-invocation: true
allowed-tools: Bash(make verify) Bash(make sqlcheck) Bash(make ask) Bash(make keys) Bash(curl -s http://localhost:8000/health) Read
---

Run these in order and stop at the first failure, showing the exact error:
1. `make verify` (unit tests + frontend build, no API keys needed)
2. `make keys` (5/5 services)
3. `make sqlcheck` (target 11/11)
4. `make ask` (demo question: comparison table with citations and $60,811.68 for EMEA Q2 2023, grounding ≥ 0.75)
5. `curl -s http://localhost:8000/health` (only reports whether the app is running; not a failure if it isn't)

Finish with a 5-line table: check, result, note. Don't change any files.
