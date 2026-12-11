"""Central configuration. Every value can be overridden with an environment variable."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("CITERAG_ROOT", Path(__file__).resolve().parents[2]))
DATA_DIR = Path(os.environ.get("CITERAG_DATA", ROOT / "data"))
RESULTS_DIR = Path(os.environ.get("CITERAG_RESULTS", ROOT / "results"))
EVAL_FILE = Path(os.environ.get("CITERAG_EVAL", ROOT / "eval" / "questions.jsonl"))

# Keep model downloads inside the project so they are easy to find and delete.
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "hf"))

# Source corpus. "sqlite:<path>#<translation>" or "jsonl:<path>".
CORPUS_SOURCE = os.environ.get(
    "CITERAG_SOURCE",
    "sqlite:/workspace/honest-verse/app/assets/bible/honest-verse.sqlite#KJV",
)
CORPUS_LABEL = os.environ.get("CITERAG_LABEL", "KJV")

EMBED_MODEL = os.environ.get("CITERAG_EMBED_MODEL", "BAAI/bge-small-en-v1.5")
EMBED_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
RERANK_MODEL = os.environ.get("CITERAG_RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
NLI_MODEL = os.environ.get("CITERAG_NLI_MODEL", "cross-encoder/nli-deberta-v3-xsmall")

LLM_MODEL = os.environ.get("CITERAG_LLM_MODEL", "gpt-6.2-sol")
# USD per 1M tokens (input, output), standard tier, checked Dec 11 2026.
LLM_PRICES = {"gpt-6.2-sol": (2.00, 10.00)}
LLM_BUDGET_STOP_USD = float(os.environ.get("CITERAG_BUDGET_STOP", "8.0"))
LLM_CACHE_DIR = DATA_DIR / "llm_cache"
LLM_USAGE_LOG = RESULTS_DIR / "llm_usage.jsonl"

CHUNKING = os.environ.get("CITERAG_CHUNKING", "verse_bsb")  # verse | window, optional _bsb search aid
WINDOW_SIZE = 3
WINDOW_STRIDE = 2  # 3-verse windows with 1 verse of overlap
CANDIDATES = 50  # per retriever before fusion
RERANK_POOL = 30  # fused candidates sent to the cross-encoder
CONTEXT_K = 8  # retrieved hits given to the LLM
CONTEXT_NEIGHBORS = int(os.environ.get("CITERAG_NEIGHBORS", "2"))  # +/- verses around each hit
RRF_K = 60
DEFAULT_THRESHOLD = 0.0  # replaced by the value tuned on the dev split (results/threshold.json)

REFUSAL_TEXT = "Not found in the KJV text."
