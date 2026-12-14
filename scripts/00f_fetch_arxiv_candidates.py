"""Fetch shortlisted papers from the official arXiv API (export.arxiv.org) into git-ignored data/raw/arxiv_pdfs/.
Polite: >=3s between API calls. Records which arXiv version (v1) was downloaded; a later script verifies the content."""
from __future__ import annotations

import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT = REPO_ROOT / "data" / "raw" / "arxiv_pdfs"
UA = {"User-Agent": "attr-audit-research/0.1 (academic; contact via github Guoxiaolu227/Explain)"}
NS = {"a": "http://www.w3.org/2005/Atom"}

TITLES = {
    # tier-1 candidates (reviewer flagged unfair/confounded comparison)
    "modality_alignment": "Rethinking Modality Alignment in Multi-Modal Large Language Models",
    "nopose": "No Pose, No Problem: Surprisingly Simple 3D Gaussian Splats from Sparse Unposed Images",
    "rodimus": "Rodimus*: Breaking the Accuracy-Efficiency Trade-Off with Efficient Attentions",
    "evfsam": "EVF-SAM: Early Vision-Language Fusion for Text-Prompted Segment Anything Model",
    "dt_framedrop": "Decision Transformer under Random Frame Dropping",
    "latent_bo": "Latent Bayesian Optimization via Autoregressive Normalizing Flows",
    "vimoe": "ViMoE: An Empirical Study of Designing Vision Mixture-of-Experts",
    "whatdoyousee": "What Do You See? Enhancing Zero-Shot Image Classification with Multimodal Large Language Models",
    "westofn": "Annotation-Efficient Language Model Alignment via Diverse and Representative Response Texts",
    "skill_safe_rl": "Skill-based Safe Reinforcement Learning with Risk Planning",
    # tier-2 candidates (controlled setting by design)
    "pooling_attn": "Pooling And Attention: What Are Effective Designs For LLM-Based Embedding Models?",
    "llm_ideas": "Can LLMs Generate Novel Research Ideas? A Large-Scale Human Study with 100+ NLP Researchers",
    "adapters_adv": "Revisiting Adapters with Adversarial Training",
}


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    index = {}
    for slug, title in TITLES.items():
        pdf = OUT / f"{slug}.pdf"
        q = f'ti:"{title.replace("*", "")}"'
        try:
            r = requests.get("https://export.arxiv.org/api/query", params={"search_query": q, "max_results": 3},
                             headers=UA, timeout=60)
            time.sleep(3.0)
            if r.status_code != 200:
                print(slug, "API", r.status_code)
                index[slug] = {"title": title, "status": f"api_{r.status_code}"}
                continue
            root = ET.fromstring(r.text)
            hit = None
            for e in root.findall("a:entry", NS):
                t = " ".join((e.findtext("a:title", "", NS) or "").split())
                if norm(t).startswith(norm(title)[:60]) or norm(title).startswith(norm(t)[:60]):
                    hit = (t, e.findtext("a:id", "", NS))
                    break
            if not hit:
                print(slug, "NOT FOUND on arXiv")
                index[slug] = {"title": title, "status": "not_found"}
                continue
            aid = hit[1].rsplit("/abs/", 1)[-1]
            base = re.sub(r"v\d+$", "", aid)
            got = None
            for suffix in ("v1", ""):
                u = f"https://arxiv.org/pdf/{base}{suffix}"
                pr = requests.get(u, headers=UA, timeout=120)
                time.sleep(3.0)
                if pr.status_code == 200 and pr.content.startswith(b"%PDF"):
                    pdf.write_bytes(pr.content)
                    got = u
                    break
            print(slug, "OK" if got else "PDF FAIL", base, got, pdf.stat().st_size if got else "")
            index[slug] = {"title": title, "arxiv_title": hit[0], "arxiv_id": base, "pdf_url": got,
                           "status": "ok" if got else "pdf_fail"}
        except Exception as e:
            print(slug, "ERROR", type(e).__name__, str(e)[:150])
            index[slug] = {"title": title, "status": f"error_{type(e).__name__}"}
    (OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print("downloaded:", sum(1 for v in index.values() if v["status"] == "ok"), "/", len(index))


if __name__ == "__main__":
    sys.exit(main())
