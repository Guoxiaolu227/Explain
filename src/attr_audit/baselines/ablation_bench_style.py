from __future__ import annotations

from ..llm.client import BaseLLMClient
from ..llm.render import render_paper, render_prompt
from ..schemas.verdict import AuditVerdict, BenchmarkInstance
from .direct_llm import SYSTEM


class AblationBenchStyleBaseline:
    """B4: AblationBench-style missing-ablation planning (no sufficiency gate, no confounder graph)."""

    name = "B4-AblationBenchStyle"

    def __init__(self, llm: BaseLLMClient, model: str = "gpt-4.1"):
        self.llm, self.model = llm, model

    def run(self, inst: BenchmarkInstance) -> AuditVerdict:
        prompt = render_prompt("baseline_ablation.j2", paper_text=render_paper(inst.paper),
                               claim=inst.claim, case_id=inst.case_id)
        v, _ = self.llm.complete_json(prompt, SYSTEM, self.model, AuditVerdict)
        return v.model_copy(update={"case_id": inst.case_id, "paper_id": inst.paper.paper_id,
                                    "method_name": self.name})
