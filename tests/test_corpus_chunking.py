from citerag.chunking import verse_chunks, window_chunks
from citerag.corpus import _build, clean_display, clean_index


def test_cleaning_removes_pilcrow_and_brackets():
    raw = "\u00b6 And the earth was without form; and darkness [was] upon the face of the deep."
    assert clean_display(raw).startswith("And the earth")
    assert "[was]" in clean_display(raw)
    assert "[" not in clean_index(raw) and "darkness was upon" in clean_index(raw)


def test_ligatures_folded_for_search():
    assert clean_index("Render unto C\u00e6sar") == "Render unto Caesar"


def test_empty_rows_dropped():
    c = _build([(1, "GEN", "Genesis", 1, 1, "In the beginning"), (1, "GEN", "Genesis", 1, 2, "  ")], "T")
    assert len(c) == 1 and c.stats["dropped_empty"] == 1


def test_verse_chunks_one_per_verse(corpus):
    chunks = verse_chunks(corpus)
    assert len(chunks) == len(corpus)
    assert all(len(c.uids) == 1 for c in chunks)


def test_windows_cover_every_verse_and_stay_in_chapter(corpus):
    chunks = window_chunks(corpus, size=3, stride=2)
    covered = {u for c in chunks for u in c.uids}
    assert covered == set(corpus.by_uid)
    for c in chunks:
        assert len({u.rsplit(":", 1)[0] for u in c.uids}) == 1  # one chapter per window
        assert 1 <= len(c.uids) <= 3


def test_window_overlap_is_one_verse(corpus):
    chunks = window_chunks(corpus, size=3, stride=2)
    a, b = chunks[0], chunks[1]
    if a.chapter == b.chapter and a.book == b.book:
        assert len(set(a.uids) & set(b.uids)) == 1
