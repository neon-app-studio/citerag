# citerag: cited question answering over the King James Bible

A small, complete retrieval-augmented generation (RAG) system. Ask a question in plain English and get a short answer where **every sentence cites book, chapter and verse**. Code checks that each citation is real and came from the retrieved text. When the text doesn't support an answer, the system says **"Not found in the KJV text."**

![demo](docs/demo.gif)

**Headline numbers** (held-out test split, measured, see [Results](#results)):

| | Dense-only baseline | Final system |
|---|---|---|
| Retrieval Hit@5 (right verse in top 5) | 0.600 | **0.822** |
| Retrieval MRR | 0.515 | **0.715** |
| Out-of-scope / false-premise questions refused | | **15 / 15** |
| Answerable questions answered | | **41 / 45** (0.911) |
| Citations pointing to a real, retrieved verse | | **1.000** (93 of 93 cited verses; nothing had to be stripped) |
| Total OpenAI spend for the whole project | | **$0.42** |

## Why this dataset

I'm not religious. I chose the Bible as a dataset for engineering reasons: it's one of the largest freely available, well-structured text collections in the world. The KJV alone has over 31,000 verses, it's public domain, and it exists in dozens of languages. Most importantly, every passage has an exact address (book, chapter, verse), so every citation this system produces can be checked automatically against ground truth. That turns "is the answer grounded?" from a judgment call into something measurable.

## How it works

```mermaid
flowchart LR
    DB[(Honest Verse SQLite<br/>read-only)] --> L[Loader + cleaning<br/>¶ marks, brackets, ligatures]
    L --> C[Verse chunks<br/>+ BSB search aid]
    C --> E[bge-small embeddings<br/>FAISS exact index]
    C --> K[BM25 keyword index]
    Q[Question] --> RT{Reference router<br/>e.g. John 3:16}
    RT -- exact reference --> X[Fetch verses directly]
    RT -- free text --> E & K
    E --> F[Reciprocal Rank Fusion]
    K --> F
    F --> RR[Cross-encoder rerank<br/>ms-marco-MiniLM]
    RR --> G{Score gate<br/>tuned on dev}
    G -- too low --> NF[Not found]
    G -- ok --> CX[Context: top 8 verses<br/>± 2 neighbours]
    X --> CX
    CX --> LLM[gpt-6.2-sol<br/>must cite Book C:V]
    LLM --> V{Citation checker<br/>exists? retrieved?}
    V -- no valid citation / NOT_FOUND --> NF
    V -- ok --> A[Answer + cited verses]
```

1. **Load and clean.** Read the KJV from the Honest Verse app database (read-only). Remove the 2,970 ¶ paragraph marks, keep the translators' [supplied words] for display but drop the brackets for search, fold ligatures (Cæsar → Caesar).
2. **Chunk.** One chunk per verse, so a citation points at exactly one verse. Each chunk's *search* text also carries the same verse from the Berean Standard Bible (public domain, modern English); answers and citations always use the KJV text.
3. **Index.** Dense vectors (BAAI/bge-small-en-v1.5, 384-d, FAISS exact inner product) plus a BM25 keyword index.
4. **Retrieve.** Exact references like "Proverbs 3:5-6" skip search. Everything else runs dense and BM25 in parallel, merges them with Reciprocal Rank Fusion, and reranks the top 30 with a cross-encoder.
5. **Gate.** If the best rerank score is below a threshold tuned on the dev split, answer "not found" without calling the LLM.
6. **Generate.** The top 8 verses, each widened to ±2 neighbouring verses, go to gpt-6.2-sol with instructions to cite [Book C:V] for every claim or reply NOT_FOUND.
7. **Verify.** Code parses every citation, keeps only verses that exist and were in the context, and refuses if no valid citation is left.

Plain-English walkthrough of every step: [HOW_IT_WORKS.md](HOW_IT_WORKS.md). Why each choice was made: [DESIGN_DECISIONS.md](DESIGN_DECISIONS.md).

## Quickstart

Needs Python 3.11+, [uv](https://docs.astral.sh/uv/), ~2 GB disk for the env and ~0.5 GB for models (CPU only, no GPU).

```bash
make setup                      # .venv with CPU-only torch
export OPENAI_API_KEY=...       # only needed for answers (see .env.example)
make index                      # export corpus + build indexes (~10 min on 8 CPUs)
make eval                       # retrieval ablation (free), threshold tuning (free), end-to-end (paid, cached)
make app                        # http://localhost:8501
make test lint                  # unit tests + ruff
```

The corpus path is set by `CITERAG_SOURCE` (default: the Honest Verse SQLite file; a generic `jsonl:` loader also exists). LLM calls are cached on disk (`data/llm_cache/`) and logged with token counts and cost (`results/llm_usage.jsonl`). A hard stop refuses new calls once logged spend reaches $8.

## Evaluation

[`eval/questions.jsonl`](eval/questions.jsonl) holds **107 hand-written questions**: 32 direct facts, 26 topical/paraphrased (modern wording, e.g. "How should I deal with worry and anxiety?"), 12 reference lookups, 11 multi-verse, 26 out-of-scope or false-premise ("What year did Jesus visit Japan?", "What does Genesis 51:1 say?"). Every gold reference was checked against the database text by script (each item lists phrases that must appear in its gold verses).

The set is split, stratified by type, into **dev (47)** for tuning and **test (60)** for reporting. Every choice (chunking, search aid, threshold, context size) was made on dev; test numbers below were not used for any decision.

Metrics:
- **Hit@k**: share of questions with at least one gold verse in the top k verses. **Recall@k**: share of a question's gold verses in the top k. **MRR**: 1 / rank of the first gold verse. Window chunks are flattened to verses so every row is compared on the same amount of text.
- **Citation validity**: share of cited verses that exist *and* were in the model's context (checked before any stripping).
- **Gold agreement**: share of answers citing at least one gold verse; share of cited verses that are gold.
- **Faithfulness (free, local)**: each answer sentence vs. the verses it cites, scored by an NLI cross-encoder (nli-deberta-v3-xsmall). Plus a [manual spot-check](results/SPOTCHECK.md).
- **Refusal precision/recall**: "refuse" is the positive class; out-of-scope questions should be refused.
- **Latency**: retrieval time plus the LLM call's measured time.

## Results

All numbers below come from `results/*.json` and are regenerated by `python scripts/make_report.py`.

### Retrieval ablation (test split, n=45 answerable questions)

| Chunking | Retriever | Hit@1 | Hit@5 | Recall@5 | Recall@10 | MRR | ms/query |
|---|---|---|---|---|---|---|---|
| verse | Dense only (bge-small) | 0.422 | 0.600 | 0.466 | 0.520 | 0.515 | 49 |
| verse | BM25 only | 0.333 | 0.600 | 0.459 | 0.498 | 0.449 | 24 |
| verse | Hybrid (RRF) | 0.356 | 0.689 | 0.519 | 0.558 | 0.495 | 62 |
| verse | Hybrid + rerank | 0.533 | 0.711 | 0.536 | 0.574 | 0.609 | 233 |
| verse | Hybrid + rerank + reference router | 0.578 | 0.733 | 0.558 | 0.596 | 0.642 | 235 |
| 3-verse window | Dense only (bge-small) | 0.111 | 0.400 | 0.305 | 0.408 | 0.226 | 55 |
| 3-verse window | BM25 only | 0.089 | 0.400 | 0.337 | 0.433 | 0.212 | 16 |
| 3-verse window | Hybrid (RRF) | 0.111 | 0.467 | 0.346 | 0.469 | 0.246 | 80 |
| 3-verse window | Hybrid + rerank | 0.222 | 0.644 | 0.529 | 0.588 | 0.387 | 356 |
| 3-verse window | Hybrid + rerank + reference router | 0.200 | 0.711 | 0.596 | 0.632 | 0.399 | 358 |
| verse + BSB search aid | Dense only (bge-small) | 0.444 | 0.733 | 0.526 | 0.587 | 0.579 | 26 |
| verse + BSB search aid | BM25 only | 0.378 | 0.644 | 0.465 | 0.534 | 0.482 | 30 |
| verse + BSB search aid | Hybrid (RRF) | 0.467 | 0.778 | 0.542 | 0.575 | 0.589 | 70 |
| verse + BSB search aid | Hybrid + rerank | 0.578 | 0.778 | 0.552 | 0.606 | 0.670 | 310 |
| verse + BSB search aid | Hybrid + rerank + reference router | 0.622 | 0.822 | 0.597 | 0.650 | 0.715 | 336 |
| window + BSB search aid | Dense only (bge-small) | 0.111 | 0.311 | 0.238 | 0.387 | 0.220 | 26 |
| window + BSB search aid | BM25 only | 0.111 | 0.422 | 0.340 | 0.420 | 0.247 | 19 |
| window + BSB search aid | Hybrid (RRF) | 0.156 | 0.467 | 0.371 | 0.495 | 0.298 | 61 |
| window + BSB search aid | Hybrid + rerank | 0.289 | 0.644 | 0.513 | 0.630 | 0.455 | 612 |
| window + BSB search aid | Hybrid + rerank + reference router | 0.267 | 0.733 | 0.602 | 0.674 | 0.473 | 625 |

### Retrieval ablation (all split, n=81 answerable questions)

| Chunking | Retriever | Hit@1 | Hit@5 | Recall@5 | Recall@10 | MRR | ms/query |
|---|---|---|---|---|---|---|---|
| verse | Dense only (bge-small) | 0.333 | 0.531 | 0.397 | 0.489 | 0.439 | 42 |
| verse | BM25 only | 0.296 | 0.518 | 0.390 | 0.453 | 0.397 | 24 |
| verse | Hybrid (RRF) | 0.346 | 0.617 | 0.459 | 0.493 | 0.460 | 60 |
| verse | Hybrid + rerank | 0.494 | 0.667 | 0.508 | 0.550 | 0.568 | 233 |
| verse | Hybrid + rerank + reference router | 0.531 | 0.679 | 0.521 | 0.566 | 0.596 | 229 |
| 3-verse window | Dense only (bge-small) | 0.123 | 0.395 | 0.299 | 0.411 | 0.245 | 55 |
| 3-verse window | BM25 only | 0.123 | 0.370 | 0.307 | 0.390 | 0.226 | 16 |
| 3-verse window | Hybrid (RRF) | 0.111 | 0.444 | 0.332 | 0.426 | 0.251 | 67 |
| 3-verse window | Hybrid + rerank | 0.235 | 0.605 | 0.497 | 0.569 | 0.394 | 362 |
| 3-verse window | Hybrid + rerank + reference router | 0.210 | 0.667 | 0.559 | 0.606 | 0.402 | 375 |
| verse + BSB search aid | Dense only (bge-small) | 0.383 | 0.667 | 0.475 | 0.545 | 0.507 | 30 |
| verse + BSB search aid | BM25 only | 0.309 | 0.568 | 0.398 | 0.477 | 0.420 | 29 |
| verse + BSB search aid | Hybrid (RRF) | 0.420 | 0.679 | 0.471 | 0.546 | 0.532 | 74 |
| verse + BSB search aid | Hybrid + rerank | 0.518 | 0.716 | 0.517 | 0.576 | 0.610 | 285 |
| verse + BSB search aid | Hybrid + rerank + reference router | 0.556 | 0.753 | 0.554 | 0.616 | 0.647 | 310 |
| window + BSB search aid | Dense only (bge-small) | 0.123 | 0.358 | 0.261 | 0.422 | 0.241 | 33 |
| window + BSB search aid | BM25 only | 0.148 | 0.395 | 0.298 | 0.381 | 0.262 | 19 |
| window + BSB search aid | Hybrid (RRF) | 0.173 | 0.481 | 0.372 | 0.474 | 0.312 | 60 |
| window + BSB search aid | Hybrid + rerank | 0.259 | 0.617 | 0.497 | 0.610 | 0.426 | 606 |
| window + BSB search aid | Hybrid + rerank + reference router | 0.235 | 0.679 | 0.559 | 0.634 | 0.434 | 625 |

### Final retriever by question type (test split)

| Type | n | Hit@5 | Recall@10 | MRR |
|---|---|---|---|---|
| direct | 18 | 1.000 | 0.898 | 0.870 |
| topical | 15 | 0.600 | 0.303 | 0.459 |
| reference | 6 | 1.000 | 1.000 | 1.000 |
| multi | 6 | 0.667 | 0.424 | 0.600 |

### Refusal gate (rerank score, tuned on dev)

Threshold -8.935 (strictest gate with zero false refusals on dev (chosen)).

| Split | OOS caught by gate | Answerable wrongly blocked |
|---|---|---|
| dev | 6/10 | 0/30 |
| test | 1/14 | 0/39 |
| test, if tuned for best dev balanced accuracy (t=-1.430, rejected) | 9/14 | 9/39 |

(dev at that alternative: 9/10 caught, 3/30 wrongly blocked)

### End-to-end (gpt-6.2-sol), context expansion off vs on

| Metric | test, ±0 verses | test, ±2 verses (default) | dev, ±0 | dev, ±2 |
|---|---|---|---|---|
| Answerable questions answered | 0.844 | 0.911 | 0.806 | 0.889 |
| Out-of-scope refused (refusal recall) | 1.000 | 1.000 | 1.000 | 1.000 |
| Refusal precision | 0.682 | 0.789 | 0.611 | 0.733 |
| Citations that exist and were in the context | 1.000 | 1.000 | 1.000 | 1.000 |
| Answers citing at least one gold verse | 0.921 | 0.927 | 0.828 | 0.844 |
| Cited verses that are gold (mean per answer) | 0.844 | 0.801 | 0.741 | 0.748 |
| Answer sentences entailed by cited verses (NLI) | 0.960 | 0.833 | 0.811 | 0.727 |
| Answers with every sentence entailed (NLI) | 0.947 | 0.800 | 0.741 | 0.677 |
| Latency p50, ms | 1741 | 1979 | 1743 | 1808 |
| Latency p95, ms | 2929 | 3322 | 3352 | 3180 |

Test split: 60 questions (45 answerable, 15 out-of-scope). Refusal confusion at ±2: {'tp': 15, 'fp': 4, 'fn': 0, 'tn': 41}; at ±0: {'tp': 15, 'fp': 7, 'fn': 0, 'tn': 38}.
Refusal reasons at ±2 (test): {'answered': 41, 'model_not_found': 17, 'low_retrieval_score': 1, 'reference_not_in_text': 1}.

### LLM cost (every paid call this project made)

| API calls | Input tokens | Output tokens | Cost (USD, 2 per 1M in, 10 per 1M out) | Mean per call |
|---|---|---|---|---|
| 197 | 177,541 | 6,535 | $0.4204 | $0.00213 |

**Reading these numbers**
- The test split has 45 answerable questions, so one question moves Hit@5 by 0.022. Small differences between rows are within noise.
- Topical recall is the weak spot (Recall@10 0.303). The gold lists for topical questions name the best-known verses, but many other verses are also on topic, so these numbers understate usefulness; they still show real misses (e.g. "Is arrogance dangerous?" does not surface Proverbs 16:18).
- The rerank-score gate is weak: on test it caught 1 of 14 out-of-scope questions. Almost all refusals come from the model replying NOT_FOUND, backed by the citation check. A stricter gate tuned for dev accuracy would have caught 9/14 on test but wrongly blocked 9 of 39 answerable questions, so it was rejected.
- NLI faithfulness is a conservative lower bound. In the spot-check, most "not entailed" sentences were clearly supported but phrased in modern English against 17th-century wording (e.g. "God told Noah to make the ark of gopher wood [Genesis 6:14]" scored 0.006). Widening the context to ±2 verses raised answer rate and refusal precision but lowered NLI scores, partly because answers then cite verse ranges.

## Limitations

- English KJV only. Other Honest Verse translations and languages are not indexed yet (the loader is corpus-agnostic).
- Eval set is small and written by the project author; gold lists for topical questions are incomplete.
- The search aid uses a second translation (BSB) to match modern wording; answers stay KJV-only.
- The reranker (ms-marco-MiniLM) was trained on web search, not archaic English; its scores separate in-scope from out-of-scope poorly.
- Multi-verse questions (Ten Commandments, beatitudes) still fail when no single verse ranks high enough to pull in the passage.
- Latency is dominated by the LLM call (p50 ≈ 1.7 s); retrieval is ~0.3 s on CPU.

## Cost

Retrieval, reranking, embeddings and faithfulness grading run locally and cost nothing. The only paid part is answer generation with gpt-6.2-sol ($2 per 1M input tokens, $10 per 1M output tokens, standard tier). Everything in this repo, including two full end-to-end evaluation runs, cost **$0.4204** for 197 API calls (177,541 input + 6,535 output tokens), about $0.002 per answer. Reruns are served from the cache for free.

## Project layout

```
src/citerag/      corpus loader, chunking, indexes, retrieval, refs parser, citations, pipeline, LLM, eval
app/app.py        Streamlit UI
eval/             questions.jsonl (107 items, dev/test split)
results/          measured results (JSON/CSV/JSONL), RESULTS.md, SPOTCHECK.md, llm_usage.jsonl
scripts/          CI smoke eval, demo recorder, report generator
tests/            pytest unit tests + a 12-chapter KJV fixture
```

## License

Code: MIT ([LICENSE](LICENSE)). Text: KJV, public domain in most countries, Crown copyright in the UK. See [DATA_LICENSE.md](DATA_LICENSE.md).
