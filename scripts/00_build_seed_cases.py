"""Build data/seed_cases/seed_cases.jsonl from the five examples in idea.txt.

IMPORTANT: these are hand-modeled structures to unit-test the logic. Metric numbers for the CDVAE case and the
appendix case are PLACEHOLDERS (idea.txt gives none). They are NOT experimental evidence.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from attr_audit.core.taxonomy import FactorTaxonomy  # noqa: E402
from attr_audit.ingestion.masker import CrossSectionMasker  # noqa: E402
from attr_audit.schemas import (  # noqa: E402
    BenchmarkInstance, ClaimSpec, EvidenceSpan, ExperimentRun, FactorConditionMatrix, FactorValue,
    ParsedPaper, SectionObj, TableObj, TableRow,
)

TAX = FactorTaxonomy.from_yaml()
OUT = REPO_ROOT / "data" / "seed_cases" / "seed_cases.jsonl"


def fv(name, value, sec, loc, quote="", explicit=True, appendix=False):
    st = ("appendix_table" if appendix else "table") if explicit else ("appendix_prose" if appendix else "prose")
    return name, FactorValue(
        factor_name=name, category=TAX.get_category(name), value=value,
        source_span=EvidenceSpan(section_id=sec, locator=loc, quote=quote or f"{name}={value}",
                                 is_appendix=appendix, source_type=st),
        is_table_explicit=explicit)


def run(run_id, label, table_id, metrics, factors, appendix=False):
    return ExperimentRun(run_id=run_id, method_label=label, table_id=table_id, metrics=metrics,
                         factors=dict(factors), is_appendix=appendix)


def row(rid, cells, metrics):
    return TableRow(row_id=rid, cells=cells, metrics=metrics)


cases: list[BenchmarkInstance] = []

# ---- case 01: toy attention confound -------------------------------------------------
claim1 = ClaimSpec(
    claim_id="c1", claim_text="The proposed attention mechanism significantly improves model performance.",
    target_factor="attention_module", claimed_treatment_value="new", baseline_control_value="original",
    metric_name="Accuracy", primary_ours_run_id="Table1_Ours", primary_baseline_run_id="Table1_Baseline")
paper1 = ParsedPaper(
    paper_id="toy_attention", title="Toy: a new attention module",
    sections=[SectionObj(section_id="s1", title="Results",
                         text="The proposed attention mechanism significantly improves model performance.")],
    tables=[TableObj(table_id="Table1", caption="Main results", section_id="s1",
                     columns=["Method", "attention", "training_data", "epochs", "Accuracy"], rows=[
        row("Table1_Baseline", {"Method": "Baseline", "attention": "original", "training_data": "100K", "epochs": "50"}, {"Accuracy": 82.1}),
        row("Table1_Ours", {"Method": "Ours", "attention": "new", "training_data": "200K", "epochs": "100"}, {"Accuracy": 86.7}),
    ])])
m1 = FactorConditionMatrix(paper_id="toy_attention", claim=claim1, runs=[
    run("Table1_Baseline", "Baseline", "Table1", {"Accuracy": 82.1}, [
        fv("attention_module", "original", "Table1", "Table1_Baseline"),
        fv("train_data_size", "100K", "Table1", "Table1_Baseline"),
        fv("train_epochs", "50", "Table1", "Table1_Baseline")]),
    run("Table1_Ours", "Ours", "Table1", {"Accuracy": 86.7}, [
        fv("attention_module", "new", "Table1", "Table1_Ours"),
        fv("train_data_size", "200K", "Table1", "Table1_Ours"),
        fv("train_epochs", "100", "Table1", "Table1_Ours")]),
])
cases.append(BenchmarkInstance(
    case_id="case_01_toy_attention", tier="toy_sanity", paper=paper1, claim=claim1, gold_status="CONFOUNDED",
    gold_confounders=["train_data_size", "train_epochs"], gold_factor_matrix=m1,
    provenance="idea.txt section 3.1 toy example (exact numbers from idea.txt)."))

# ---- case 02: CDVAE selection budget (real case A, structure only) --------------------
claim2 = ClaimSpec(
    claim_id="c2", claim_text="Our method significantly outperforms the baseline on the generation success rate.",
    target_factor="generative_method", claimed_treatment_value="CDVAE", baseline_control_value="baseline",
    metric_name="success_rate", primary_ours_run_id="Table1_CDVAE", primary_baseline_run_id="Table1_Baseline")
quote_b10 = "For each target, CDVAE samples 10 candidates and the best one is reported."
quote_b1 = "The baseline generates a single candidate per target."
paper2 = ParsedPaper(
    paper_id="cdvae_openreview", title="Crystal Diffusion VAE for Periodic Material Generation (structure only)",
    sections=[SectionObj(section_id="sec4_1", title="Evaluation protocol", text=f"{quote_b10} {quote_b1}")],
    tables=[TableObj(table_id="Table1", caption="Success rate", section_id="sec4_1", columns=["Method", "success_rate"], rows=[
        row("Table1_Baseline", {"Method": "Baseline"}, {"success_rate": 0.40}),
        row("Table1_CDVAE", {"Method": "CDVAE"}, {"success_rate": 0.60}),
    ])])
m2 = FactorConditionMatrix(paper_id="cdvae_openreview", claim=claim2, runs=[
    run("Table1_Baseline", "Baseline", "Table1", {"success_rate": 0.40}, [
        fv("generative_method", "baseline", "Table1", "Table1_Baseline"),
        fv("selection_budget", "best-of-1", "sec4_1", "para1", quote_b1, explicit=False)]),
    run("Table1_CDVAE", "CDVAE", "Table1", {"success_rate": 0.60}, [
        fv("generative_method", "CDVAE", "Table1", "Table1_CDVAE"),
        fv("selection_budget", "best-of-10", "sec4_1", "para1", quote_b10, explicit=False)]),
])
cases.append(BenchmarkInstance(
    case_id="case_02_cdvae_selection_budget", tier="tier1_natural", paper=paper2, claim=claim2,
    gold_status="CONFOUNDED", gold_confounders=["selection_budget"], gold_factor_matrix=m2,
    rebuttal_note="Per idea.txt: authors later let the baseline also pick best of 10; success rate became 'close' (qualitative; raw numbers not yet obtained).",
    provenance="idea.txt real case A (OpenReview CDVAE). Metric values are PLACEHOLDERS; verify against the original PDF/reviews before any reporting."))

# ---- case 03: Adapt-and-Adjust full (interaction already discussed) --------------------
claim3 = ClaimSpec(
    claim_id="c3", claim_text="mBERT improves character error rate.", target_factor="mbert",
    claimed_treatment_value="with", baseline_control_value="without", metric_name="CER", higher_is_better=False,
    primary_ours_run_id="Table2_BS_mbert", primary_baseline_run_id="Table2_MT", author_discusses_interaction=True)
quote_int = "The effect of mBERT depends on the training setting: it slightly hurts under MT but helps under BS."
paper3 = ParsedPaper(
    paper_id="adapt_and_adjust", title="Adapt-and-Adjust (structure only)",
    sections=[SectionObj(section_id="sec5", title="Analysis", text=f"We ablate mBERT. {quote_int}")],
    tables=[TableObj(table_id="Table2", caption="CER (lower is better)", section_id="sec5",
                     columns=["setting", "mbert", "CER"], rows=[
        row("Table2_MT", {"setting": "MT", "mbert": "without"}, {"CER": 17.9}),
        row("Table2_MT_mbert", {"setting": "MT", "mbert": "with"}, {"CER": 18.1}),
        row("Table2_BS", {"setting": "BS", "mbert": "without"}, {"CER": 17.9}),
        row("Table2_BS_mbert", {"setting": "BS", "mbert": "with"}, {"CER": 17.8}),
    ])])


def r3(rid, label, setting, mb, cer):
    return run(rid, label, "Table2", {"CER": cer}, [
        fv("training_setting", setting, "Table2", rid), fv("mbert", mb, "Table2", rid)])


m3 = FactorConditionMatrix(paper_id="adapt_and_adjust", claim=claim3, runs=[
    r3("Table2_MT", "MT", "MT", "without", 17.9), r3("Table2_MT_mbert", "MT+mBERT", "MT", "with", 18.1),
    r3("Table2_BS", "BS", "BS", "without", 17.9), r3("Table2_BS_mbert", "BS+mBERT", "BS", "with", 17.8)])
cases.append(BenchmarkInstance(
    case_id="case_03_adapt_adjust_full", tier="tier2_sufficient", paper=paper3, claim=claim3,
    gold_status="INTERACTION_QUALIFIED", gold_confounders=[],
    gold_supporting_pairs=[("Table2_BS_mbert", "Table2_BS"), ("Table2_MT_mbert", "Table2_MT")],
    gold_factor_matrix=m3,
    rebuttal_note="idea.txt: authors already discuss the setting-dependent effect; NOT an attribution error.",
    provenance="idea.txt real case B, Table 2 values from idea.txt."))

# ---- case 04: Tier-3 masked version of case 03 ---------------------------------------
mp4, mm4, oracle4 = CrossSectionMasker().mask_instance(
    paper3, m3, mask_run_ids=["Table2_MT_mbert", "Table2_BS"], mask_prose_quotes=[quote_int],
    outcome_effect="QUALIFIES_CLAIM", expected_discriminative_factors=["training_setting"],
    summary="Hidden rows show mBERT hurts under MT (18.1 vs 17.9) and helps only under BS (17.8 vs 17.9).")
mm4.claim = mm4.claim.model_copy(update={"author_discusses_interaction": False})
mp4 = mp4.model_copy(update={"paper_id": "adapt_and_adjust_masked"})
mm4 = mm4.model_copy(update={"paper_id": "adapt_and_adjust_masked"})
cases.append(BenchmarkInstance(
    case_id="case_04_adapt_adjust_masked", tier="tier3_masked_oracle", paper=mp4, claim=mm4.claim,
    gold_status="CONFOUNDED", gold_confounders=["training_setting"], gold_factor_matrix=mm4, hidden_oracle=oracle4,
    provenance="Programmatic masking of case_03 (rows MT+mBERT and BS + prose discussion hidden)."))

# ---- case 05: appendix already contains the matched control ----------------------------
claim5 = ClaimSpec(
    claim_id="c5", claim_text="Our attention module improves accuracy.", target_factor="attention_module",
    claimed_treatment_value="new", baseline_control_value="original", metric_name="Accuracy",
    primary_ours_run_id="Table1_Ours", primary_baseline_run_id="Table1_Base")
paper5 = ParsedPaper(
    paper_id="toy_appendix_control", title="Toy: matched control lives in the appendix",
    sections=[SectionObj(section_id="s1", title="Results", text="Ours improves accuracy (Table 1)."),
              SectionObj(section_id="appA", title="Additional baselines", is_appendix=True,
                         text="Table A1 reports the original attention trained for 100 epochs, matching our budget.")],
    tables=[TableObj(table_id="Table1", caption="Main", section_id="s1", columns=["Method", "attention", "epochs", "Accuracy"], rows=[
                row("Table1_Base", {"Method": "Baseline", "attention": "original", "epochs": "50"}, {"Accuracy": 80.0}),
                row("Table1_Ours", {"Method": "Ours", "attention": "new", "epochs": "100"}, {"Accuracy": 85.0})]),
            TableObj(table_id="TableA1", caption="Equal-budget baseline", section_id="appA", is_appendix=True,
                     columns=["Method", "attention", "epochs", "Accuracy"], rows=[
                row("TableA1_Baseline_100e", {"Method": "Baseline", "attention": "original", "epochs": "100"}, {"Accuracy": 82.0})])])
m5 = FactorConditionMatrix(paper_id="toy_appendix_control", claim=claim5, runs=[
    run("Table1_Base", "Baseline", "Table1", {"Accuracy": 80.0}, [
        fv("attention_module", "original", "Table1", "Table1_Base"), fv("train_epochs", "50", "Table1", "Table1_Base")]),
    run("Table1_Ours", "Ours", "Table1", {"Accuracy": 85.0}, [
        fv("attention_module", "new", "Table1", "Table1_Ours"), fv("train_epochs", "100", "Table1", "Table1_Ours")]),
    run("TableA1_Baseline_100e", "Baseline-100e", "TableA1", {"Accuracy": 82.0}, [
        fv("attention_module", "original", "TableA1", "TableA1_Baseline_100e", appendix=True),
        fv("train_epochs", "100", "TableA1", "TableA1_Baseline_100e", appendix=True)], appendix=True),
])
cases.append(BenchmarkInstance(
    case_id="case_05_appendix_sufficient", tier="tier2_sufficient", paper=paper5, claim=claim5,
    gold_status="SUFFICIENT", gold_supporting_pairs=[("Table1_Ours", "TableA1_Baseline_100e")], gold_factor_matrix=m5,
    provenance="Synthetic structure modeled on idea.txt Tier-2 description; numbers are placeholders."))

OUT.parent.mkdir(parents=True, exist_ok=True)
with OUT.open("w", encoding="utf-8") as f:
    for c in cases:
        f.write(c.model_dump_json() + "\n")
print(f"wrote {len(cases)} cases -> {OUT}")
