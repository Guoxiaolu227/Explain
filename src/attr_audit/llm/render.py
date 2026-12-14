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


def is_reference_section(s) -> bool:
    t = s.title.strip().lower()
    return t.startswith("references") or t.startswith("bibliography")


def render_paper(paper: ParsedPaper, max_chars: int = 110000, drop_references: bool = True) -> str:
    """Render a paper for prompting. References are dropped; if still too long, keep the head (main paper) and the
    tail (appendix) and mark the cut explicitly -- never silently."""
    parts = [f"# {paper.title}"]
    for s in paper.sections:
        if drop_references and is_reference_section(s):
            continue
        parts.append(f"## [{s.section_id}]{' (APPENDIX)' if s.is_appendix else ''} {s.title}\n{s.text}")
    for t in paper.tables:
        parts.append(render_table(t))
    text = "\n\n".join(parts)
    if len(text) > max_chars:
        head, tail = int(max_chars * 0.65), int(max_chars * 0.35)
        text = text[:head] + "\n\n[...MIDDLE OF PAPER TRUNCATED FOR LENGTH...]\n\n" + text[-tail:]
    return text
