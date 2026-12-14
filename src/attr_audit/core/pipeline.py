from __future__ import annotations

from ..llm.client import BaseLLMClient
from ..llm.render import render_paper, render_prompt
from ..schemas.attribution import FactorConditionMatrix
from ..schemas.paper import ParsedPaper
from ..schemas.verdict import AuditVerdict
from .discriminative_planner import DiscriminativePlanner  # noqa: F401
from .identifiability_solver import IdentifiabilitySolver
from .taxonomy import FactorTaxonomy


class AttrAuditPipeline:
    """Stage 1 (LLM extraction) -> Stage 2 (symbolic audit) -> Stage 3 (planning)."""

    def __init__(self, llm_client: BaseLLMClient | None, taxonomy: FactorTaxonomy, model: str = "gpt-4.1"):
        self.llm = llm_client
        self.tax = taxonomy
        self.model = model
        self.solver = IdentifiabilitySolver(taxonomy)

    def extract(self, paper: ParsedPaper, claim) -> FactorConditionMatrix:
        if self.llm is None:
            raise RuntimeError("Stage-1 extraction needs an LLM client; pass a pre-extracted matrix instead.")
        prompt = render_prompt("extract_factors.j2", paper_text=render_paper(paper), claim=claim)
        matrix, _ = self.llm.complete_json(
            prompt, "You are a precise extractor of experimental conditions. Output JSON only.",
            self.model, FactorConditionMatrix,
        )
        return matrix

    def run(self, case_id: str, paper: ParsedPaper | None = None, claim=None,
            matrix: FactorConditionMatrix | None = None, method_name: str = "AttrAudit",
            **solver_kwargs) -> AuditVerdict:
        if matrix is None:
            matrix = self.extract(paper, claim)
        return self.solver.audit(matrix, case_id, method_name=method_name, **solver_kwargs)
