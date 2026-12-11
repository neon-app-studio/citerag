"""python -m citerag.build_index [verse window verse_bsb ...]: export the corpus and build indexes.

A suffix such as "_bsb" adds a modern translation (Berean Standard Bible) to the search text of each
chunk, read from the same SQLite file. Answers and citations always use the main corpus (KJV).
"""

from __future__ import annotations

import json
import sys

from . import config
from .corpus import load_search_aid, load_source
from .index import build, load_embedder

AIDS = {"bsb": "BSB"}


def main(kinds: list[str]) -> None:
    corpus = load_source(config.CORPUS_SOURCE, config.CORPUS_LABEL)
    corpus.save_jsonl(config.DATA_DIR / "corpus" / f"{corpus.label.lower()}.jsonl")
    (config.DATA_DIR / "corpus" / "stats.json").write_text(json.dumps(corpus.stats, indent=2))
    print("corpus", corpus.stats)
    emb = load_embedder()
    for kind in kinds:
        aid = None
        if "_" in kind:
            db = config.CORPUS_SOURCE.partition(":")[2].partition("#")[0]
            aid = load_search_aid(db, AIDS[kind.split("_", 1)[1]])
        print("index", build(corpus, kind, emb, aid=aid), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or ["verse", "window", "verse_bsb", "window_bsb"])
