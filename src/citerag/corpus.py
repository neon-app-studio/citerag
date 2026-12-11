"""Corpus loading. Each unit is one addressable verse; loaders are pluggable."""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import asdict, dataclass
from pathlib import Path

from .errors import SetupError

PILCROW = "\u00b6"
_WS = re.compile(r"\s+")


@dataclass(frozen=True)
class Unit:
    uid: str  # canonical address, e.g. "JHN 3:16"
    book: str  # book code, e.g. "JHN"
    book_name: str  # display name, e.g. "John"
    book_ord: int
    chapter: int
    verse: int
    text: str  # display text: paragraph marks removed, [supplied words] kept
    text_index: str  # search text: brackets removed

    @property
    def label(self) -> str:
        return f"{self.book_name} {self.chapter}:{self.verse}"


def uid_of(book: str, chapter: int, verse: int) -> str:
    return f"{book} {chapter}:{verse}"


def clean_display(text: str) -> str:
    return _WS.sub(" ", text.replace(PILCROW, " ")).strip()


_FOLD = str.maketrans({"\u00e6": "ae", "\u00c6": "Ae", "\u0153": "oe", "\u0152": "Oe", "\u2019": "'"})


def clean_index(text: str) -> str:
    """Search text: drop the KJV's [supplied words] brackets and fold ligatures (Cæsar -> Caesar)."""
    text = clean_display(text).replace("[", "").replace("]", "").translate(_FOLD)
    return _WS.sub(" ", text).strip()


class Corpus:
    def __init__(self, units: list[Unit], label: str = "KJV", stats: dict | None = None):
        self.units = units
        self.label = label
        self.stats = stats or {}
        self.by_uid = {u.uid: u for u in units}
        self.books: dict[str, tuple[str, int]] = {}
        self.chapters: dict[tuple[str, int], list[Unit]] = {}
        for u in units:
            self.books.setdefault(u.book, (u.book_name, u.book_ord))
            self.chapters.setdefault((u.book, u.chapter), []).append(u)

    def __len__(self) -> int:
        return len(self.units)

    def get(self, book: str, chapter: int, verse: int) -> Unit | None:
        return self.by_uid.get(uid_of(book, chapter, verse))

    def save_jsonl(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            for u in self.units:
                f.write(json.dumps(asdict(u), ensure_ascii=False) + "\n")


def load_sqlite(db_path: str | Path, translation: str = "KJV") -> Corpus:
    """Read one translation from an Honest Verse style SQLite file, strictly read-only."""
    if not Path(db_path).is_file():
        raise SetupError(
            f"Bible database not found: {db_path}\n"
            "Put an Honest Verse style SQLite file there, or point CITERAG_SOURCE at one "
            "(sqlite:<path>#KJV) or at a jsonl file (jsonl:<path>). See 'Getting the text' in the README."
        )
    uri = f"file:{Path(db_path).resolve()}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        rows = con.execute(
            "SELECT b.ord, b.code, b.name, v.chapter, v.verse, v.text "
            "FROM verses v JOIN books b ON b.ord = v.book "
            "WHERE v.tr = ? ORDER BY b.ord, v.chapter, v.verse",
            (translation,),
        ).fetchall()
    except sqlite3.DatabaseError as e:
        raise SetupError(f"{db_path} is not a usable Honest Verse style database ({e}). See the README.") from e
    finally:
        con.close()
    if not rows:
        raise SetupError(f"Translation '{translation}' has no verses in {db_path}.")
    return _build(rows, translation)


def _build(rows, label: str) -> Corpus:
    units: list[Unit] = []
    stats = {"rows": 0, "dropped_empty": 0, "pilcrows_removed": 0, "verses_with_brackets": 0}
    for ord_, code, name, ch, vs, text in rows:
        stats["rows"] += 1
        if not text or not clean_display(text):
            stats["dropped_empty"] += 1
            continue
        stats["pilcrows_removed"] += text.count(PILCROW)
        stats["verses_with_brackets"] += "[" in text
        units.append(
            Unit(uid_of(code, ch, vs), code, name, int(ord_), int(ch), int(vs),
                 clean_display(text), clean_index(text))
        )
    stats["units"] = len(units)
    return Corpus(units, label, stats)


def load_jsonl(path: str | Path, label: str = "KJV") -> Corpus:
    """Generic loader: one JSON object per line with book, book_name, book_ord, chapter, verse, text."""
    rows = []
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                d = json.loads(line)
                rows.append((d["book_ord"], d["book"], d["book_name"], d["chapter"], d["verse"], d["text"]))
    return _build(rows, label)


def load_source(source: str, label: str = "KJV") -> Corpus:
    kind, _, rest = source.partition(":")
    if kind == "sqlite":
        path, _, tr = rest.partition("#")
        return load_sqlite(path, tr or label)
    if kind == "jsonl":
        return load_jsonl(rest, label)
    raise ValueError(f"unknown corpus source: {source}")


def load_search_aid(db_path: str | Path, translation: str) -> dict[str, str]:
    """Verse texts from a second (modern) translation keyed by the same address.

    Used only to help search find archaic verses from modern wording. Answers and citations still
    come from the main corpus text.
    """
    corpus = load_sqlite(db_path, translation)
    return {u.uid: u.text_index for u in corpus.units}
