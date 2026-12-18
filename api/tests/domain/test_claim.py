from datetime import date

import pytest
from pydantic import ValidationError

from tlapia.domain.claim import (
    BoolField,
    ClaimExtraction,
    Currency,
    DateField,
    Locale,
    LossType,
    LossTypeField,
    Money,
    MoneyField,
    TextField,
)


def make_extraction() -> ClaimExtraction:
    return ClaimExtraction(
        policy_number=TextField(value="AUT-123456", confidence=0.9),
        loss_date=DateField(value=date(2026, 12, 1), confidence=0.8),
        loss_type=LossTypeField(value=LossType.AUTO_COLLISION, confidence=0.95),
        city=TextField(value="Querétaro", confidence=0.9),
        state=TextField(value="Querétaro", confidence=0.9),
        estimated_loss=MoneyField(
            value=Money(amount_minor=1_500_000, currency=Currency.MXN), confidence=0.7
        ),
        injuries=BoolField(value=False, confidence=0.9),
        police_report=BoolField(value=None, confidence=0.2),
        third_party_involved=BoolField(value=True, confidence=0.8),
        summary=TextField(value="Choque por alcance en avenida.", confidence=0.9),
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
