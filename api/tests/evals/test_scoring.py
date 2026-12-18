from tests.factories import make_extraction
from tlapia.domain.claim import Locale, TextField
from tlapia.evals.scoring import FieldOutcome, score_case, summary_matches_locale


def test_hallucinated_policy_number_scored_as_hallucination() -> None:
    expected = make_extraction().model_copy(
        update={"policy_number": TextField(value=None, confidence=1.0)}
    )
    predicted = make_extraction()
    assert score_case(expected, predicted)["policy_number"] is FieldOutcome.HALLUCINATION


def test_missing_value_scored_as_miss() -> None:
    predicted = make_extraction().model_copy(
        update={"policy_number": TextField(value=None, confidence=0.2)}
    )
    assert score_case(make_extraction(), predicted)["policy_number"] is FieldOutcome.MISS


def test_wrong_value_scored_as_wrong() -> None:
    predicted = make_extraction().model_copy(
        update={"policy_number": TextField(value="AUT-000000", confidence=0.9)}
    )
    assert score_case(make_extraction(), predicted)["policy_number"] is FieldOutcome.WRONG


def test_accent_and_case_insensitive_text_match() -> None:
    predicted = make_extraction().model_copy(
        update={"city": TextField(value="queretaro", confidence=0.9)}
    )
    assert score_case(make_extraction(), predicted)["city"] is FieldOutcome.CORRECT


def test_summary_is_not_exact_scored() -> None:
    assert "summary" not in score_case(make_extraction(), make_extraction())


def test_spanish_summary_matches_es_mx() -> None:
    assert summary_matches_locale("Choque por alcance en la avenida.", Locale.ES_MX)
    assert not summary_matches_locale("The car was hit from behind.", Locale.ES_MX)


def test_english_summary_matches_en() -> None:
    assert summary_matches_locale("A broken hose flooded the laundry room.", Locale.EN)
    assert not summary_matches_locale("Se rompió la manguera de la lavadora.", Locale.EN)


def test_missing_summary_does_not_match() -> None:
    assert not summary_matches_locale(None, Locale.EN)
