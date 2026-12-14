from __future__ import annotations

from collections import defaultdict
from typing import Any

from ..core.taxonomy import FactorTaxonomy
from ..schemas.verdict import AuditVerdict, BenchmarkInstance
from .equivalence_checker import is_discriminative_proposal


def _prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return round(p, 4), round(r, 4), round(f, 4)


def _defect_block(pairs) -> dict[str, Any]:
    tp = sum(1 for i, v in pairs if i.gold_status == "CONFOUNDED" and v.status == "CONFOUNDED")
    fp = sum(1 for i, v in pairs if i.gold_status != "CONFOUNDED" and v.status == "CONFOUNDED")
    fn = sum(1 for i, v in pairs if i.gold_status == "CONFOUNDED" and v.status != "CONFOUNDED")
    neg = sum(1 for i, _ in pairs if i.gold_status != "CONFOUNDED")
    p, r, f = _prf(tp, fp, fn)
    return {
        "n": len(pairs), "defect_precision": p, "defect_recall": r, "defect_f1": f,
        "false_alarm_rate": round(fp / neg, 4) if neg else None,
        "status_accuracy": round(sum(1 for i, v in pairs if i.gold_status == v.status) / len(pairs), 4) if pairs else None,
    }


def evaluate_predictions(instances: list[BenchmarkInstance], verdicts: list[AuditVerdict],
                         taxonomy: FactorTaxonomy, lenient: bool = False) -> dict[str, Any]:
    vmap = {v.case_id: v for v in verdicts}
    pairs = [(i, vmap[i.case_id]) for i in instances if i.case_id in vmap]
    out: dict[str, Any] = {"n_cases": len(pairs)}
    d = _defect_block(pairs)
    out.update({k: v for k, v in d.items() if k != "n"})
    out["tier2_false_alarm_rate"] = d["false_alarm_rate"]  # FAR over all gold-non-confounded cases

    ctp = cfp = cfn = 0
    valid = n_conf = n_exp = n_conf_gm = 0
    cost_sum, cost_n = 0.0, 0
    oracle_n = oracle_ok = 0
    for inst, v in pairs:
        gold = {taxonomy.normalize_factor(f) for f in inst.gold_confounders}
        pred = {taxonomy.normalize_factor(f) for f in v.confounding_factors} if v.status == "CONFOUNDED" else set()
        top_valid = False
        elim_ok = False
        if v.minimal_experiments and inst.gold_factor_matrix is not None:
            top = v.minimal_experiments[0]
            top_valid, _ = is_discriminative_proposal(top, inst.gold_factor_matrix, list(gold), taxonomy,
                                                       lenient=lenient)
            elim = {taxonomy.normalize_factor(f) for f in top.eliminated_factors}
            exp = {taxonomy.normalize_factor(f) for f in (inst.hidden_oracle.expected_discriminative_factors
                                                         if inst.hidden_oracle else [])}
            elim_ok = exp <= elim
        if inst.gold_status == "CONFOUNDED":
            ctp += len(gold & pred)
            cfp += len(pred - gold)
            cfn += len(gold - pred)
            n_conf += 1
            n_conf_gm += 1 if inst.gold_factor_matrix is not None else 0
            n_exp += len(v.minimal_experiments)
            if v.status == "CONFOUNDED":
                cost_sum += v.estimated_total_cost_score
                cost_n += 1
            if v.status == "CONFOUNDED" and top_valid:
                valid += 1
        if inst.hidden_oracle is not None:
            oracle_n += 1
            if v.status == "CONFOUNDED" and top_valid and elim_ok:
                oracle_ok += 1
    cp, cr, cf = _prf(ctp, cfp, cfn)
    out.update({
        "confounder_precision": cp, "confounder_recall": cr, "confounder_f1": cf,
        "discriminative_validity_rate": round(valid / n_conf_gm, 4) if n_conf_gm else None,
        "mean_experiment_count": round(n_exp / n_conf, 4) if n_conf else None,
        "mean_cost_score": round(cost_sum / cost_n, 4) if cost_n else 0.0,
        "tier3_oracle_alignment_rate": round(oracle_ok / oracle_n, 4) if oracle_n else None,
    })
    by_tier = defaultdict(list)
    for p in pairs:
        by_tier[p[0].tier].append(p)
    out["per_tier"] = {t: _defect_block(ps) for t, ps in sorted(by_tier.items())}
    out["per_case"] = {i.case_id: {"gold": i.gold_status, "pred": v.status,
                                   "pred_confounders": v.confounding_factors} for i, v in pairs}
    return out


def check_killswitch(summary_by_method: dict[str, dict], thresholds: dict, n_cases: int) -> dict[str, Any]:
    min_n = thresholds.get("min_pilot_size", 45)
    is_sanity = n_cases < min_n
    checks: list[str] = []
    status = "SANITY_ONLY" if is_sanity else "GO"
    b1 = summary_by_method.get("B1-TableDiff")
    b2 = summary_by_method.get("B2-DirectLLM")
    flagged = None
    if b1 is not None:
        hit = b1["defect_f1"] > thresholds["table_diff_max_solve_rate"]
        checks.append(f"B1-TableDiff defect_f1={b1['defect_f1']} vs max {thresholds['table_diff_max_solve_rate']} -> {'TRIGGERED' if hit else 'ok'}")
        if hit:
            flagged = "REDESIGN_DATA"
    else:
        checks.append("B1-TableDiff not run")
    if b2 is not None:
        far = b2.get("tier2_false_alarm_rate")
        hit = b2["defect_f1"] > thresholds["direct_llm_max_f1"] and far is not None and far < thresholds["direct_llm_min_tier2_far"]
        checks.append(f"B2-DirectLLM defect_f1={b2['defect_f1']}, FAR={far} vs F1>{thresholds['direct_llm_max_f1']} & FAR<{thresholds['direct_llm_min_tier2_far']} -> {'TRIGGERED' if hit else 'ok'}")
        if hit:
            flagged = "STOP_METHOD_PAPER"
    else:
        checks.append("B2-DirectLLM not run (dry-run mode): gate cannot be evaluated")
    if not is_sanity and flagged:
        status = flagged
    elif not is_sanity and (b1 is None or b2 is None):
        status = "INCOMPLETE"
    return {"is_sanity_dryrun": is_sanity, "n_cases": n_cases, "min_pilot_size": min_n,
            "status": status, "would_trigger": flagged, "checks": checks}
