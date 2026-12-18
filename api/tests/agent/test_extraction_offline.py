import json
from datetime import date

from tests.factories import make_extraction
from tests.fakes import FakeLlm
from tlapia.agent.extraction import AdkClaimExtractor
from tlapia.domain.claim import ClaimInput, Currency, Locale
from tlapia.domain.validation import RejectReason

CLAIM = ClaimInput(
    claim_id="c-1",
    locale=Locale.ES_MX,
    report_date=date(2026, 12, 10),
    policy_currency=Currency.MXN,
    narrative="...",
)


def payload_with(path: tuple[str, ...], value: object) -> str:
    data = make_extraction().model_dump(mode="json")
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return json.dumps(data)


async def extract(payload: str):  # noqa: ANN201
    return await AdkClaimExtractor(model=FakeLlm(model="fake", payload=payload)).extract(CLAIM)


async def test_valid_output_is_extracted() -> None:
    result = await extract(json.dumps(make_extraction().model_dump(mode="json")))
    assert result.extraction == make_extraction()
    assert (result.input_tokens, result.output_tokens, result.model) == (10, 5, "fake")


async def test_confidence_out_of_range_is_schema_invalid() -> None:
    result = await extract(payload_with(("city", "confidence"), 1.7))
    assert result.rejected is not None
    assert result.rejected.reasons == (RejectReason.SCHEMA_INVALID,)


async def test_negative_amount_is_schema_invalid() -> None:
    result = await extract(payload_with(("estimated_loss", "value", "amount_minor"), -5))
    assert result.rejected is not None
    assert result.rejected.reasons == (RejectReason.SCHEMA_INVALID,)


async def test_non_json_output_is_schema_invalid() -> None:
    result = await extract("sorry, I cannot help")
    assert result.rejected is not None
    assert result.rejected.reasons == (RejectReason.SCHEMA_INVALID,)


async def test_future_loss_date_is_rejected_by_rules() -> None:
    result = await extract(payload_with(("loss_date", "value"), "2027-01-01"))
    assert result.rejected is not None
    assert RejectReason.LOSS_DATE_AFTER_REPORT in result.rejected.reasons
