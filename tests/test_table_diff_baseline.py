from attr_audit.baselines import TableDiffBaseline


def run(tax, cases, cid):
    return TableDiffBaseline(tax).run(cases[cid])


def test_catches_table_visible_confounds(tax, cases):
    v = run(tax, cases, "case_01_toy_attention")
    assert v.status == "CONFOUNDED" and set(v.confounding_factors) == {"train_data_size", "train_epochs"}
    assert run(tax, cases, "case_04_adapt_adjust_masked").status == "CONFOUNDED"


def test_misses_prose_buried_confound(tax, cases):
    assert run(tax, cases, "case_02_cdvae_selection_budget").status == "SUFFICIENT"


def test_false_alarm_when_control_in_appendix(tax, cases):
    v = run(tax, cases, "case_05_appendix_sufficient")
    assert v.status == "CONFOUNDED" and v.confounding_factors == ["train_epochs"]


def test_no_planning_ability(tax, cases):
    assert run(tax, cases, "case_01_toy_attention").minimal_experiments == []
