from attr_audit.core.identifiability_solver import IdentifiabilitySolver
from attr_audit.evaluation.equivalence_checker import is_discriminative_proposal


def test_cdvae_top_proposal_is_level1(tax, cases):
    v = IdentifiabilitySolver(tax).audit(cases["case_02_cdvae_selection_budget"].gold_factor_matrix, "c2")
    top = v.minimal_experiments[0]
    assert top.cost_level == 1 and top.cost_score == 1.0
    assert top.eliminated_factors == ["selection_budget"]


def test_toy_prefers_cheaper_ours_downgrade_and_is_valid(tax, cases):
    inst = cases["case_01_toy_attention"]
    v = IdentifiabilitySolver(tax).audit(inst.gold_factor_matrix, "c1")
    top = v.minimal_experiments[0]
    assert top.proposal_id == "P2_ours_to_base"
    assert top.cost_score == 6.0 and top.cost_level == 2
    ok, rem = is_discriminative_proposal(top, inst.gold_factor_matrix, inst.gold_confounders, tax)
    assert ok and rem == []


def test_both_equivalent_designs_accepted(tax, cases):
    inst = cases["case_01_toy_attention"]
    v = IdentifiabilitySolver(tax).audit(inst.gold_factor_matrix, "c1")
    for p in v.minimal_experiments:
        ok, rem = is_discriminative_proposal(p, inst.gold_factor_matrix, inst.gold_confounders, tax)
        if p.proposal_id in ("P1_base_to_ours", "P2_ours_to_base"):
            assert ok
        else:  # partial isolation of one factor must NOT be accepted as fully discriminative
            assert not ok and rem


def test_proposals_sorted_full_resolution_first(tax, cases):
    v = IdentifiabilitySolver(tax).audit(cases["case_01_toy_attention"].gold_factor_matrix, "c1")
    assert len(v.minimal_experiments[0].eliminated_factors) == 2
    assert len(v.minimal_experiments[-1].eliminated_factors) == 1


def test_masked_case_proposal_uses_only_visible_runs(tax, cases):
    inst = cases["case_04_adapt_adjust_masked"]
    v = IdentifiabilitySolver(tax).audit(inst.gold_factor_matrix, "c4")
    ok, _ = is_discriminative_proposal(v.minimal_experiments[0], inst.gold_factor_matrix, ["training_setting"], tax)
    assert ok
    assert set(inst.hidden_oracle.expected_discriminative_factors) <= set(v.minimal_experiments[0].eliminated_factors)
