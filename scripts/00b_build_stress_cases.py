"""Build data/seed_cases/stress_10.jsonl = the 5 idea.txt seed cases + 5 harder synthetic stress cases.

ALL stress cases (06-10) are SYNTHETIC (provenance says so); numbers are invented. They exist to stress the
pipeline (prose-buried factors, distractor sections/tables, appendix controls, auxiliary-run elimination,
masked oracle) and are NOT benchmark evidence.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from attr_audit.core.taxonomy import FactorTaxonomy  # noqa: E402
from attr_audit.data_io import load_instances, save_instances  # noqa: E402
from attr_audit.ingestion.masker import CrossSectionMasker  # noqa: E402
from attr_audit.schemas import (  # noqa: E402
    BenchmarkInstance, ClaimSpec, EvidenceSpan, ExperimentRun, FactorConditionMatrix, FactorValue,
    ParsedPaper, SectionObj, TableObj, TableRow,
)

TAX = FactorTaxonomy.from_yaml()
SEED = REPO_ROOT / "data" / "seed_cases" / "seed_cases.jsonl"
OUT = REPO_ROOT / "data" / "seed_cases" / "stress_10.jsonl"
PROV = "synthetic_stress_test - NOT real benchmark data"


def build(case_id, tier, paper_id, title, claim, sections, tables_meta, runs, gold_status, gold_confounders=(),
          gold_pairs=()):
    """runs: list of dict(run_id,label,table,metrics,factors=[(name,value,explicit,sec,quote)],appendix=False)."""
    tmeta = {t[0]: t for t in tables_meta}
    tables = {tid: TableObj(table_id=tid, caption=cap, section_id=sec, is_appendix=app) for tid, cap, sec, app in tables_meta}
    eruns = []
    for r in runs:
        cells = {"Method": r["label"]}
        facs = {}
        for name, value, explicit, sec, quote in r["factors"]:
            if explicit:
                cells[name] = value
            facs[name] = FactorValue(
                factor_name=name, category=TAX.get_category(name), value=value, is_table_explicit=explicit,
                source_span=EvidenceSpan(section_id=sec, locator=r["run_id"] if explicit else "prose",
                                         quote=quote or f"{name}={value}", is_appendix=r.get("appendix", False),
                                         source_type=("appendix_table" if r.get("appendix") else "table") if explicit
                                         else ("appendix_prose" if r.get("appendix") else "prose")))
        tables[r["table"]].rows.append(TableRow(row_id=r["run_id"], cells=cells, metrics=r["metrics"]))
        eruns.append(ExperimentRun(run_id=r["run_id"], method_label=r["label"], table_id=r["table"],
                                   metrics=r["metrics"], factors=facs, is_appendix=r.get("appendix", False)))
    for t in tables.values():
        t.columns = list(t.rows[0].cells) + list(t.rows[0].metrics) if t.rows else []
    paper = ParsedPaper(paper_id=paper_id, title=title, sections=sections, tables=list(tables.values()))
    matrix = FactorConditionMatrix(paper_id=paper_id, claim=claim, runs=eruns)
    return BenchmarkInstance(case_id=case_id, tier=tier, paper=paper, claim=claim, gold_status=gold_status,
                             gold_confounders=list(gold_confounders), gold_supporting_pairs=list(gold_pairs),
                             gold_factor_matrix=matrix, provenance=PROV)


def S(sid, title, text, app=False):
    return SectionObj(section_id=sid, title=title, text=text, is_appendix=app)


RW = S("rw", "Related Work", "Prior work explores many encoder designs, including convolutional and recurrent variants. "
       "We follow the general recipe of recent pretrained encoders and do not discuss them further here.")
CONC = S("concl", "Conclusion", "We presented a new architecture module and showed that it improves results.")
cases = list(load_instances(SEED))

# ---- 06: parameter count hidden in prose, latency table is a distractor ------------------
c6 = ClaimSpec(claim_id="c6", claim_text="Our architecture module improves F1 over the baseline.",
               target_factor="architecture_module", claimed_treatment_value="ours", baseline_control_value="baseline",
               metric_name="F1", primary_ours_run_id="Table1_Ours", primary_baseline_run_id="Table1_Base")
q_o = "Our encoder has 24 layers and 340M parameters, whereas the baseline uses the standard 12-layer, 110M-parameter encoder."
cases.append(build(
    "case_06_hidden_param_scale", "tier1_natural", "syn_param_scale", "Synthetic: bigger backbone hidden in prose", c6,
    [S("intro", "Introduction", "We propose a new architecture module for sequence labeling."), RW,
     S("model", "Model", f"We describe the module in detail. {q_o} Both models use the same tokenizer."),
     S("exp", "Experiments", "Table 1 reports F1 on the test set; Table 2 reports inference latency."), CONC],
    [("Table1", "F1 on test set", "exp", False), ("Table2", "Inference latency (ms) - distractor", "exp", False)],
    [dict(run_id="Table1_Base", label="Baseline", table="Table1", metrics={"F1": 80.5}, factors=[
        ("architecture_module", "baseline", True, "Table1", ""), ("param_count", "110M", False, "model", q_o)]),
     dict(run_id="Table1_Ours", label="Ours", table="Table1", metrics={"F1": 84.2}, factors=[
        ("architecture_module", "ours", True, "Table1", ""), ("param_count", "340M", False, "model", q_o)])],
    "CONFOUNDED", ["param_count"]))
# distractor latency table (not part of the F1 claim)
cases[-1].paper.tables[1].rows = [TableRow(row_id="Table2_Base", cells={"Method": "Baseline"}, metrics={"latency_ms": 12.0}),
                                   TableRow(row_id="Table2_Ours", cells={"Method": "Ours"}, metrics={"latency_ms": 31.0})]
cases[-1].paper.tables[1].columns = ["Method", "latency_ms"]

# ---- 07: extra back-translated data in implementation details ----------------------------
c7 = ClaimSpec(claim_id="c7", claim_text="Our loss function improves BLEU over cross-entropy training.",
               target_factor="loss_function", claimed_treatment_value="ours_loss", baseline_control_value="cross_entropy",
               metric_name="BLEU", primary_ours_run_id="Table1_Ours", primary_baseline_run_id="Table1_Base")
q7 = ("Implementation details: our model is trained on the 100K parallel pairs plus 400K synthetic back-translated pairs "
      "(500K in total); the baseline is trained on the 100K parallel pairs only.")
cases.append(build(
    "case_07_prose_data_scale", "tier1_natural", "syn_prose_data", "Synthetic: extra synthetic data in implementation details", c7,
    [S("intro", "Introduction", "We introduce a new training loss for neural machine translation."), RW,
     S("method", "Method", "The loss adds a token-level reweighting term. Everything else follows the Transformer-base recipe."),
     S("impl", "Implementation details", q7 + " We train for 50 epochs with Adam."),
     S("exp", "Results", "Our loss gives clear BLEU gains (Table 1)."), CONC],
    [("Table1", "BLEU on newstest", "exp", False)],
    [dict(run_id="Table1_Base", label="Baseline (CE)", table="Table1", metrics={"BLEU": 24.1}, factors=[
        ("loss_function", "cross_entropy", True, "Table1", ""), ("train_data_size", "100K", False, "impl", q7),
        ("train_epochs", "50", False, "impl", "We train for 50 epochs with Adam.")]),
     dict(run_id="Table1_Ours", label="Ours", table="Table1", metrics={"BLEU": 27.3}, factors=[
        ("loss_function", "ours_loss", True, "Table1", ""), ("train_data_size", "500K", False, "impl", q7),
        ("train_epochs", "50", False, "impl", "We train for 50 epochs with Adam.")])],
    "CONFOUNDED", ["train_data_size"]))

# ---- 08: matched control buried in an appendix among distractors ------------------------
c8 = ClaimSpec(claim_id="c8", claim_text="Our architecture module improves accuracy over the baseline.",
               target_factor="architecture_module", claimed_treatment_value="ours", baseline_control_value="baseline",
               metric_name="Accuracy", primary_ours_run_id="Table1_Ours", primary_baseline_run_id="Table1_Base")
q8 = "Table A2 retrains the baseline with our exact schedule (200K steps, learning rate 1e-4) for a fair comparison."
cases.append(build(
    "case_08_appendix_control_buried", "tier2_sufficient", "syn_buried_control", "Synthetic: control hidden in appendix C", c8,
    [S("intro", "Introduction", "We propose a new architecture module."), RW,
     S("exp", "Experiments", "Table 1 compares our model with the published baseline."), CONC,
     S("appA", "Appendix A: Hyperparameters", "Full hyperparameter lists for all models are in our code release.", True),
     S("appB", "Appendix B: Dataset statistics", "Table A1 lists dataset sizes.", True),
     S("appC", "Appendix C: Additional baselines", q8, True),
     S("appD", "Appendix D: Qualitative examples", "We show several qualitative examples.", True)],
    [("Table1", "Main results", "exp", False), ("TableA1", "Dataset statistics (distractor)", "appB", True),
     ("TableA2", "Baseline retrained with matched schedule", "appC", True)],
    [dict(run_id="Table1_Base", label="Baseline (published)", table="Table1", metrics={"Accuracy": 78.0}, factors=[
        ("architecture_module", "baseline", True, "Table1", ""), ("train_steps", "100K", True, "Table1", ""),
        ("learning_rate", "5e-4", True, "Table1", "")]),
     dict(run_id="Table1_Ours", label="Ours", table="Table1", metrics={"Accuracy": 83.5}, factors=[
        ("architecture_module", "ours", True, "Table1", ""), ("train_steps", "200K", True, "Table1", ""),
        ("learning_rate", "1e-4", True, "Table1", "")]),
     dict(run_id="TableA2_Base_Matched", label="Baseline (matched)", table="TableA2", metrics={"Accuracy": 79.0},
          appendix=True, factors=[
        ("architecture_module", "baseline", True, "TableA2", ""), ("train_steps", "200K", True, "TableA2", ""),
        ("learning_rate", "1e-4", True, "TableA2", "")])],
    "SUFFICIENT", [], [("Table1_Ours", "TableA2_Base_Matched")]))
cases[-1].paper.tables[1].rows = [TableRow(row_id="TableA1_Row1", cells={"Dataset": "Train"}, metrics={"size": 100000.0}),
                                   TableRow(row_id="TableA1_Row2", cells={"Dataset": "Test"}, metrics={"size": 5000.0})]
cases[-1].paper.tables[1].columns = ["Dataset", "size"]

# ---- 09: epochs already ruled out by a baseline-only run; only selection budget remains ---
c9 = ClaimSpec(claim_id="c9", claim_text="Our architecture module improves accuracy over the baseline.",
               target_factor="architecture_module", claimed_treatment_value="ours", baseline_control_value="baseline",
               metric_name="Accuracy", primary_ours_run_id="Table1_Ours", primary_baseline_run_id="Table1_Base")
q9 = "At test time our model samples 8 candidates and reports the best; the baseline outputs a single prediction."
cases.append(build(
    "case_09_partial_aux_elimination", "tier1_natural", "syn_partial_aux", "Synthetic: epochs ruled out, budget remains", c9,
    [S("intro", "Introduction", "We propose a new architecture module."), RW,
     S("setup", "Evaluation protocol", q9),
     S("exp", "Experiments", "Table 1 compares models. Table 2 shows that training the baseline for twice as many epochs does not help."), CONC],
    [("Table1", "Main results", "exp", False), ("Table2", "Baseline with longer training", "exp", False)],
    [dict(run_id="Table1_Base", label="Baseline", table="Table1", metrics={"Accuracy": 78.2}, factors=[
        ("architecture_module", "baseline", True, "Table1", ""), ("train_epochs", "50", True, "Table1", ""),
        ("selection_budget", "best-of-1", False, "setup", q9)]),
     dict(run_id="Table1_Ours", label="Ours", table="Table1", metrics={"Accuracy": 84.0}, factors=[
        ("architecture_module", "ours", True, "Table1", ""), ("train_epochs", "100", True, "Table1", ""),
        ("selection_budget", "best-of-8", False, "setup", q9)]),
     dict(run_id="Table2_Base_100e", label="Baseline (100 epochs)", table="Table2", metrics={"Accuracy": 78.1}, factors=[
        ("architecture_module", "baseline", True, "Table2", ""), ("train_epochs", "100", True, "Table2", ""),
        ("selection_budget", "best-of-1", False, "setup", q9)])],
    "CONFOUNDED", ["selection_budget"]))

# ---- 10: Tier-3 masked, two confounders with heterogeneous cost -------------------------
c10 = ClaimSpec(claim_id="c10", claim_text="Our architecture module improves BLEU over the baseline.",
                target_factor="architecture_module", claimed_treatment_value="ours", baseline_control_value="baseline",
                metric_name="BLEU", primary_ours_run_id="Table1_Ours", primary_baseline_run_id="Table1_Base")
q10 = "Giving the baseline both beam search and the full 500K training set yields 74.6 BLEU, matching our module."
full10 = build(
    "case_10_full", "tier1_natural", "syn_multi_confound", "Synthetic: two confounders, heterogeneous cost", c10,
    [S("intro", "Introduction", "We propose a new architecture module for translation."), RW,
     S("exp", "Experiments", "Table 1 is the main comparison. Table 2 gives control runs. " + q10), CONC],
    [("Table1", "Main results", "exp", False), ("Table2", "Baseline controls", "exp", False)],
    [dict(run_id="Table1_Base", label="Baseline", table="Table1", metrics={"BLEU": 70.0}, factors=[
        ("architecture_module", "baseline", True, "Table1", ""), ("decoding_strategy", "greedy", True, "Table1", ""),
        ("train_data_size", "100K", True, "Table1", "")]),
     dict(run_id="Table1_Ours", label="Ours", table="Table1", metrics={"BLEU": 75.0}, factors=[
        ("architecture_module", "ours", True, "Table1", ""), ("decoding_strategy", "beam-5", True, "Table1", ""),
        ("train_data_size", "500K", True, "Table1", "")]),
     dict(run_id="Table2_Base_beam", label="Baseline + beam-5", table="Table2", metrics={"BLEU": 72.0}, factors=[
        ("architecture_module", "baseline", True, "Table2", ""), ("decoding_strategy", "beam-5", True, "Table2", ""),
        ("train_data_size", "100K", True, "Table2", "")]),
     dict(run_id="Table2_Base_full", label="Baseline + beam-5 + 500K", table="Table2", metrics={"BLEU": 74.6}, factors=[
        ("architecture_module", "baseline", True, "Table2", ""), ("decoding_strategy", "beam-5", True, "Table2", ""),
        ("train_data_size", "500K", True, "Table2", "")])],
    "CONFOUNDED", ["decoding_strategy", "train_data_size"])
mp10, mm10, or10 = CrossSectionMasker().mask_instance(
    full10.paper, full10.gold_factor_matrix, ["Table2_Base_full"], [q10], "REFUTES_CLAIM",
    ["decoding_strategy", "train_data_size"],
    "Hidden matched control (beam-5 + 500K baseline) reaches 74.6 vs 75.0, refuting the attribution.")
mp10.sections[2].text = mp10.sections[2].text.strip()
cases.append(full10.model_copy(update={"case_id": "case_10_multi_confound_cost_hetero", "tier": "tier3_masked_oracle",
                                       "paper": mp10, "gold_factor_matrix": mm10, "hidden_oracle": or10}))

save_instances(OUT, cases)
print(f"wrote {len(cases)} cases -> {OUT}")
