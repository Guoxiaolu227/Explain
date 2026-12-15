"""Verification B: how often do real reviews complain about CROSS-PAPER baseline protocol discrepancies
(numbers copied from the baseline's paper, baseline re-run with different settings, mismatch with published results)?
Local only: scans ReviewerAblationBench full.parquet (ICLR) and reground.json (ACL/EMNLP/...). Keyword evidence only;
snippets must be read by a human to estimate precision."""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW = REPO_ROOT / "data" / "raw"

PATTERNS = {
    "copied_numbers": r"(?:copied|taken|cited|reported|borrowed|directly)\s+(?:from|in)\s+(?:the\s+)?(?:original|their|previous|prior)\s+(?:paper|work|table)",
    "rerun_baseline": r"(?:re-?run|re-?implement|re-?train|reproduc)\w*.{0,70}(?:baseline|original paper|same (?:setting|split|budget|data|protocol))",
    "cited_protocol_diff": r"(?:original paper|in their paper|official (?:code|repo|implementation)|cited paper).{0,90}(?:different|higher|lower|better|worse|resolution|epochs|split|setting|hyperparameter|preprocessing|dataset|backbone|metric|version)",
    "reported_mismatch": r"(?:discrepancy|inconsistent|mismatch|differ(?:s|ent)? from|much lower than|lower than).{0,70}(?:original|reported in|published|their paper|prior work)",
    "baseline_setup_missing": r"(?:baseline|prior method|compared method)s?.{0,60}(?:not (?:clear|specified|stated|reported)|unclear|different (?:setting|protocol|split|codebase)|how (?:were|are) .{0,30} (?:trained|evaluated|tuned))",
}
CORE = {"copied_numbers", "cited_protocol_diff", "reported_mismatch"}
RX = {k: re.compile(v, re.I | re.S) for k, v in PATTERNS.items()}


def scan(text: str) -> dict[str, str]:
    hits = {}
    for k, rx in RX.items():
        m = rx.search(text)
        if m:
            s = max(0, m.start() - 160)
            hits[k] = text[s:m.end() + 220].replace("\n", " ")
    return hits


def main():
    out = {}
    # ---- ICLR (ReviewerAblationBench full) ----
    df = pd.read_parquet(RAW / "ablation_bench" / "full.parquet").drop_duplicates("paper_title")
    per = defaultdict(set)
    strong, snippets = [], []
    for _, r in df.iterrows():
        try:
            reviews = json.loads(r["review_text"])
            reviews = reviews if isinstance(reviews, list) else [str(reviews)]
        except Exception:
            reviews = [str(r["review_text"])]
        paper_hits = {}
        best = None
        for rv in reviews:
            h = scan(rv)
            for k in h:
                paper_hits.setdefault(k, h[k])
            if len(h) >= 2 and (set(h) & CORE):
                best = h
        for k in paper_hits:
            per[k].add(r["paper_title"])
        if (set(paper_hits) & CORE and len(paper_hits) >= 2) or best:
            strong.append(r["paper_title"])
            snippets.append(("ICLR", r["paper_title"], best or paper_hits))
    out["iclr"] = {"n_papers": int(len(df)), "per_pattern": {k: len(v) for k, v in per.items()},
                   "strong_core_and_2plus": len(strong)}
    # ---- ReGround ----
    d = json.load(open(RAW / "reground" / "reground.json", encoding="utf-8"))
    per2 = defaultdict(set)
    strong2, snippets2 = set(), []
    n2 = 0
    for venue, pm in d.items():
        for pid, items in pm.items():
            n2 += 1
            for it in (items.values() if isinstance(items, dict) else items):
                h = scan(it.get("review", ""))
                for k in h:
                    per2[k].add((venue, pid))
                if len(h) >= 2 and (set(h) & CORE):
                    if (venue, pid) not in strong2:
                        snippets2.append(("ACL", f"{venue}/{pid[:8]}", h, it.get("rebuttal", "")[:420].replace("\n", " ")))
                    strong2.add((venue, pid))
    out["reground"] = {"n_papers": n2, "per_pattern": {k: len(v) for k, v in per2.items()},
                       "strong_core_and_2plus": len(strong2)}
    print(json.dumps(out, indent=2))
    shown = 0
    print("\n######## ICLR snippets (strong) ########")
    for src, title, h in snippets[:12]:
        print(f"\n[{src}] {title[:90]}")
        for k, s in list(h.items())[:2]:
            print(f"   ({k}) ...{s[:380]}")
        shown += 1
    print("\n######## ACL/EMNLP snippets (strong) ########")
    for src, title, h, reb in snippets2[:8]:
        print(f"\n[{src}] {title}")
        for k, s in list(h.items())[:2]:
            print(f"   ({k}) ...{s[:380]}")
        print(f"   REBUTTAL: {reb[:300]}")
    (REPO_ROOT / "data" / "processed").mkdir(parents=True, exist_ok=True)
    (REPO_ROOT / "data" / "processed" / "cross_paper_supply.json").write_text(
        json.dumps({"counts": out, "iclr_snips": [(a, b, c) for a, b, c in snippets[:40]],
                    "acl_snips": snippets2[:40]}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
