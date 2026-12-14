"""Offline re-score of a finished run's predictions.jsonl (no API calls): strict vs lenient proposal matching.

lenient = post-hoc evaluator relaxation (added after seeing the first live results): ignore factors that the gold
annotation does not cover, and match values by their numeric tokens ('best-of-10' ~ '10'). Strict numbers remain the
primary, as-run results; both are reported.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import typer

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from attr_audit.core.taxonomy import FactorTaxonomy  # noqa: E402
from attr_audit.data_io import load_instances  # noqa: E402
from attr_audit.evaluation import evaluate_predictions  # noqa: E402
from attr_audit.schemas import AuditVerdict  # noqa: E402

COLS = ["defect_f1", "tier2_false_alarm_rate", "confounder_f1", "discriminative_validity_rate", "mean_cost_score"]


def main(run_dir: Path = typer.Option(...), dataset: Path = typer.Option(...)):
    tax = FactorTaxonomy.from_yaml()
    insts = load_instances(dataset)
    by_m = defaultdict(list)
    for line in (run_dir / "predictions.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        by_m[r["method"]].append(AuditVerdict.model_validate(r["verdict"]))
    out = {"strict": {}, "lenient": {}}
    for m, vs in by_m.items():
        out["strict"][m] = evaluate_predictions(insts, vs, tax, lenient=False)
        out["lenient"][m] = evaluate_predictions(insts, vs, tax, lenient=True)
    (run_dir / "metrics_rescored.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["| method | defect_f1 | FAR | conf_f1 | disc_valid (strict) | disc_valid (lenient) | cost (lenient) |", "|---|---|---|---|---|---|---|"]
    for m in by_m:
        s, l = out["strict"][m], out["lenient"][m]
        lines.append(f"| {m} | {s['defect_f1']} | {s['tier2_false_alarm_rate']} | {s['confounder_f1']} | "
                     f"{s['discriminative_validity_rate']} | {l['discriminative_validity_rate']} | {l['mean_cost_score']} |")
    (run_dir / "table_rescored.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    typer.echo("\n".join(lines))


if __name__ == "__main__":
    app = typer.Typer(pretty_exceptions_show_locals=False, add_completion=False)
    app.command()(main)
    app()
