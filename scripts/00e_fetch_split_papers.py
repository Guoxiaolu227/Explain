"""Download the PDFs of the ReviewerAblationBench dev split (paper_source URLs) and extract text. Needs network."""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd
import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
from attr_audit.ingestion.pdf_parser import pdf_to_text  # noqa: E402

RAW = REPO_ROOT / "data" / "raw"
UA = {"User-Agent": "Mozilla/5.0 (research; attr-audit)"}


def main(split: str = "dev"):
    df = pd.read_parquet(RAW / "ablation_bench" / f"{split}.parquet")
    (RAW / f"pdfs_{split}").mkdir(parents=True, exist_ok=True)
    (RAW / f"text_{split}").mkdir(parents=True, exist_ok=True)
    ok = 0
    for i, (_, r) in enumerate(df.iterrows()):
        pdf = RAW / f"pdfs_{split}" / f"{i:03d}.pdf"
        if not pdf.exists():
            try:
                resp = requests.get(r["paper_source"], headers=UA, timeout=90)
                if resp.status_code != 200 or not resp.content.startswith(b"%PDF"):
                    print(i, "FAIL", resp.status_code, r["paper_source"][:80])
                    continue
                pdf.write_bytes(resp.content)
            except Exception as e:
                print(i, "FAIL", type(e).__name__, str(e)[:100])
                continue
            time.sleep(0.5)
        try:
            text, n = pdf_to_text(pdf)
            (RAW / f"text_{split}" / f"{i:03d}.txt").write_text(text, encoding="utf-8")
            print(i, "ok", n, "pages", len(text), "chars", r["paper_title"][:60])
            ok += 1
        except Exception as e:
            print(i, "PARSE FAIL", type(e).__name__, str(e)[:100])
    print("done", ok, "/", len(df))


if __name__ == "__main__":
    main(*(sys.argv[1:2] or ["dev"]))
