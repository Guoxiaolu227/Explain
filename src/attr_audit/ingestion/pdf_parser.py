"""PDF -> ParsedPaper using PyMuPDF. Tables stay inside the section text (PDF table extraction is unreliable);
text after the 'References' heading is treated as appendix material."""
from __future__ import annotations

import re
from pathlib import Path

import fitz  # PyMuPDF

from ..schemas.paper import ParsedPaper, SectionObj

HEAD_RE = re.compile(r"^\s*(\d+(?:\.\d+)*\.?)\s+([A-Z][A-Za-z0-9 ,:;\-'&/()]{2,90})\s*$")
APP_HEAD_RE = re.compile(r"^\s*([A-Z](?:\.\d+)*)\s+([A-Z][A-Za-z0-9 ,:;\-'&/()]{2,90})\s*$")
APPX_RE = re.compile(r"^\s*(?:[A-Z]\s+)?(?:APPENDIX|APPENDICES|Appendix|Appendices|SUPPLEMENTARY MATERIAL)\b.{0,60}$")
TOP_RE = re.compile(r"^\s*(abstract|references|bibliography|appendix(?:es)?|supplementary(?: material)?)\s*$", re.I)


def pdf_to_text(path: str | Path) -> tuple[str, int]:
    doc = fitz.open(str(path))
    pages = [p.get_text("text") for p in doc]
    return "\n".join(pages), len(pages)


def parse_pdf(path: str | Path, paper_id: str, title: str = "") -> ParsedPaper:
    text, n_pages = pdf_to_text(path)
    lines = text.splitlines()
    sections: list[SectionObj] = []
    cur_title, cur_lines, in_app, k = "front matter", [], False, 0

    def flush():
        nonlocal k, cur_lines
        body = "\n".join(cur_lines).strip()
        if body:
            sections.append(SectionObj(section_id=f"sec{k}", title=cur_title, text=body, is_appendix=in_app))
            k += 1
        cur_lines = []

    in_refs = False
    for ln in lines:
        top = TOP_RE.match(ln)
        if in_refs and not top:
            # inside the reference list only a clear APPENDIX heading ends it (reference lines look like headings)
            head = APPX_RE.match(ln)
        else:
            head = (HEAD_RE.match(ln) or (APP_HEAD_RE.match(ln) if in_app else None)) if not top else None
        if top or head:
            flush()
            cur_title = ln.strip()
            in_refs = bool(top and top.group(1).lower() in ("references", "bibliography"))
            if top and top.group(1).lower() in ("references", "bibliography", "appendix", "appendices",
                                                 "supplementary", "supplementary material"):
                in_app = True
            if head and APPX_RE.match(ln):
                in_app = True
        else:
            cur_lines.append(ln)
    flush()
    return ParsedPaper(paper_id=paper_id, title=title, sections=sections, tables=[],
                       metadata={"n_pages": n_pages, "total_chars": len(text), "source": str(path)})
