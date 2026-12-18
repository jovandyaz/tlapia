import pytest
from pydantic import ValidationError

from tests.factories import make_extraction
from tlapia.domain.claim import (
    ClaimExtraction,
    Currency,
    Locale,
    Money,
    TextField,
)


def test_money_rejects_negative() -> None:
    with pytest.raises(ValidationError):
        Money(amount_minor=-1, currency=Currency.MXN)


@pytest.mark.parametrize("confidence", [1.2, -0.1])
def test_confidence_out_of_range_rejected(confidence: float) -> None:
    with pytest.raises(ValidationError):
        TextField(value="x", confidence=confidence)


def test_claim_extraction_roundtrips_json() -> None:
    extraction = make_extraction()
    assert ClaimExtraction.model_validate_json(extraction.model_dump_json()) == extraction


def test_models_are_frozen() -> None:
    extraction = make_extraction()
    with pytest.raises(ValidationError):
        extraction.summary = TextField(value="otro", confidence=0.5)  # type: ignore[misc]


def test_locale_values() -> None:
    assert {locale.value for locale in Locale} == {"es-MX", "en"}
