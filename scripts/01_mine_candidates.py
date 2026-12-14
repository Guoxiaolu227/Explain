"""Mine Tier-1/Tier-2 candidates from local ReGround / ReviewerAblationBench data (data/raw/, git-ignored)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import typer

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from attr_audit.ingestion import ablationbench_loader, reground_loader  # noqa: E402


def main(reground: Optional[Path] = typer.Option(None, help="Path to reground.json"),
         ablation: Optional[Path] = typer.Option(None, help="Local JSON/JSONL of reviewer-ablation-bench"),
         out: Path = typer.Option(REPO_ROOT / "data" / "processed" / "candidates.json")):
    result: dict = {}
    if reground:
        r = reground_loader.mine_candidates(reground)
        typer.echo(f"ReGround: {r['n_papers']} papers; per-pattern paper hits: {r['papers_by_pattern']}")
        typer.echo(f"tier1 candidates: {len(r['tier1_candidates'])}, tier2 candidates: {len(r['tier2_candidates'])}")
        result["reground"] = r
    if ablation:
        recs = ablationbench_loader.filter_confounding(ablationbench_loader.load_records(ablation))
        typer.echo(f"ReviewerAblationBench confounding-like records: {len(recs)}")
        result["ablationbench"] = recs
    if not result:
        typer.echo("Nothing to do: pass --reground and/or --ablation (download data to data/raw/ first).")
        raise typer.Exit(1)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    typer.echo(f"wrote {out} (candidates only: human review required before entering any tier)")


if __name__ == "__main__":
    typer.run(main)
