"""Build Tier-3 masked instances from fully-annotated instances using a JSON spec.

spec: {"<case_id>": {"new_case_id": str, "mask_run_ids": [...], "mask_prose_quotes": [...],
                      "outcome_effect": "QUALIFIES_CLAIM", "expected_discriminative_factors": [...],
                      "gold_confounders": [...], "summary": str}}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import typer

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from attr_audit.data_io import load_instances, save_instances  # noqa: E402
from attr_audit.ingestion.masker import CrossSectionMasker  # noqa: E402


def main(instances: Path = typer.Option(..., help="JSONL of full instances"),
         spec: Path = typer.Option(..., help="JSON spec of masks"),
         out: Path = typer.Option(REPO_ROOT / "data" / "benchmark" / "tier3_masked_oracle.jsonl")):
    specs = json.loads(spec.read_text(encoding="utf-8"))
    built = []
    for inst in load_instances(instances):
        s = specs.get(inst.case_id)
        if not s:
            continue
        mp, mm, oracle = CrossSectionMasker().mask_instance(
            inst.paper, inst.gold_factor_matrix, s["mask_run_ids"], s.get("mask_prose_quotes", []),
            s["outcome_effect"], s["expected_discriminative_factors"], s.get("summary", ""))
        built.append(inst.model_copy(update={
            "case_id": s["new_case_id"], "tier": "tier3_masked_oracle", "paper": mp,
            "gold_factor_matrix": mm, "hidden_oracle": oracle, "gold_status": "CONFOUNDED",
            "gold_confounders": s.get("gold_confounders", s["expected_discriminative_factors"])}))
    save_instances(out, built)
    typer.echo(f"wrote {len(built)} masked instances -> {out}")


if __name__ == "__main__":
    typer.run(main)
