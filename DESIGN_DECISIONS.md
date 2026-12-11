# Design decisions

Each decision lists what was chosen, what else was considered, the tradeoff, and the measurement behind it. Unless noted, numbers are from the held-out **test** split (170 questions: 129 answerable, 41 out-of-scope); choices were made on the **dev** split (133). The question set grew from 107 to 303 questions on Dec 11, 2026 and every number here was re-measured; most dropped (README, "What changed").

## 1. Corpus and cleaning

- **Source:** the KJV table in the Honest Verse app's SQLite database, opened with `mode=ro` so the app project can't be modified. 31,102 verses, no empty slots in the KJV.
- **Cleaning:** 2,970 ¶ paragraph marks removed. 14,250 verses contain [supplied words] (words the 1611 translators added in italics). They are kept for display, because that is the faithful text, and their brackets are dropped for search and for the LLM prompt, so "[was]" doesn't break tokens or get mistaken for a citation. Ligatures are folded for search (Cæsar → Caesar, Zacchæus → Zacchaeus); without this the keyword index could not match "Caesar".
- **Corpus-agnostic loader:** `load_source("sqlite:<path>#<translation>")` or `load_source("jsonl:<path>")`. Any text whose units have book / chapter / verse addresses works; nothing downstream knows it's the Bible.

## 2. Chunking: one verse per chunk

| Option | Test Hit@5 (hybrid + rerank + router) | MRR |
|---|---|---|
| **Verse** (chosen, with search aid) | **0.674** | **0.573** |
| Verse, no aid | 0.620 | 0.520 |
| 3-verse window, 1-verse overlap | 0.636 | 0.365 |
| Window + aid | 0.636 | 0.402 |

Verses are the unit people cite, so a verse chunk makes every citation exact. Windows carry more context per chunk but blur the ranking (the right verse shares a slot with two others). Windows were worse on Hit@1 and MRR in every row and worse on Hit@5 in every row except the no-aid router row (0.636 vs 0.620). Comparison is in verse units (window hits flattened to verses), so both use the same amount of text at each k.

What windows were good for (context) is recovered at generation time instead: each retrieved verse is widened to ±2 neighbours before it goes to the LLM (section 7).

## 3. Search aid: a modern translation in the search text

The KJV is 17th-century English; questions are modern. "How should I deal with worry and anxiety?" shares almost no words with "Be careful for nothing" (Philippians 4:6). Fix: each verse's *search* text also includes the same verse from the Berean Standard Bible (public domain since 2023, already in the Honest Verse database), e.g. "Be anxious for nothing". The answer, prompt and citations use only the KJV.

| Hybrid + rerank + router | Hit@5 | Recall@10 | MRR |
|---|---|---|---|
| KJV only | 0.620 | 0.525 | 0.520 |
| KJV + BSB search aid | **0.674** | **0.577** | **0.573** |

On dev: Hit@5 0.608 → 0.657. Cost: index build time 81 s → 317 s; query latency unchanged in practice.

## 4. Embedding model: BAAI/bge-small-en-v1.5

- 33M parameters, 384 dimensions, ~130 MB, runs on CPU (31k verses embedded in 81 s on 8 cores; 317 s with the longer aid text). Strong on retrieval benchmarks for its size, MIT license.
- Considered: bge-base (better but 3× slower and 440 MB; disk was tight), OpenAI embeddings (paid, adds a network call per query, and the brief was to keep retrieval free and local).
- Queries get bge's retrieval instruction prefix; vectors are L2-normalised, so inner product = cosine similarity.

## 5. Vector store: FAISS IndexFlatIP (exact)

31k × 384 floats = 48 MB. Exact search takes a few milliseconds, so approximate indexes (HNSW, IVF) would add recall loss and tuning for no gain. FAISS is one pip package with no server. A hosted vector DB would add an account, a network hop and possibly a bill, and none of that is needed at this size.

## 6. Hybrid search + reranking

| Verse + aid, test | Hit@1 | Hit@5 | MRR | ms/query |
|---|---|---|---|---|
| Dense only | 0.341 | 0.550 | 0.438 | 18 |
| BM25 only | 0.295 | 0.496 | 0.382 | 33 |
| Hybrid (RRF, k=60) | 0.349 | 0.566 | 0.448 | 51 |
| Hybrid + rerank | 0.426 | 0.643 | 0.529 | 235 |
| + reference router | **0.481** | **0.674** | **0.573** | 235 |

- **BM25** catches exact names and rare words (Melchizedek, gopher wood); **dense** catches meaning. **Reciprocal Rank Fusion** merges the two rankings by rank only (score = Σ 1/(60 + rank)), so their incompatible score scales don't matter and there are no weights to tune.
- **Cross-encoder rerank** (cross-encoder/ms-marco-MiniLM-L-6-v2, 22M params): reads question and verse together, which is more accurate than comparing two separate vectors. Applied to the top 30 fused candidates only, because it is slow: it took query time from 51 to 235 ms in this setup. On test it improves the order (Hit@1 +0.077, MRR +0.081) and also Hit@5 (+0.077).
- **Reference router:** "Romans 8:28" or "Phil 4:13" is parsed (book aliases, ordinals, ranges) and fetched directly; reference questions hit 1.000 (18 of 18 on test). A reference to a verse that doesn't exist ("Genesis 51:1") is refused without any model call. Chapter-only references ("Psalm 23") add that chapter's verses to the reranker's pool.
- Honest note: on the 12-chapter CI fixture (now 26 questions; it was 18 before the expansion), reranking left Hit@5 unchanged (0.769 → 0.769; it had lowered it, 0.778 → 0.722, on the earlier 18). The reranker was trained on web search and is not tuned for archaic text; the full-corpus gain is real but modest.

## 7. Context for the LLM: top 8 verses, each widened ±2

Retrieval stays precise at verse level; the model sees the surrounding lines ("small-to-big"). Overlapping ranges in a chapter are merged. Chosen on dev:

| | test ±0 | test ±2 | dev ±0 | dev ±2 |
|---|---|---|---|---|
| Answerable answered | 0.783 | **0.876** | 0.804 | **0.902** |
| Refusal precision | 0.594 | **0.719** | 0.608 | **0.756** |
| NLI sentence entailment | **0.847** | 0.829 | **0.824** | 0.680 |
| Latency p50 (ms) | 1717 | 1772 | 1677 | 1742 |

Tradeoff accepted: more questions answered (e.g. "Who climbed a tree to see Jesus?" now gets verse 19:2 that names Zacchaeus), at the cost of lower NLI scores and broader range citations ("[Matthew 26:13-17]"). The spot-check found the NLI drop is mostly scoring noise rather than unsupported claims (see results/SPOTCHECK.md).

## 8. Refusal: three layers

1. **Score gate before the LLM.** Policy: the strictest threshold on the top rerank score that blocks **zero** answerable dev questions (threshold −7.98, re-tuned on the larger dev split; it was −8.935 on the first 107 questions). A question wrongly blocked here is lost, while one let through still faces the next two layers. Result: dev 13/28 out-of-scope caught, 0/86 wrongly blocked; **test 8/36 caught, 2/111 wrongly blocked** (zero on dev does not guarantee zero on test). The gate generalised poorly; it is a cheap pre-filter, not the main defence. The alternative (best dev balanced accuracy, threshold −4.082) caught 16/36 on test but wrongly blocked 7/111, so it was rejected.
2. **Model refusal.** The prompt requires the exact reply NOT_FOUND when the passages don't answer the question or it rests on a false premise. This did most of the work (42 of 57 test refusals; 10 came from the score gate and 5 from references that don't exist).
3. **Citation check.** Every [Book C:V] is parsed; verses that don't exist or weren't in the context are stripped, and an answer with no valid citation is refused. In the evaluation runs the model never cited an invalid verse (484 of 484 cited verses valid across all 303 questions at ±2, and 264 of 264 at ±0), so this layer never fired; it is tested with unit tests.

Overall on test: **41/41 out-of-scope refused**; 16 of 129 answerable questions were refused too (precision 0.719), mostly because retrieval missed the needed verses and the model correctly said NOT_FOUND; the gate itself wrongly blocked 2.

## 9. LLM: OpenAI gpt-6.2-sol

- Chosen by the project owner for answer quality; $2 per 1M input tokens, $10 per 1M output (standard tier). Alternatives considered: a local 1–3B model via llama.cpp (free, but weaker at following the strict citation format and slow on CPU), and the cheaper gpt-6.1-terra.
- Guardrails: on-disk response cache keyed by model + messages (reruns are free and reproducible), every call logged with tokens and cost, hard stop at $8 logged spend (the expansion job ran with a $1.40 total stop). The recorded answers ship in `eval/llm_replay.jsonl`, so `make eval` replays them for free.
- **Measured cost of all recorded evaluation runs: $1.1946** for 549 calls (502,222 input tokens, 19,018 output): $0.4204 for the first 107 questions, $0.7742 for the 196 added. ≈ $0.002 per answer, ~900 input tokens per call.

## 10. Faithfulness grading: free and local

- Local NLI cross-encoder (cross-encoder/nli-deberta-v3-xsmall): each answer sentence (citations removed) is the hypothesis; the KJV text of the verses it cites is the premise. "Entailed" = entailment probability ≥ 0.5.
- Not an LLM judge: that would add cost and grade one model with another. Downside: the NLI model is weak on archaic English and on long quoted lists, so it under-reports support. A manual spot-check of every answer is written up in results/SPOTCHECK.md.

## 11. Evaluation design

- 303 hand-written questions in 5 types (92 direct, 74 topical, 34 reference, 31 multi, 72 out-of-scope), gold references verified against the database text by script (scripts/verify_questions.py); audit notes in eval/QUESTION_AUDIT.md.
- Stratified dev/test split (133/170). All tuning on dev, reporting on test, plus "all" for the retrieval table. The original 107 keep their original split; the 196 added later were written without looking at any system output.
- Sample size: one test question = 0.008 Hit@5 (was 0.022 with 45). Still not precise: differences under about 0.03 are noise.

## 12. UI and tooling

Streamlit (one file, shows answer, cited verses, retrieved passages with every stage's score). Gradio was the alternative; Streamlit's table and layout needed less code. Tooling: uv, ruff, pytest (54 tests), GitHub Actions (lint, tests, retrieval smoke eval on a 12-chapter fixture with no secrets and no LLM calls).
