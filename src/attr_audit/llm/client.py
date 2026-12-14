from __future__ import annotations

import hashlib
import json
import os
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from pydantic import BaseModel


class BaseLLMClient(ABC):
    @abstractmethod
    def complete_json(self, prompt: str, system_prompt: str, model: str,
                      schema_model: type[BaseModel]) -> tuple[BaseModel, dict[str, Any]]:
        """Return (parsed object, usage/meta dict)."""


class CachedOpenAIClient(BaseLLMClient):
    """OpenAI-compatible client with deterministic on-disk cache (temperature 0)."""

    def __init__(self, api_key: str | None = None, base_url: str | None = None,
                 cache_dir: str | Path | None = None):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self.base_url = base_url or os.environ.get("OPENAI_BASE_URL") or None
        self.cache_dir = Path(cache_dir or os.environ.get("ATTR_AUDIT_CACHE_DIR", ".cache/llm"))
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._client = None

    def _get_client(self):
        if not self.api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is not set. Copy .env.example to .env, fill it in, and export it "
                "(PowerShell: $env:OPENAI_API_KEY='...'), or use --mode dry-run."
            )
        if self._client is None:
            from openai import OpenAI
            self._client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        return self._client

    def complete_json(self, prompt, system_prompt, model, schema_model):
        key = hashlib.sha256(
            json.dumps([model, system_prompt, prompt, schema_model.__name__], ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            rec = json.loads(path.read_text(encoding="utf-8"))
            return schema_model.model_validate(rec["parsed"]), {**rec["meta"], "cached": True}
        client = self._get_client()
        t0 = time.time()
        resp = client.chat.completions.create(
            model=model, temperature=0.0,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
        )
        text = resp.choices[0].message.content or "{}"
        parsed = schema_model.model_validate_json(text)
        meta = {
            "model": model, "latency_s": round(time.time() - t0, 3),
            "prompt_tokens": getattr(resp.usage, "prompt_tokens", None),
            "completion_tokens": getattr(resp.usage, "completion_tokens", None),
            "cached": False,
        }
        path.write_text(json.dumps({"parsed": json.loads(parsed.model_dump_json()), "meta": meta},
                                   ensure_ascii=False), encoding="utf-8")
        return parsed, meta


class MockLLMClient(BaseLLMClient):
    """Returns registered fixtures: queue of dicts / models, or a callable(prompt)->dict."""

    def __init__(self, responses=None):
        self.responses = responses if responses is not None else []
        self.calls: list[str] = []

    def complete_json(self, prompt, system_prompt, model, schema_model):
        self.calls.append(prompt)
        r = self.responses(prompt) if callable(self.responses) else self.responses.pop(0)
        if isinstance(r, BaseModel):
            return r, {"mock": True}
        return schema_model.model_validate(r), {"mock": True}
