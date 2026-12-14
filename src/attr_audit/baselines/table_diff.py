from __future__ import annotations

from ..core.taxonomy import FactorTaxonomy
from ..schemas.verdict import AuditVerdict, BenchmarkInstance

LABEL_COLS = {"method", "model", "system", "name", "approach"}


def _norm(v: str) -> str:
    return " ".join(str(v).strip().lower().split())


class TableDiffBaseline:
    """B1: purely tabular row-factor-difference checker. Never reads prose or appendix tables.

    This is the honest 'simple checker' baseline named in idea.txt: it parses explicit
    factor columns of main-text tables and compares the primary ours/baseline rows.
    """

    name = "B1-TableDiff"

    def __init__(self, taxonomy: FactorTaxonomy):
        self.tax = taxonomy

    def _factor_cells(self, row) -> dict[str, str]:
        return {self.tax.normalize_factor(k): _norm(v) for k, v in row.cells.items()
                if k.strip().lower() not in LABEL_COLS}

    def run(self, inst: BenchmarkInstance) -> AuditVerdict:
        claim = inst.claim
        target = self.tax.normalize_factor(claim.target_factor)
        t_val, c_val = _norm(claim.claimed_treatment_value), _norm(claim.baseline_control_value)
        rows = [(t, r) for t in inst.paper.tables if not t.is_appendix for r in t.rows]
        info = {r.row_id: self._factor_cells(r) for _, r in rows}

        def is_treat(r):
            return r.row_id == claim.primary_ours_run_id or info[r.row_id].get(target) == t_val

        def is_ctrl(r):
            return r.row_id == claim.primary_baseline_run_id or info[r.row_id].get(target) == c_val

        base = dict(case_id=inst.case_id, paper_id=inst.paper.paper_id, method_name=self.name)
        treats = [r for _, r in rows if is_treat(r)]
        ctrls = [r for _, r in rows if is_ctrl(r)]
        if not treats or not ctrls:
            return AuditVerdict(**base, status="SUFFICIENT", raw_reasoning="Primary rows not found in main tables.")

        def diff(a, b):
            ia, ib = info[a.row_id], info[b.row_id]
            return sorted(k for k in (set(ia) | set(ib)) - {target} if ia.get(k) != ib.get(k))

        pairs = [(t, c) for t in treats for c in ctrls if t.row_id != c.row_id and not diff(t, c)]
        if pairs:
            return AuditVerdict(**base, status="SUFFICIENT",
                                supporting_contrast_pairs=[(t.row_id, c.row_id) for t, c in pairs],
                                raw_reasoning="Main-table rows already differ only in the target column.")
        ours = next((r for r in treats if r.row_id == claim.primary_ours_run_id), treats[0])
        basr = next((r for r in ctrls if r.row_id == claim.primary_baseline_run_id), ctrls[0])
        d = diff(ours, basr)
        return AuditVerdict(**base, status="CONFOUNDED", confounding_factors=d,
                            raw_reasoning=f"Main-table rows {ours.row_id} vs {basr.row_id} differ in {d}.")
