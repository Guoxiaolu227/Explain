import csv
import json

from attr_audit.baselines import OracleFactorRuleBaseline, TableDiffBaseline
from attr_audit.core.pipeline import AttrAuditPipeline
from attr_audit.evaluation import check_killswitch, evaluate_predictions, write_run
from attr_audit.llm.client import MockLLMClient
from attr_audit.schemas import FactorConditionMatrix

THR = {"min_pilot_size": 45, "table_diff_max_solve_rate": 0.65,
       "direct_llm_max_f1": 0.75, "direct_llm_min_tier2_far": 0.15}


def test_dryrun_metrics_and_killswitch_flagged_sanity(tax, cases, tmp_path):
    insts = list(cases.values())
    b1 = [TableDiffBaseline(tax).run(i) for i in insts]
    b5 = [OracleFactorRuleBaseline(tax).run(i) for i in insts]
    s1, s5 = evaluate_predictions(insts, b1, tax), evaluate_predictions(insts, b5, tax)
    assert s5["defect_f1"] == 1.0 and s5["tier2_false_alarm_rate"] == 0.0
    assert s5["confounder_f1"] == 1.0 and s5["discriminative_validity_rate"] == 1.0
    assert s5["tier3_oracle_alignment_rate"] == 1.0 and s5["status_accuracy"] == 1.0
    assert s1["tier2_false_alarm_rate"] == 0.5 and s1["discriminative_validity_rate"] == 0.0
    assert s1["defect_f1"] < s5["defect_f1"]
    ks = check_killswitch({"B1-TableDiff": s1, "B5-OracleFactors-Rule": s5}, THR, len(insts))
    assert ks["is_sanity_dryrun"] and ks["status"] == "SANITY_ONLY"

    reg = tmp_path / "registry.csv"
    d = write_run("t", "seed", {"x": 1}, {"B1-TableDiff": b1, "B5": b5},
                  {"B1-TableDiff": s1, "B5": s5}, ks, runs_root=tmp_path / "runs", registry_path=reg)
    for f in ("config_snapshot.yaml", "predictions.jsonl", "metrics_summary.json", "killswitch_report.md"):
        assert (d / f).exists()
    rows = list(csv.DictReader(reg.open(encoding="utf-8")))
    assert len(rows) == 2 and rows[0]["is_sanity_dryrun"] == "True"
    assert json.loads((d / "metrics_summary.json").read_text(encoding="utf-8"))["killswitch"]["status"] == "SANITY_ONLY"


def test_killswitch_triggers_at_full_size():
    big = {"defect_f1": 0.9, "tier2_false_alarm_rate": 0.1}
    ks = check_killswitch({"B1-TableDiff": {"defect_f1": 0.3}, "B2-DirectLLM": big}, THR, 45)
    assert ks["status"] == "STOP_METHOD_PAPER"
    ks = check_killswitch({"B1-TableDiff": {"defect_f1": 0.7}}, THR, 45)
    assert ks["status"] == "REDESIGN_DATA"


def test_pipeline_with_mock_llm_stage1(tax, cases):
    inst = cases["case_02_cdvae_selection_budget"]
    mock = MockLLMClient([json.loads(inst.gold_factor_matrix.model_dump_json())])
    pipe = AttrAuditPipeline(mock, tax)
    v = pipe.run(inst.case_id, paper=inst.paper, claim=inst.claim)
    assert v.status == "CONFOUNDED" and v.confounding_factors == ["selection_budget"]
    assert len(mock.calls) == 1 and "CDVAE" in mock.calls[0]
    assert isinstance(pipe.extract.__self__, AttrAuditPipeline) and FactorConditionMatrix
