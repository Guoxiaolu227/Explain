import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from attr_audit.core.taxonomy import FactorTaxonomy  # noqa: E402
from attr_audit.data_io import load_instances  # noqa: E402

SEED = ROOT / "data" / "seed_cases" / "seed_cases.jsonl"


@pytest.fixture(scope="session")
def tax():
    return FactorTaxonomy.from_yaml()


@pytest.fixture(scope="session")
def cases():
    return {i.case_id: i for i in load_instances(SEED)}
