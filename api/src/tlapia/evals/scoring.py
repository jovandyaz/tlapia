"""Field-level scoring that separates a missed value from an invented one."""

import unicodedata
from enum import StrEnum

from pydantic import BaseModel

from tlapia.domain.claim import ClaimExtraction, Locale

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


_SPANISH_WORDS = frozenset({"el", "la", "los", "las", "del", "por", "con", "se", "una", "y"})
_ENGLISH_WORDS = frozenset(
    {
        "the",
        "a",
        "an",
        "and",
        "was",
        "of",
        "with",
        "from",
        "were",
        "about",
        "has",
        "to",
        "for",
        "is",
        "on",
    }
)


def summary_matches_locale(summary: str | None, locale: Locale) -> bool:
    """Cheap language check: enough to catch a summary written in the wrong language."""
    if not summary:
        return False
    words = {word.strip(".,;:!?()\"'").casefold() for word in summary.split()}
    spanish = len(words & _SPANISH_WORDS)
    english = len(words & _ENGLISH_WORDS)
    return spanish > english if locale is Locale.ES_MX else english > spanish
