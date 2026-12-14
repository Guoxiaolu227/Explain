from __future__ import annotations

import re

from ..core.discriminative_planner import ABSENT
from ..core.identifiability_solver import norm_value
from ..core.taxonomy import FactorTaxonomy
from ..schemas.attribution import FactorConditionMatrix
from ..schemas.verdict import ControlProposal


_NUMS = re.compile(r"\d+(?:\.\d+)?")


def _veq(a: str | None, b: str | None, lenient: bool) -> bool:
    if a == b:
        return True
    if not lenient or a is None or b is None:
        return False
    na, nb = _NUMS.findall(a), _NUMS.findall(b)
    return bool(na) and na == nb  # e.g. 'best-of-10' ~ '10' ~ '10 candidates'


def is_discriminative_proposal(proposal: ControlProposal, matrix: FactorConditionMatrix,
                               target_confounders: list[str], taxonomy: FactorTaxonomy,
                               lenient: bool = False) -> tuple[bool, list[str]]:
    """A proposal is valid iff the hypothetical new run forms a controlled contrast (differs from some
    existing unmasked run ONLY in the target factor, with the two target values being treatment/control).
    This accepts any equivalent design (upgrade baseline OR downgrade ours).

    If the proposal names an existing `base_run_id`, its factors are the starting point and
    `interventions` / `resulting_factors` are overlaid on top (fair to proposals that give only deltas)."""
    claim = matrix.claim
    target = taxonomy.normalize_factor(claim.target_factor)
    t_val = taxonomy.canonical_value(target, claim.claimed_treatment_value)
    c_val = taxonomy.canonical_value(target, claim.baseline_control_value)

    new: dict[str, str] = {}
    base = next((r for r in matrix.runs if r.run_id == proposal.base_run_id and not r.is_masked), None)
    if base is not None:
        new = {taxonomy.normalize_factor(n): taxonomy.canonical_value(n, fv.value) for n, fv in base.factors.items()}
    for src in (proposal.interventions, proposal.resulting_factors):
        for k, v in src.items():
            nk = taxonomy.normalize_factor(k)
            if v == ABSENT:
                new.pop(nk, None)
            else:
                new[nk] = taxonomy.canonical_value(nk, v)
    new_t = (taxonomy.canonical_value(target, proposal.target_factor_value)
             if proposal.target_factor_value else new.get(target))
    if proposal.resulting_factors.get(claim.target_factor) or proposal.resulting_factors.get(target):
        new_t = new.get(target)
    if new_t is None:
        new_t = new.get(target)
    new[target] = new_t
    universe = {taxonomy.normalize_factor(n) for r in matrix.runs for n in r.factors} | {target}
    if lenient:  # post-hoc evaluator relaxation: ignore factors the gold annotation does not cover
        new = {k: v for k, v in new.items() if k in universe}

    # Factors that differ between the primary ours/baseline runs but are NOT gold confounders were already
    # resolved by auxiliary evidence in the paper (e.g. a baseline-only run); a new run may still differ in them.
    gold = {taxonomy.normalize_factor(f) for f in target_confounders}
    resolved: set[str] = set()
    if gold:
        po = next((r for r in matrix.runs if r.run_id == claim.primary_ours_run_id), None)
        pb = next((r for r in matrix.runs if r.run_id == claim.primary_baseline_run_id), None)
        if po is not None and pb is not None:
            ov = {taxonomy.normalize_factor(n): taxonomy.canonical_value(n, fv.value) for n, fv in po.factors.items()}
            bv = {taxonomy.normalize_factor(n): taxonomy.canonical_value(n, fv.value) for n, fv in pb.factors.items()}
            resolved = {k for k in (set(ov) | set(bv)) - {target} if ov.get(k) != bv.get(k)} - gold

    best: list[str] | None = None
    for r in matrix.runs:
        if r.is_masked:
            continue
        rv = {taxonomy.normalize_factor(n): taxonomy.canonical_value(n, fv.value) for n, fv in r.factors.items()}
        if {new_t, rv.get(target)} != {t_val, c_val}:
            continue
        diff = sorted(k for k in (set(new) | set(rv)) - {target} if not _veq(new.get(k), rv.get(k), lenient))
        if not [d for d in diff if d not in resolved]:
            return True, []
        if best is None or len(diff) < len(best):
            best = diff
    return False, best if best is not None else [taxonomy.normalize_factor(f) for f in target_confounders]
