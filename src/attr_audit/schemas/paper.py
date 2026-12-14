from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class EvidenceSpan(BaseModel):
    section_id: str
    locator: str = ""
    quote: str = ""
    is_appendix: bool = False
    source_type: Literal["table", "prose", "caption", "appendix_table", "appendix_prose"] = "prose"


class TableRow(BaseModel):
    row_id: str
    cells: dict[str, str] = Field(default_factory=dict)
    metrics: dict[str, float] = Field(default_factory=dict)
    masked: bool = False


class TableObj(BaseModel):
    table_id: str
    caption: str = ""
    section_id: str = ""
    is_appendix: bool = False
    columns: list[str] = Field(default_factory=list)
    rows: list[TableRow] = Field(default_factory=list)


class SectionObj(BaseModel):
    section_id: str
    title: str = ""
    text: str = ""
    is_appendix: bool = False


class ParsedPaper(BaseModel):
    paper_id: str
    title: str = ""
    venue: str = ""
    sections: list[SectionObj] = Field(default_factory=list)
    tables: list[TableObj] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
