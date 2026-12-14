from __future__ import annotations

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
