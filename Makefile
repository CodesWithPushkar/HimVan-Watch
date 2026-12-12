.PHONY: bootstrap doctor seed-demo autopilot dev test e2e evaluate restore

PYTHON ?= python

bootstrap:
	$(PYTHON) -m backend.scripts.bootstrap

doctor:
	$(PYTHON) -m backend.scripts.doctor

seed-demo:
	$(PYTHON) -m backend.pipelines.demo.seed

autopilot:
	$(PYTHON) -m backend.pipelines.autopilot

dev:
	uvicorn backend.app.main:app --reload --port 8000

test:
	pytest backend/tests -q

e2e:
	cd frontend && npm run test:e2e

evaluate:
	$(PYTHON) -m backend.scripts.evaluate

restore:
	$(PYTHON) -m backend.pipelines.ops.backup --restore-latest
