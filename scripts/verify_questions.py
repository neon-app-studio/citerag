"""Check eval/questions.jsonl against the database text. No model calls.

    python scripts/verify_questions.py            # exits 1 on any problem
    python scripts/verify_questions.py --sample 36 --seed 20261211 --new-from 108   # plus a hand-read sample

Checks: unique ids; valid category/split fields; every gold uid exists in the KJV corpus; every must_contain
phrase appears in the gold text (case-insensitive, brackets removed, ligatures folded by the loader);
out-of-scope items have no gold; near-duplicate questions (token Jaccard >= 0.5 or difflib ratio >= 0.75)
and answerable questions with heavily overlapping gold are listed for review.
"""

from __future__ import annotations

import argparse
import difflib
import itertools
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from citerag import config  # noqa: E402
from citerag.corpus import load_jsonl  # noqa: E402

STOP = set(
    "a an and are as at be by did do does for from has have how i in is it its of on or say says said the "
    "to was what when where which who whom why with you your me my we our they their that this there "
    "bible verse about according".split()
)


def fold(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("[", "").replace("]", "")).lower()


def toks(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--new-from", type=int, default=1, help="sample only q-numbers >= this")
    args = ap.parse_args()
    corpus = load_jsonl(config.DATA_DIR / "corpus" / f"{config.CORPUS_LABEL.lower()}.jsonl", config.CORPUS_LABEL)
    qs = [json.loads(x) for x in config.EVAL_FILE.open(encoding="utf-8") if x.strip()]
    problems = 0

    def bad(msg: str) -> None:
        nonlocal problems
        problems += 1
        print("PROBLEM", msg)

    ids = [q["id"] for q in qs]
    if len(set(ids)) != len(ids):
        bad("duplicate ids")
    for q in qs:
        if q["category"] not in {"direct", "topical", "reference", "multi", "oos"}:
            bad(f"{q['id']} category {q['category']}")
        if q["split"] not in {"dev", "test"}:
            bad(f"{q['id']} split {q['split']}")
        if q["answerable"] == (q["category"] == "oos"):
            bad(f"{q['id']} answerable flag disagrees with category")
        if not q["answerable"]:
            if q["gold"]:
                bad(f"{q['id']} out-of-scope item has gold")
            continue
        missing = [u for u in q["gold"] if u not in corpus.by_uid]
        if not q["gold"] or missing:
            bad(f"{q['id']} gold missing from DB: {missing}")
            continue
        text = fold(" ".join(corpus.by_uid[u].text_index for u in q["gold"]))
        for m in q["must_contain"]:
            if fold(m) not in text:
                bad(f"{q['id']} must_contain not in gold text: {m!r}")
    near = []
    for a, b in itertools.combinations(qs, 2):
        ta, tb = toks(a["question"]), toks(b["question"])
        j = len(ta & tb) / len(ta | tb) if ta and tb else 0
        r = difflib.SequenceMatcher(None, a["question"].lower(), b["question"].lower()).ratio()
        if j >= 0.5 or r >= 0.75:
            near.append((a["id"], b["id"]))
    ans = [q for q in qs if q["answerable"]]
    overlap = [
        (a["id"], b["id"])
        for a, b in itertools.combinations(ans, 2)
        if len(set(a["gold"]) & set(b["gold"])) / min(len(a["gold"]), len(b["gold"])) >= 0.5
    ]
    same_q = [
        (a["id"], b["id"])
        for a, b in itertools.combinations(qs, 2)
        if a["question"].strip().lower() == b["question"].strip().lower()
    ]
    if same_q:
        bad(f"identical questions: {same_q}")
    print(f"{len(qs)} questions, {len(ans)} answerable, {problems} problems")
    print("near-duplicate pairs to review:", near or "none")
    print("answerable pairs with >=50% shared gold (reviewed by hand, see eval/QUESTION_AUDIT.md):", overlap or "none")
    if args.sample:
        rng = random.Random(args.seed)
        for q in rng.sample([q for q in qs if int(q["id"][1:]) >= args.new_from], args.sample):
            print(f"\n## {q['id']} [{q['category']}/{q['split']}] {q['question']}")
            if q["answerable"]:
                for u in q["gold"][:3]:
                    print(f"   {u}: {corpus.by_uid[u].text_index[:140]}")
                print(f"   must_contain: {q['must_contain']}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
