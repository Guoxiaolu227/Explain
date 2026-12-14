from attr_audit.core.cost_model import estimate_experiment_cost


def runs(cases, cid):
    return [r for r in cases[cid].gold_factor_matrix.runs if not r.is_masked]


def test_same_physical_experiment_same_cost(tax, cases):
    rs = runs(cases, "case_01_toy_attention")
    # (a) baseline with new attention, (b) ours with data/epochs downgraded: identical experiment
    a = {"attention_module": "new", "train_data_size": "100K", "train_epochs": "50"}
    b = {"train_epochs": "50", "attn": "new", "data_size": "100,000"}
    assert estimate_experiment_cost(a, rs, tax) == estimate_experiment_cost(b, rs, tax) == (6.0, 2)
    big = {"attention_module": "original", "train_data_size": "200K", "train_epochs": "100"}
    assert estimate_experiment_cost(big, rs, tax) == (14.0, 3)


def test_checkpoint_reuse_is_level1(tax, cases):
    rs = runs(cases, "case_02_cdvae_selection_budget")
    p1 = {"generative_method": "baseline", "selection_budget": "best-of-10"}
    p2 = {"generative_method": "CDVAE", "selection_budget": "best-of-1"}
    assert estimate_experiment_cost(p1, rs, tax) == (1.0, 1) == estimate_experiment_cost(p2, rs, tax)


def test_value_canonicalization(tax):
    cv = tax.canonical_value
    assert cv("selection_budget", "best-of-10") == cv("selection_budget", "10 candidates") == cv("selection_budget", "10") == "10"
    assert cv("train_data_size", "100,000") == cv("train_data_size", "100K") == "100k"
    assert cv("train_epochs", "50 epochs") == "50"
    assert cv("param_count", "340M") == "340m"
    assert cv("decoding_strategy", "Beam-5") == "beam-5"
