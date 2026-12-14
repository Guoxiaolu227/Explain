from __future__ import annotations

import re
from itertools import product

from ..schemas.attribution import ExperimentRun, FactorConditionMatrix
from ..schemas.paper import EvidenceSpan
from ..schemas.verdict import AuditVerdict, CompetingHypothesis
from .discriminative_planner import DiscriminativePlanner
from .taxonomy import FactorTaxonomy


def norm_value(v: str) -> str:
    return re.sub(r"\s+", " ", str(v).strip().lower())


class IdentifiabilitySolver:
    """Deterministic attribution-identifiability auditor (Stage 2).

    Given a factor-condition matrix, decides whether the full set of runs
    contains a controlled contrast (identical on all factors except the target)
    that supports the author's attribution.
    """

    def __init__(self, taxonomy: FactorTaxonomy):
        self.tax = taxonomy
        self.planner = DiscriminativePlanner(taxonomy)

    # ---- helpers -------------------------------------------------------
    def _view(self, run: ExperimentRun, include_prose: bool) -> dict[str, str]:
        out: dict[str, str] = {}
        for name, fv in run.factors.items():
            if include_prose or fv.is_table_explicit:
                out[self.tax.normalize_factor(name)] = self.tax.canonical_value(name, fv.value)
        return out

    def _diff(self, a: dict[str, str], b: dict[str, str], target: str) -> list[str]:
        keys = (set(a) | set(b)) - {target}
        return sorted(k for k in keys if a.get(k) != b.get(k))

    def _signed_effect(self, treat: ExperimentRun, ctrl: ExperimentRun, metric: str, hib: bool) -> float | None:
        if metric not in treat.metrics or metric not in ctrl.metrics:
            return None
        d = treat.metrics[metric] - ctrl.metrics[metric]
        return d if hib else -d

    # ---- main entry ----------------------------------------------------
    def audit(
        self,
        matrix: FactorConditionMatrix,
        case_id: str,
        method_name: str = "AttrAudit",
        include_appendix: bool = True,
        include_prose_factors: bool = True,
    ) -> AuditVerdict:
        claim = matrix.claim
        target = self.tax.normalize_factor(claim.target_factor)
        t_val = self.tax.canonical_value(target, claim.claimed_treatment_value)
        c_val = self.tax.canonical_value(target, claim.baseline_control_value)

        active = [r for r in matrix.runs if not r.is_masked and (include_appendix or not r.is_appendix)]
        views = {r.run_id: self._view(r, include_prose_factors) for r in active}
        by_id = {r.run_id: r for r in active}
        treats = [r for r in active if views[r.run_id].get(target) == t_val]
        ctrls = [r for r in active if views[r.run_id].get(target) == c_val]

        # Controlled contrast search
        pairs: list[tuple[ExperimentRun, ExperimentRun]] = []
        for rt, rc in product(treats, ctrls):
            if not self._diff(views[rt.run_id], views[rc.run_id], target):
                pairs.append((rt, rc))
        pairs.sort(key=lambda p: (p[0].run_id, p[1].run_id))

        def pair_spans(prs):
            spans: list[EvidenceSpan] = []
            for rt, rc in prs:
                for r in (rt, rc):
                    for fv in r.factors.values():
                        if fv.source_span not in spans and self.tax.normalize_factor(fv.factor_name) == target:
                            spans.append(fv.source_span)
            return spans

        base = dict(case_id=case_id, paper_id=matrix.paper_id, method_name=method_name)

        if pairs:
            notes: list[str] = []
            effects = []
            for rt, rc in pairs:
                e = self._signed_effect(rt, rc, claim.metric_name, claim.higher_is_better)
                if e is not None:
                    effects.append((rt.run_id, rc.run_id, e))
            has_pos = any(e > 0 for _, _, e in effects)
            has_neg = any(e < 0 for _, _, e in effects)
            supporting = [(rt.run_id, rc.run_id) for rt, rc in pairs]
            if has_pos and has_neg:
                msg = "Effect direction of target factor reverses across controlled contrasts: " + "; ".join(
                    f"{a} vs {b}: {e:+.3g}" for a, b, e in effects
                )
                notes.append(msg)
                if claim.author_discusses_interaction:
                    return AuditVerdict(
                        **base, status="INTERACTION_QUALIFIED", supporting_contrast_pairs=supporting,
                        interaction_notes=notes, evidence_spans=pair_spans(pairs),
                        raw_reasoning="Controlled contrasts exist, effect reverses, author already discusses it.",
                    )
                notes.append("Author does not discuss the reversal (unacknowledged interaction).")
            return AuditVerdict(
                **base, status="SUFFICIENT", supporting_contrast_pairs=supporting,
                interaction_notes=notes, evidence_spans=pair_spans(pairs),
                raw_reasoning="A controlled contrast pair differing only in the target factor exists.",
            )

        # ---- CONFOUNDED branch ----
        r_ours = by_id.get(claim.primary_ours_run_id)
        r_base = by_id.get(claim.primary_baseline_run_id)
        if r_ours is None or r_base is None or r_ours not in treats or r_base not in ctrls:
            best = None
            for rt, rc in product(treats, ctrls):
                d = self._diff(views[rt.run_id], views[rc.run_id], target)
                key = (len(d), rt.run_id, rc.run_id)
                if best is None or key < best[0]:
                    best = (key, rt, rc)
            if best is None:
                return AuditVerdict(
                    **base, status="CONFOUNDED",
                    raw_reasoning="No visible treatment/control run pair; cannot construct contrast.",
                )
            _, r_ours, r_base = best

        raw_conf = self._diff(views[r_ours.run_id], views[r_base.run_id], target)

        # Partial elimination with auxiliary runs (differ ONLY on f, same target value)
        unresolved: list[str] = []
        ruled_out: list[tuple[str, tuple[str, str]]] = []
        for f in raw_conf:
            aux_found = None
            for r1, r2 in product(active, active):
                if r1.run_id == r2.run_id:
                    continue
                v1, v2 = views[r1.run_id], views[r2.run_id]
                if v1.get(target) != v2.get(target):
                    continue
                if v1.get(f) != views[r_base.run_id].get(f) or v2.get(f) != views[r_ours.run_id].get(f):
                    continue
                if self._diff(v1, v2, target) == [f]:
                    eff = self._signed_effect(r2, r1, claim.metric_name, claim.higher_is_better)
                    if eff is not None:
                        aux_found = (r1.run_id, r2.run_id, eff)
                        break
            if aux_found and aux_found[2] <= 0:
                ruled_out.append((f, (aux_found[0], aux_found[1])))
            else:
                unresolved.append(f)

        if not unresolved:
            return AuditVerdict(
                **base, status="SUFFICIENT",
                supporting_contrast_pairs=[p for _, p in ruled_out],
                interaction_notes=[f"Confounder '{f}' ruled out by auxiliary runs {p}." for f, p in ruled_out],
                raw_reasoning="No direct controlled pair, but all differing factors are ruled out by auxiliary runs.",
            )

        hyps: list[CompetingHypothesis] = []
        for i, f in enumerate(unresolved, 1):
            spans: list[EvidenceSpan] = []
            for r in (r_ours, r_base):
                for name, fv in r.factors.items():
                    if self.tax.normalize_factor(name) == f and fv.source_span not in spans:
                        spans.append(fv.source_span)
            hyps.append(CompetingHypothesis(
                hypothesis_id=f"H{i}", factor_name=f, category=self.tax.get_category(f),
                explanation=(
                    f"Gain may be due to '{f}' ({views[r_base.run_id].get(f, '<unspecified>')} -> "
                    f"{views[r_ours.run_id].get(f, '<unspecified>')}) rather than '{target}'."
                ),
                evidence_spans=spans,
            ))
        proposals = self.planner.plan(matrix, r_ours, r_base, unresolved)
        return AuditVerdict(
            **base, status="CONFOUNDED", confounding_factors=unresolved,
            competing_hypotheses=hyps, minimal_experiments=proposals,
            estimated_total_cost_score=proposals[0].cost_score if proposals else 0.0,
            evidence_spans=[s for h in hyps for s in h.evidence_spans],
            raw_reasoning=f"No controlled contrast; {r_ours.run_id} vs {r_base.run_id} co-vary in {unresolved}.",
        )
