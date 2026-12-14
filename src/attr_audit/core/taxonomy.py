from __future__ import annotations

import re
from pathlib import Path

import yaml

DEFAULT_TAXONOMY_PATH = Path(__file__).resolve().parents[3] / "configs" / "factor_taxonomy.yaml"


class FactorTaxonomy:
    def __init__(self, categories: dict, aliases: dict[str, str] | None = None):
        self.categories = categories
        self.aliases = {k.lower(): v for k, v in (aliases or {}).items()}
        self._factor_to_cat: dict[str, str] = {}
        for cat, spec in categories.items():
            for f in spec.get("factors", []):
                self._factor_to_cat[f] = cat

    @classmethod
    def from_yaml(cls, path: str | Path | None = None) -> "FactorTaxonomy":
        p = Path(path) if path else DEFAULT_TAXONOMY_PATH
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
        return cls(data["categories"], data.get("aliases", {}))

    def guide(self) -> str:
        """Human/LLM-readable list of canonical factor names grouped by category and cost level."""
        lines = []
        for cat, spec in self.categories.items():
            lines.append(f"- {cat} (cost level {spec['cost_level']}): " + ", ".join(spec.get("factors", [])))
        lines.append("- other: any factor not listed (use a short snake_case name)")
        return "\n".join(lines)

    def normalize_factor(self, name: str) -> str:
        key = name.strip().lower().replace(" ", "_").replace("-", "_")
        return self.aliases.get(key, key)

    def get_category(self, name: str) -> str:
        return self._factor_to_cat.get(self.normalize_factor(name), "other")

    def get_cost_weight(self, name: str, category: str | None = None) -> float:
        cat = category or self.get_category(name)
        if cat in self.categories:
            return float(self.categories[cat]["cost_weight"])
        return 3.0

    def get_cost_level(self, name: str, category: str | None = None) -> int:
        cat = category or self.get_category(name)
        if cat in self.categories:
            return int(self.categories[cat]["cost_level"])
        return 2

    def canonical_value(self, name: str, value: str) -> str:
        """Canonical string for a factor value so that '100,000' == '100K', 'best-of-10' == '10 candidates' == '10'."""
        v = " ".join(str(value).strip().lower().split())
        f = self.normalize_factor(name)
        if f in COUNT_FACTORS:  # a plain count: first number
            m = re.search(r"\d+(?:\.\d+)?", v)
            if m:
                return m.group(0)
        if f in SCALE_FACTORS:  # number with optional k/m/b suffix
            n = parse_numeric(v)
            if n is not None:
                return format_scale(n)
        return v


COUNT_FACTORS = {"selection_budget", "best_of_n"}
SCALE_FACTORS = {"train_data_size", "train_epochs", "train_steps", "param_count", "pretrain_corpus"}
_NUM_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*([kKmMbB]?)(?![a-zA-Z])")
_MULT = {"": 1.0, "k": 1e3, "m": 1e6, "b": 1e9}


def parse_numeric(v) -> float | None:
    """'100K' -> 1e5, '100,000' -> 1e5, '340M' -> 3.4e8, '50 epochs' -> 50. None if no number."""
    if v is None:
        return None
    m = _NUM_RE.search(str(v))
    if not m:
        m2 = re.search(r"\d+(?:\.\d+)?", str(v))
        return float(m2.group(0)) if m2 else None
    return float(m.group(1).replace(",", "")) * _MULT[m.group(2).lower()]


def format_scale(n: float) -> str:
    for mult, suf in ((1e9, "b"), (1e6, "m"), (1e3, "k")):
        if n >= mult and abs(n / mult - round(n / mult, 4)) < 1e-9:
            x = n / mult
            return (f"{x:g}") + suf
    return f"{n:g}"
