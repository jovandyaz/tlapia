"""Business rules applied to every model extraction. Code decides; the model only reads."""

import re
from datetime import timedelta
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, ValidationError

from tlapia.domain.claim import ClaimExtraction, ClaimInput

MAX_LOSS_AGE = timedelta(days=365)


class RejectReason(StrEnum):
    LOSS_DATE_AFTER_REPORT = "LOSS_DATE_AFTER_REPORT"
    LOSS_DATE_TOO_OLD = "LOSS_DATE_TOO_OLD"
    EMPTY_SUMMARY = "EMPTY_SUMMARY"
    SCHEMA_INVALID = "SCHEMA_INVALID"


class ValidationWarning(StrEnum):
    """Accepted, but the adjuster should look: the claim is not rejected."""

    CURRENCY_DIFFERS_FROM_POLICY = "CURRENCY_DIFFERS_FROM_POLICY"
    CONFIDENT_NULL = "CONFIDENT_NULL"


MAX_NULL_CONFIDENCE = 0.5


class ValidatedClaim(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)

    extraction: ClaimExtraction
    warnings: tuple[ValidationWarning, ...] = ()


class ExtractionRejected(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)

    reasons: tuple[RejectReason, ...]


def validate_extraction(
    extraction: ClaimExtraction, claim: ClaimInput
) -> ValidatedClaim | ExtractionRejected:
    reasons: list[RejectReason] = []
    warnings: list[ValidationWarning] = []

    loss_date = extraction.loss_date.value
    if loss_date is not None:
        if loss_date > claim.report_date:
            reasons.append(RejectReason.LOSS_DATE_AFTER_REPORT)
        elif claim.report_date - loss_date > MAX_LOSS_AGE:
            reasons.append(RejectReason.LOSS_DATE_TOO_OLD)

    amount = extraction.estimated_loss.value
    if amount is not None and amount.currency != claim.policy_currency:
        # A claimant may quote a repair in another currency; keep the amount for the adjuster.
        warnings.append(ValidationWarning.CURRENCY_DIFFERS_FROM_POLICY)

    fields = (getattr(extraction, name) for name in ClaimExtraction.model_fields)
    if any(f.value is None and f.confidence > MAX_NULL_CONFIDENCE for f in fields):
        warnings.append(ValidationWarning.CONFIDENT_NULL)

    summary = extraction.summary.value
    if summary is None or not summary.strip():
        reasons.append(RejectReason.EMPTY_SUMMARY)

    if reasons:
        return ExtractionRejected(reasons=tuple(reasons))
    return ValidatedClaim(extraction=extraction, warnings=tuple(warnings))


def validate_model_output(output: object, claim: ClaimInput) -> ValidatedClaim | ExtractionRejected:
    """Parse raw model output, then apply the business rules."""
    try:
        extraction = ClaimExtraction.model_validate(output)
    except ValidationError:
        return ExtractionRejected(reasons=(RejectReason.SCHEMA_INVALID,))
    return validate_extraction(extraction, claim)


_AMOUNT = re.compile(r"(\d[\d.,]*)\s*(k|mil)?\b", re.IGNORECASE)


def _to_decimal(number: str) -> Decimal:
    """Resolve `,` and `.` as thousands or decimal separators."""
    if "," in number and "." in number:
        decimal_sep = "," if number.rfind(",") > number.rfind(".") else "."
        thousands_sep = "." if decimal_sep == "," else ","
        return Decimal(number.replace(thousands_sep, "").replace(decimal_sep, "."))
    for sep in (",", "."):
        if sep in number:
            groups = number.split(sep)
            if all(len(group) == 3 for group in groups[1:]):
                return Decimal(number.replace(sep, ""))
            return Decimal(number.replace(sep, "."))
    return Decimal(number)


def parse_amount(text: str) -> int | None:
    """Parse a digit-based amount into minor units. Number words are the model's job."""
    match = _AMOUNT.search(text)
    if match is None:
        return None
    value = _to_decimal(match.group(1).rstrip(".,"))
    if match.group(2) is not None:
        value *= 1000
    return int((value * 100).to_integral_value())
