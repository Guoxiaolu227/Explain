"""Build the REAL full-paper pilot set from locally downloaded PDFs.

Gold labels: AI-annotated (this assistant + 4 read-only sub-agents), single annotator per paper, grounded in verbatim
quotes from the paper text; NOT human-verified. `quote_verified` records whether each quote was found verbatim
(whitespace-normalized) in the parsed PDF text. Cases 06-... may share a paper with a different claim.
Outputs: data/processed/real_pilot.jsonl (git-ignored full text) and data/benchmark/real_pilot_manifest.json (tracked,
metadata + short quotes only).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from attr_audit.data_io import save_instances  # noqa: E402
from attr_audit.ingestion.pdf_parser import parse_pdf, pdf_to_text  # noqa: E402
from attr_audit.schemas import BenchmarkInstance, ClaimSpec  # noqa: E402

RAW = REPO_ROOT / "data" / "raw"
PDF = {"cdvae": RAW / "pdfs" / "cdvae.pdf", "adapt_and_adjust": RAW / "pdfs" / "adapt_and_adjust.pdf"}
for s in ["nopose", "rodimus", "evfsam", "dt_framedrop", "latent_bo", "whatdoyousee", "westofn", "skill_safe_rl",
          "pooling_attn", "adapters_adv"]:
    PDF[s] = RAW / "arxiv_pdfs" / f"{s}.pdf"

T1, T2 = "tier1_natural", "tier2_sufficient"
C, S, I = "CONFOUNDED", "SUFFICIENT", "INTERACTION_QUALIFIED"

CASES = [
    dict(id="r01_cdvae_propopt", paper="cdvae", tier=T1, gold=C, conf=["selection_budget"],
         claim="CDVAE significantly outperforms Cond-DFC-VAE in property optimization success rate (Table 3).",
         target="generative_model", treat="CDVAE", ctrl="Cond-DFC-VAE", metric="success rate (SR5)", hib=True,
         quotes=["We use an independently trained property predictor to select the best one from the 10 decoded materials.",
                 "Cond-DFC-VAE is a conditional VAE so we directly condition on the target property for sampling optimized materials"],
         reviewer="(idea.txt case A; OpenReview thread not retrievable) author method selects best of 10 candidates, control used one", conf_level="medium"),
    dict(id="r02_dt_framedrop", paper="dt_framedrop", tier=T1, gold=C, conf=["training_data_access", "online_environment_interaction"],
         claim="DeFog (offline Decision Transformer with train-time frame masking and drop-span embedding) outperforms the online RL baselines TD3 and RLRD under severe frame-drop rates.",
         target="frame_dropping_training_method", treat="DeFog", ctrl="online TD3 / RLRD", metric="average return under frame drop", hib=True,
         quotes=["We note that TD3 also has the privilege to interact with the environment.",
                 "We note that the online methods such as RLRD and TD3 are trained directly in the environment."],
         reviewer="I don't think the comparison between online RL methods like TD3 / RLRD and DT / DeFog is fair.", conf_level="medium"),
    dict(id="r03_skill_safe_rl", paper="skill_safe_rl", tier=T1, gold=C, conf=["pretrain_corpus", "action_space_abstraction", "planning_compute"],
         claim="SSkP (skill-based policy with a PU-learned skill risk predictor and risk planning) outperforms Recovery RL, SMBPO and CPQ in reward versus safety violations on four MuJoCo environments.",
         target="skill_risk_planning_component", treat="SSkP", ctrl="Recovery RL / SMBPO / CPQ", metric="PtR/#V", hib=True,
         quotes=["SSkP learns the skill model and the skill risk predictor from the offline demonstration data and deploys them to support the online safe RL policy learning.",
                 "A fixed horizon length H = 10 for skill action sequences is used in the experiments."],
         reviewer="It's thus hard to judge whether the use of skills is the real reason for the difference in performance or the use of planning in every environment step.", conf_level="medium"),
    dict(id="r04_nopose_vs_mvsplat", paper="nopose", tier=T1, gold=C, conf=["pretrain_corpus"],
         claim="NoPoSplat achieves better novel view synthesis quality than the pose-required baselines such as pixelSplat and MVSplat (Table 1).",
         target="architecture_module", treat="NoPoSplat", ctrl="pixelSplat / MVSplat", metric="PSNR", hib=True,
         quotes=["We initialize the encoder/decoder and Gaussian center head with the weights from MASt3R, while the remaining layers are initialized randomly."],
         reviewer="Otherwise, we cannot tell whether the performance gain comes from better model design or using larger and high-quality data", conf_level="low"),
    dict(id="r05_rodimus_scale", paper="rodimus", tier=T1, gold=C, conf=["param_count", "compute_budget", "pretrain_corpus"],
         claim="Rodimus+ models outperform Mamba2 and other recurrent models on downstream zero-shot tasks at the larger scales of Table 2.",
         target="architecture_module", treat="Rodimus", ctrl="Mamba2", metric="average zero-shot accuracy", hib=True,
         quotes=["the training corpora for these models may still differ"],
         reviewer="Such differences make it difficult to understand if the improvement comes from the proposed gating design or from pure increase in capacity.", conf_level="medium"),
    dict(id="r06_evfsam_tab2", paper="evfsam", tier=T1, gold=C, conf=["train_data_size", "backbone_model"],
         claim="EVF-SAM outperforms previous state-of-the-art referring segmentation methods such as LISA and PSALM (Table 2).",
         target="architecture_module", treat="EVF-SAM", ctrl="LISA / PSALM", metric="cIoU", hib=True,
         quotes=["EVF-SAM obtains better performance with less training data."],
         reviewer="The experiments in Tab. 2 are done using different training data, which makes fair comparison difficult.", conf_level="medium"),
    dict(id="r07_adapt_adjust_mbert", paper="adapt_and_adjust", tier=T2, gold=I, conf=[],
         claim="Adding multilingual BERT (mBERT) improves multilingual speech recognition character error rate.",
         target="mbert", treat="with mBERT", ctrl="without mBERT", metric="average CER", hib=False,
         quotes=["The performance of mBERT depends heavily on the quality of acoustic models.",
                 "Without adapters and logit adjustments, the improvement over BS is marginal and mBERT performance is even worse if standard multilingual training is used."],
         reviewer="", conf_level="medium"),
    dict(id="r08_westofn", paper="westofn", tier=T2, gold=I, conf=[],
         claim="At a fixed annotation budget, AEPO (selecting diverse and representative responses) yields DPO models with higher reward than the West-of-N strategy.",
         target="response_selection_strategy", treat="AEPO", ctrl="West-of-N", metric="Eurus reward score", hib=True,
         quotes=["We do not claim that AEPO outperforms WoN in every situation. WoN is an effective strategy when an abundance of annotations is available.",
                 "we reduce the number of instructions for WoN to 2/N so that the number of required annotations is the same as for AEPO."],
         reviewer="The authors use fewer prompts for West-of-N, which could unfairly disadvantage its performance", conf_level="medium"),
    dict(id="r09_pooling", paper="pooling_attn", tier=T2, gold=S, conf=[],
         claim="With bidirectional attention, multi-layer trainable pooling outperforms last-layer trainable pooling for LLM-based embedding models on MTEB.",
         target="pooling_strategy", treat="multi-layer trainable pooling", ctrl="last-layer trainable pooling", metric="MTEB average", hib=True,
         quotes=["Since the models are trained on the same dataset but differ in either pooling or attention strategy, this approach allows us to isolate the impact of these strategies and ensures a fair comparison between them."],
         reviewer="Investigating simpler versions of the model, such as training the attention matrix on only the last layer's output, could help isolate the benefits of incorporating multiple layers.", conf_level="medium"),
    dict(id="r10_adapters", paper="adapters_adv", tier=T2, gold=S, conf=[],
         claim="When co-training ViT-B16 on clean and adversarial inputs, adding domain-specific adapter parameters (separate classification tokens) improves clean accuracy over a fully shared co-trained network.",
         target="adapter_parameters", treat="with domain-specific adapters", ctrl="fully shared parameters", metric="ImageNet top-1 clean accuracy", hib=True,
         quotes=["a fully shared VIT-B16 trained with the co-training loss Eq. 1 fails to retain any robustness."],
         reviewer="", conf_level="medium"),
    dict(id="r11_latent_bo", paper="latent_bo", tier=T2, gold=S, conf=[],
         claim="SeqFlow, the invertible autoregressive normalizing flow with complete reconstruction, yields better latent Bayesian optimization performance than a flow model with a lossy BiLSTM mapping (TextFlow).",
         target="mapping_function", treat="SeqFlow", ctrl="TextFlow", metric="Guacamol objective score", hib=True,
         quotes=["Both models utilize a same Normalizing Flow (NF) framework.",
                 "Although TextFlow has more parameters, our SeqFlow model resolves the value discrepancy problem, resulting in higher optimization performance."],
         reviewer="the current comparisons to baselines do not prove the hypothesis to be correct because the experiment is confounded by all the other differing implementation choices in those baselines.", conf_level="medium"),
    dict(id="r12_whatdoyousee", paper="whatdoyousee", tier=T2, gold=S, conf=[],
         claim="Fusing Gemini-Pro generated image descriptions and initial predictions with the CLIP image feature improves zero-shot ImageNet top-1 accuracy over the CLIP ViT-L/14 image feature alone.",
         target="mllm_generated_features", treat="CLIP + MLLM features", ctrl="CLIP image feature only", metric="ImageNet top-1", hib=True,
         quotes=["CLIP (ViT-L/14) [3] 65.1 87.6 54.3 86.8 61.2 65.1 46.7 83.4 87.9 37.3"],
         reviewer="which leads to an unfair advantage", conf_level="medium"),
    dict(id="r13_rodimus_ctrl", paper="rodimus", tier=T2, gold=S, conf=[],
         claim="Rodimus (data-dependent tempered selection) achieves better downstream zero-shot average accuracy than Mamba2 when trained from scratch with the same configuration.",
         target="gating_mechanism", treat="Rodimus", ctrl="Mamba2", metric="average zero-shot accuracy", hib=True,
         quotes=["for a fair comparison."],
         reviewer="", conf_level="medium"),
    dict(id="r14_evfsam_fusion", paper="evfsam", tier=T2, gold=S, conf=[],
         claim="Early vision-language fusion inside the multimodal encoder gives better text-prompted SAM segmentation than late fusion with the same encoder.",
         target="fusion_mechanism", treat="early fusion", ctrl="late fusion (concat)", metric="cIoU on RefCOCO testA", hib=True,
         quotes=["We train all models for 15k iterations"],
         reviewer="", conf_level="medium"),
    dict(id="r15_nopose_space", paper="nopose", tier=T2, gold=S, conf=[],
         claim="Predicting Gaussians directly in a canonical space (NoPoSplat) gives better novel view synthesis than transform-then-fuse prediction of per-view Gaussians.",
         target="gaussian_output_space", treat="canonical space", ctrl="transform-then-fuse", metric="PSNR", hib=True,
         quotes=["For fair comparisons, both methods use the same backbone and head but differ in the prediction of Gaussian space."],
         reviewer="", conf_level="medium"),
]


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def main():
    out_inst, manifest = [], []
    cache: dict[str, tuple] = {}
    for c in CASES:
        slug = c["paper"]
        if slug not in cache:
            paper = parse_pdf(PDF[slug], slug, title=slug)
            text, n_pages = pdf_to_text(PDF[slug])
            cache[slug] = (paper, norm(text), n_pages)
        paper, ntext, n_pages = cache[slug]
        verified = [norm(q) in ntext for q in c["quotes"]]
        claim = ClaimSpec(claim_id=c["id"], claim_text=c["claim"], target_factor=c["target"],
                          claimed_treatment_value=c["treat"], baseline_control_value=c["ctrl"],
                          metric_name=c["metric"], higher_is_better=c["hib"], author_discusses_interaction=False)
        inst = BenchmarkInstance(
            case_id=c["id"], tier=c["tier"], paper=paper.model_copy(update={"paper_id": f"{slug}"}), claim=claim,
            gold_status=c["gold"], gold_confounders=c["conf"], gold_factor_matrix=None,
            provenance=f"real paper PDF ({slug}); AI-annotated gold ({c['conf_level']} confidence), not human-verified")
        out_inst.append(inst)
        body = sum(len(s.text) for s in paper.sections if not s.title.lower().startswith(("references", "bibliography")))
        manifest.append(dict(case_id=c["id"], paper=slug, tier=c["tier"], gold_status=c["gold"],
                             gold_confounders=c["conf"], claim=c["claim"], target_factor=c["target"],
                             n_pages=n_pages, n_chars_no_refs=body, annotation_confidence=c["conf_level"],
                             evidence_quotes=c["quotes"], quote_verified=verified, reviewer_quote=c["reviewer"],
                             source=("OpenReview references/pdf" if slug in ("cdvae", "adapt_and_adjust") else "arXiv v1 PDF")))
        print(f"{c['id']:24s} {c['tier']:15s} {c['gold']:22s} pages={n_pages:3d} chars_noref={body:6d} quotes_verified={verified}")
    save_instances(REPO_ROOT / "data" / "processed" / "real_pilot.jsonl", out_inst)
    mp = REPO_ROOT / "data" / "benchmark" / "real_pilot_manifest.json"
    mp.parent.mkdir(parents=True, exist_ok=True)
    mp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    assert all(not i.claim.author_discusses_interaction for i in out_inst)
    print(f"wrote {len(out_inst)} cases; positives(CONFOUNDED)={sum(c['gold']==C for c in CASES)}")


if __name__ == "__main__":
    main()
