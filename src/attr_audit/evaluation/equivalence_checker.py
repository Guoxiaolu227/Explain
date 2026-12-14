from __future__ import annotations

from ..core.discriminative_planner import ABSENT
from ..core.identifiability_solver import norm_value
from ..core.taxonomy import FactorTaxonomy
from ..schemas.attribution import FactorConditionMatrix
from ..schemas.verdict import ControlProposal


def is_discriminative_proposal(proposal: ControlProposal, matrix: FactorConditionMatrix,
                               target_confounders: list[str], taxonomy: FactorTaxonomy
                               ) -> tuple[bool, list[str]]:
    """A proposal is valid iff the hypothetical new run forms a controlled contrast (differs from some
    existing unmasked run ONLY in the target factor, with the two target values being treatment/control).
    This accepts any equivalent design (upgrade baseline OR downgrade ours)."""
    claim = matrix.claim
    target = taxonomy.normalize_factor(claim.target_factor)
    t_val, c_val = norm_value(claim.claimed_treatment_value), norm_value(claim.baseline_control_value)
    new = {taxonomy.normalize_factor(k): norm_value(v) for k, v in proposal.resulting_factors.items() if v != ABSENT}
    new_t = new.get(target) or norm_value(proposal.target_factor_value)
    new[target] = new_t
    best: list[str] | None = None
    for r in matrix.runs:
        if r.is_masked:
            continue
        rv = {taxonomy.normalize_factor(n): norm_value(fv.value) for n, fv in r.factors.items()}
        if {new_t, rv.get(target)} != {t_val, c_val}:
            continue
        diff = sorted(k for k in (set(new) | set(rv)) - {target} if new.get(k) != rv.get(k))
        if not diff:
            return True, []
        if best is None or len(diff) < len(best):
            best = diff
    return False, best if best is not None else [taxonomy.normalize_factor(f) for f in target_confounders]
