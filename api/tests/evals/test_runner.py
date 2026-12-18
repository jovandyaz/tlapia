from datetime import UTC, datetime
from pathlib import Path

from tlapia.domain.claim import ClaimInput
from tlapia.domain.validation import ExtractionRejected, RejectReason
from tlapia.evals.dataset import DATASET_V1, EvalCase, load_cases
from tlapia.evals.runner import SMOKE_CASE_IDS, run_eval, write_report
from tlapia.ports import ExtractionResult

CASES = load_cases(DATASET_V1)
GOLD = {case.input.claim_id: case for case in CASES}


class GoldExtractor:
    """Returns the gold answer: a perfect extractor."""

    async def extract(self, claim: ClaimInput) -> ExtractionResult:
        return ExtractionResult(
            extraction=GOLD[claim.claim_id].expected,
            rejected=None,
            input_tokens=100,
            output_tokens=50,
            latency_ms=10,
            model="fake-gold",
        )


class RejectingExtractor:
    async def extract(self, claim: ClaimInput) -> ExtractionResult:
        return ExtractionResult(
            extraction=None,
            rejected=ExtractionRejected(reasons=(RejectReason.EMPTY_SUMMARY,)),
            input_tokens=100,
            output_tokens=50,
            latency_ms=10,
            model="fake-reject",
        )


async def test_runner_with_fake_extractor_reports_perfect_scores() -> None:
    report = await run_eval(CASES, GoldExtractor())
    assert report.overall_accuracy == 1.0
    assert report.hallucination_rate == 0.0
    assert set(report.per_locale_accuracy.values()) == {1.0}
    assert report.cases == len(CASES)
    assert report.input_tokens == 100 * len(CASES)


async def test_runner_counts_rejections() -> None:
    report = await run_eval(CASES, RejectingExtractor())
    assert report.rejected == len(CASES)
    assert report.overall_accuracy < 1.0


async def test_smoke_subset_has_eight_balanced_cases() -> None:
    report = await run_eval(CASES, GoldExtractor(), subset="smoke")
    assert report.cases == 8 == len(SMOKE_CASE_IDS)
    smoke: list[EvalCase] = [GOLD[cid] for cid in SMOKE_CASE_IDS]
    assert sum(case.input.locale == "es-MX" for case in smoke) == 4


async def test_report_includes_model_sha_and_date(tmp_path: Path) -> None:
    report = await run_eval(CASES, GoldExtractor())
    assert report.model == "fake-gold"
    assert len(report.git_sha) >= 7
    assert report.run_date == datetime.now(UTC).date()
    path = write_report(report, tmp_path)
    assert path.name.startswith(f"{report.run_date.isoformat()}-fake-gold-{report.git_sha}")
    assert path.read_text(encoding="utf-8").startswith("{")
