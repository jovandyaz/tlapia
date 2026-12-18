"""Synthetic eval cases. Every dataset file starts with a `{"_synthetic": true}` header line."""

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from tlapia.domain.claim import ClaimExtraction, ClaimInput

DATASETS_DIR = Path(__file__).resolve().parents[3] / "evals" / "datasets"
DATASET_V1 = DATASETS_DIR / "claims_v1.jsonl"


class EvalCase(BaseModel):
    model_config = ConfigDict(frozen=True)

    input: ClaimInput
    expected: ClaimExtraction
    tags: frozenset[str]


def load_cases(path: Path) -> tuple[EvalCase, ...]:
    lines = path.read_text(encoding="utf-8").splitlines()
    header = json.loads(lines[0])
    if header.get("_synthetic") is not True:
        raise ValueError(f"{path} is not marked synthetic")
    return tuple(EvalCase.model_validate_json(line) for line in lines[1:] if line.strip())
