"""Parse references such as "John 3:16", "1 Cor 13:4-7", "Psalm 23" and "[Proverbs 3:5-6]"."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Abbreviations beyond full names and unique prefixes. Keys are normalized (lowercase, no spaces/dots).
ALIASES = {
    "ge": "GEN", "gn": "GEN", "ex": "EXO", "exod": "EXO", "lv": "LEV", "nm": "NUM", "dt": "DEU",
    "jdg": "JDG", "judg": "JDG", "ru": "RUT", "1sam": "1SA", "2sam": "2SA", "1kgs": "1KI",
    "2kgs": "2KI", "1chr": "1CH", "2chr": "2CH", "esth": "EST", "ps": "PSA", "psa": "PSA",
    "psalm": "PSA", "pss": "PSA", "pr": "PRO", "prov": "PRO", "eccl": "ECC", "qoh": "ECC",
    "song": "SNG", "songofsongs": "SNG", "canticles": "SNG", "sos": "SNG", "ezek": "EZK",
    "eze": "EZK", "jl": "JOL", "am": "AMO", "obad": "OBA", "jnh": "JON", "mi": "MIC",
    "nah": "NAM", "zeph": "ZEP", "zech": "ZEC", "mt": "MAT", "matt": "MAT", "mk": "MRK",
    "mrk": "MRK", "lk": "LUK", "jn": "JHN", "jhn": "JHN", "rm": "ROM", "phil": "PHP",
    "php": "PHP", "phlm": "PHM", "philem": "PHM", "jas": "JAS", "jam": "JAS", "1jn": "1JN",
    "2jn": "2JN", "3jn": "3JN", "jud": "JUD", "rev": "REV", "revelations": "REV",
    "1thess": "1TH", "2thess": "2TH", "songsofsolomon": "SNG",
}
_ORDINALS = {"i": "1", "ii": "2", "iii": "3", "first": "1", "second": "2", "third": "3",
             "1st": "1", "2nd": "2", "3rd": "3"}
SINGLE_CHAPTER = {"OBA", "PHM", "2JN", "3JN", "JUD"}  # books with one chapter: "Jude 5" means verse 5
_PREFIX = r"(?:[123]|iii|ii|i|first|second|third|1st|2nd|3rd)"
_BOOK = rf"(?:{_PREFIX}\s*)?[a-z][a-z.]*(?:\s+of\s+[a-z]+)?"
_NUM = r"\d{1,3}(?!\d)"
REF_RE = re.compile(
    rf"(?P<book>{_BOOK})\s*(?P<ch>{_NUM})"
    rf"(?:\s*:\s*(?P<v1>{_NUM})(?:\s*[-\u2013]\s*(?P<v2>{_NUM}))?|\s*[-\u2013]\s*(?P<c2>{_NUM}))?",
    re.IGNORECASE,
)
CITATION_RE = re.compile(r"\[([^\[\]]{2,80})\]")
_LOOKS_LIKE_CITATION = re.compile(r"\d+\s*:\s*\d+")
_VERSES_ONLY = re.compile(r"(\d{1,3})(?:\s*[-\u2013]\s*(\d{1,3}))?")


@dataclass(frozen=True)
class Ref:
    book: str
    chapter: int
    v_start: int | None = None
    v_end: int | None = None

    def verses(self) -> list[int]:
        if self.v_start is None:
            return []
        return list(range(self.v_start, (self.v_end or self.v_start) + 1))

    def uids(self) -> list[str]:
        return [f"{self.book} {self.chapter}:{v}" for v in self.verses()]

    def label(self, books: dict[str, tuple[str, int]]) -> str:
        name = books.get(self.book, (self.book, 0))[0]
        if self.v_start is None:
            return f"{name} {self.chapter}"
        if self.v_end and self.v_end != self.v_start:
            return f"{name} {self.chapter}:{self.v_start}-{self.v_end}"
        return f"{name} {self.chapter}:{self.v_start}"


def _norm(s: str) -> str:
    s = s.lower().replace(".", " ").strip()
    parts = s.split()
    if parts and parts[0] in _ORDINALS:
        parts[0] = _ORDINALS[parts[0]]
    return "".join(parts)


class RefParser:
    def __init__(self, books: dict[str, tuple[str, int]]):
        """books: code -> (display name, order)."""
        self.books = books
        self.full = {_norm(name): code for code, (name, _) in books.items()}
        self.full.update({_norm(code): code for code in books})
        self.alias = {k: v for k, v in ALIASES.items() if v in books}

    def resolve_book(self, token: str) -> str | None:
        n = _norm(token)
        if not n:
            return None
        if n in self.full:
            return self.full[n]
        if n in self.alias:
            return self.alias[n]
        if len(n) >= 3:
            hits = {code for name, code in self.full.items() if name.startswith(n)}
            if len(hits) == 1:
                return hits.pop()
        return None

    def _from_match(self, m: re.Match) -> Ref | None:
        code = self.resolve_book(m.group("book"))
        if code is None:
            return None
        ch, v1, v2 = int(m.group("ch")), m.group("v1"), m.group("v2")
        if code in SINGLE_CHAPTER and v1 is None and ch > 1:
            # "Jude 5" / "Jude 3-5": the number is a verse, since the book has only one chapter
            v1, v2, ch = str(ch), m.group("c2"), 1
        if v1 and v2 and int(v2) < int(v1):  # "John 3:18-16": assume the user swapped them
            v1, v2 = v2, v1
        return Ref(code, ch, int(v1) if v1 else None, int(v2) if v2 else None)

    def find(self, text: str) -> list[Ref]:
        """All references in free text, tolerating false starts like "in 1 Corinthians 13"."""
        refs: list[Ref] = []
        pos, n = 0, len(text)
        while pos < n:
            if pos > 0 and text[pos - 1].isalnum():
                pos += 1
                continue
            m = REF_RE.match(text, pos)
            ref = self._from_match(m) if m else None
            if ref:
                refs.append(ref)
                pos = m.end()
            else:
                pos += 1
        return refs

    def parse(self, text: str) -> Ref | None:
        """Parse a string that is exactly one reference."""
        m = REF_RE.fullmatch(text.strip())
        return self._from_match(m) if m else None


@dataclass
class Citation:
    raw: str
    refs: list[Ref]

    @property
    def parsed(self) -> bool:
        return bool(self.refs)


def extract_citations(text: str, parser: RefParser) -> list[Citation]:
    """Bracketed citations like [John 3:16] or [John 3:16; Romans 5:8].

    Brackets that do not look like a chapter:verse address (for example KJV supplied words such
    as [was]) are ignored. Brackets that look like one but do not parse are kept as failed citations.
    """
    out: list[Citation] = []
    for m in CITATION_RE.finditer(text):
        raw = m.group(1)
        if not _LOOKS_LIKE_CITATION.search(raw):
            continue
        refs: list[Ref] = []
        for part in re.split(r"[;,]", raw):
            ref = parser.parse(part)
            if ref is not None and ref.v_start is not None:
                refs.append(ref)
            elif refs and (m := _VERSES_ONLY.fullmatch(part.strip())):
                # "Psalm 23:1, 3": a bare verse number continues the previous chapter
                v1, v2 = int(m.group(1)), int(m.group(2)) if m.group(2) else None
                if v2 is not None and v2 < v1:
                    v1, v2 = v2, v1
                refs.append(Ref(refs[-1].book, refs[-1].chapter, v1, v2))
        out.append(Citation(raw, refs))
    return out
