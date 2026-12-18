"""Claim domain types. Enum values and field names are language-neutral (English)."""

from datetime import date
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class Locale(StrEnum):
    ES_MX = "es-MX"
    EN = "en"


class LossType(StrEnum):
    AUTO_COLLISION = "AUTO_COLLISION"
    AUTO_THEFT = "AUTO_THEFT"
    HOME_WATER_DAMAGE = "HOME_WATER_DAMAGE"
    HOME_FIRE = "HOME_FIRE"
    HOME_THEFT = "HOME_THEFT"
    OTHER = "OTHER"


class Currency(StrEnum):
    MXN = "MXN"
    USD = "USD"


Confidence = Annotated[float, Field(ge=0.0, le=1.0)]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)


class Money(_Frozen):
    """An amount in minor units (cents), never a float."""

    amount_minor: Annotated[int, Field(ge=0)]
    currency: Currency


class TextField(_Frozen):
    value: str | None
    confidence: Confidence


class DateField(_Frozen):
    value: date | None
    confidence: Confidence


class BoolField(_Frozen):
    value: bool | None
    confidence: Confidence


class MoneyField(_Frozen):
    value: Money | None
    confidence: Confidence


class LossTypeField(_Frozen):
    value: LossType | None
    confidence: Confidence


class ClaimExtraction(_Frozen):
    """What the model reads from a narrative. Holds no direct identifiers (names, CURP, RFC)."""

    policy_number: TextField
    loss_date: DateField
    loss_type: LossTypeField
    city: TextField
    state: TextField
    estimated_loss: MoneyField
    injuries: BoolField
    police_report: BoolField
    third_party_involved: BoolField
    summary: TextField


class ClaimInput(_Frozen):
    claim_id: str
    locale: Locale
    report_date: date
    policy_currency: Currency
    narrative: str
