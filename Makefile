PY := .venv/bin/python

run:
	bash run.sh

cases:
	$(PY) eval/run_eval.py --prompt-version v1 --delay 3

cases-local:
	$(PY) eval/run_eval.py --prompt-version v1 --local --delay 2

cases-failed:
	$(PY) eval/run_eval.py --prompt-version v1 --local --delay 2 --failed

build-web:
	cd frontend && npm run build --silent

verify:
	cd backend && ../$(PY) -m pytest -q
	cd frontend && npm run build --silent

install:
	.venv/bin/pip install -r backend/requirements.txt
	cd frontend && npm install

keys:
	$(PY) scripts/check_keys.py

test:
	cd backend && ../$(PY) -m pytest

ingest:
	cd backend && ../$(PY) -m app.ingest ../data/docs

ask:
	cd backend && ../$(PY) -m app.cli

sqlcheck:
	$(PY) scripts/check_sql.py

api:
	cd backend && ../.venv/bin/uvicorn app.main:app --reload --port 8000

web:
	cd frontend && npm run dev

eval:
	$(PY) eval/run_eval.py --prompt-version v1
	$(PY) eval/run_eval.py --prompt-version v2
	$(PY) eval/run_eval.py --compare v1 v2

.PHONY: run cases cases-local cases-failed build-web verify install keys test ingest ask sqlcheck api web eval
