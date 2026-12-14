from __future__ import annotations

from ..core.taxonomy import FactorTaxonomy
from ..llm.client import BaseLLMClient
from ..llm.render import render_paper, render_prompt
from ..schemas.verdict import AuditVerdict, BenchmarkInstance
from ._common import finalize_llm_verdict
from .direct_llm import SYSTEM


class AblationBenchStyleBaseline:
    """B4: AblationBench-style missing-ablation planning (no sufficiency gate, no confounder graph)."""

    name = "B4-AblationBenchStyle"

    def __init__(self, llm: BaseLLMClient, model: str = "deepseek-flash", taxonomy: FactorTaxonomy | None = None):
        self.llm, self.model = llm, model
        self.tax = taxonomy or FactorTaxonomy.from_yaml()

    def run(self, inst: BenchmarkInstance) -> AuditVerdict:
        prompt = render_prompt("baseline_ablation.j2", paper_text=render_paper(inst.paper), claim=inst.claim,
                               case_id=inst.case_id, taxonomy_guide=self.tax.guide())
        v, _ = self.llm.complete_json(prompt, SYSTEM, self.model, AuditVerdict)
        return finalize_llm_verdict(v, inst, self.name, self.tax)
