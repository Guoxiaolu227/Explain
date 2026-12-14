"""PDF -> ParsedPaper using PyMuPDF. Tables stay inside the section text (PDF table extraction is unreliable).

Extracted PDF text often splits headings over two lines ('A' / 'MORE EXPERIMENTAL ANALYSIS'), and the appendix follows the
reference list, so the reference list must end at the first appendix heading (otherwise the appendix is lost)."""
from __future__ import annotations

import re
from pathlib import Path

import fitz  # PyMuPDF

from ..schemas.paper import ParsedPaper, SectionObj

HEAD_RE = re.compile(r"^\s*(\d+(?:\.\d+)*\.?)\s+([A-Z][A-Za-z0-9 ,:;\-'&/()]{2,90})\s*$")
APP_HEAD_RE = re.compile(r"^\s*([A-Z](?:\.\d+)*)\s+([A-Z][A-Za-z0-9 ,:;\-'&/()]{2,90})\s*$")
APPX_RE = re.compile(r"^\s*(?:[A-Z]\s+)?(?:APPENDIX|APPENDICES|Appendix|Appendices|SUPPLEMENTARY MATERIAL)\b.{0,60}$")
TOP_RE = re.compile(r"^\s*(abstract|references|bibliography|appendix(?:es)?|supplementary(?: material)?)\s*$", re.I)
LONE_NUM_RE = re.compile(r"^\s*(\d+(?:\.\d+)*)\.?\s*$")
LONE_LET_RE = re.compile(r"^\s*([A-Z])(?:\.\d+)?\s*$")
_BAD_TITLE = ("published", "preprint", "under review")
_CAPTION_RE = re.compile(r"^(table|figure|fig\.|algorithm)\s*\d", re.I)


def _title_ok(s: str | None) -> bool:
    if not s:
        return False
    s = s.strip()
    if not (3 <= len(s) <= 90) or not s[0].isupper() or s.endswith(".") or sum(c.isalpha() for c in s) < 3:
        return False
    return not s.lower().startswith(_BAD_TITLE) and not _CAPTION_RE.match(s)


def pdf_to_text(path: str | Path) -> tuple[str, int]:
    doc = fitz.open(str(path))
    pages = [p.get_text("text") for p in doc]
    return "\n".join(pages), len(pages)


def parse_text(text: str, n_pages: int, paper_id: str, title: str = "", source: str = "") -> ParsedPaper:
    lines = text.splitlines()
    sections: list[SectionObj] = []
    cur_title, cur_lines, in_app, in_refs, k = "front matter", [], False, False, 0

    def flush():
        nonlocal k, cur_lines
        body = "\n".join(cur_lines).strip()
        if body:
            sections.append(SectionObj(section_id=f"sec{k}", title=cur_title, text=body, is_appendix=in_app))
            k += 1
        cur_lines = []

    i = 0
    while i < len(lines):
        ln = lines[i]
        nxt = lines[i + 1] if i + 1 < len(lines) else None
        top = TOP_RE.match(ln)
        new_title, skip, to_app, to_refs = None, 0, False, False
        if top:
            new_title = ln.strip()
            w = top.group(1).lower()
            to_refs = w in ("references", "bibliography")
            to_app = w not in ("abstract",)
        elif in_refs:  # the reference list ends only at a clear appendix heading
            if APPX_RE.match(ln):
                new_title, to_app = ln.strip(), True
            elif re.match(r"^\s*A\s*$", ln) and _title_ok(nxt):
                new_title, skip, to_app = f"A {nxt.strip()}", 1, True
        else:
            if HEAD_RE.match(ln) or (in_app and APP_HEAD_RE.match(ln)):
                new_title = ln.strip()
            elif LONE_NUM_RE.match(ln) and not in_app and _title_ok(nxt):
                new_title, skip = f"{ln.strip()} {nxt.strip()}", 1
            elif in_app and LONE_LET_RE.match(ln) and _title_ok(nxt):
                new_title, skip = f"{ln.strip()} {nxt.strip()}", 1
        if new_title is not None:
            flush()
            cur_title = new_title
            in_refs = to_refs
            if to_app:
                in_app = True
            i += 1 + skip
            continue
        cur_lines.append(ln)
        i += 1
    flush()
    return ParsedPaper(paper_id=paper_id, title=title, sections=sections, tables=[],
                       metadata={"n_pages": n_pages, "total_chars": len(text), "source": source})


def parse_pdf(path: str | Path, paper_id: str, title: str = "") -> ParsedPaper:
    text, n_pages = pdf_to_text(path)
    return parse_text(text, n_pages, paper_id, title, str(path))
