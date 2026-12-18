"""Field-level scoring that separates a missed value from an invented one."""

import unicodedata
from enum import StrEnum

from pydantic import BaseModel

from tlapia.domain.claim import ClaimExtraction

SCORED_FIELDS: tuple[str, ...] = tuple(
    name for name in ClaimExtraction.model_fields if name != "summary"
)


class FieldOutcome(StrEnum):
    CORRECT = "CORRECT"
    MISS = "MISS"
    HALLUCINATION = "HALLUCINATION"
    WRONG = "WRONG"


def _normalize(value: object) -> object:
    if isinstance(value, str):
        decomposed = unicodedata.normalize("NFKD", value.casefold().strip())
        return "".join(char for char in decomposed if not unicodedata.combining(char))
    if isinstance(value, BaseModel):
        return value.model_dump()
    return value


def _value_of(extraction: ClaimExtraction, field: str) -> object:
    return getattr(extraction, field).value


def score_field(expected: object, predicted: object) -> FieldOutcome:
    if expected is None:
        return FieldOutcome.CORRECT if predicted is None else FieldOutcome.HALLUCINATION
    if predicted is None:
        return FieldOutcome.MISS
    return (
        FieldOutcome.CORRECT
        if _normalize(expected) == _normalize(predicted)
        else FieldOutcome.WRONG
    )


def score_case(expected: ClaimExtraction, predicted: ClaimExtraction) -> dict[str, FieldOutcome]:
    return {
        field: score_field(_value_of(expected, field), _value_of(predicted, field))
        for field in SCORED_FIELDS
    }
