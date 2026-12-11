"""Deterministic citation checks: every cited verse must exist and must have been retrieved."""

from __future__ import annotations

from dataclasses import dataclass, field

from .refs import CITATION_RE, RefParser, extract_citations


@dataclass
class CitationReport:
    cited: list[str] = field(default_factory=list)  # verse uids the answer cites
    valid: list[str] = field(default_factory=list)  # exist in corpus and were in the context
    not_in_corpus: list[str] = field(default_factory=list)
    not_retrieved: list[str] = field(default_factory=list)
    unparsed: list[str] = field(default_factory=list)  # bracket looked like a citation but did not parse

    @property
    def ok(self) -> bool:
        return bool(self.valid)

    @property
    def all_valid(self) -> bool:
        return bool(self.cited) and not (self.not_in_corpus or self.not_retrieved or self.unparsed)


def check(answer: str, parser: RefParser, corpus_uids, context_uids) -> CitationReport:
    rep = CitationReport()
    context = set(context_uids)
    for cit in extract_citations(answer, parser):
        if not cit.parsed:
            rep.unparsed.append(cit.raw)
            continue
        for ref in cit.refs:
            for uid in ref.uids():
                if uid in rep.cited:
                    continue
                rep.cited.append(uid)
                if uid not in corpus_uids:
                    rep.not_in_corpus.append(uid)
                elif uid not in context:
                    rep.not_retrieved.append(uid)
                else:
                    rep.valid.append(uid)
    return rep


def strip_bad_citations(answer: str, parser: RefParser, valid: set[str]) -> str:
    """Remove bracketed citations that contain no valid verse, so users never see a fake address."""

    def repl(m):
        cits = extract_citations(m.group(0), parser)
        if not cits:
            return m.group(0)  # not a citation (e.g. KJV supplied word)
        uids = {u for c in cits for r in c.refs for u in r.uids()}
        return m.group(0) if uids & valid else ""

    return CITATION_RE.sub(repl, answer).replace("  ", " ").strip()
