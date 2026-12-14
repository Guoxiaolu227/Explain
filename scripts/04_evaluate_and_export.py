"""Print/export metrics of a finished run as Markdown + LaTeX."""
from __future__ import annotations

import json
from pathlib import Path

import typer

COLS = [("defect_f1", "Defect F1"), ("tier2_false_alarm_rate", "FAR"), ("confounder_f1", "Conf. F1"),
        ("discriminative_validity_rate", "Disc. valid."), ("mean_cost_score", "Mean cost")]


def main(run_dir: Path = typer.Option(..., help="runs/<id> directory")):
    data = json.loads((run_dir / "metrics_summary.json").read_text(encoding="utf-8"))
    summ = data["summaries"]
    md = ["| Method | " + " | ".join(h for _, h in COLS) + " |", "|---|" + "---|" * len(COLS)]
    tex = ["\\begin{tabular}{l" + "r" * len(COLS) + "}", "\\toprule",
           "Method & " + " & ".join(h for _, h in COLS) + " \\\\", "\\midrule"]
    for m, s in summ.items():
        vals = [str(s.get(k)) for k, _ in COLS]
        md.append(f"| {m} | " + " | ".join(vals) + " |")
        tex.append(m.replace("_", "\\_") + " & " + " & ".join(vals) + " \\\\")
    tex += ["\\bottomrule", "\\end{tabular}"]
    (run_dir / "table.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (run_dir / "table.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")
    typer.echo("\n".join(md))
    typer.echo("\n" + "\n".join(tex))
    typer.echo(f"\nkill-switch: {data['killswitch']['status']} (sanity_dryrun={data['killswitch']['is_sanity_dryrun']})")


if __name__ == "__main__":
    typer.run(main)
