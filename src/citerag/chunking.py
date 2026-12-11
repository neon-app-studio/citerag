"""Turn verses into retrievable chunks: single verses, or overlapping windows inside a chapter."""

from __future__ import annotations

from dataclasses import dataclass

from .corpus import Corpus, Unit


@dataclass(frozen=True)
class Chunk:
    cid: int
    book: str
    book_name: str
    chapter: int
    v_start: int
    v_end: int
    uids: tuple[str, ...]
    text: str  # display text
    text_index: str  # search text
    text_aid: str = ""  # optional modern-English rendering of the same verses, used only for search

    @property
    def label(self) -> str:
        if self.v_end == self.v_start:
            return f"{self.book_name} {self.chapter}:{self.v_start}"
        return f"{self.book_name} {self.chapter}:{self.v_start}-{self.v_end}"

    @property
    def search_text(self) -> str:
        if self.text_aid:
            return f"{self.label} {self.text_index} || {self.text_aid}"
        return f"{self.label} {self.text_index}"


def _make(cid: int, units: list[Unit], aid: dict[str, str] | None = None) -> Chunk:
    first, last = units[0], units[-1]
    aid_text = " ".join(aid.get(u.uid, "") for u in units).strip() if aid else ""
    return Chunk(cid, first.book, first.book_name, first.chapter, first.verse, last.verse,
                 tuple(u.uid for u in units), " ".join(u.text for u in units),
                 " ".join(u.text_index for u in units), aid_text)


def verse_chunks(corpus: Corpus, aid: dict[str, str] | None = None) -> list[Chunk]:
    return [_make(i, [u], aid) for i, u in enumerate(corpus.units)]


def window_chunks(corpus: Corpus, size: int = 3, stride: int = 2,
                  aid: dict[str, str] | None = None) -> list[Chunk]:
    """Windows of size verses moving by stride, never crossing a chapter boundary.

    size=3, stride=2 gives one verse of overlap, so every verse sits in at least one window and
    a thought that spans a window edge still appears whole in the neighbouring window.
    """
    if size < 1 or stride < 1 or stride > size:
        raise ValueError("need 1 <= stride <= size")
    chunks: list[Chunk] = []
    for units in corpus.chapters.values():
        start = 0
        while True:
            window = units[start:start + size]
            chunks.append(_make(len(chunks), window, aid))
            if start + size >= len(units):
                break
            start += stride
    return chunks


def make_chunks(corpus: Corpus, kind: str, size: int = 3, stride: int = 2,
                aid: dict[str, str] | None = None) -> list[Chunk]:
    """kind is "verse" or "window", optionally suffixed with a search-aid label, e.g. "verse_bsb"."""
    base = kind.split("_")[0]
    if base == "verse":
        return verse_chunks(corpus, aid)
    if base == "window":
        return window_chunks(corpus, size, stride, aid)
    raise ValueError(f"unknown chunking: {kind}")
