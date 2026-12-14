from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from .paper import EvidenceSpan

_CATS = {"inference_protocol", "eval_metric", "method_component", "hyperparam", "train_budget",
         "data_scale", "model_scale", "other"}

FactorCategory = Literal[
    "inference_protocol",
    "eval_metric",
    "method_component",
    "hyperparam",
    "train_budget",
    "data_scale",
    "model_scale",
    "other",
]


class FactorValue(BaseModel):
    factor_name: str
    category: FactorCategory = "other"
    value: str
    source_span: EvidenceSpan = Field(default_factory=EvidenceSpan)
    is_table_explicit: bool = True
    is_context_factor: bool = False

    @field_validator("value", mode="before")
    @classmethod
    def _val(cls, v):
        return "" if v is None else str(v)

    @field_validator("category", mode="before")
    @classmethod
    def _cat(cls, v):
        return v if v in _CATS else "other"


class ExperimentRun(BaseModel):
    run_id: str
    method_label: str = ""
    factors: dict[str, FactorValue] = Field(default_factory=dict)
    metrics: dict[str, float] = Field(default_factory=dict)
    table_id: Optional[str] = None
    is_appendix: bool = False
    is_masked: bool = False

    @field_validator("metrics", mode="before")
    @classmethod
    def _metrics(cls, v):
        out = {}
        for k, x in (v or {}).items():
            try:
                out[k] = float(x)
            except (TypeError, ValueError):
                continue
        return out


class ExtractedRunsPayload(BaseModel):
    runs: list[ExperimentRun] = Field(default_factory=list)
    author_discusses_interaction: bool = False


class ClaimSpec(BaseModel):
    claim_id: str
    claim_text: str = ""
    target_factor: str
    claimed_treatment_value: str
    baseline_control_value: str
    metric_name: str
    higher_is_better: bool = True
    primary_ours_run_id: str = ""
    primary_baseline_run_id: str = ""
    author_discusses_interaction: bool = False


class FactorConditionMatrix(BaseModel):
    paper_id: str
    claim: ClaimSpec
    runs: list[ExperimentRun] = Field(default_factory=list)
