from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from ..schemas.paper import ParsedPaper

PROMPT_DIR = Path(__file__).parent / "prompts"
_env = Environment(loader=FileSystemLoader(str(PROMPT_DIR)), undefined=StrictUndefined,
                   trim_blocks=True, lstrip_blocks=True)


def render_prompt(name: str, **kwargs) -> str:
    return _env.get_template(name).render(**kwargs)


def render_table(t) -> str:
    lines = [f"[{t.table_id}]{' (APPENDIX)' if t.is_appendix else ''} {t.caption}"]
    for r in t.rows:
        cells = "; ".join(f"{k}={v}" for k, v in r.cells.items())
        mets = "; ".join(f"{k}={v}" for k, v in r.metrics.items())
        lines.append(f"  - {r.row_id}: {cells} | {mets}")
    return "\n".join(lines)


def render_paper(paper: ParsedPaper) -> str:
    parts = [f"# {paper.title}"]
    for s in paper.sections:
        parts.append(f"## [{s.section_id}]{' (APPENDIX)' if s.is_appendix else ''} {s.title}\n{s.text}")
    for t in paper.tables:
        parts.append(render_table(t))
    return "\n\n".join(parts)
