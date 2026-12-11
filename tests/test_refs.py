import pytest

from citerag.refs import Ref, RefParser, extract_citations


@pytest.fixture(scope="module")
def parser(corpus):
    books = dict(corpus.books)
    books.update({"1CO": ("1 Corinthians", 46), "SNG": ("Song of Solomon", 22), "PHP": ("Philippians", 50),
                  "PHM": ("Philemon", 57), "PSA": ("Psalms", 19), "PRO": ("Proverbs", 20),
                  "JUD": ("Jude", 65), "1JN": ("1 John", 62), "2JN": ("2 John", 63), "3JN": ("3 John", 64),
                  "OBA": ("Obadiah", 31)})
    return RefParser(books)


@pytest.mark.parametrize("text,ref", [
    ("John 3:16", Ref("JHN", 3, 16)),
    ("What does jn 3:16 say?", Ref("JHN", 3, 16)),
    ("Show me Proverbs 3:5-6", Ref("PRO", 3, 5, 6)),
    ("Read 1 Cor 13:4", Ref("1CO", 13, 4)),
    ("I Corinthians 13:4", Ref("1CO", 13, 4)),
    ("Phil 4:13", Ref("PHP", 4, 13)),
    ("Philem 1:6", Ref("PHM", 1, 6)),
    ("Song of Solomon 2:1", Ref("SNG", 2, 1)),
    ("Psalm 23", Ref("PSA", 23)),
    ("what does it say in 1 Corinthians 13?", Ref("1CO", 13)),
])
def test_find(parser, text, ref):
    assert parser.find(text)[0] == ref


@pytest.mark.parametrize("text", [
    "Who won the 2022 World Cup?", "What are the 10 commandments", "Is it 3 o'clock", "Hezekiah 3:5",
])
def test_no_false_positives(parser, text):
    assert parser.find(text) == []


def test_ref_uids_and_label(parser):
    r = Ref("PRO", 3, 5, 6)
    assert r.uids() == ["PRO 3:5", "PRO 3:6"]
    assert r.label(parser.books) == "Proverbs 3:5-6"


def test_citations_ignore_supplied_words(parser):
    text = "darkness [was] upon the deep [Genesis 1:2]. Love [John 3:16; Romans 5:8] [Hezekiah 3:5]"
    cits = extract_citations(text, parser)
    raws = [c.raw for c in cits]
    assert "was" not in raws
    assert [r.book for r in cits[0].refs] == ["GEN"]
    assert {r.book for r in cits[1].refs} == {"JHN", "ROM"}
    assert cits[2].parsed is False


@pytest.mark.parametrize("text,ref", [
    ("What does Jude 5 say?", Ref("JUD", 1, 5)),  # single-chapter book: the number is a verse
    ("Jude 3-5", Ref("JUD", 1, 3, 5)),
    ("Jude 1:5", Ref("JUD", 1, 5)),
    ("Jude 1", Ref("JUD", 1)),
    ("2 John 5", Ref("2JN", 1, 5)),
    ("3 John 4", Ref("3JN", 1, 4)),
    ("Obad 4", Ref("OBA", 1, 4)),
    ("Philemon 5", Ref("PHM", 1, 5)),
    ("John 3:18-16", Ref("JHN", 3, 16, 18)),  # reversed range is swapped
    ("Songs of Solomon 2:1", Ref("SNG", 2, 1)),
    ("1st John 4:8", Ref("1JN", 4, 8)),
])
def test_edge_cases(parser, text, ref):
    found = parser.find(text)
    assert found and found[0] == ref


def test_citation_verse_lists(parser):
    cits = extract_citations("See [Psalm 23:1, 3] and [Genesis 1:1-3, 5; John 3:16]", parser)
    assert cits[0].refs == [Ref("PSA", 23, 1), Ref("PSA", 23, 3)]
    assert cits[1].refs == [Ref("GEN", 1, 1, 3), Ref("GEN", 1, 5), Ref("JHN", 3, 16)]
