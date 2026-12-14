"""Download real public sources into git-ignored data/raw/. Needs network. Prints sizes/schema; never prints secrets."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW = REPO_ROOT / "data" / "raw"
UA = {"User-Agent": "Mozilla/5.0 (research; attr-audit)"}


def get(url, dest: Path, binary=True):
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        r = requests.get(url, headers=UA, timeout=120)
        print(f"GET {url} -> {r.status_code} ({len(r.content)} bytes)")
        if r.status_code == 200:
            dest.write_bytes(r.content)
            return True
    except Exception as e:
        print(f"GET {url} FAILED: {type(e).__name__}: {str(e)[:200]}")
    return False


def main():
    get("https://openreview.net/references/pdf?id=ipUXLgc7Tr", RAW / "pdfs" / "cdvae.pdf")
    get("https://api.openreview.net/notes?forum=03RLpj-tc_", RAW / "openreview" / "cdvae_notes.json")
    get("https://api2.openreview.net/notes?forum=03RLpj-tc_", RAW / "openreview" / "cdvae_notes_v2.json")
    get("https://openreview.net/references/pdf?id=O4Lhg3V8n-", RAW / "pdfs" / "adapt_and_adjust.pdf")
    for br in ("main", "master"):
        if get(f"https://raw.githubusercontent.com/UKPLab/emnlp2026-reground/{br}/reground.json",
               RAW / "reground" / "reground.json"):
            break
    try:
        from huggingface_hub import HfApi, hf_hub_download
        files = HfApi().list_repo_files("ai-coscientist/reviewer-ablation-bench", repo_type="dataset")
        print("HF files:", files)
        for f in files:
            if f.endswith((".parquet", ".json", ".jsonl", ".csv")):
                p = hf_hub_download("ai-coscientist/reviewer-ablation-bench", f, repo_type="dataset",
                                    local_dir=str(RAW / "ablation_bench"))
                print("downloaded", p, Path(p).stat().st_size)
    except Exception as e:
        print(f"HF download FAILED: {type(e).__name__}: {str(e)[:300]}")
    for p in sorted(RAW.rglob("*")):
        if p.is_file():
            print(f"{p.relative_to(RAW)}  {p.stat().st_size}")


if __name__ == "__main__":
    sys.exit(main())
