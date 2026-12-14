from __future__ import annotations

from ..schemas.attribution import ExperimentRun
from .taxonomy import FactorTaxonomy, parse_numeric

ABSENT = "<none>"
INFERENCE_CATS = {"inference_protocol", "eval_metric"}
TRAINING_CATS = {"method_component", "hyperparam", "train_budget", "data_scale", "model_scale", "other"}
SCALE_CATS = {"data_scale", "model_scale", "train_budget"}


def _canon(res: dict[str, str], tax: FactorTaxonomy) -> dict[str, str]:
    return {tax.normalize_factor(k): tax.canonical_value(k, v) for k, v in res.items() if v != ABSENT}


def estimate_experiment_cost(resulting_factors: dict[str, str], existing_runs: list[ExperimentRun],
                             tax: FactorTaxonomy) -> tuple[float, int]:
    """Cost of running ONE new experiment described by its full factor assignment.

    Depends only on (resulting_factors, existing visible runs, taxonomy) -- never on how the proposal was
    phrased (base run / interventions), so equivalent designs get identical cost.
    - If an existing run already has the same training-side factors, an existing checkpoint can be reused and only
      inference/eval factors change -> level 1, cost = number of changed inference factors (>=1).
    - Otherwise retraining: 3.0 base; each scale factor (data/model/budget) costs low if below the largest value already
      used in the paper, high if at/above it (data/model: 2.0 vs 8.0, budget: 1.0 vs 3.0).
    """
    res = _canon(resulting_factors, tax)
    runs = [r for r in existing_runs if not r.is_masked]
    for r in runs:
        rv = _canon({n: fv.value for n, fv in r.factors.items()}, tax)
        keys = set(rv) | set(res)
        train_keys = [k for k in keys if tax.get_category(k) in TRAINING_CATS]
        if all(rv.get(k) == res.get(k) for k in train_keys):
            n_changed = sum(1 for k in keys if tax.get_category(k) in INFERENCE_CATS and rv.get(k) != res.get(k))
            return round(max(1.0, float(n_changed)), 4), 1
    cost, level = 3.0, 2
    for f, val in res.items():
        cat = tax.get_category(f)
        if cat not in SCALE_CATS:
            continue
        x = parse_numeric(val)
        if x is None:
            continue
        observed = []
        for r in runs:
            for n, fv in r.factors.items():
                if tax.normalize_factor(n) == f:
                    y = parse_numeric(tax.canonical_value(n, fv.value))
                    if y is not None:
                        observed.append(y)
        low = bool(observed) and x < max(observed)
        if cat == "train_budget":
            cost += 1.0 if low else 3.0
        else:
            cost += 2.0 if low else 8.0
            if not low:
                level = 3
    return round(cost, 4), level
