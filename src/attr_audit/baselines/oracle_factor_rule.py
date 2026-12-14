from __future__ import annotations

from ..core.identifiability_solver import IdentifiabilitySolver
from ..core.taxonomy import FactorTaxonomy
from ..schemas.verdict import AuditVerdict, BenchmarkInstance


class OracleFactorRuleBaseline:
    """B5: symbolic audit on the gold factor matrix (upper bound; isolates extraction error)."""

    name = "B5-OracleFactors-Rule"

    def __init__(self, taxonomy: FactorTaxonomy, include_appendix: bool = True,
                 include_prose_factors: bool = True, name: str | None = None):
        self.solver = IdentifiabilitySolver(taxonomy)
        self.include_appendix, self.include_prose = include_appendix, include_prose_factors
        if name:
            self.name = name

    def run(self, inst: BenchmarkInstance) -> AuditVerdict:
        if inst.gold_factor_matrix is None:
            raise ValueError(f"{inst.case_id}: gold_factor_matrix required for oracle baseline")
        return self.solver.audit(inst.gold_factor_matrix, inst.case_id, method_name=self.name,
                                 include_appendix=self.include_appendix,
                                 include_prose_factors=self.include_prose)
