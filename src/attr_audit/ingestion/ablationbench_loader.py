"""Loader for ai-coscientist/reviewer-ablation-bench from local JSON/JSONL, or HF `datasets` if installed.

Exact field names are unverified (see docs/00); we search a few likely text keys and keep the raw record.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

CONFOUND_RE = re.compile(
    r"fair|same (?:budget|setting|data|training)|confound|isolat|attribut|control experiment|"
    r"best[- ]of|more (?:data|epochs|parameters)|unfair", re.I)
TEXT_KEYS = ("ground_truth", "review", "ablations", "reviewer_ablations", "text")


def load_records(path: str | Path | None = None, hf_name: str = "ai-coscientist/reviewer-ablation-bench"):
    if path:
        p = Path(path)
        txt = p.read_text(encoding="utf-8")
        if p.suffix == ".jsonl":
            return [json.loads(l) for l in txt.splitlines() if l.strip()]
        data = json.loads(txt)
        return data if isinstance(data, list) else list(data.values())
    try:
        from datasets import load_dataset  # type: ignore
    except ImportError as e:
        raise RuntimeError("Pass a local JSON/JSONL path, or `pip install datasets`.") from e
    ds = load_dataset(hf_name)
    return [dict(r) for split in ds.values() for r in split]


def filter_confounding(records: list[dict]) -> list[dict]:
    out = []
    for r in records:
        blob = " ".join(str(r.get(k, "")) for k in TEXT_KEYS) or json.dumps(r, ensure_ascii=False)
        if CONFOUND_RE.search(blob):
            out.append(r)
    return out
