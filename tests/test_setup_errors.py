"""Clear errors for an incomplete setup (missing key, text or index) and .env handling."""

import os

import pytest

from citerag import config
from citerag.corpus import load_sqlite
from citerag.errors import SetupError
from citerag.llm import LLM


def test_missing_api_key_is_a_clear_error(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(SetupError, match="OPENAI_API_KEY"):
        LLM(cache_dir=tmp_path, usage_log=tmp_path / "u.jsonl").complete([{"role": "user", "content": "hi"}])


def test_placeholder_key_from_env_example_counts_as_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-...")
    with pytest.raises(SetupError, match="OPENAI_API_KEY"):
        LLM(cache_dir=tmp_path, usage_log=tmp_path / "u.jsonl").complete([{"role": "user", "content": "hi"}])


def test_cached_answers_need_no_key(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    llm = LLM(cache_dir=tmp_path, usage_log=tmp_path / "u.jsonl")
    msgs = [{"role": "user", "content": "hi"}]
    import hashlib
    import json

    key = hashlib.sha256(json.dumps({"m": llm.model, "msg": msgs, "max": 600}, sort_keys=True).encode()).hexdigest()
    usage = {"prompt_tokens": 1, "completion_tokens": 1}
    (tmp_path / f"{key}.json").write_text(json.dumps({"text": "cached", "usage": usage}))
    text, meta = llm.complete(msgs)
    assert text == "cached" and meta["cached"] and meta["cost_usd"] == 0.0


def test_missing_database_is_a_clear_error(tmp_path):
    with pytest.raises(SetupError, match="Getting the text|CITERAG_SOURCE"):
        load_sqlite(tmp_path / "nope.sqlite", "KJV")


def test_dotenv_is_loaded_but_never_overrides_the_environment(monkeypatch, tmp_path):
    env = tmp_path / ".env"
    env.write_text("# comment\nQA_TEST_A=from_file\nQA_TEST_B=\"quoted\"\nOPENAI_API_KEY=sk-...\nQA_TEST_C=from_file\n")
    monkeypatch.setenv("QA_TEST_C", "from_env")
    monkeypatch.delenv("QA_TEST_A", raising=False)
    monkeypatch.delenv("QA_TEST_B", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    config._load_dotenv(env)
    assert os.environ["QA_TEST_A"] == "from_file"
    assert os.environ["QA_TEST_B"] == "quoted"
    assert os.environ["QA_TEST_C"] == "from_env"
    assert "OPENAI_API_KEY" not in os.environ  # placeholder ignored
    monkeypatch.delenv("QA_TEST_A")
    monkeypatch.delenv("QA_TEST_B")


def test_relative_source_resolves_against_repo_root():
    assert config._resolve_source("sqlite:data/x.sqlite#KJV") == f"sqlite:{config.ROOT}/data/x.sqlite#KJV"
    assert config._resolve_source("sqlite:/abs/x.sqlite#KJV") == "sqlite:/abs/x.sqlite#KJV"
