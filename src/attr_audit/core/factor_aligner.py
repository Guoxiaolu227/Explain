"""Stage-1 helper: normalize factor names/categories of an extracted matrix against the taxonomy."""
from __future__ import annotations

from ..schemas.attribution import FactorConditionMatrix
from .taxonomy import FactorTaxonomy


def align_matrix(matrix: FactorConditionMatrix, taxonomy: FactorTaxonomy) -> FactorConditionMatrix:
    m = matrix.model_copy(deep=True)
    for run in m.runs:
        new = {}
        for name, fv in run.factors.items():
            canon = taxonomy.normalize_factor(name)
            fv.factor_name = canon
            fv.category = taxonomy.get_category(canon)
            new[canon] = fv
        run.factors = new
    return m
