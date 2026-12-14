from __future__ import annotations

from ..schemas.attribution import ExperimentRun, FactorConditionMatrix
from ..schemas.verdict import ControlProposal
from .cost_model import ABSENT, estimate_experiment_cost
from .taxonomy import FactorTaxonomy


class DiscriminativePlanner:
    """Stage 3: cost-aware minimal discriminative control planner.

    Cost is computed from the *resulting* experiment (see cost_model), so equivalent designs cost the same."""

    def __init__(self, taxonomy: FactorTaxonomy):
        self.tax = taxonomy

    def _values(self, run: ExperimentRun) -> dict[str, str]:
        return {self.tax.normalize_factor(n): fv.value for n, fv in run.factors.items()}

    def _make(self, pid: str, start: ExperimentRun, other: ExperimentRun, factors: list[str],
              target: str, target_value: str, label: str, visible_runs: list[ExperimentRun]) -> ControlProposal:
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
        cost, level = estimate_experiment_cost(resulting, visible_runs, self.tax)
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
        vis = [r for r in matrix.runs if not r.is_masked]
        props = [
            self._make("P1_base_to_ours", r_base, r_ours, unresolved, target,
                       claim.baseline_control_value,
                       "Give the baseline the same conditions as the proposed method.", vis),
            self._make("P2_ours_to_base", r_ours, r_base, unresolved, target,
                       claim.claimed_treatment_value,
                       "Give the proposed method the same conditions as the baseline.", vis),
        ]
        if len(unresolved) > 1:
            for i, f in enumerate(unresolved, 1):
                props.append(self._make(f"P3_{i}_isolate_{f}", r_base, r_ours, [f], target,
                                        claim.baseline_control_value,
                                        f"Partial: isolate only '{f}'.", vis))
        props.sort(key=lambda p: (-len(p.eliminated_factors), p.cost_score, p.proposal_id))
        return props
