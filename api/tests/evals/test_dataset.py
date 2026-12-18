import json
from pathlib import Path

from tlapia.domain.claim import Locale
from tlapia.domain.validation import ValidatedClaim, validate_extraction
from tlapia.evals.dataset import DATASET_V1, load_cases

REQUIRED_TAGS = {
    "relative-date",
    "amount-in-words",
    "amount-separators",
    "missing-policy",
    "mixed-language",
    "injury",
    "non-claim-inquiry",
}


def test_dataset_is_marked_synthetic() -> None:
    first_line = Path(DATASET_V1).read_text(encoding="utf-8").splitlines()[0]
    assert json.loads(first_line)["_synthetic"] is True


def test_dataset_balance() -> None:
    cases = load_cases(DATASET_V1)
    by_locale = [case.input.locale for case in cases]
    assert by_locale.count(Locale.ES_MX) >= 12
    assert by_locale.count(Locale.EN) >= 12


def test_required_tags_present() -> None:
    tags: set[str] = set().union(*(case.tags for case in load_cases(DATASET_V1)))
    assert tags >= REQUIRED_TAGS


def test_claim_ids_are_unique() -> None:
    ids = [case.input.claim_id for case in load_cases(DATASET_V1)]
    assert len(ids) == len(set(ids))


def test_expected_values_pass_validation() -> None:
    for case in load_cases(DATASET_V1):
        result = validate_extraction(case.expected, case.input)
        assert isinstance(result, ValidatedClaim), case.input.claim_id
