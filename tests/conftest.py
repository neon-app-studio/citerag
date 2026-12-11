from pathlib import Path

import pytest

from citerag.corpus import load_jsonl

FIXTURE = Path(__file__).parent / "fixtures" / "mini_kjv.jsonl"


@pytest.fixture(scope="session")
def corpus():
    return load_jsonl(FIXTURE)
