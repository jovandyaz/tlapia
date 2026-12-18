"""Runs an extractor over eval cases and aggregates what it got right, missed or invented."""

import asyncio
import statistics
import subprocess
from collections import Counter, defaultdict
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from tlapia.evals.dataset import EvalCase
from tlapia.evals.scoring import (
    SCORED_FIELDS,
    FieldOutcome,
    score_case,
    score_field,
    summary_matches_locale,
)
from tlapia.ports import ClaimExtractor, ExtractionResult

SMOKE_CASE_IDS: tuple[str, ...] = ("es01", "es03", "es07", "es08", "en01", "en03", "en05", "en07")
CONCURRENCY = 4
_EMPTY_RESULT = ExtractionResult(
    extraction=None, rejected=None, input_tokens=0, output_tokens=0, latency_ms=0, model="none"
)


class CaseResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    claim_id: str
    locale: str
    outcomes: dict[str, FieldOutcome]
    rejected: bool
    error: str | None = None
    summary_locale_ok: bool
    warnings: tuple[str, ...] = ()
    latency_ms: int


class EvalReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    model: str
    git_sha: str
    run_date: date
    subset: str | None
    cases: int
    overall_accuracy: float
    field_accuracy: dict[str, float]
    per_locale_accuracy: dict[str, float]
    hallucination_rate: float
    rejected: int
    errored: int
    summary_locale_ok_rate: float
    warnings: dict[str, int]
    input_tokens: int
    output_tokens: int
    latency_p50_ms: float
    latency_p95_ms: float
    mean_confidence_correct: float | None
    mean_confidence_wrong: float | None
    results: tuple[CaseResult, ...]


def git_sha() -> str:
    completed = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
    )
    return completed.stdout.strip()


def _outcomes(case: EvalCase, result: ExtractionResult) -> dict[str, FieldOutcome]:
    if result.extraction is None:
        # A rejected or empty extraction predicted nothing: gold values count as misses.
        return {
            field: score_field(getattr(case.expected, field).value, None) for field in SCORED_FIELDS
        }
    return score_case(case.expected, result.extraction)


def _rate(outcomes: Sequence[FieldOutcome]) -> float:
    return sum(o is FieldOutcome.CORRECT for o in outcomes) / len(outcomes) if outcomes else 0.0


def _mean(values: Sequence[float]) -> float | None:
    return statistics.fmean(values) if values else None


def _percentile(values: Sequence[int], pct: float) -> float:
    if len(values) < 2:
        return float(values[0]) if values else 0.0
    return statistics.quantiles(values, n=100, method="inclusive")[int(pct) - 1]


async def run_eval(
    cases: Sequence[EvalCase], extractor: ClaimExtractor, *, subset: str | None = None
) -> EvalReport:
    selected = [c for c in cases if subset != "smoke" or c.input.claim_id in SMOKE_CASE_IDS]
    semaphore = asyncio.Semaphore(CONCURRENCY)

    async def run_one(case: EvalCase) -> ExtractionResult | str:
        """One failing case (quota, network, adapter bug) must not discard the paid run."""
        async with semaphore:
            try:
                return await extractor.extract(case.input)
            except Exception as exc:
                return f"{type(exc).__name__}: {exc}"

    attempts = await asyncio.gather(*(run_one(case) for case in selected))
    results = [a for a in attempts if isinstance(a, ExtractionResult)]

    case_results: list[CaseResult] = []
    by_field: dict[str, list[FieldOutcome]] = defaultdict(list)
    by_locale: dict[str, list[FieldOutcome]] = defaultdict(list)
    hallucination_slots: list[FieldOutcome] = []
    confidence_correct: list[float] = []
    confidence_wrong: list[float] = []

    for case, attempt in zip(selected, attempts, strict=True):
        error = attempt if isinstance(attempt, str) else None
        result = attempt if isinstance(attempt, ExtractionResult) else _EMPTY_RESULT
        outcomes = _outcomes(case, result)
        locale = case.input.locale.value
        # An errored case measured the infrastructure, not the model: keep it out of the scores.
        for field, outcome in outcomes.items() if error is None else ():
            by_field[field].append(outcome)
            by_locale[locale].append(outcome)
            if getattr(case.expected, field).value is None:
                hallucination_slots.append(outcome)
            if result.extraction is not None:
                confidence = getattr(result.extraction, field).confidence
                target = confidence_correct if outcome is FieldOutcome.CORRECT else confidence_wrong
                target.append(confidence)
        case_results.append(
            CaseResult(
                claim_id=case.input.claim_id,
                locale=locale,
                outcomes=outcomes,
                rejected=result.rejected is not None,
                error=error,
                summary_locale_ok=summary_matches_locale(
                    result.extraction.summary.value if result.extraction else None,
                    case.input.locale,
                ),
                warnings=tuple(w.value for w in result.warnings),
                latency_ms=result.latency_ms,
            )
        )

    all_outcomes = [o for outcomes in by_field.values() for o in outcomes]
    latencies = [r.latency_ms for r in results]
    return EvalReport(
        model=results[0].model if results else "none",
        git_sha=git_sha(),
        run_date=datetime.now(UTC).date(),
        subset=subset,
        cases=len(selected),
        overall_accuracy=_rate(all_outcomes),
        field_accuracy={field: _rate(outcomes) for field, outcomes in by_field.items()},
        per_locale_accuracy={locale: _rate(o) for locale, o in by_locale.items()},
        hallucination_rate=(
            sum(o is FieldOutcome.HALLUCINATION for o in hallucination_slots)
            / len(hallucination_slots)
            if hallucination_slots
            else 0.0
        ),
        rejected=sum(r.rejected is not None for r in results),
        errored=len(attempts) - len(results),
        summary_locale_ok_rate=(
            sum(r.summary_locale_ok for r in scored) / len(scored)
            if (scored := [r for r in case_results if r.error is None])
            else 0.0
        ),
        warnings=dict(Counter(w for r in case_results for w in r.warnings)),
        input_tokens=sum(r.input_tokens for r in results),
        output_tokens=sum(r.output_tokens for r in results),
        latency_p50_ms=_percentile(latencies, 50),
        latency_p95_ms=_percentile(latencies, 95),
        mean_confidence_correct=_mean(confidence_correct),
        mean_confidence_wrong=_mean(confidence_wrong),
        results=tuple(case_results),
    )


def write_report(report: EvalReport, results_dir: Path) -> Path:
    results_dir.mkdir(parents=True, exist_ok=True)
    name = f"{report.run_date.isoformat()}-{report.model}-{report.git_sha}"
    if report.subset:
        name += f"-{report.subset}"
    path = results_dir / f"{name}.json"
    path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return path


def to_markdown(report: EvalReport) -> str:
    lines = [
        f"Model `{report.model}` · commit `{report.git_sha}` · {report.run_date} · "
        f"{report.cases} cases{f' ({report.subset})' if report.subset else ''}",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Overall field accuracy | {report.overall_accuracy:.1%} |",
        *(f"| Accuracy `{loc}` | {acc:.1%} |" for loc, acc in report.per_locale_accuracy.items()),
        f"| Hallucination rate | {report.hallucination_rate:.1%} |",
        f"| Rejected extractions | {report.rejected} |",
        f"| Errored cases | {report.errored} |",
        f"| Summary in the claim's language | {report.summary_locale_ok_rate:.1%} |",
        *(f"| Warning `{name}` | {count} |" for name, count in report.warnings.items()),
        f"| Tokens in / out | {report.input_tokens} / {report.output_tokens} |",
        f"| Latency p50 / p95 | {report.latency_p50_ms:.0f} / {report.latency_p95_ms:.0f} ms |",
        "",
        "| Field | Accuracy |",
        "|---|---|",
        *(f"| `{field}` | {acc:.1%} |" for field, acc in report.field_accuracy.items()),
    ]
    return "\n".join(lines)
