# Data license

The MIT license covers the code only.

**Text:** King James Version (Authorized Version), 1769 standard text, as prepared by eBible.org
(eng-kjv) and shipped in the Honest Verse app database.

- The KJV is in the **public domain in most countries**, including the United States.
- In the **United Kingdom** the Authorized Version is under perpetual **Crown copyright**
  (letters patent), administered by Cambridge University Press. Anyone distributing the text
  in the UK should check that use against the Crown's terms.

This repository does not ship the full text. `make index` reads it from a local SQLite file.
The only text committed here is a small test fixture (`tests/fixtures/mini_kjv.jsonl`, 12
chapters) used by unit tests and CI.

**Models** (downloaded at run time, not committed): BAAI/bge-small-en-v1.5 (MIT),
cross-encoder/ms-marco-MiniLM-L-6-v2 (Apache-2.0), cross-encoder/nli-deberta-v3-xsmall (Apache-2.0).
