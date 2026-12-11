"""Copy recorded model answers (eval/llm_replay.jsonl) into the on-disk cache so the end-to-end
evaluation replays them for free. Existing cache files are never overwritten.

    python scripts/seed_cache.py            # seed data/llm_cache from eval/llm_replay.jsonl
    python scripts/seed_cache.py --export   # write eval/llm_replay.jsonl from data/llm_cache
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from citerag import config  # noqa: E402

REPLAY = ROOT / "eval" / "llm_replay.jsonl"


def seed() -> None:
    config.LLM_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    added = 0
    for line in REPLAY.open(encoding="utf-8"):
        d = json.loads(line)
        path = config.LLM_CACHE_DIR / f"{d['key']}.json"
        if not path.exists():
            path.write_text(json.dumps(d["payload"]))
            added += 1
    print(f"seeded {added} recorded answers into {config.LLM_CACHE_DIR}")


def export(keys_file: str | None = None) -> None:
    keys = set(Path(keys_file).read_text().split()) if keys_file else None
    n = 0
    with REPLAY.open("w", encoding="utf-8") as f:
        for p in sorted(config.LLM_CACHE_DIR.glob("*.json")):
            if keys is None or p.stem in keys:
                f.write(json.dumps({"key": p.stem, "payload": json.loads(p.read_text())}) + "\n")
                n += 1
    print(f"wrote {n} answers to {REPLAY}")


if __name__ == "__main__":
    if "--export" in sys.argv:
        export(sys.argv[sys.argv.index("--export") + 1] if len(sys.argv) > sys.argv.index("--export") + 1 else None)
    else:
        seed()
