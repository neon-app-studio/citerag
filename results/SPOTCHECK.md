# Manual faithfulness spot-check

Configuration: final system (verse + BSB search aid, hybrid + rerank + router, ±2 context), run file results/e2e_items_n2.jsonl. Reviewer: the project author, Dec 11 2026.

**Scope:** all 73 answered questions (dev + test) were read against the verses they cite. Three long answers (q033, q041, q078) were read only in their first ~400 characters plus the NLI-flagged sentences.

## Findings

**Unsupported or invented claims: none found.** Every claim read could be traced to the cited verse or verse range.

**NLI false negatives:** NLI flagged 22 sentences as not entailed. On reading, all 22 are supported by the verses they cite (q041's last sentence and q049's second sentence only loosely: accurate, but tangential to the question). Examples:
- q001 "God told Noah to make the ark of gopher wood [Genesis 6:14]": entailment 0.006. Verse: "Make thee an ark of gopher wood".
- q022 "The walls of Jericho fell down flat [Joshua 6:20]": 0.005.
- q079 "The wise men brought gold, frankincense, and myrrh [Matthew 2:11]": 0.003.
- q078 verbatim quotes of Ecclesiastes 3:2-8: 0.25 to 0.42 (long quoted lists).
Cause: the small NLI model handles 17th-century wording ("thee", "saith") and long quotations poorly. The NLI numbers in the README are therefore a lower bound.

**Real quality issues (supported, but weaker than they should be):**
- Incomplete answers when retrieval missed part of a passage: q073 (armour of God) names 3 of the pieces and says "the passage names three pieces", which is wrong as a description of Ephesians 6:13-17; q057 (who is my neighbour) describes the setup of the parable but does not name the Samaritan.
- Broad range citations: q017 cites [Matthew 26:13-17] where 26:14-15 is the support; q025 cites [Genesis 3:1-8] for a claim in 3:4-5. The citations are valid but less precise. This comes from the ±2 context widening.
- Off-centre verse choice on topical questions: q035 (revenge) cites Deuteronomy 32:41 ("I will render vengeance to mine enemies"), which is about God's vengeance and is a weak fit; q043 (qualities of love) and q050 (new strength) give supported answers but miss the best-known passages (1 Corinthians 13, Isaiah 40:31) because retrieval did not surface them.

**Refusals:** all 26 out-of-scope / false-premise questions were refused. The 8 answerable questions refused (4 test, 4 dev at ±2) were all retrieval misses where the model correctly said NOT_FOUND for the verses it was given (e.g. Ten Commandments, beatitudes, Lord's Prayer).
