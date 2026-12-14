import json

import pytest

from attr_audit.baselines import OracleFactorRuleBaseline, TableDiffBaseline
from attr_audit.core.factor_aligner import align_matrix
from attr_audit.core.identifiability_solver import IdentifiabilitySolver
from attr_audit.data_io import load_instances
from attr_audit.evaluation import evaluate_predictions
from attr_audit.evaluation.equivalence_checker import is_discriminative_proposal
from attr_audit.llm.client import _strip_json_fences, resolve_provider_config
from attr_audit.schemas import (AuditVerdict, ControlProposal, ExperimentRun, ExtractedRunsPayload,
                                FactorConditionMatrix, FactorValue)

from conftest import ROOT


def test_pdf_parser_keeps_appendix_after_references():
    from attr_audit.ingestion.pdf_parser import parse_text
    from attr_audit.llm.render import render_paper
    text = ("Title\nABSTRACT\nWe study X.\n1\nINTRODUCTION\nIntro text.\n2\nMETHOD\nMethod text.\n"
            "REFERENCES\nSmith, J. A paper. 2020.\nDoe, A. Another. 2021.\n13\n"
            "A\nMORE EXPERIMENTAL ANALYSIS\nTextFlow baseline row.\nB\nSECOND APPENDIX\nMore text.\n")
    p = parse_text(text, 5, "t")
    out = render_paper(p)
    assert "Smith, J. A paper" not in out and "Doe, A." not in out
    assert "TextFlow baseline row" in out and "More text" in out
    assert any(s.is_appendix and "MORE EXPERIMENTAL" in s.title for s in p.sections)
    assert not any(s.is_appendix for s in p.sections if "INTRODUCTION" in s.title)


def test_resolve_deepseek(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "k-test")
    monkeypatch.delenv("DEEPSEEK_BASE_URL", raising=False)
    key, url, env = resolve_provider_config("deepseek-flash")
    assert key == "k-test" and url == "https://api.deepseek.com" and env == "DEEPSEEK_API_KEY"
    key, url, env = resolve_provider_config("gpt-4.1", api_key=None)
    assert env == "OPENAI_API_KEY"


def test_strip_json_fences():
    assert _strip_json_fences('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert _strip_json_fences('Here you go: {"a": {"b": 2}} thanks') == '{"a": {"b": 2}}'


def test_schema_coercions():
    fv = FactorValue(factor_name="epochs", value=100, category="weird")
    assert fv.value == "100" and fv.category == "other" and fv.source_span.section_id == ""
    r = ExperimentRun(run_id="r", metrics={"acc": "86.7", "note": "n/a"})
    assert r.metrics == {"acc": 86.7}
    v = AuditVerdict(status=" confounded ", supporting_contrast_pairs=[["a", "b"], ["x"]],
                     minimal_experiments=[{"interventions": {"epochs": 100}, "cost_score": None}])
    assert v.status == "CONFOUNDED" and v.supporting_contrast_pairs == [("a", "b")]
    assert v.minimal_experiments[0].interventions == {"epochs": "100"}


def test_align_matrix_normalizes(tax, cases):
    inst = cases["case_01_toy_attention"]
    payload = ExtractedRunsPayload(runs=[
        ExperimentRun(run_id="a", factors={"epochs": FactorValue(factor_name="epochs", value="50")})])
    m = align_matrix(FactorConditionMatrix(paper_id="p", claim=inst.claim, runs=payload.runs), tax)
    assert "train_epochs" in m.runs[0].factors and m.runs[0].factors["train_epochs"].category == "train_budget"


def test_equivalence_accepts_base_run_plus_interventions(tax, cases):
    inst = cases["case_01_toy_attention"]
    p = ControlProposal(proposal_id="x", base_run_id="Table1_Ours", target_factor_value="new",
                        interventions={"data_size": "100K", "epochs": "50"})
    ok, rem = is_discriminative_proposal(p, inst.gold_factor_matrix, ["train_data_size", "train_epochs"], tax)
    assert ok, rem
    p2 = ControlProposal(proposal_id="y", base_run_id="Table1_Baseline", target_factor_value="original",
                         interventions={"epochs": "100"})  # only epochs aligned, data still differs
    ok2, rem2 = is_discriminative_proposal(p2, inst.gold_factor_matrix, ["train_data_size", "train_epochs"], tax)
    assert not ok2


@pytest.fixture(scope="module")
def stress():
    return load_instances(ROOT / "data" / "seed_cases" / "stress_10.jsonl")


def test_stress_suite_oracle_is_perfect(tax, stress):
    assert len(stress) == 10
    vs = [OracleFactorRuleBaseline(tax).run(i) for i in stress]
    s = evaluate_predictions(stress, vs, tax)
    assert s["defect_f1"] == 1.0 and s["tier2_false_alarm_rate"] == 0.0 and s["status_accuracy"] == 1.0
    assert s["confounder_f1"] == 1.0 and s["discriminative_validity_rate"] == 1.0
    assert s["tier3_oracle_alignment_rate"] == 1.0


def test_case09_epochs_ruled_out_by_aux_run(tax, stress):
    inst = next(i for i in stress if i.case_id == "case_09_partial_aux_elimination")
    v = IdentifiabilitySolver(tax).audit(inst.gold_factor_matrix, inst.case_id)
    assert v.status == "CONFOUNDED" and v.confounding_factors == ["selection_budget"]


def test_case10_cheapest_design_and_masking(tax, stress):
    inst = next(i for i in stress if i.case_id.startswith("case_10"))
    v = IdentifiabilitySolver(tax).audit(inst.gold_factor_matrix, inst.case_id)
    assert set(v.confounding_factors) == {"decoding_strategy", "train_data_size"}
    assert v.minimal_experiments[0].proposal_id == "P2_ours_to_base"
    blob = json.dumps([s.text for s in inst.paper.sections]) + json.dumps(
        [r.model_dump() for t in inst.paper.tables for r in t.rows])
    assert "74.6" not in blob


def test_b1_on_stress_fails_as_designed(tax, stress):
    vs = {i.case_id: TableDiffBaseline(tax).run(i) for i in stress}
    assert vs["case_06_hidden_param_scale"].status == "SUFFICIENT"       # prose-buried
    assert vs["case_07_prose_data_scale"].status == "SUFFICIENT"         # prose-buried
    assert vs["case_08_appendix_control_buried"].status == "CONFOUNDED"  # false alarm
