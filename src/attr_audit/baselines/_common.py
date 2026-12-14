from __future__ import annotations

from ..core.cost_model import ABSENT, estimate_experiment_cost
from ..core.taxonomy import FactorTaxonomy
from ..schemas.verdict import AuditVerdict, BenchmarkInstance


def finalize_llm_verdict(v: AuditVerdict, inst: BenchmarkInstance, name: str, tax: FactorTaxonomy) -> AuditVerdict:
    """Fill ids, normalize factor names, and score cost with the SAME deterministic cost model as AttrAudit.

    The cost depends only on the resulting experiment (base run factors + interventions + resulting_factors) and
    the visible runs of the gold matrix (if the instance has one; otherwise no checkpoint-reuse can be detected)."""
    v = v.model_copy(deep=True)
    v.case_id, v.paper_id, v.method_name = inst.case_id, inst.paper.paper_id, name
    v.confounding_factors = [tax.normalize_factor(f) for f in v.confounding_factors]
    if v.status != "CONFOUNDED":
        v.minimal_experiments = []
        v.confounding_factors = []
        return v
    runs = [r for r in (inst.gold_factor_matrix.runs if inst.gold_factor_matrix else []) if not r.is_masked]
    for p in v.minimal_experiments:
        p.eliminated_factors = [tax.normalize_factor(f) for f in p.eliminated_factors]
        base = next((r for r in runs if r.run_id == p.base_run_id), None)
        res = {n: fv.value for n, fv in base.factors.items()} if base else {}
        res.update(p.interventions or {})
        res.update(p.resulting_factors or {})
        if p.target_factor_value:
            res[inst.claim.target_factor] = p.target_factor_value
        p.cost_score, p.cost_level = estimate_experiment_cost(res, runs, tax)
    if v.minimal_experiments:
        v.estimated_total_cost_score = v.minimal_experiments[0].cost_score
    return v
