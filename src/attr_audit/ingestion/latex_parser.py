"""Lightweight regex LaTeX parser -> ParsedPaper. Good enough for pilot data; verify on real sources."""
from __future__ import annotations

import re

from ..schemas.paper import ParsedPaper, SectionObj, TableObj, TableRow

SECTION_RE = re.compile(r"\\(?:section|subsection)\*?\{([^}]*)\}")
APPENDIX_RE = re.compile(r"\\appendix\b")
TABLE_RE = re.compile(r"\\begin\{table\*?\}(.*?)\\end\{table\*?\}", re.S)
CAPTION_RE = re.compile(r"\\caption\{((?:[^{}]|\{[^{}]*\})*)\}")
LABEL_RE = re.compile(r"\\label\{([^}]*)\}")
TABULAR_RE = re.compile(r"\\begin\{tabular\}\{[^}]*\}(.*?)\\end\{tabular\}", re.S)
CMD_RE = re.compile(r"\\(?:textbf|textit|emph|underline|mathbf)\{([^}]*)\}")


def _clean(cell: str) -> str:
    cell = CMD_RE.sub(r"\1", cell)
    return re.sub(r"\\[a-zA-Z]+\*?|[{}$]", "", cell).strip()


def _num(s: str):
    try:
        return float(s)
    except ValueError:
        return None


def _parse_table(body: str, idx: int, section_id: str, is_app: bool) -> TableObj:
    cap = CAPTION_RE.search(body)
    lab = LABEL_RE.search(body)
    tid = lab.group(1) if lab else f"table_{idx}"
    tab = TABULAR_RE.search(body)
    rows: list[TableRow] = []
    columns: list[str] = []
    if tab:
        lines = [l.strip() for l in re.split(r"\\\\", tab.group(1)) if l.strip()]
        lines = [re.sub(r"\\(?:hline|toprule|midrule|bottomrule)", "", l).strip() for l in lines]
        lines = [l for l in lines if l]
        if lines:
            columns = [_clean(c) for c in lines[0].split("&")]
            for j, l in enumerate(lines[1:], 1):
                cells = [_clean(c) for c in l.split("&")]
                d, m = {}, {}
                for k, v in zip(columns, cells):
                    n = _num(v)
                    if n is not None and k:
                        m[k] = n
                    else:
                        d[k] = v
                rows.append(TableRow(row_id=f"{tid}_row{j}", cells=d, metrics=m))
    return TableObj(table_id=tid, caption=_clean(cap.group(1)) if cap else "", section_id=section_id,
                    is_appendix=is_app, columns=columns, rows=rows)


def parse_latex(text: str, paper_id: str, title: str = "") -> ParsedPaper:
    app_m = APPENDIX_RE.search(text)
    app_pos = app_m.start() if app_m else len(text) + 1
    tables = []
    for i, m in enumerate(TABLE_RE.finditer(text)):
        tables.append(_parse_table(m.group(1), i, f"pos{m.start()}", m.start() >= app_pos))
    body = TABLE_RE.sub("", text)
    app_pos2 = APPENDIX_RE.search(body)
    app_pos2 = app_pos2.start() if app_pos2 else len(body) + 1
    heads = list(SECTION_RE.finditer(body))
    sections = []
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(body)
        sections.append(SectionObj(section_id=f"sec{i}", title=h.group(1),
                                   text=body[h.end():end].strip(), is_appendix=h.start() >= app_pos2))
    return ParsedPaper(paper_id=paper_id, title=title, sections=sections, tables=tables)
