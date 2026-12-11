# One-command setup: make setup index eval app
PY ?= .venv/bin/python

.PHONY: setup index index-quick seed-cache eval eval-retrieval tune eval-e2e app test lint demo clean-models all

all: setup index eval

setup:  ## create .venv from uv.lock (CPU-only torch on Linux) and install the package
	uv sync --frozen --extra dev

index:  ## export the corpus (read-only) and build all four indexes used by the evaluation (~16 min on 8 CPUs)
	$(PY) -m citerag.build_index verse window verse_bsb window_bsb

index-quick:  ## build only the index the app uses (verse + modern-translation search aid, ~6 min)
	$(PY) -m citerag.build_index verse_bsb

seed-cache:  ## load recorded model answers so the end-to-end eval replays for free
	$(PY) scripts/seed_cache.py

eval: eval-retrieval tune eval-e2e  ## full evaluation

eval-retrieval:  ## ablation table, no LLM calls
	$(PY) -m citerag.evaluate retrieval

tune:  ## pick the refusal threshold on the dev split
	$(PY) -m citerag.evaluate tune

eval-e2e: seed-cache  ## end-to-end: replays recorded answers (free); delete data/llm_cache first to call the API again
	$(PY) -m citerag.evaluate e2e

app:  ## local UI on http://localhost:8501
	$(PY) -m streamlit run app/app.py --server.headless true --client.toolbarMode minimal

test:
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check src tests app scripts

demo:  ## record docs/demo.gif (app must be running)
	$(PY) scripts/record_demo.py

clean-models:  ## delete downloaded model weights (re-downloaded on next run)
	rm -rf .cache/hf
