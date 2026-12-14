"""Stage-1 helpers: claim spec construction and factor-name alignment."""
from __future__ import annotations

from ..schemas.attribution import ClaimSpec, FactorConditionMatrix
from .taxonomy import FactorTaxonomy


def build_claim(**kwargs) -> ClaimSpec:
    return ClaimSpec(**kwargs)
