from __future__ import annotations

from pathlib import Path

from .schemas.verdict import BenchmarkInstance


def load_instances(path: str | Path) -> list[BenchmarkInstance]:
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(BenchmarkInstance.model_validate_json(line))
    return out


def save_instances(path: str | Path, instances: list[BenchmarkInstance]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        for i in instances:
            f.write(i.model_dump_json() + "\n")
