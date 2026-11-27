# CrediAudit developer tasks. Every target is a thin wrapper over `python -m`.
# Windows users can run the underlying command directly (see README).

PY ?= python
PKG = src/credit_audit

.PHONY: help install fmt lint test test-fast demo synth eval eval-mock compare serve clean

help:
	@echo "install   install package with dev extras"
	@echo "fmt       ruff format"
	@echo "lint      ruff check"
	@echo "test      full pytest suite"
	@echo "synth     regenerate the synthetic document corpus"
	@echo "demo      run one application end to end (MockLLM, no API key)"
	@echo "eval-mock run the smoke eval set with MockLLM (CI target)"
	@echo "eval      run the gold eval set against the configured provider"
	@echo "compare   compare LangGraph vs minimal control flow on a case subset"
	@echo "serve     start the FastAPI service"

install:
	$(PY) -m pip install -e ".[dev]"

fmt:
	$(PY) -m ruff format $(PKG) evals tests
	$(PY) -m ruff check --fix $(PKG) evals tests

lint:
	$(PY) -m ruff check $(PKG) evals tests

test:
	$(PY) -m pytest

synth:
	$(PY) -m credit_audit.cli synth --out assets/synthetic

demo:
	$(PY) -m credit_audit.cli demo

eval-mock:
	$(PY) -m credit_audit.cli eval --dataset evals/datasets/smoke.jsonl

eval:
	$(PY) -m credit_audit.cli eval --dataset evals/datasets/gold.jsonl --engine langgraph

compare:
	$(PY) -m credit_audit.cli compare --dataset evals/datasets/smoke.jsonl

serve:
	$(PY) -m uvicorn credit_audit.api.app:app --reload --port 8080

clean:
	$(PY) -c "import shutil,pathlib;[shutil.rmtree(p, ignore_errors=True) for p in map(pathlib.Path, ['.pytest_cache','.ruff_cache','build','dist','src/credit_audit_agent.egg-info'])]"
