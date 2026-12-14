"""Phase 0 kill-switch pilot runner.

dry-run: offline, symbolic-only methods (B1, B5, NoProse/NoAppendix ablations) -> code-logic sanity.
live:    also runs B2/B3/B4 and AttrAudit with LLM Stage-1 extraction (DeepSeek: needs DEEPSEEK_API_KEY + network).
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from pathlib import Path

import typer
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from attr_audit.baselines import (  # noqa: E402
    AblationBenchStyleBaseline, DirectLLMBaseline, OracleFactorRuleBaseline, RAGStructuredBaseline,
    TableDiffBaseline,
)
from attr_audit.core.pipeline import AttrAuditPipeline  # noqa: E402
from attr_audit.core.taxonomy import FactorTaxonomy  # noqa: E402
from attr_audit.data_io import load_instances  # noqa: E402
from attr_audit.evaluation import check_killswitch, evaluate_predictions, write_run  # noqa: E402


class _AttrAuditLive:
    name = "AttrAudit"

    def __init__(self, pipe: AttrAuditPipeline):
        self.pipe = pipe

    def run(self, inst):
        return self.pipe.run(inst.case_id, paper=inst.paper, claim=inst.claim, method_name=self.name)


def main(dataset: Path = typer.Option(REPO_ROOT / "data" / "seed_cases" / "seed_cases.jsonl"),
         mode: str = typer.Option("dry-run", help="dry-run | live"),
         model: str = typer.Option(os.environ.get("ATTR_AUDIT_MODEL", "deepseek-flash")),
         run_name: str = typer.Option("pilot"),
         notes: str = typer.Option("")):
    if mode not in ("dry-run", "live"):
        raise typer.BadParameter("mode must be dry-run or live")
    tax = FactorTaxonomy.from_yaml()
    thresholds = yaml.safe_load((REPO_ROOT / "configs" / "pilot_experiment.yaml").read_text(encoding="utf-8"))
    instances = load_instances(dataset)

    methods = []
    if any(i.paper.tables for i in instances):
        methods.append(TableDiffBaseline(tax))
    else:
        typer.echo("[skip] B1-TableDiff: no structured tables in this dataset (PDF text only).")
    if all(i.gold_factor_matrix is not None for i in instances):
        methods += [
            OracleFactorRuleBaseline(tax),
            OracleFactorRuleBaseline(tax, include_prose_factors=False, name="AttrAudit-NoProse"),
            OracleFactorRuleBaseline(tax, include_appendix=False, name="AttrAudit-NoAppendix"),
        ]
    else:
        typer.echo("[skip] B5/NoProse/NoAppendix: some instances have no gold factor matrix.")
    llm = pipe = None
    if mode == "live":
        from attr_audit.llm.client import CachedOpenAIClient
        llm = CachedOpenAIClient()
        pipe = AttrAuditPipeline(llm, tax, model)
        methods += [DirectLLMBaseline(llm, model, tax), RAGStructuredBaseline(llm, model, taxonomy=tax),
                    AblationBenchStyleBaseline(llm, model, tax), _AttrAuditLive(pipe)]

    verdicts, summaries, errors = {}, {}, {}
    for m in methods:
        vs = []
        for idx, i in enumerate(instances, 1):
            try:
                vs.append(m.run(i))
                print(f"[{m.name}] {idx}/{len(instances)} {i.case_id} gold={i.gold_status[:5]} -> {vs[-1].status[:5]}", flush=True)
            except Exception as e:  # keep going, but record loudly; failed cases are excluded for that method
                errors.setdefault(m.name, {})[i.case_id] = f"{type(e).__name__}: {str(e)[:300]}"
                typer.echo(f"[ERROR] {m.name} {i.case_id}: {type(e).__name__}: {str(e)[:200]}", err=True)
                if "is not set" in str(e):
                    raise
        verdicts[m.name] = vs
        summaries[m.name] = evaluate_predictions(instances, vs, tax)
    ks = check_killswitch(summaries, thresholds, len(instances))
    extra = {"errors": errors, "model": model if mode == "live" else None,
             "llm_usage": llm.usage_summary() if llm else None}
    cfg = {"dataset": str(dataset), "mode": mode, "model": model if mode == "live" else None,
           "thresholds": thresholds, "methods": [m.name for m in methods]}
    run_dir = write_run(run_name, dataset.name, cfg, verdicts, summaries, ks, notes=notes or f"mode={mode}",
                        extra=extra)
    if pipe:
        with (run_dir / "extracted_matrices.jsonl").open("w", encoding="utf-8") as f:
            for cid, mat in pipe.last_extracted.items():
                f.write(json.dumps({"case_id": cid, "matrix": json.loads(mat.model_dump_json())}, ensure_ascii=False) + "\n")

    typer.echo(f"\nrun_dir: {run_dir}\nkill-switch status: {ks['status']} (sanity_dryrun={ks['is_sanity_dryrun']}, n={ks['n_cases']})")
    typer.echo(f"{'method':26s} n  defect_f1  FAR     conf_f1  disc_valid  cost")
    for n, s in summaries.items():
        typer.echo(f"{n:26s} {s['n_cases']:<2} {s['defect_f1']:<9} {str(s['tier2_false_alarm_rate']):<7} {s['confounder_f1']:<8} "
                   f"{str(s['discriminative_validity_rate']):<11} {s['mean_cost_score']}")
    if llm:
        typer.echo(f"llm usage: {extra['llm_usage']}")
    if errors:
        typer.echo(f"errors: { {k: list(v) for k, v in errors.items()} }")
    typer.echo("\nper-case predictions (gold | " + " | ".join(summaries) + "):")
    for inst in instances:
        row = [summaries[n]["per_case"].get(inst.case_id, {}).get("pred", "ERR")[:5] for n in summaries]
        typer.echo(f"  {inst.case_id:36s} {inst.gold_status[:5]} | " + " | ".join(row))


if __name__ == "__main__":
    # never show locals in tracebacks: they could contain the API key
    app = typer.Typer(pretty_exceptions_show_locals=False, add_completion=False)
    app.command()(main)
    app()
