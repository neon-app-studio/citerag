from citerag.chunking import verse_chunks
from citerag.citations import check, strip_bad_citations
from citerag.pipeline import Pipeline
from citerag.refs import RefParser
from citerag.retrieve import Hit


def test_citation_check_buckets(corpus):
    p = RefParser(corpus.books)
    ans = "God loved the world [John 3:16]. Also [John 3:17]. And [John 99:1]. [Hezekiah 1:1]"
    rep = check(ans, p, corpus.by_uid, context_uids=["JHN 3:16"])
    assert rep.valid == ["JHN 3:16"]
    assert rep.not_retrieved == ["JHN 3:17"]
    assert rep.not_in_corpus == ["JHN 99:1"]
    assert rep.unparsed == ["Hezekiah 1:1"]
    assert rep.ok and not rep.all_valid


def test_strip_bad_citations(corpus):
    p = RefParser(corpus.books)
    out = strip_bad_citations("Loved [John 3:16]. Made up [John 99:1]. Was [was] there.", p, {"JHN 3:16"})
    assert "[John 3:16]" in out and "99:1" not in out and "[was]" in out


class FakeRetriever:
    def __init__(self, corpus, score):
        self.chunks = verse_chunks(corpus)
        self.by_uid = {c.uids[0]: [c.cid] for c in self.chunks}
        self.score = score

    def search(self, q, mode, k, extra_cids=None):
        return [Hit(c, self.score, {}) for c in self.chunks[:k]]


class FakeLLM:
    def __init__(self, text):
        self.text, self.calls = text, 0

    def complete(self, messages, max_tokens=600):
        self.calls += 1
        return self.text, {"cached": False, "latency_s": 0.01}


def _pipe(corpus, score, text, threshold=0.0):
    return Pipeline(corpus, FakeRetriever(corpus, score), FakeLLM(text), threshold=threshold, context_k=5)


def test_low_score_refuses_without_calling_llm(corpus):
    p = _pipe(corpus, -5.0, "anything")
    r = p.answer("What is the capital of Australia?")
    assert r.refused and r.reason == "low_retrieval_score" and p.llm.calls == 0


def test_missing_reference_refuses(corpus):
    r = _pipe(corpus, 5.0, "x").answer("What does John 99:1 say?")
    assert r.refused and r.reason == "reference_not_in_text" and "John 99:1" in r.answer


def test_model_not_found_refuses(corpus):
    r = _pipe(corpus, 5.0, "NOT_FOUND").answer("Who is the president?")
    assert r.refused and r.reason == "model_not_found"


def test_uncited_or_fake_citation_answer_refuses(corpus):
    first = verse_chunks(corpus)[0].label
    r = _pipe(corpus, 5.0, "It says so [Hezekiah 3:5].").answer("question about " + first)
    assert r.refused and r.reason == "no_valid_citations"


def test_grounded_answer_passes(corpus):
    c0 = verse_chunks(corpus)[0]
    r = _pipe(corpus, 5.0, f"It says this [{c0.label}].").answer("What is said?")
    assert not r.refused and r.citations["valid"] == [c0.uids[0]]


def test_empty_and_whitespace_questions_never_reach_the_model(corpus):
    p = _pipe(corpus, 5.0, "anything")
    for q in ("", "   ", "\n\t"):
        r = p.answer(q)
        assert r.refused and r.reason == "empty_question"
    assert p.llm.calls == 0


def test_overlong_question_is_rejected_without_a_model_call(corpus):
    from citerag import config

    p = _pipe(corpus, 5.0, "anything")
    r = p.answer("love " * config.MAX_QUESTION_CHARS)
    assert r.refused and r.reason == "question_too_long" and p.llm.calls == 0
