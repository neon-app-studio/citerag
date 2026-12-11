# citerag: cited question answering over the King James Bible

I'm not religious. I chose the Bible as a dataset for engineering reasons: it's one of the largest freely available, well-structured text collections in the world. The KJV alone has over 31,000 verses, it's public domain, and it exists in dozens of languages. Most importantly, every passage has an exact address (book, chapter, verse), so every citation this system produces can be checked automatically against ground truth. That turns "is the answer grounded?" from a judgment call into something measurable.

Retrieval-Augmented Generation (RAG)

A small, complete retrieval-augmented generation (RAG) system. Ask a question in plain English and get a short answer where **every sentence cites book, chapter and verse**. Code checks that each citation is real and came from the retrieved text. When the text doesn't support an answer, the system says **"Not found in the KJV text."**

![demo](docs/demo.gif)

**Headline numbers** (held-out test split: 170 questions, 129 answerable and 41 out-of-scope; measured, see [Results](#results)). These are lower than the first version of this table, which used a 60-question test split; see [what changed](#what-changed-when-the-question-set-grew-from-107-to-303).

| | Dense-only baseline | Final system |
|---|---|---|
| Retrieval Hit@5 (right verse in top 5) | 0.512 | **0.674** |
| Retrieval MRR | 0.410 | **0.573** |
| Out-of-scope / false-premise questions refused | | **41 / 41** |
| Answerable questions answered | | **113 / 129** (0.876) |
| Citations pointing to a real, retrieved verse | | **1.000** (270 of 270 cited verses; nothing had to be stripped) |
| OpenAI spend for everything recorded, both full runs (549 calls) | | **$1.19** |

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

Needs Python 3.11+, [uv](https://docs.astral.sh/uv/), `make`, about 2 GB of disk for the environment and 0.5 GB for models (CPU only, no GPU). Dependencies are pinned in `uv.lock`.

```bash
make setup         # .venv from uv.lock (CPU-only torch on Linux)
make index         # export the corpus (read-only) and build the four indexes the evaluation compares
make eval          # retrieval ablation (free), threshold tuning (free), end-to-end (replays recorded answers, free)
make test lint     # unit tests + ruff
make app           # http://localhost:8501   (new questions need OPENAI_API_KEY, see below)
```

`make index-quick` builds only the one index the app uses (verse + search aid) if you just want to try the app.

### Getting the text

The repo does not ship the Bible text (see [DATA_LICENSE.md](DATA_LICENSE.md)). `make index` reads it from an SQLite file laid out like the Honest Verse app database:

- `books(ord, code, name)`: `ord` is the book order (1 = Genesis), `code` a short code such as `GEN`.
- `verses(tr, book, chapter, verse, text)`: one row per verse; `tr` is the translation label (`KJV` for the corpus, `BSB` for the search aid) and `book` is `books.ord`.

Put the file at `data/source/honest-verse.sqlite`, or point `CITERAG_SOURCE` at it (`sqlite:/path/to/file.sqlite#KJV`, as an environment variable or in `.env`). It is opened read-only. A plain KJV file can also be used through the generic `jsonl:<path>` loader (one JSON object per line with `book`, `book_name`, `book_ord`, `chapter`, `verse`, `text`). That route has no second translation for the search aid, so build the plain verse index only (`python -m citerag.build_index verse`, then set `CITERAG_CHUNKING=verse`); it scores lower, see the ablation.

### Answers, the API key and cost

Retrieval, reranking and the faithfulness grader run locally. Only answer generation calls OpenAI, so only that needs `OPENAI_API_KEY` (copy `.env.example` to `.env`, or export it). Without a key the app starts and shows a clear message when a question needs a new answer.

`make eval` replays the 549 model answers recorded for the reported results (`eval/llm_replay.jsonl`, loaded into `data/llm_cache/` by `make seed-cache`), so it is free and needs no key. To call the API again, delete `data/llm_cache/` first (about $1.19 for the full set; model output can differ slightly from the recorded run). Every real call is logged with token counts and cost in `results/llm_usage.jsonl` (override the path with `CITERAG_USAGE_LOG`), and a hard stop refuses new calls once logged spend reaches $8. Questions are limited to 1,000 characters.

Latency columns (ms/query, p50/p95) depend on the machine; the numbers in this README were measured on an 8-CPU Linux box. Every other metric is deterministic and reproduces exactly.

## Evaluation

[`eval/questions.jsonl`](eval/questions.jsonl) holds **303 hand-written questions**: 92 direct facts, 74 topical/paraphrased (modern wording, e.g. "How should I deal with worry and anxiety?"), 34 reference lookups, 31 multi-verse, 72 out-of-scope or false-premise ("What year did Jesus visit Japan?", "What does Genesis 51:1 say?"). Every gold reference was checked against the database text by script (each item lists phrases that must appear in its gold verses): `python scripts/verify_questions.py`. How the set was built and checked is in [`eval/QUESTION_AUDIT.md`](eval/QUESTION_AUDIT.md).

The set is split, stratified by type, into **dev (133)** for tuning and **test (170)** for reporting. The first 107 questions (q001-q107) were written while the system was being built; the other 196 (q108-q303) were written afterwards, from the text of the Bible alone, without looking at any system output. Every choice (chunking, search aid, context size) was made on the original dev questions; after the expansion the only thing re-tuned was the rerank-score gate threshold, with the same rule as before, on the larger dev split. No test question was used for any decision.

Metrics:
- **Hit@k**: share of questions with at least one gold verse in the top k verses. **Recall@k**: share of a question's gold verses in the top k. **MRR**: 1 / rank of the first gold verse. Window chunks are flattened to verses so every row is compared on the same amount of text.
- **Citation validity**: share of cited verses that exist *and* were in the model's context (checked before any stripping).
- **Gold agreement**: share of answers citing at least one gold verse; share of cited verses that are gold.
- **Faithfulness (free, local)**: each answer sentence vs. the verses it cites, scored by an NLI cross-encoder (nli-deberta-v3-xsmall). Plus a [manual spot-check](results/SPOTCHECK.md).
- **Refusal precision/recall**: "refuse" is the positive class; out-of-scope questions should be refused.
- **Latency**: retrieval time plus the LLM call's measured time.

## Results

All numbers below come from `results/*.json` and are regenerated by `python scripts/make_report.py`.

### Retrieval ablation (test split, n=129 answerable questions)

| Chunking | Retriever | Hit@1 | Hit@5 | Recall@5 | Recall@10 | MRR | ms/query |
|---|---|---|---|---|---|---|---|
| verse | Dense only (bge-small) | 0.318 | 0.512 | 0.415 | 0.449 | 0.410 | 20 |
| verse | BM25 only | 0.264 | 0.465 | 0.374 | 0.406 | 0.356 | 26 |
| verse | Hybrid (RRF) | 0.302 | 0.566 | 0.447 | 0.493 | 0.412 | 44 |
| verse | Hybrid + rerank | 0.403 | 0.605 | 0.466 | 0.503 | 0.487 | 165 |
| verse | Hybrid + rerank + reference router | 0.450 | 0.620 | 0.491 | 0.525 | 0.520 | 173 |
| 3-verse window | Dense only (bge-small) | 0.140 | 0.395 | 0.315 | 0.398 | 0.253 | 15 |
| 3-verse window | BM25 only | 0.116 | 0.326 | 0.283 | 0.348 | 0.206 | 17 |
| 3-verse window | Hybrid (RRF) | 0.140 | 0.419 | 0.328 | 0.410 | 0.256 | 31 |
| 3-verse window | Hybrid + rerank | 0.217 | 0.558 | 0.455 | 0.502 | 0.350 | 236 |
| 3-verse window | Hybrid + rerank + reference router | 0.186 | 0.636 | 0.535 | 0.574 | 0.365 | 249 |
| verse + BSB search aid | Dense only (bge-small) | 0.341 | 0.550 | 0.410 | 0.475 | 0.438 | 18 |
| verse + BSB search aid | BM25 only | 0.295 | 0.496 | 0.381 | 0.445 | 0.382 | 33 |
| verse + BSB search aid | Hybrid (RRF) | 0.349 | 0.566 | 0.421 | 0.497 | 0.448 | 51 |
| verse + BSB search aid | Hybrid + rerank | 0.426 | 0.643 | 0.491 | 0.539 | 0.529 | 235 |
| verse + BSB search aid | Hybrid + rerank + reference router | 0.481 | 0.674 | 0.528 | 0.577 | 0.573 | 235 |
| window + BSB search aid | Dense only (bge-small) | 0.163 | 0.388 | 0.310 | 0.394 | 0.272 | 24 |
| window + BSB search aid | BM25 only | 0.132 | 0.349 | 0.292 | 0.363 | 0.233 | 22 |
| window + BSB search aid | Hybrid (RRF) | 0.186 | 0.450 | 0.352 | 0.431 | 0.306 | 33 |
| window + BSB search aid | Hybrid + rerank | 0.248 | 0.550 | 0.444 | 0.510 | 0.384 | 526 |
| window + BSB search aid | Hybrid + rerank + reference router | 0.217 | 0.636 | 0.532 | 0.583 | 0.402 | 528 |

### Retrieval ablation (all split, n=231 answerable questions)

| Chunking | Retriever | Hit@1 | Hit@5 | Recall@5 | Recall@10 | MRR | ms/query |
|---|---|---|---|---|---|---|---|
| verse | Dense only (bge-small) | 0.294 | 0.493 | 0.386 | 0.447 | 0.391 | 21 |
| verse | BM25 only | 0.260 | 0.446 | 0.353 | 0.396 | 0.349 | 26 |
| verse | Hybrid (RRF) | 0.312 | 0.550 | 0.426 | 0.475 | 0.411 | 41 |
| verse | Hybrid + rerank | 0.407 | 0.593 | 0.463 | 0.505 | 0.486 | 162 |
| verse | Hybrid + rerank + reference router | 0.450 | 0.615 | 0.489 | 0.531 | 0.520 | 172 |
| 3-verse window | Dense only (bge-small) | 0.130 | 0.398 | 0.307 | 0.400 | 0.251 | 18 |
| 3-verse window | BM25 only | 0.108 | 0.329 | 0.271 | 0.359 | 0.206 | 17 |
| 3-verse window | Hybrid (RRF) | 0.126 | 0.420 | 0.328 | 0.407 | 0.252 | 30 |
| 3-verse window | Hybrid + rerank | 0.208 | 0.563 | 0.456 | 0.527 | 0.353 | 243 |
| 3-verse window | Hybrid + rerank + reference router | 0.177 | 0.628 | 0.522 | 0.581 | 0.365 | 248 |
| verse + BSB search aid | Dense only (bge-small) | 0.316 | 0.545 | 0.405 | 0.472 | 0.419 | 22 |
| verse + BSB search aid | BM25 only | 0.277 | 0.493 | 0.370 | 0.440 | 0.376 | 32 |
| verse + BSB search aid | Hybrid (RRF) | 0.355 | 0.541 | 0.403 | 0.487 | 0.446 | 57 |
| verse + BSB search aid | Hybrid + rerank | 0.433 | 0.628 | 0.481 | 0.531 | 0.523 | 238 |
| verse + BSB search aid | Hybrid + rerank + reference router | 0.485 | 0.667 | 0.524 | 0.575 | 0.569 | 238 |
| window + BSB search aid | Dense only (bge-small) | 0.143 | 0.407 | 0.309 | 0.420 | 0.265 | 30 |
| window + BSB search aid | BM25 only | 0.126 | 0.372 | 0.296 | 0.362 | 0.235 | 21 |
| window + BSB search aid | Hybrid (RRF) | 0.160 | 0.476 | 0.360 | 0.442 | 0.297 | 39 |
| window + BSB search aid | Hybrid + rerank | 0.221 | 0.554 | 0.442 | 0.536 | 0.370 | 528 |
| window + BSB search aid | Hybrid + rerank + reference router | 0.191 | 0.628 | 0.517 | 0.593 | 0.385 | 544 |

### Final retriever by question type (test split)

| Type | n | Hit@5 | Recall@10 | MRR |
|---|---|---|---|---|
| direct | 52 | 0.750 | 0.734 | 0.628 |
| topical | 42 | 0.524 | 0.315 | 0.391 |
| reference | 18 | 1.000 | 1.000 | 1.000 |
| multi | 17 | 0.471 | 0.297 | 0.401 |

### Refusal gate (rerank score, tuned on dev)

Threshold -7.980 (strictest gate with zero false refusals on dev (chosen)).

| Split | OOS caught by gate | Answerable wrongly blocked |
|---|---|---|
| dev | 13/28 | 0/86 |
| test | 8/36 | 2/111 |
| test, if tuned for best dev balanced accuracy (t=-4.082, rejected) | 16/36 | 7/111 |

(dev at that alternative: 18/28 caught, 1/86 wrongly blocked)

### End-to-end (gpt-6.2-sol), context expansion off vs on

| Metric | test, ±0 verses | test, ±2 verses (default) | dev, ±0 | dev, ±2 |
|---|---|---|---|---|
| Answerable questions answered | 0.783 | 0.876 | 0.804 | 0.902 |
| Out-of-scope refused (refusal recall) | 1.000 | 1.000 | 1.000 | 1.000 |
| Refusal precision | 0.594 | 0.719 | 0.608 | 0.756 |
| Citations that exist and were in the context | 1.000 | 1.000 | 1.000 | 1.000 |
| Answers citing at least one gold verse | 0.852 | 0.841 | 0.768 | 0.804 |
| Cited verses that are gold (mean per answer) | 0.780 | 0.682 | 0.698 | 0.704 |
| Answer sentences entailed by cited verses (NLI) | 0.847 | 0.829 | 0.824 | 0.680 |
| Answers with every sentence entailed (NLI) | 0.820 | 0.793 | 0.787 | 0.633 |
| Latency p50, ms | 1717 | 1772 | 1677 | 1742 |
| Latency p95, ms | 2933 | 3130 | 3386 | 3376 |

Test split: 170 questions (129 answerable, 41 out-of-scope). Refusal confusion at ±2: {'tp': 41, 'fp': 16, 'fn': 0, 'tn': 113}; at ±0: {'tp': 41, 'fp': 28, 'fn': 0, 'tn': 101}.
Refusal reasons at ±2 (test): {'answered': 113, 'model_not_found': 42, 'low_retrieval_score': 10, 'reference_not_in_text': 5}.

### LLM cost (every paid call made by the two evaluation runs)

| API calls | Input tokens | Output tokens | Cost (USD, 2 per 1M in, 10 per 1M out) | Mean per call |
|---|---|---|---|---|
| 549 | 502,222 | 19,018 | $1.1946 | $0.00218 |

**Reading these numbers**
- The test split has 129 answerable questions, so one question moves Hit@5 by 0.008. Small differences between rows are within noise.
- Topical recall is the weak spot (Recall@10 0.315). The gold lists for topical questions name the best-known verses, but many other verses are also on topic, so these numbers understate usefulness; they still show real misses (e.g. "Is arrogance dangerous?" does not surface Proverbs 16:18).
- The rerank-score gate is weak: on test it caught 8 of 36 out-of-scope questions, and wrongly blocked 2 of 111 answerable ones (on dev it blocks none, which is how the threshold is chosen). Almost all refusals come from the model replying NOT_FOUND, backed by the citation check. A looser rule (best dev balanced accuracy, t = -4.08) would have caught 16/36 on test but wrongly blocked 7 of 111 answerable questions, so it was rejected.
- NLI faithfulness is a conservative lower bound. In the spot-check, most "not entailed" sentences were clearly supported but phrased in modern English against 17th-century wording (e.g. "God told Noah to make the ark of gopher wood [Genesis 6:14]" scored 0.006). Widening the context to ±2 verses raised answer rate and refusal precision but lowered NLI scores, partly because answers then cite verse ranges.

### What changed when the question set grew from 107 to 303

The first published numbers used a 60-question test split (45 answerable). The expanded test split has 170 questions (129 answerable), and it includes those original 60. Final system, same code except a re-tuned gate threshold (-8.94 to -7.98):

| Test split, final system | Before (60 q) | After (170 q) | Original 60 only, new build | New 110 only |
|---|---|---|---|---|
| Retrieval Hit@5 | 0.822 | **0.674** | 0.822 | 0.595 |
| Retrieval Hit@1 | 0.622 | 0.481 | n/a | n/a |
| Retrieval MRR | 0.715 | 0.573 | 0.715 | 0.497 |
| Retrieval Recall@10 | 0.650 | 0.577 | 0.650 | 0.538 |
| Dense-only baseline Hit@5 / MRR | 0.600 / 0.515 | 0.512 / 0.410 | n/a | n/a |
| Out-of-scope refused | 15 / 15 | 41 / 41 | 15 / 15 | 26 / 26 |
| Answerable answered (±2) | 0.911 | 0.876 | 0.889 | 0.869 |
| Refusal precision (±2) | 0.789 | 0.719 | 0.750 | 0.703 |
| Answers citing a gold verse | 0.927 | 0.841 | 0.950 | 0.781 |
| Cited verses that are gold | 0.801 | 0.682 | 0.821 | 0.607 |
| Sentences entailed by cited verses (NLI) | 0.833 | 0.829 | 0.828 | 0.830 |
| Citations real and in context | 1.000 | 1.000 | 1.000 | 1.000 |

Retrieval and gold-citation numbers dropped; faithfulness (NLI), citation validity and out-of-scope refusal did not. On the original 60 the new build gives the same retrieval numbers as before; the drop comes from the 110 new questions, which are harder (more topical and multi-verse items whose gold lists are incomplete). One possible reason is that the first 107 were written alongside the system and the new ones were not; I have not tested that. The re-tuned gate moved one original question from answered to refused (0.911 to 0.889).

## Limitations

- English KJV only. Other Honest Verse translations and languages are not indexed yet (the loader is corpus-agnostic). A question in another language is not rejected: the model may answer in that language, so its quotes are then translations of the KJV text. The "Cited verses" panel always shows the exact KJV wording.
- The eval set (303 questions, 170 in test) is written by the project author, and gold lists for topical questions are incomplete, so topical and multi-verse numbers understate usefulness. Out-of-scope refusal is 41 of 41, but that is a hand-written set, not a guarantee.
- The search aid uses a second translation (BSB) to match modern wording; answers stay KJV-only.
- The reranker (ms-marco-MiniLM) was trained on web search, not archaic English; its scores separate in-scope from out-of-scope poorly.
- Multi-verse questions (Ten Commandments, beatitudes) still fail when no single verse ranks high enough to pull in the passage.
- Latency is dominated by the LLM call (p50 ≈ 1.7 s); retrieval is ~0.2 s on CPU.

## Cost

Retrieval, reranking, embeddings and faithfulness grading run locally and cost nothing. The only paid part is answer generation with gpt-6.2-sol ($2 per 1M input tokens, $10 per 1M output tokens, standard tier). The recorded end-to-end evaluation runs cost **$1.1946** in total for 549 API calls (502,222 input + 19,018 output tokens), about $0.002 per answer: $0.4204 for the first 107 questions and $0.7742 for the expansion. Re-running everything from scratch would cost about the same as the total. Reruns are served from the cache for free.

## Project layout

```
src/citerag/      corpus loader, chunking, indexes, retrieval, refs parser, citations, pipeline, LLM, eval
app/app.py        Streamlit UI
eval/             questions.jsonl (303 items, dev/test split), QUESTION_AUDIT.md, llm_replay.jsonl (recorded model answers)
results/          measured results (JSON/CSV/JSONL), RESULTS.md, SPOTCHECK.md, llm_usage.jsonl
scripts/          question checker, CI smoke eval, demo recorder, report generator, cache seeding
tests/            pytest unit tests + a 12-chapter KJV fixture
QA_REPORT.md      what was tested before release, what was fixed, what is still open
```

## License

Code: MIT ([LICENSE](LICENSE)). Text: KJV, public domain in most countries, Crown copyright in the UK. See [DATA_LICENSE.md](DATA_LICENSE.md).
