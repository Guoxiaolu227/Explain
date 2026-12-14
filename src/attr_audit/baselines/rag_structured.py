from __future__ import annotations

import re

from ..core.taxonomy import FactorTaxonomy
from ..llm.client import BaseLLMClient
from ..llm.render import is_reference_section, render_prompt, render_table
from ..schemas.verdict import AuditVerdict, BenchmarkInstance
from ._common import finalize_llm_verdict
from .direct_llm import SYSTEM

_TOK = re.compile(r"[a-z0-9_]+")


def _tokens(s: str) -> set[str]:
    return set(_TOK.findall(s.lower()))


class RAGStructuredBaseline:
    """B3: token-overlap retrieval of top-k blocks, then structured LLM judgement."""

    name = "B3-RAGStructured"

    def __init__(self, llm: BaseLLMClient, model: str = "deepseek-flash", top_k: int = 6,
                 taxonomy: FactorTaxonomy | None = None, chunk_chars: int = 1500):
        self.llm, self.model, self.top_k, self.chunk_chars = llm, model, top_k, chunk_chars
        self.tax = taxonomy or FactorTaxonomy.from_yaml()

    def _chunks(self, text: str) -> list[str]:
        out, cur = [], ""
        for ln in text.splitlines(keepends=True):
            if len(cur) + len(ln) > self.chunk_chars and cur:
                out.append(cur)
                cur = ""
            cur += ln
        if cur.strip():
            out.append(cur)
        return out or [text]

    def retrieve(self, inst: BenchmarkInstance) -> list[str]:
        q = _tokens(inst.claim.claim_text + " " + inst.claim.target_factor + " " + inst.claim.metric_name)
        blocks = [f"[{s.section_id}]{' (APPENDIX)' if s.is_appendix else ''} {s.title}\n{c}"
                  for s in inst.paper.sections if not is_reference_section(s) for c in self._chunks(s.text)]
        blocks += [render_table(t) for t in inst.paper.tables]
        scored = sorted(blocks, key=lambda b: (-len(q & _tokens(b)) / (len(_tokens(b)) ** 0.5 + 1), b))
        return scored[: self.top_k]

    def run(self, inst: BenchmarkInstance) -> AuditVerdict:
        evidence = "\n\n".join(self.retrieve(inst))
        prompt = render_prompt("baseline_rag_structured.j2", evidence=evidence, claim=inst.claim,
                               case_id=inst.case_id, taxonomy_guide=self.tax.guide())
        v, _ = self.llm.complete_json(prompt, SYSTEM, self.model, AuditVerdict)
        return finalize_llm_verdict(v, inst, self.name, self.tax)
