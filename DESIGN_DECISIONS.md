# Design decisions

Each decision lists what was chosen, what else was considered, the tradeoff, and the measurement behind it. Unless noted, numbers are from the held-out **test** split (45 answerable, 15 out-of-scope questions); choices were made on the **dev** split.

## 1. Corpus and cleaning

- **Source:** the KJV table in the Honest Verse app's SQLite database, opened with `mode=ro` so the app project can't be modified. 31,102 verses, no empty slots in the KJV.
- **Cleaning:** 2,970 ¶ paragraph marks removed. 14,250 verses contain [supplied words] (words the 1611 translators added in italics). They are kept for display, because that is the faithful text, and their brackets are dropped for search and for the LLM prompt, so "[was]" doesn't break tokens or get mistaken for a citation. Ligatures are folded for search (Cæsar → Caesar, Zacchæus → Zacchaeus); without this the keyword index could not match "Caesar".
- **Corpus-agnostic loader:** `load_source("sqlite:<path>#<translation>")` or `load_source("jsonl:<path>")`. Any text whose units have book / chapter / verse addresses works; nothing downstream knows it's the Bible.

## 2. Chunking: one verse per chunk

| Option | Test Hit@5 (hybrid + rerank + router) | MRR |
|---|---|---|
| **Verse** (chosen, with search aid) | **0.822** | **0.715** |
| Verse, no aid | 0.733 | 0.642 |
| 3-verse window, 1-verse overlap | 0.711 | 0.399 |
| Window + aid | 0.733 | 0.473 |

Verses are the unit people cite, so a verse chunk makes every citation exact. Windows carry more context per chunk but blur the ranking (the right verse shares a slot with two others) and were worse on every retriever. Comparison is in verse units (window hits flattened to verses), so both use the same amount of text at each k.

What windows were good for (context) is recovered at generation time instead: each retrieved verse is widened to ±2 neighbours before it goes to the LLM (section 7).

## 3. Search aid: a modern translation in the search text

The KJV is 17th-century English; questions are modern. "How should I deal with worry and anxiety?" shares almost no words with "Be careful for nothing" (Philippians 4:6). Fix: each verse's *search* text also includes the same verse from the Berean Standard Bible (public domain since 2023, already in the Honest Verse database), e.g. "Be anxious for nothing". The answer, prompt and citations use only the KJV.

| Hybrid + rerank + router | Hit@5 | Recall@10 | MRR |
|---|---|---|---|
| KJV only | 0.733 | 0.596 | 0.642 |
| KJV + BSB search aid | **0.822** | **0.650** | **0.715** |

On dev: Hit@5 0.611 → 0.667. Cost: index build time 81 s → 317 s; query latency unchanged in practice.

## 4. Embedding model: BAAI/bge-small-en-v1.5

- 33M parameters, 384 dimensions, ~130 MB, runs on CPU (31k verses embedded in 81 s on 8 cores; 317 s with the longer aid text). Strong on retrieval benchmarks for its size, MIT license.
- Considered: bge-base (better but 3× slower and 440 MB; disk was tight), OpenAI embeddings (paid, adds a network call per query, and the brief was to keep retrieval free and local).
- Queries get bge's retrieval instruction prefix; vectors are L2-normalised, so inner product = cosine similarity.

## 5. Vector store: FAISS IndexFlatIP (exact)

31k × 384 floats = 48 MB. Exact search takes a few milliseconds, so approximate indexes (HNSW, IVF) would add recall loss and tuning for no gain. FAISS is one pip package with no server. A hosted vector DB would add an account, a network hop and possibly a bill, and none of that is needed at this size.

## 6. Hybrid search + reranking

| Verse + aid, test | Hit@1 | Hit@5 | MRR | ms/query |
|---|---|---|---|---|
| Dense only | 0.444 | 0.733 | 0.579 | 26 |
| BM25 only | 0.378 | 0.644 | 0.482 | 30 |
| Hybrid (RRF, k=60) | 0.467 | 0.778 | 0.589 | 70 |
| Hybrid + rerank | 0.578 | 0.778 | 0.670 | 310 |
| + reference router | **0.622** | **0.822** | **0.715** | 336 |

- **BM25** catches exact names and rare words (Melchizedek, gopher wood); **dense** catches meaning. **Reciprocal Rank Fusion** merges the two rankings by rank only (score = Σ 1/(60 + rank)), so their incompatible score scales don't matter and there are no weights to tune.
- **Cross-encoder rerank** (cross-encoder/ms-marco-MiniLM-L-6-v2, 22M params): reads question and verse together, which is more accurate than comparing two separate vectors. Applied to the top 30 fused candidates only, because it is slow: it took query time from 70 to 310 ms in this setup. It mostly improves the *order* (Hit@1 +0.111, MRR +0.081 on test) rather than Hit@5.
- **Reference router:** "Romans 8:28" or "Phil 4:13" is parsed (book aliases, ordinals, ranges) and fetched directly; reference questions hit 1.000. A reference to a verse that doesn't exist ("Genesis 51:1") is refused without any model call. Chapter-only references ("Psalm 23") add that chapter's verses to the reranker's pool.
- Honest note: on the 12-chapter CI fixture (18 questions), reranking *lowered* Hit@5 (0.778 → 0.722). The reranker was trained on web search and is not tuned for archaic text; the full-corpus gain is real but modest.

## 7. Context for the LLM: top 8 verses, each widened ±2

Retrieval stays precise at verse level; the model sees the surrounding lines ("small-to-big"). Overlapping ranges in a chapter are merged. Chosen on dev:

| | test ±0 | test ±2 | dev ±0 | dev ±2 |
|---|---|---|---|---|
| Answerable answered | 0.844 | **0.911** | 0.806 | **0.889** |
| Refusal precision | 0.682 | **0.789** | 0.611 | **0.733** |
| NLI sentence entailment | **0.960** | 0.833 | **0.811** | 0.727 |
| Latency p50 (ms) | 1741 | 1979 | 1743 | 1808 |

Tradeoff accepted: more questions answered (e.g. "Who climbed a tree to see Jesus?" now gets verse 19:2 that names Zacchaeus), at the cost of lower NLI scores and broader range citations ("[Matthew 26:13-17]"). The spot-check found the NLI drop is mostly scoring noise rather than unsupported claims (see results/SPOTCHECK.md).

## 8. Refusal: three layers

1. **Score gate before the LLM.** Policy: the strictest threshold on the top rerank score that blocks **zero** answerable dev questions (threshold −8.935). A question wrongly blocked here is lost, while one let through still faces the next two layers. Result: dev 6/10 out-of-scope caught, 0/30 wrongly blocked; **test 1/14 caught, 0/39 wrongly blocked**. The gate generalised poorly; it is a cheap pre-filter, not the main defence. The alternative (best dev balanced accuracy, threshold −1.430) caught 9/14 on test but wrongly blocked 9/39, so it was rejected.
2. **Model refusal.** The prompt requires the exact reply NOT_FOUND when the passages don't answer the question or it rests on a false premise. This did most of the work (17 of 19 test refusals).
3. **Citation check.** Every [Book C:V] is parsed; verses that don't exist or weren't in the context are stripped, and an answer with no valid citation is refused. In the evaluation runs the model never cited an invalid verse (160 of 160 cited verses valid across all 107 questions), so this layer never fired; it is tested with unit tests.

Overall on test: **15/15 out-of-scope refused**; 4 of 45 answerable questions were refused (all by the model, because retrieval missed the needed verses).

## 9. LLM: OpenAI gpt-6.2-sol

- Chosen by the project owner for answer quality; $2 per 1M input tokens, $10 per 1M output (standard tier). Alternatives considered: a local 1–3B model via llama.cpp (free, but weaker at following the strict citation format and slow on CPU), and the cheaper gpt-6.1-terra.
- Guardrails: on-disk response cache keyed by model + messages (reruns are free and reproducible), every call logged with tokens and cost, hard stop at $8 logged spend. The recorded answers ship in `eval/llm_replay.jsonl`, so `make eval` replays them for free.
- **Measured cost of the two full evaluation runs: $0.4204** for 197 calls (177,541 input tokens, 6,535 output). ≈ $0.002 per answer, ~900 input tokens per call.

## 10. Faithfulness grading: free and local

- Local NLI cross-encoder (cross-encoder/nli-deberta-v3-xsmall): each answer sentence (citations removed) is the hypothesis; the KJV text of the verses it cites is the premise. "Entailed" = entailment probability ≥ 0.5.
- Not an LLM judge: that would add cost and grade one model with another. Downside: the NLI model is weak on archaic English and on long quoted lists, so it under-reports support. A manual spot-check of every answer is written up in results/SPOTCHECK.md.

## 11. Evaluation design

- 107 hand-written questions in 5 types, gold references verified against the database text by script.
- Stratified dev/test split (47/60). All tuning on dev, reporting on test, plus "all" for the retrieval table.
- Small sample: one test question = 0.022 Hit@5. The results are directional, not precise.

## 12. UI and tooling

Streamlit (one file, shows answer, cited verses, retrieved passages with every stage's score). Gradio was the alternative; Streamlit's table and layout needed less code. Tooling: uv, ruff, pytest (54 tests), GitHub Actions (lint, tests, retrieval smoke eval on a 12-chapter fixture with no secrets and no LLM calls).
