# How it works, in plain words

A walkthrough of how the project works: each part has what it does, why, and a one-line summary.

## The problem

A chatbot that answers from documents has two failure modes: it makes things up, or it cites sources that don't say what it claims. This project answers questions from the King James Bible and forces every claim to point at a verse, then checks those pointers in code. If it can't find support, it says so.

> "It's a RAG system where every answer has to cite book, chapter and verse, and code verifies each citation before the user sees it."

## 1. Loading and cleaning the text

The text comes from the database inside my Honest Verse app. The project opens it read-only. Cleaning fixes three things:
- **¶ marks** (old paragraph signs) are removed.
- **[Bracketed words]** are words the 1611 translators added. They're kept when showing a verse but removed for searching, so "[was]" doesn't confuse search or look like a citation.
- **Ligatures** like "Cæsar" become "Caesar" for search, otherwise typing "Caesar" would find nothing.

> "I clean the text for search but keep the original for display, so search works and what users read is still faithful."

## 2. Chunking: what counts as one searchable piece

RAG systems cut documents into chunks and search the chunks. I tested two ways: **one verse per chunk**, and **3-verse windows** that overlap by one verse. One verse per chunk won on every measure, because a verse is exactly what you cite. Windows blur the ranking: the right verse has to share its slot with two others.

To still give the model context, after search I widen each found verse to the 2 verses before and after it ("small-to-big": search small, read big).

> "I search at verse level for precision and widen to neighbouring verses for context. I measured both chunking options; verse-level won."

## 3. Embeddings: search by meaning

An **embedding model** turns text into a list of 384 numbers, so that texts with similar meaning end up with similar numbers. I use **bge-small-en-v1.5**, a small free model that runs on a normal CPU. Every verse is turned into numbers once ("indexing", about 5 minutes). At question time, the question is turned into numbers too, and **FAISS** finds the verses whose numbers are closest. With 31,000 verses an exact search takes milliseconds, so no approximate tricks are needed.

**The archaic-English problem:** people ask "how do I deal with anxiety?" but the KJV says "be careful for nothing". So each verse's search text also includes the same verse from a modern public-domain translation (the Berean Standard Bible). Search can match modern wording, but the answer and citations still use only the KJV. This raised Hit@5 from 0.733 to 0.822.

> "Embeddings let search match meaning, not just words. Because the KJV is archaic, I index each verse with a modern parallel translation for matching, but answer only from the KJV."

## 4. Keyword search (BM25)

Meaning-based search can miss rare exact words, like names ("Melchizedek") or "gopher wood". **BM25** is classic keyword scoring: words that are rare in the whole collection count more. It's free and instant.

## 5. Hybrid search: combining both

I run both searches and merge them with **Reciprocal Rank Fusion (RRF)**. Each verse gets points based on its *position* in each list: 1 / (60 + rank). A verse that's near the top in both lists wins. Using positions instead of raw scores means I don't have to compare two different scoring scales.

> "Keyword search catches exact names, embeddings catch meaning, and RRF merges them by rank so I don't need to tune weights."

## 6. Reranking

The first searches are fast but rough. A **cross-encoder reranker** (ms-marco-MiniLM) reads the question and a verse *together* and scores how well the verse answers it. It's more accurate but slower, so it only rescores the top 30 candidates. It mostly improved what lands at #1 (Hit@1 0.467 → 0.578).

**Reference router:** if the question contains a reference like "Romans 8:28" or "Phil 4:13", the system fetches that verse directly. If the verse doesn't exist ("Genesis 51:1"), it says so without calling the AI at all.

## 7. Saying "not found"

Three layers:
1. **Score gate:** if even the best reranked verse scores very low, stop before calling the AI (saves money). I set the cutoff on the dev questions so it never blocked a real question there. On the test questions it only caught 8 of 36 off-topic questions, so it's a cheap pre-filter, not the main defence.
2. **The model:** it must reply exactly NOT_FOUND when the verses don't answer the question. This caught most off-topic and false-premise questions.
3. **Citation check:** see step 9.

Result on the test set: all 41 off-topic / trick questions were refused; 113 of 129 real questions were answered.

## 8. Generation

The question and the found verses go to **gpt-6.2-sol** (OpenAI). The instructions: use only these verses, end every sentence with a citation like [John 3:16], keep it short, or reply NOT_FOUND. Every call is cached on disk (a rerun costs nothing), logged with token counts and cost, and blocked once spending reaches $8. The two full evaluation runs cost $0.42 in total.

## 9. Citation checking

After the model answers, code finds every [Book C:V], parses it (handling "1 Cor", "Psalm", ranges like 3:5-6), and checks two things: does the verse exist, and was it actually in the verses the model was given? Bad citations are removed. If no valid citation is left, the answer is replaced with "Not found". In the tests, all 160 cited verses were valid, so the check never had to remove anything, but it's there and unit-tested for when a model slips.

> "I don't trust the model to cite correctly; I verify every citation against the corpus and the retrieved set."

## 10. Evaluation: how I know it works

- **303 hand-written questions** of five types: direct facts, everyday-language topics, reference lookups, multi-verse, and off-topic/trick questions. Each real question has "gold" verses, checked by a script against the database.
- **Dev/test split:** I made every choice using the 133 dev questions and report the 170 test questions I never tuned on. (I started with 107 questions and added 196 more later, written without looking at any system output. The numbers went down when I did that: Hit@5 went from 0.822 to 0.674. The bigger test is the more honest one.) That's how you avoid fooling yourself.
- **Retrieval metrics:** **Hit@5** = did a right verse show up in the top 5? **Recall@10** = how many of the right verses are in the top 10? **MRR** = how high the first right verse ranks (1st = 1.0, 2nd = 0.5, ...).
- **Ablation:** the same questions run through dense-only, keyword-only, hybrid and hybrid + rerank, with both chunking methods, so each part's contribution is measured.
- **Faithfulness:** a small free "does A follow from B?" model (NLI) checks each answer sentence against its cited verses. It's strict with old English, so I also read the answers myself (results/SPOTCHECK.md).
- **Refusals:** precision (when it refuses, was that right?) and recall (did it refuse every off-topic question?).

> "The headline numbers were measured on a held-out test set that I never tuned on, including the ones that look bad."

## Where it's weak (say this before they ask)

- Everyday-language topic questions are the hardest: Recall@10 0.315 on test.
- Multi-verse lists (Ten Commandments) fail when no single verse ranks high enough.
- The score gate barely helps; the model does most of the refusing.
- The test set is small: one question moves Hit@5 by about 2 points.
