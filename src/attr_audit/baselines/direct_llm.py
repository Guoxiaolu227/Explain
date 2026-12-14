from __future__ import annotations

from ..llm.client import BaseLLMClient
from ..llm.render import render_paper, render_prompt
from ..schemas.verdict import AuditVerdict, BenchmarkInstance

SYSTEM = "You are a rigorous machine-learning peer reviewer. Output JSON only."


class DirectLLMBaseline:
    """B2: strong LLM reads the full paper (incl. appendix) and judges directly."""

    name = "B2-DirectLLM"

    def __init__(self, llm: BaseLLMClient, model: str = "gpt-4.1"):
        self.llm, self.model = llm, model

    def run(self, inst: BenchmarkInstance) -> AuditVerdict:
        prompt = render_prompt("baseline_direct.j2", paper_text=render_paper(inst.paper),
                               claim=inst.claim, case_id=inst.case_id)
        v, _ = self.llm.complete_json(prompt, SYSTEM, self.model, AuditVerdict)
        return v.model_copy(update={"case_id": inst.case_id, "paper_id": inst.paper.paper_id,
                                    "method_name": self.name})
