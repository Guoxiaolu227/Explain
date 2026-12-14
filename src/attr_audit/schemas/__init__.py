from .paper import EvidenceSpan, TableRow, TableObj, SectionObj, ParsedPaper
from .attribution import (
    FactorCategory,
    FactorValue,
    ExperimentRun,
    ClaimSpec,
    FactorConditionMatrix,
    ExtractedRunsPayload,
)
from .verdict import (
    AttributionStatus,
    CompetingHypothesis,
    ControlProposal,
    AuditVerdict,
    HiddenOracleOutcome,
    BenchmarkInstance,
)

__all__ = [
    "EvidenceSpan", "TableRow", "TableObj", "SectionObj", "ParsedPaper",
    "FactorCategory", "FactorValue", "ExperimentRun", "ClaimSpec", "FactorConditionMatrix", "ExtractedRunsPayload",
    "AttributionStatus", "CompetingHypothesis", "ControlProposal", "AuditVerdict",
    "HiddenOracleOutcome", "BenchmarkInstance",
]
