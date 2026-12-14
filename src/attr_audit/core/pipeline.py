from __future__ import annotations

from ..llm.client import BaseLLMClient
from ..llm.render import render_paper, render_prompt
from ..schemas.attribution import ExtractedRunsPayload, FactorConditionMatrix
from ..schemas.paper import ParsedPaper
from ..schemas.verdict import AuditVerdict
from .discriminative_planner import DiscriminativePlanner  # noqa: F401
from .factor_aligner import align_matrix
from .identifiability_solver import IdentifiabilitySolver
from .taxonomy import FactorTaxonomy


class AttrAuditPipeline:
    """Stage 1 (LLM extraction) -> Stage 2 (symbolic audit) -> Stage 3 (planning)."""

    def __init__(self, llm_client: BaseLLMClient | None, taxonomy: FactorTaxonomy, model: str = "deepseek-flash"):
        self.llm = llm_client
        self.tax = taxonomy
        self.model = model
        self.solver = IdentifiabilitySolver(taxonomy)
        self.last_extracted: dict[str, FactorConditionMatrix] = {}

    def extract(self, paper: ParsedPaper, claim) -> FactorConditionMatrix:
        if self.llm is None:
            raise RuntimeError("Stage-1 extraction needs an LLM client; pass a pre-extracted matrix instead.")
        claim_in = claim.model_copy(update={"author_discusses_interaction": False})  # never leak gold into Stage 1
        prompt = render_prompt("extract_factors.j2", paper_text=render_paper(paper), claim=claim_in,
                               taxonomy_guide=self.tax.guide())
        payload, _ = self.llm.complete_json(
            prompt, "You are a precise extractor of experimental conditions. Output JSON only.",
            self.model, ExtractedRunsPayload,
        )
        claim_out = claim_in.model_copy(update={"author_discusses_interaction": payload.author_discusses_interaction})
        matrix = FactorConditionMatrix(paper_id=paper.paper_id, claim=claim_out, runs=payload.runs)
        return align_matrix(matrix, self.tax)

    def run(self, case_id: str, paper: ParsedPaper | None = None, claim=None,
            matrix: FactorConditionMatrix | None = None, method_name: str = "AttrAudit",
            **solver_kwargs) -> AuditVerdict:
        if matrix is None:
            matrix = self.extract(paper, claim)
        self.last_extracted[case_id] = matrix
        return self.solver.audit(matrix, case_id, method_name=method_name, **solver_kwargs)
