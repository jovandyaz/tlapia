from datetime import date

import pytest

from tests.factories import make_extraction
from tlapia.domain.claim import (
    ClaimExtraction,
    ClaimInput,
    Currency,
    DateField,
    Locale,
    MoneyField,
    TextField,
)
from tlapia.domain.validation import (
    ExtractionRejected,
    RejectReason,
    ValidatedClaim,
    ValidationWarning,
    parse_amount,
    validate_extraction,
)

REPORT_DATE = date(2026, 12, 10)


def claim(currency: Currency = Currency.MXN) -> ClaimInput:
    return ClaimInput(
        claim_id="c-1",
        locale=Locale.ES_MX,
        report_date=REPORT_DATE,
        policy_currency=currency,
        narrative="...",
    )


def with_loss_date(value: date) -> ClaimExtraction:
    return make_extraction().model_copy(
        update={"loss_date": DateField(value=value, confidence=0.9)}
    )


def reasons(result: ValidatedClaim | ExtractionRejected) -> tuple[RejectReason, ...]:
    assert isinstance(result, ExtractionRejected)
    return result.reasons


def test_future_loss_date_rejected() -> None:
    result = validate_extraction(with_loss_date(date(2026, 12, 11)), claim())
    assert RejectReason.LOSS_DATE_AFTER_REPORT in reasons(result)


def test_loss_date_older_than_a_year_rejected() -> None:
    result = validate_extraction(with_loss_date(date(2025, 12, 9)), claim())
    assert RejectReason.LOSS_DATE_TOO_OLD in reasons(result)


def test_currency_differing_from_policy_is_a_warning() -> None:
    result = validate_extraction(make_extraction(), claim(Currency.USD))
    assert isinstance(result, ValidatedClaim)
    assert result.warnings == (ValidationWarning.CURRENCY_DIFFERS_FROM_POLICY,)
    assert result.extraction.estimated_loss == make_extraction().estimated_loss


def test_confident_null_is_a_warning() -> None:
    extraction = make_extraction().model_copy(
        update={"loss_date": DateField(value=None, confidence=0.9)}
    )
    result = validate_extraction(extraction, claim())
    assert isinstance(result, ValidatedClaim)
    assert ValidationWarning.CONFIDENT_NULL in result.warnings


def test_low_confidence_null_has_no_warning() -> None:
    extraction = make_extraction().model_copy(
        update={"loss_date": DateField(value=None, confidence=0.3)}
    )
    result = validate_extraction(extraction, claim())
    assert isinstance(result, ValidatedClaim)
    assert result.warnings == ()


def test_empty_summary_rejected() -> None:
    extraction = make_extraction().model_copy(
        update={"summary": TextField(value="  ", confidence=0.9)}
    )
    assert RejectReason.EMPTY_SUMMARY in reasons(validate_extraction(extraction, claim()))


def test_valid_extraction_passes() -> None:
    result = validate_extraction(make_extraction(), claim())
    assert isinstance(result, ValidatedClaim)
    assert result.extraction == make_extraction()


def test_unknown_amount_is_not_a_currency_mismatch() -> None:
    extraction = make_extraction().model_copy(
        update={"estimated_loss": MoneyField(value=None, confidence=0.1)}
    )
    assert isinstance(validate_extraction(extraction, claim(Currency.USD)), ValidatedClaim)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("$15,000", 1_500_000),
        ("15.000 pesos", 1_500_000),
        ("15k", 1_500_000),
        ("15 mil", 1_500_000),
        ("$1,250.50", 125_050),
        ("sin monto", None),
    ],
)
def test_parse_amount(text: str, expected: int | None) -> None:
    assert parse_amount(text) == expected


def test_schema_invalid_model_output_is_rejected() -> None:
    from tlapia.domain.validation import validate_model_output

    result = validate_model_output({"policy_number": {"value": "x", "confidence": 2.0}}, claim())
    assert reasons(result) == (RejectReason.SCHEMA_INVALID,)


def test_valid_model_output_is_validated() -> None:
    from tlapia.domain.validation import validate_model_output

    output = make_extraction().model_dump()
    assert isinstance(validate_model_output(output, claim()), ValidatedClaim)
