"""OpenAI chat wrapper with an on-disk cache, per-call token/cost logging and a hard budget stop."""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

from . import config
from .errors import SetupError


class BudgetExceeded(RuntimeError):
    pass


def cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    pin, pout = config.LLM_PRICES[model]
    return prompt_tokens / 1e6 * pin + completion_tokens / 1e6 * pout


def spent_usd(log: Path = config.LLM_USAGE_LOG) -> float:
    if not log.exists():
        return 0.0
    return sum(json.loads(line)["cost_usd"] for line in log.open() if line.strip())


class LLM:
    def __init__(self, model: str = config.LLM_MODEL, cache_dir: Path = config.LLM_CACHE_DIR,
                 usage_log: Path = config.LLM_USAGE_LOG, budget_stop: float = config.LLM_BUDGET_STOP_USD):
        self.model, self.cache_dir, self.usage_log, self.budget_stop = model, cache_dir, usage_log, budget_stop
        self._client = None

    @property
    def client(self):
        if self._client is None:
            from openai import OpenAI

            key = os.environ.get("OPENAI_API_KEY", "").strip()
            if not key or key.endswith("..."):
                raise SetupError("OPENAI_API_KEY is not set. Export it or put it in .env "
                                 "(see .env.example). Answers already in data/llm_cache are served without a key.")
            self._client = OpenAI(api_key=key)  # reads OPENAI_API_KEY from the environment
        return self._client

    def complete(self, messages: list[dict], max_tokens: int = 600) -> tuple[str, dict]:
        key = hashlib.sha256(json.dumps({"m": self.model, "msg": messages, "max": max_tokens},
                                        sort_keys=True).encode()).hexdigest()
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            d = json.loads(path.read_text())
            return d["text"], {**d["usage"], "cached": True, "latency_s": d.get("latency_s", 0.0), "cost_usd": 0.0}
        if spent_usd(self.usage_log) >= self.budget_stop:
            raise BudgetExceeded(f"LLM spend reached the USD {self.budget_stop:.2f} stop")
        t0 = time.perf_counter()
        resp = self.client.chat.completions.create(model=self.model, messages=messages,
                                                   max_completion_tokens=max_tokens)
        latency = time.perf_counter() - t0
        text = (resp.choices[0].message.content or "").strip()
        u = resp.usage
        usage = {"prompt_tokens": u.prompt_tokens, "completion_tokens": u.completion_tokens}
        cost = cost_usd(self.model, u.prompt_tokens, u.completion_tokens)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"text": text, "usage": usage, "model": self.model, "latency_s": latency}))
        self.usage_log.parent.mkdir(parents=True, exist_ok=True)
        with self.usage_log.open("a") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "model": self.model, **usage,
                                "cost_usd": round(cost, 6), "latency_s": round(latency, 2)}) + "\n")
        return text, {**usage, "cached": False, "latency_s": latency, "cost_usd": cost}
