import pytest

from attr_audit.ingestion.masker import CrossSectionMasker


@pytest.fixture
def base(cases):
    i = cases["case_03_adapt_adjust_full"]
    return i.paper, i.gold_factor_matrix


QUOTE = "The effect of mBERT depends on the training setting: it slightly hurts under MT but helps under BS."


def test_masking_removes_rows_and_prose(base):
    paper, matrix = base
    mp, mm, oracle = CrossSectionMasker().mask_instance(
        paper, matrix, ["Table2_MT_mbert"], [QUOTE], "QUALIFIES_CLAIM", ["training_setting"])
    ids = {r.row_id for t in mp.tables for r in t.rows}
    assert "Table2_MT_mbert" not in ids
    assert QUOTE not in " ".join(s.text for s in mp.sections)
    assert [r.run_id for r in mm.runs if r.is_masked] == ["Table2_MT_mbert"]
    assert oracle.masked_runs[0].metrics["CER"] == 18.1
    # original untouched
    assert any(r.row_id == "Table2_MT_mbert" for t in paper.tables for r in t.rows)


def test_unknown_run_id_rejected(base):
    paper, matrix = base
    with pytest.raises(ValueError):
        CrossSectionMasker().mask_instance(paper, matrix, ["nope"], [], "QUALIFIES_CLAIM", [])


def test_missing_quote_rejected(base):
    paper, matrix = base
    with pytest.raises(ValueError):
        CrossSectionMasker().mask_instance(paper, matrix, ["Table2_MT_mbert"], ["not in paper"], "QUALIFIES_CLAIM", [])


def test_leak_detected_when_metric_value_in_prose(base):
    paper, matrix = base
    p = paper.model_copy(deep=True)
    p.sections[0].text += " MT with mBERT reaches 18.1 CER."
    with pytest.raises(ValueError, match="18.1"):
        CrossSectionMasker().mask_instance(p, matrix, ["Table2_MT_mbert"], [QUOTE], "QUALIFIES_CLAIM", [])


def test_seed_case_04_has_no_hidden_values_visible(cases):
    c = cases["case_04_adapt_adjust_masked"]
    blob = " ".join(s.text for s in c.paper.sections) + " ".join(
        str(v) for t in c.paper.tables for r in t.rows for v in r.metrics.values())
    assert "18.1" not in blob
