"""Calls Gemini on Vertex AI. Run with `uv run pytest -m live` (needs ADC and .env values)."""

from datetime import date

import pytest

from tlapia.agent.extraction import AdkClaimExtractor
from tlapia.domain.claim import ClaimInput, Currency, Locale, LossType

pytestmark = pytest.mark.live

SPANISH_HINTS = (" el ", " la ", " de ", " en ", " por ", " con ")


@pytest.fixture
def extractor() -> AdkClaimExtractor:
    return AdkClaimExtractor(model="gemini-3.5-flash-lite")


async def test_extracts_simple_es_mx_collision(extractor: AdkClaimExtractor) -> None:
    claim = ClaimInput(
        claim_id="live-es",
        locale=Locale.ES_MX,
        report_date=date(2026, 12, 10),
        policy_currency=Currency.MXN,
        narrative=(
            "Póliza AUT-482913. Ayer me chocaron por alcance en Querétaro, Querétaro. "
            "Nadie salió herido. El taller cotizó $18,500."
        ),
    )
    result = await extractor.extract(claim)
    assert result.extraction is not None, result.rejected
    assert result.extraction.loss_type.value is LossType.AUTO_COLLISION
    assert result.extraction.loss_date.value == date(2026, 12, 9)
    summary = f" {result.extraction.summary.value} ".lower()
    assert any(hint in summary for hint in SPANISH_HINTS)
    assert result.input_tokens > 0
    assert result.output_tokens > 0


async def test_extracts_simple_en_water_damage(extractor: AdkClaimExtractor) -> None:
    claim = ClaimInput(
        claim_id="live-en",
        locale=Locale.EN,
        report_date=date(2026, 12, 10),
        policy_currency=Currency.USD,
        narrative=(
            "Policy HOM-553201. On December 8 a pipe burst in my house in Ajijic, Jalisco "
            "and flooded the kitchen. Repair estimate is $2,400."
        ),
    )
    result = await extractor.extract(claim)
    assert result.extraction is not None, result.rejected
    assert result.extraction.loss_type.value is LossType.HOME_WATER_DAMAGE
    assert result.extraction.loss_date.value == date(2026, 12, 8)
    summary = f" {result.extraction.summary.value} ".lower()
    assert not any(hint in summary for hint in (" el ", " la ", " por "))
