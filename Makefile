# One-command setup: make setup index eval app
PY ?= .venv/bin/python
UV_TORCH = --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple --index-strategy unsafe-best-match

.PHONY: setup index eval eval-retrieval tune eval-e2e app test lint demo clean-models all

all: setup index eval

setup:  ## create .venv with CPU-only torch and install the package
	uv venv --python 3.13 .venv
	uv pip install --python $(PY) $(UV_TORCH) "torch==2.*" -e ".[dev]"

index:  ## export the corpus (read-only) and build verse + window indexes
	$(PY) -m citerag.build_index verse window

eval: eval-retrieval tune eval-e2e  ## full evaluation

eval-retrieval:  ## ablation table, no LLM calls
	$(PY) -m citerag.evaluate retrieval

tune:  ## pick the refusal threshold on the dev split
	$(PY) -m citerag.evaluate tune

eval-e2e:  ## end-to-end with the LLM (cached on disk), NLI faithfulness, cost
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
