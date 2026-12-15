"""Verification A: BLIND full-paper attribution audit. The model gets ONLY the paper text (references dropped, appendix
kept): no claim, no target factor, no metric, no table hint. It must find (at most 3) substantive attribution flaws itself.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Literal

import typer
from pydantic import BaseModel, Field, field_validator

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from attr_audit.core.taxonomy import FactorTaxonomy  # noqa: E402
from attr_audit.data_io import load_instances  # noqa: E402
from attr_audit.llm.client import CachedOpenAIClient  # noqa: E402
from attr_audit.llm.render import render_paper  # noqa: E402


class BlindFinding(BaseModel):
    rank: int = 1
    severity: Literal["critical", "major", "minor"] = "major"
    affected_claim: str = ""
    compared_methods: str = ""
    table_or_section: str = ""
    confounding_factors: list[str] = Field(default_factory=list)
    why_not_already_controlled: str = ""
    minimal_control_experiment: str = ""

    @field_validator("severity", mode="before")
    @classmethod
    def _sev(cls, v):
        v = str(v).strip().lower()
        return v if v in ("critical", "major", "minor") else "major"

    @field_validator("rank", mode="before")
    @classmethod
    def _rank(cls, v):
        try:
            return int(v)
        except (TypeError, ValueError):
            return 1

    @field_validator("confounding_factors", mode="before")
    @classmethod
    def _cf(cls, v):
        return [str(x) for x in (v or [])]

    @field_validator("affected_claim", "compared_methods", "table_or_section", "why_not_already_controlled",
                     "minimal_control_experiment", mode="before")
    @classmethod
    def _s(cls, v):
        return "" if v is None else str(v)


class BlindAuditOutput(BaseModel):
    paper_id: str = ""
    has_major_attribution_flaw: bool = False
    findings: list[BlindFinding] = Field(default_factory=list)
    overall_summary: str = ""


PROMPT = """You are an expert ML peer reviewer auditing ONE manuscript (main text and appendix; references removed) for
substantive EXPERIMENTAL ATTRIBUTION FLAWS: places where the paper attributes an empirical improvement to a proposed
component/method/idea, but the compared systems also differ in other important factors (training data or its size,
pretrained initialization, parameter count, training compute/tokens/epochs, number of samples or selection budget
such as best-of-N, privileged information or data access, evaluation protocol, ...), AND no controlled comparison anywhere
in the main text or the appendix isolates the attributed factor.

Paper:
{paper_text}

Rules:
- You are NOT told which claims matter. Find them yourself.
- Report at most 3 findings, ranked by severity (rank 1 = most severe). Quote the table/section.
- A finding is only valid if the confound is concrete (you can name the compared systems and the co-varying factor) and
  no controlled comparison in the paper (including appendix ablations, same-budget re-runs) already resolves it.
- If the paper's core empirical claims are adequately supported by controlled comparisons, or the paper transparently
  discusses the setting dependence, return has_major_attribution_flaw=false and findings=[].
- Do NOT output generic review boilerplate (more datasets, more seeds, more hyperparameter tuning, more baselines) unless
  it is a concrete asymmetric confound.
Canonical factor names (use when applicable):
{taxonomy_guide}

Return ONE JSON object: {{"paper_id": "", "has_major_attribution_flaw": bool,
"findings": [{{"rank": 1, "severity": "critical|major|minor", "affected_claim": str, "compared_methods": str,
"table_or_section": str, "confounding_factors": [str], "why_not_already_controlled": str,
"minimal_control_experiment": str}}], "overall_summary": str}}."""


def main(model: str = typer.Option("deepseek-flash"),
         dataset: Path = typer.Option(REPO_ROOT / "data" / "processed" / "real_pilot.jsonl")):
    tax = FactorTaxonomy.from_yaml()
    seen = {}
    for i in load_instances(dataset):
        seen.setdefault(i.paper.paper_id, i.paper)
    llm = CachedOpenAIClient()
    run_dir = REPO_ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_blind_audit_real12"
    run_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    t0 = time.time()
    for n, (pid, paper) in enumerate(seen.items(), 1):
        prompt = PROMPT.format(paper_text=render_paper(paper), taxonomy_guide=tax.guide())
        try:
            out, meta = llm.complete_json(prompt, "You are a rigorous ML peer reviewer. Output JSON only.", model,
                                          BlindAuditOutput)
            out.paper_id = pid
            rows.append(out)
            print(f"[{n}/{len(seen)}] {pid:18s} flaw={out.has_major_attribution_flaw} n_findings={len(out.findings)}", flush=True)
        except Exception as e:
            print(f"[{n}/{len(seen)}] {pid} ERROR {type(e).__name__}: {str(e)[:200]}", flush=True)
    with (run_dir / "blind_predictions.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(r.model_dump_json() + "\n")
    lines = [f"# Blind audit ({model}), {len(rows)}/{len(seen)} papers", ""]
    for r in rows:
        lines.append(f"## {r.paper_id}: flaw={r.has_major_attribution_flaw}")
        for fd in r.findings:
            lines.append(f"- #{fd.rank} [{fd.severity}] {fd.table_or_section} | {fd.compared_methods} | "
                         f"{fd.confounding_factors} :: {fd.affected_claim}")
        lines.append("")
    (run_dir / "blind_report.md").write_text("\n".join(lines), encoding="utf-8")
    usage = llm.usage_summary()
    usage["wall_s"] = round(time.time() - t0, 1)
    (run_dir / "usage.json").write_text(json.dumps(usage, indent=2), encoding="utf-8")
    print("run_dir:", run_dir)
    print("usage:", usage)


if __name__ == "__main__":
    app = typer.Typer(pretty_exceptions_show_locals=False, add_completion=False)
    app.command()(main)
    app()
