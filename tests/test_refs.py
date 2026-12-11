import pytest

from citerag.refs import Ref, RefParser, extract_citations


@pytest.fixture(scope="module")
def parser(corpus):
    books = dict(corpus.books)
    books.update({"1CO": ("1 Corinthians", 46), "SNG": ("Song of Solomon", 22), "PHP": ("Philippians", 50),
                  "PHM": ("Philemon", 57), "PSA": ("Psalms", 19), "PRO": ("Proverbs", 20)})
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
