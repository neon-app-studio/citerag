# Question audit (eval/questions.jsonl)

Dec 11, 2026. The set grew from 107 to 303 questions. This file records what was checked. Re-run the automatic checks with `python scripts/verify_questions.py`.

## What was added

196 questions (q108-q303), written from knowledge of the KJV text before any new evaluation output existed. The original q001-q107 are unchanged, with their original dev/test labels. New items got a seeded, type-stratified dev/test split.

| Category | Dev | Test | Total |
|---|---|---|---|
| direct | 40 | 52 | 92 |
| topical | 32 | 42 | 74 |
| reference | 16 | 18 | 34 |
| multi | 14 | 17 | 31 |
| out-of-scope | 31 | 41 | 72 |
| **Total** | **133** | **170** | **303** |

Test: 129 answerable + 41 out-of-scope. Dev: 102 answerable + 31 out-of-scope.

## Checks (all by script, on the final file)

1. **Gold references exist.** Every gold reference was written as a reference string, expanded by the project's own reference parser, and checked against the KJV rows in the database: 231 answerable items, 0 missing.
2. **must_contain phrases appear in the gold text.** Case-insensitive, brackets removed, ligatures folded (æ → ae). 0 failures. Drafting caught and fixed: "Shadrach, Meshach, and Abednego" (the KJV spells it "Abed-nego"), "By their fruits ye shall know them" (not the KJV wording; now "know them by their fruits"), and two book abbreviations the parser rejected.
3. **Structure.** Unique ids, valid category and split, out-of-scope items have no gold, answerable items have gold. 0 problems.
4. **Out-of-scope items really are out of scope.** Out-of-scope terms (e.g. Tobit, Judith, Jasher, Barnabas, Thomas as a gospel, electricity, telephone, social media) were searched for in the KJV text. Reference-style out-of-scope items ("Psalm 200:1", "Genesis 1:50", "Jude 2:1") were checked to be addresses that do not exist.
5. **No duplicates.** No identical questions. A pairwise check (token Jaccard ≥ 0.5 or difflib ratio ≥ 0.75) over all 303 questions flags 47 pairs. They were all read: almost all are the shared templates "What does X say?" / "Show me X" (reference items) and the out-of-scope patterns ("What does the Book of Jasher / Gospel of Thomas / ... say about ...?"), where the wording is similar but the target differs. Questions that duplicated another question's target were replaced during drafting (q163, q139, q216-q218, q227, q228, q234, q235).
6. **Gold overlap.** Answerable pairs whose gold shares at least half its verses: 10 pairs. All 10 were read. Eight involve original questions (q002/q061, q016/q079, q027/q074, q039/q078, q043/q066, q056/q067, q058/q075, q060/q081): a direct or topical question and a multi-verse question on the same passage, kept from the first version. Two involve new questions and are accepted as different questions about the same passage: q071/q205 and q172/q256.

## Hand-read sample

A random sample of **36 new questions** (seed 20261211, `--new-from 108`) was read together with the gold verse text, for correctness and ambiguity. 23 are answerable (gold read) and 13 are out-of-scope (read for being truly out of scope).

- No wrong gold and no phrase that fails to support the question.
- Gold lists for topical questions are the best-known verses, not every relevant verse (for example q182 "What makes a good ruler?", q197 "Where does real peace come from?"). Retrieval and gold-citation numbers on topical questions are therefore a lower bound.
- Ambiguities noted and left as they are, because changing questions after seeing results would be tuning on test: q108 (first king of Israel: Saul is the answer in the text, though Judges 9 has Abimelech made king at Shechem); q074 (first three days, gold covers days 1-3); q133 (two feedings in the Gospels; gold is the five thousand).
- A second read, of 18 generated answers to new questions, is in results/SPOTCHECK.md (Part 2).

## Not done / limits

- One author wrote all questions and gold; no second reviewer.
- During drafting, 12 of the 208 drafted questions were dropped and 9 were replaced (ids in item 5), all before any evaluation result existed. After the first evaluation run no question was changed.
- The thresholds in item 5 are heuristics; they find similar wording, not similar meaning. Meaning-level duplicates were checked through the gold-overlap check (item 6) and by reading.
