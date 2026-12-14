from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

from .attribution import ClaimSpec, ExperimentRun, FactorCategory, FactorConditionMatrix
from .paper import EvidenceSpan, ParsedPaper

AttributionStatus = Literal["SUFFICIENT", "CONFOUNDED", "INTERACTION_QUALIFIED"]


class CompetingHypothesis(BaseModel):
    hypothesis_id: str
    factor_name: str
    category: FactorCategory = "other"
    explanation: str = ""
    evidence_spans: list[EvidenceSpan] = Field(default_factory=list)


class ControlProposal(BaseModel):
    proposal_id: str
    description: str = ""
    base_run_id: str = ""
    target_factor_value: str = ""
    interventions: dict[str, str] = Field(default_factory=dict)
    resulting_factors: dict[str, str] = Field(default_factory=dict)
    eliminated_factors: list[str] = Field(default_factory=list)
    cost_score: float = 0.0
    cost_level: int = 1
    rationale: str = ""


class AuditVerdict(BaseModel):
    case_id: str
    paper_id: str = ""
    method_name: str = ""
    status: AttributionStatus
    supporting_contrast_pairs: list[tuple[str, str]] = Field(default_factory=list)
    confounding_factors: list[str] = Field(default_factory=list)
    competing_hypotheses: list[CompetingHypothesis] = Field(default_factory=list)
    minimal_experiments: list[ControlProposal] = Field(default_factory=list)
    estimated_total_cost_score: float = 0.0
    interaction_notes: list[str] = Field(default_factory=list)
    evidence_spans: list[EvidenceSpan] = Field(default_factory=list)
    raw_reasoning: str = ""


class HiddenOracleOutcome(BaseModel):
    masked_run_ids: list[str] = Field(default_factory=list)
    masked_runs: list[ExperimentRun] = Field(default_factory=list)
    outcome_effect: Literal["CONFIRMS_CLAIM", "QUALIFIES_CLAIM", "REFUTES_CLAIM"]
    expected_discriminative_factors: list[str] = Field(default_factory=list)
    summary: str = ""


class BenchmarkInstance(BaseModel):
    case_id: str
    tier: Literal["tier1_natural", "tier2_sufficient", "tier3_masked_oracle", "toy_sanity"]
    paper: ParsedPaper
    claim: ClaimSpec
    gold_status: AttributionStatus
    gold_confounders: list[str] = Field(default_factory=list)
    gold_supporting_pairs: list[tuple[str, str]] = Field(default_factory=list)
    gold_factor_matrix: Optional[FactorConditionMatrix] = None
    hidden_oracle: Optional[HiddenOracleOutcome] = None
    rebuttal_note: str = ""
    provenance: str = ""
