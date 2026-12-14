from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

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
    proposal_id: str = ""
    description: str = ""
    base_run_id: str = ""
    target_factor_value: str = ""
    interventions: dict[str, str] = Field(default_factory=dict)
    resulting_factors: dict[str, str] = Field(default_factory=dict)
    eliminated_factors: list[str] = Field(default_factory=list)
    cost_score: float = 0.0
    cost_level: int = 1
    rationale: str = ""

    @field_validator("interventions", "resulting_factors", mode="before")
    @classmethod
    def _strdict(cls, v):
        return {str(k): ("" if x is None else str(x)) for k, x in (v or {}).items()}

    @field_validator("proposal_id", "description", "base_run_id", "target_factor_value", "rationale", mode="before")
    @classmethod
    def _str(cls, v):
        return "" if v is None else str(v)

    @field_validator("cost_score", mode="before")
    @classmethod
    def _cs(cls, v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0

    @field_validator("cost_level", mode="before")
    @classmethod
    def _cl(cls, v):
        try:
            return int(v)
        except (TypeError, ValueError):
            return 1


class AuditVerdict(BaseModel):
    case_id: str = ""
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

    @field_validator("status", mode="before")
    @classmethod
    def _status(cls, v):
        return str(v).strip().upper().replace(" ", "_").replace("-", "_") if v is not None else v

    @field_validator("supporting_contrast_pairs", mode="before")
    @classmethod
    def _pairs(cls, v):
        out = []
        for p in v or []:
            if isinstance(p, (list, tuple)) and len(p) == 2:
                out.append((str(p[0]), str(p[1])))
        return out

    @field_validator("confounding_factors", mode="before")
    @classmethod
    def _cf(cls, v):
        return [str(x) for x in (v or [])]

    @field_validator("competing_hypotheses", "evidence_spans", "interaction_notes", mode="before")
    @classmethod
    def _lists_tolerant(cls, v):
        return v or []

    @field_validator("raw_reasoning", mode="before")
    @classmethod
    def _rr(cls, v):
        return "" if v is None else str(v)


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
