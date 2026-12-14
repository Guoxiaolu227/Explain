from __future__ import annotations

import re

from ..llm.client import BaseLLMClient
from ..llm.render import render_prompt, render_table
from ..schemas.verdict import AuditVerdict, BenchmarkInstance
from .direct_llm import SYSTEM

_TOK = re.compile(r"[a-z0-9_]+")


def _tokens(s: str) -> set[str]:
    return set(_TOK.findall(s.lower()))


class RAGStructuredBaseline:
    """B3: token-overlap retrieval of top-k blocks, then structured LLM judgement."""

    name = "B3-RAGStructured"

    def __init__(self, llm: BaseLLMClient, model: str = "gpt-4.1", top_k: int = 4):
        self.llm, self.model, self.top_k = llm, model, top_k

    def retrieve(self, inst: BenchmarkInstance) -> list[str]:
        q = _tokens(inst.claim.claim_text + " " + inst.claim.target_factor + " " + inst.claim.metric_name)
        blocks = [f"[{s.section_id}] {s.title}\n{s.text}" for s in inst.paper.sections]
        blocks += [render_table(t) for t in inst.paper.tables]
        scored = sorted(blocks, key=lambda b: (-len(q & _tokens(b)) / (len(_tokens(b)) ** 0.5 + 1), b))
        return scored[: self.top_k]

    def run(self, inst: BenchmarkInstance) -> AuditVerdict:
        evidence = "\n\n".join(self.retrieve(inst))
        prompt = render_prompt("baseline_rag_structured.j2", evidence=evidence,
                               claim=inst.claim, case_id=inst.case_id)
        v, _ = self.llm.complete_json(prompt, SYSTEM, self.model, AuditVerdict)
        return v.model_copy(update={"case_id": inst.case_id, "paper_id": inst.paper.paper_id,
                                    "method_name": self.name})
