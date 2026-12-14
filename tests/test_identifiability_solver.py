from attr_audit.core.identifiability_solver import IdentifiabilitySolver


def solver(tax):
    return IdentifiabilitySolver(tax)


def test_case_a_cdvae_prose_confound(tax, cases):
    v = solver(tax).audit(cases["case_02_cdvae_selection_budget"].gold_factor_matrix, "c2")
    assert v.status == "CONFOUNDED"
    assert v.confounding_factors == ["selection_budget"]


def test_case_a_missed_without_prose(tax, cases):
    v = solver(tax).audit(cases["case_02_cdvae_selection_budget"].gold_factor_matrix, "c2", include_prose_factors=False)
    assert v.status == "SUFFICIENT"


def test_toy_attention_two_confounders(tax, cases):
    v = solver(tax).audit(cases["case_01_toy_attention"].gold_factor_matrix, "c1")
    assert v.status == "CONFOUNDED"
    assert set(v.confounding_factors) == {"train_data_size", "train_epochs"}
    assert len(v.competing_hypotheses) == 2


def test_case_b_interaction_qualified(tax, cases):
    v = solver(tax).audit(cases["case_03_adapt_adjust_full"].gold_factor_matrix, "c3")
    assert v.status == "INTERACTION_QUALIFIED"
    assert len(v.supporting_contrast_pairs) == 2


def test_case_b_unacknowledged_interaction_is_noted_not_confounded(tax, cases):
    m = cases["case_03_adapt_adjust_full"].gold_factor_matrix.model_copy(deep=True)
    m.claim.author_discusses_interaction = False
    v = solver(tax).audit(m, "c3")
    assert v.status == "SUFFICIENT"
    assert any("Author does not discuss" in n for n in v.interaction_notes)


def test_masked_case_b_is_confounded_on_setting(tax, cases):
    v = solver(tax).audit(cases["case_04_adapt_adjust_masked"].gold_factor_matrix, "c4")
    assert v.status == "CONFOUNDED"
    assert v.confounding_factors == ["training_setting"]


def test_appendix_control_makes_sufficient(tax, cases):
    m = cases["case_05_appendix_sufficient"].gold_factor_matrix
    assert solver(tax).audit(m, "c5").status == "SUFFICIENT"
    v = solver(tax).audit(m, "c5", include_appendix=False)
    assert v.status == "CONFOUNDED" and v.confounding_factors == ["train_epochs"]


def test_auxiliary_run_rules_out_confounder(tax, cases):
    # Add an aux run: baseline-with-100e is not better than baseline-50e -> epochs ruled out as explanation.
    inst = cases["case_05_appendix_sufficient"]
    m = inst.gold_factor_matrix.model_copy(deep=True)
    for r in m.runs:
        if r.run_id == "TableA1_Baseline_100e":
            r.metrics["Accuracy"] = 79.0  # no gain from extra epochs
    v = solver(tax).audit(m, "c5", include_appendix=True)
    # direct controlled pair still exists in this matrix, so SUFFICIENT
    assert v.status == "SUFFICIENT"
    v2 = solver(tax).audit(m, "c5", include_appendix=False)
    assert v2.status == "CONFOUNDED"  # appendix hidden -> no aux evidence available
