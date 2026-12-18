from datetime import date

from tlapia.agent.prompts import build_instruction
from tlapia.domain.claim import ClaimInput, Currency, Locale


def claim(locale: Locale) -> ClaimInput:
    return ClaimInput(
        claim_id="c-1",
        locale=locale,
        report_date=date(2026, 12, 10),
        policy_currency=Currency.MXN,
        narrative="...",
    )


def test_prompt_states_report_date() -> None:
    assert "2026-12-10" in build_instruction(claim(Locale.ES_MX))


def test_prompt_requires_summary_in_claim_locale() -> None:
    assert "Mexican Spanish" in build_instruction(claim(Locale.ES_MX))
    assert "in English" in build_instruction(claim(Locale.EN))


def test_prompt_forbids_inventing_values() -> None:
    instruction = build_instruction(claim(Locale.EN))
    assert "null" in instruction
    assert "Never invent" in instruction


def test_prompt_states_policy_currency_and_minor_units() -> None:
    instruction = build_instruction(claim(Locale.EN))
    assert "MXN" in instruction
    assert "minor units" in instruction


def test_prompt_requires_official_spanish_place_names() -> None:
    assert "Ciudad de México" in build_instruction(claim(Locale.EN))
