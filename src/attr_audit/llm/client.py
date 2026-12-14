from __future__ import annotations

import hashlib
import json
import os
import re
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

DEEPSEEK_DEFAULT_BASE_URL = "https://api.deepseek.com"


def resolve_provider_config(model: str, api_key: str | None = None,
                            base_url: str | None = None) -> tuple[str | None, str | None, str]:
    """Return (api_key, base_url, key_env_name) for a model. Never logs the key."""
    if model.lower().startswith("deepseek"):
        key = api_key or os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("OPENAI_API_KEY")
        url = base_url or os.environ.get("DEEPSEEK_BASE_URL") or DEEPSEEK_DEFAULT_BASE_URL
        return key, url, "DEEPSEEK_API_KEY"
    key = api_key or os.environ.get("OPENAI_API_KEY")
    url = base_url or os.environ.get("OPENAI_BASE_URL") or None
    return key, url, "OPENAI_API_KEY"


def _strip_json_fences(text: str) -> str:
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t).strip()
    if not t.startswith("{"):
        i, j = t.find("{"), t.rfind("}")
        if i != -1 and j > i:
            t = t[i:j + 1]
    return t


class BaseLLMClient(ABC):
    @abstractmethod
    def complete_json(self, prompt: str, system_prompt: str, model: str,
                      schema_model: type[BaseModel]) -> tuple[BaseModel, dict[str, Any]]:
        """Return (parsed object, usage/meta dict)."""


class CachedOpenAIClient(BaseLLMClient):
    """OpenAI-compatible client (OpenAI / DeepSeek) with deterministic on-disk cache, temperature 0."""

    def __init__(self, api_key: str | None = None, base_url: str | None = None,
                 cache_dir: str | Path | None = None, model: str | None = None):
        self._api_key, self._base_url = api_key, base_url
        self.default_model = model
        self.cache_dir = Path(cache_dir or os.environ.get("ATTR_AUDIT_CACHE_DIR", ".cache/llm"))
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._clients: dict[tuple, Any] = {}
        self.usage_log: list[dict[str, Any]] = []

    def _get_client(self, model: str):
        key, url, env_name = resolve_provider_config(model, self._api_key, self._base_url)
        if not key:
            raise RuntimeError(
                f"{env_name} is not set for model '{model}'. Set it in your environment "
                f"(PowerShell: $env:{env_name}='...') or use --mode dry-run."
            )
        ck = (url, hash(key))
        if ck not in self._clients:
            from openai import OpenAI
            self._clients[ck] = OpenAI(api_key=key, base_url=url, timeout=180.0)
        return self._clients[ck]

    def _call(self, client, model, messages):
        return client.chat.completions.create(
            model=model, temperature=0.0, response_format={"type": "json_object"}, messages=messages)

    def complete_json(self, prompt, system_prompt, model, schema_model):
        ckey = hashlib.sha256(
            json.dumps([model, system_prompt, prompt, schema_model.__name__], ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        path = self.cache_dir / f"{ckey}.json"
        if path.exists():
            rec = json.loads(path.read_text(encoding="utf-8"))
            meta = {**rec["meta"], "cached": True}
            self.usage_log.append({"model": model, "schema": schema_model.__name__, **meta})
            return schema_model.model_validate(rec["parsed"]), meta
        client = self._get_client(model)
        t0 = time.time()
        messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}]
        resp = self._call(client, model, messages)
        ptok = getattr(resp.usage, "prompt_tokens", 0) or 0
        ctok = getattr(resp.usage, "completion_tokens", 0) or 0
        text = _strip_json_fences(resp.choices[0].message.content or "{}")
        repaired = False
        try:
            parsed = schema_model.model_validate_json(text)
        except (ValidationError, ValueError) as e:
            repaired = True
            messages += [{"role": "assistant", "content": text},
                         {"role": "user", "content": "Fix the JSON to satisfy this validation error and output ONLY "
                                                     f"valid JSON:\n{str(e)[:1500]}"}]
            resp2 = self._call(client, model, messages)
            ptok += getattr(resp2.usage, "prompt_tokens", 0) or 0
            ctok += getattr(resp2.usage, "completion_tokens", 0) or 0
            parsed = schema_model.model_validate_json(_strip_json_fences(resp2.choices[0].message.content or "{}"))
        meta = {"model": model, "latency_s": round(time.time() - t0, 3), "prompt_tokens": ptok,
                "completion_tokens": ctok, "cached": False, "repaired": repaired}
        path.write_text(json.dumps({"parsed": json.loads(parsed.model_dump_json()), "meta": meta},
                                   ensure_ascii=False), encoding="utf-8")
        self.usage_log.append({"model": model, "schema": schema_model.__name__, **meta})
        return parsed, meta

    def usage_summary(self) -> dict[str, Any]:
        calls = self.usage_log
        return {"n_calls": len(calls), "n_cached": sum(1 for c in calls if c.get("cached")),
                "n_repaired": sum(1 for c in calls if c.get("repaired")),
                "total_prompt_tokens": sum(c.get("prompt_tokens") or 0 for c in calls if not c.get("cached")),
                "total_completion_tokens": sum(c.get("completion_tokens") or 0 for c in calls if not c.get("cached")),
                "total_latency_s": round(sum(c.get("latency_s") or 0 for c in calls if not c.get("cached")), 2)}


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
