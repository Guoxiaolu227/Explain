from __future__ import annotations

from ..schemas.attribution import FactorConditionMatrix
from ..schemas.paper import ParsedPaper
from ..schemas.verdict import HiddenOracleOutcome


def _fmt(x: float) -> list[str]:
    return list({str(x), f"{x:g}", f"{x:.1f}", f"{x:.2f}"})


class CrossSectionMasker:
    """Tier-3 counterfactual masker: removes table rows AND their prose discussion together."""

    def mask_instance(self, paper: ParsedPaper, matrix: FactorConditionMatrix, mask_run_ids: list[str],
                      mask_prose_quotes: list[str], outcome_effect: str,
                      expected_discriminative_factors: list[str], summary: str = ""
                      ) -> tuple[ParsedPaper, FactorConditionMatrix, HiddenOracleOutcome]:
        mp = paper.model_copy(deep=True)
        mm = matrix.model_copy(deep=True)
        ids = set(mask_run_ids)
        known = {r.run_id for r in mm.runs}
        if ids - known:
            raise ValueError(f"Unknown run ids to mask: {sorted(ids - known)}")
        for t in mp.tables:
            t.rows = [r for r in t.rows if r.row_id not in ids]
        for q in mask_prose_quotes:
            hit = False
            for s in mp.sections:
                if q in s.text:
                    s.text = s.text.replace(q, "").replace("  ", " ").strip()
                    hit = True
            if not hit:
                raise ValueError(f"Quote to redact not found in any section: {q!r}")
        hidden = []
        for r in mm.runs:
            if r.run_id in ids:
                hidden.append(r.model_copy(deep=True))
                r.is_masked = True
        oracle = HiddenOracleOutcome(
            masked_run_ids=sorted(ids), masked_runs=hidden, outcome_effect=outcome_effect,
            expected_discriminative_factors=expected_discriminative_factors, summary=summary)
        self.verify_no_leakage(mp, mm, oracle, mask_prose_quotes)
        return mp, mm, oracle

    def verify_no_leakage(self, paper: ParsedPaper, matrix: FactorConditionMatrix,
                          oracle: HiddenOracleOutcome, redacted_quotes: list[str]) -> None:
        visible_vals = {v for r in matrix.runs if not r.is_masked for v in r.metrics.values()}
        unique = {v for r in oracle.masked_runs for v in r.metrics.values() if v not in visible_vals}
        text = " ".join(s.text for s in paper.sections)
        cells = " ".join(
            " ".join(list(row.cells.values()) + [str(v) for v in row.metrics.values()])
            for t in paper.tables for row in t.rows
        )
        blob = text + " " + cells
        for q in redacted_quotes:
            if q in blob:
                raise ValueError(f"Leak: redacted quote still present: {q!r}")
        for rid in oracle.masked_run_ids:
            for t in paper.tables:
                if any(r.row_id == rid for r in t.rows):
                    raise ValueError(f"Leak: masked row {rid} still in table {t.table_id}")
        import re
        for v in unique:
            for s in _fmt(v):
                if re.search(rf"(?<![\d.]){re.escape(s)}(?![\d])", blob):
                    raise ValueError(f"Leak: unique masked metric value {s} still visible")
