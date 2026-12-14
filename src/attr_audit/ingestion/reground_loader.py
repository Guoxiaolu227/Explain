"""Mine candidate review/rebuttal pairs from ReGround (reground.json: venue -> paper_id -> [ {review, rebuttal, aligned} ]).

Keyword hits are *candidates only* (known false positives); every candidate needs human review before entering a tier.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

PATTERNS = {
    "ablation": re.compile(r"\bablat", re.I),
    "fair_comparison": re.compile(r"fair(?:ly)? compar|unfair|same (?:budget|setting|training|data|number of)|apples[- ]to[- ]apples", re.I),
    "confound": re.compile(r"confound|isolat|attribut|disentangl|due to (?:the )?(?:more|additional|larger|longer)|rather than the", re.I),
    "budget": re.compile(r"best[- ]of[- ]\d+|top[- ]k|\d+ (?:samples|candidates)|compute budget|training budget|more (?:data|epochs|parameters)", re.I),
}
POINTS_TO_EXISTING = re.compile(
    r"(?:as (?:shown|reported|described) in|see|refer to|already (?:in|included|reported|shown))\s+(?:the\s+)?"
    r"(?:table|tab\.|section|sec\.|appendix|figure|fig\.)\s*[\w.\-]*", re.I)


def load_reground(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def mine_candidates(reground_path: str | Path) -> dict:
    data = load_reground(reground_path)
    papers_by_pattern: dict[str, set] = defaultdict(set)
    tier1: list[dict] = []
    tier2: list[dict] = []
    papers = 0
    for venue, pmap in data.items():
        for pid, items in pmap.items():
            papers += 1
            if isinstance(items, dict):  # real schema: paper -> {review_hash: {review, rebuttal, aligned}}
                items = list(items.values())
            for i, it in enumerate(items):
                review, rebuttal = it.get("review", ""), it.get("rebuttal", "")
                hits = [k for k, p in PATTERNS.items() if p.search(review)]
                for k in hits:
                    papers_by_pattern[k].add((venue, pid))
                if not hits or not (set(hits) & {"fair_comparison", "confound", "budget"}):
                    continue
                rec = {"venue": venue, "paper_id": pid, "item_idx": i, "hits": hits,
                       "review": review[:600], "rebuttal": rebuttal[:600],
                       "n_aligned": len(it.get("aligned", []))}
                if it.get("aligned") and POINTS_TO_EXISTING.search(rebuttal):
                    tier2.append(rec)
                else:
                    tier1.append(rec)
    return {
        "n_papers": papers,
        "papers_by_pattern": {k: len(v) for k, v in papers_by_pattern.items()},
        "tier1_candidates": tier1,
        "tier2_candidates": tier2,
    }
