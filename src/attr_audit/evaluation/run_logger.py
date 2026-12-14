from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
REGISTRY_HEADER = ["timestamp", "run_id", "dataset_name", "is_sanity_dryrun", "method_name", "n_cases",
                   "defect_f1", "tier2_far", "confounder_f1", "discriminative_validity",
                   "mean_cost_score", "killswitch_status", "notes"]


def write_run(run_name: str, dataset_name: str, config: dict[str, Any],
              verdicts_by_method: dict[str, list], summaries: dict[str, dict], killswitch: dict[str, Any],
              runs_root: Path | None = None, registry_path: Path | None = None, notes: str = "",
              extra: dict[str, Any] | None = None) -> Path:
    runs_root = runs_root or REPO_ROOT / "runs"
    registry_path = registry_path or REPO_ROOT / "worklogs" / "experiment_registry.csv"
    now = datetime.now()
    run_id = f"{now:%Y%m%d_%H%M%S}_{run_name}"
    run_dir = runs_root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "config_snapshot.yaml").write_text(
        yaml.safe_dump(config, allow_unicode=True, sort_keys=False), encoding="utf-8")
    with (run_dir / "predictions.jsonl").open("w", encoding="utf-8") as f:
        for m, vs in verdicts_by_method.items():
            for v in vs:
                f.write(json.dumps({"method": m, "verdict": json.loads(v.model_dump_json())}, ensure_ascii=False) + "\n")
    (run_dir / "metrics_summary.json").write_text(
        json.dumps({"summaries": summaries, "killswitch": killswitch, "extra": extra or {}},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"# Kill-switch report: {run_id}", "",
             f"- dataset: `{dataset_name}`", f"- n_cases: {killswitch['n_cases']}",
             f"- is_sanity_dryrun: **{killswitch['is_sanity_dryrun']}**", f"- status: **{killswitch['status']}**", ""]
    if killswitch["is_sanity_dryrun"]:
        lines += ["> n_cases < min_pilot_size: this run is a code-logic sanity check, NOT a Phase 0 Go/No-Go result.", ""]
    lines += ["## Checks", *[f"- {c}" for c in killswitch["checks"]], "", "## Per-method summary", "",
              "| method | defect_f1 | FAR | confounder_f1 | disc_validity | mean_cost |", "|---|---|---|---|---|---|"]
    for m, s in summaries.items():
        lines.append(f"| {m} | {s['defect_f1']} | {s['tier2_false_alarm_rate']} | {s['confounder_f1']} | "
                     f"{s['discriminative_validity_rate']} | {s['mean_cost_score']} |")
    (run_dir / "killswitch_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    new_file = not registry_path.exists() or registry_path.stat().st_size == 0
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    with registry_path.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(REGISTRY_HEADER)
        for m, s in summaries.items():
            w.writerow([now.isoformat(timespec="seconds"), run_id, dataset_name, killswitch["is_sanity_dryrun"], m,
                        s["n_cases"], s["defect_f1"], s["tier2_false_alarm_rate"], s["confounder_f1"],
                        s["discriminative_validity_rate"], s["mean_cost_score"], killswitch["status"], notes])
    return run_dir
