from __future__ import annotations

import re

from ..schemas.attribution import ExperimentRun, FactorConditionMatrix
from ..schemas.verdict import ControlProposal
from .taxonomy import FactorTaxonomy

_NUM = re.compile(r"(-?\d+(?:\.\d+)?)\s*([kKmMbB]?)")
_MULT = {"": 1.0, "k": 1e3, "m": 1e6, "b": 1e9}
ABSENT = "<none>"


def _to_num(v: str | None) -> float | None:
    if v is None:
        return None
    m = _NUM.search(str(v))
    if not m:
        return None
    return float(m.group(1)) * _MULT[m.group(2).lower()]


class DiscriminativePlanner:
    """Stage 3: cost-aware minimal discriminative control planner."""

    DOWNGRADE_DISCOUNT = 0.9
    DISCOUNT_CATEGORIES = {"train_budget", "data_scale"}

    def __init__(self, taxonomy: FactorTaxonomy):
        self.tax = taxonomy

    def _values(self, run: ExperimentRun) -> dict[str, str]:
        return {self.tax.normalize_factor(n): fv.value for n, fv in run.factors.items()}

    def _cost(self, factors: list[str], old: dict[str, str], new: dict[str, str]) -> tuple[float, int]:
        total, level = 0.0, 1
        for f in factors:
            w = self.tax.get_cost_weight(f)
            if self.tax.get_category(f) in self.DISCOUNT_CATEGORIES:
                a, b = _to_num(old.get(f)), _to_num(new.get(f))
                if a is not None and b is not None and b < a:
                    w *= self.DOWNGRADE_DISCOUNT
            total += w
            level = max(level, self.tax.get_cost_level(f))
        return round(total, 4), level

    def _make(self, pid: str, start: ExperimentRun, other: ExperimentRun, factors: list[str],
              target: str, target_value: str, label: str) -> ControlProposal:
        sv, ov = self._values(start), self._values(other)
        resulting = dict(sv)
        interventions: dict[str, str] = {}
        for f in factors:
            if f in ov:
                resulting[f] = ov[f]
                interventions[f] = ov[f]
            else:
                resulting.pop(f, None)
                interventions[f] = ABSENT
        cost, level = self._cost(factors, sv, ov)
        desc = f"Run a variant of '{start.run_id}' with " + ", ".join(
            f"{f}={v}" for f, v in interventions.items()
        ) + f" (target {target}={target_value})."
        return ControlProposal(
            proposal_id=pid, description=desc, base_run_id=start.run_id,
            target_factor_value=target_value, interventions=interventions,
            resulting_factors=resulting, eliminated_factors=list(factors),
            cost_score=cost, cost_level=level, rationale=label,
        )

    def plan(self, matrix: FactorConditionMatrix, r_ours: ExperimentRun, r_base: ExperimentRun,
             unresolved: list[str]) -> list[ControlProposal]:
        if not unresolved:
            return []
        claim = matrix.claim
        target = self.tax.normalize_factor(claim.target_factor)
        props = [
            self._make("P1_base_to_ours", r_base, r_ours, unresolved, target,
                       claim.baseline_control_value,
                       "Give the baseline the same conditions as the proposed method."),
            self._make("P2_ours_to_base", r_ours, r_base, unresolved, target,
                       claim.claimed_treatment_value,
                       "Give the proposed method the same conditions as the baseline."),
        ]
        if len(unresolved) > 1:
            for i, f in enumerate(unresolved, 1):
                props.append(self._make(f"P3_{i}_isolate_{f}", r_base, r_ours, [f], target,
                                        claim.baseline_control_value,
                                        f"Partial: isolate only '{f}'."))
        props.sort(key=lambda p: (-len(p.eliminated_factors), p.cost_score, p.proposal_id))
        return props
