from __future__ import annotations

from ..core.discriminative_planner import ABSENT  # noqa: F401
from ..core.taxonomy import FactorTaxonomy
from ..schemas.verdict import AuditVerdict, BenchmarkInstance


def finalize_llm_verdict(v: AuditVerdict, inst: BenchmarkInstance, name: str, tax: FactorTaxonomy) -> AuditVerdict:
    """Fill ids, normalize factor names, and score cost on the same taxonomy scale as AttrAudit."""
    v = v.model_copy(deep=True)
    v.case_id, v.paper_id, v.method_name = inst.case_id, inst.paper.paper_id, name
    v.confounding_factors = [tax.normalize_factor(f) for f in v.confounding_factors]
    if v.status != "CONFOUNDED":
        v.minimal_experiments = []
        v.confounding_factors = []
        return v
    for p in v.minimal_experiments:
        p.eliminated_factors = [tax.normalize_factor(f) for f in p.eliminated_factors]
        facs = [tax.normalize_factor(f) for f in (p.interventions or {}).keys()] or p.eliminated_factors
        if p.cost_score <= 0 and facs:
            p.cost_score = round(sum(tax.get_cost_weight(f) for f in facs), 4)
            p.cost_level = max(tax.get_cost_level(f) for f in facs)
    if v.minimal_experiments and v.estimated_total_cost_score <= 0:
        v.estimated_total_cost_score = v.minimal_experiments[0].cost_score
    return v
