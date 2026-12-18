"""`tlapia-eval`: run the extraction evals and record the result with model, commit and date."""

import argparse
import asyncio
from collections.abc import Callable, Sequence
from pathlib import Path

from tlapia.evals.dataset import DATASET_V1, DATASETS_DIR, load_cases
from tlapia.evals.runner import run_eval, to_markdown, write_report
from tlapia.ports import ClaimExtractor
from tlapia.settings import load_env_file

RESULTS_DIR = DATASETS_DIR.parent / "results"


def _adk_extractor(model: str) -> ClaimExtractor:
    from tlapia.agent.extraction import AdkClaimExtractor

    return AdkClaimExtractor(model=model)


def main(
    argv: Sequence[str] | None = None,
    *,
    extractor_factory: Callable[[str], ClaimExtractor] = _adk_extractor,
    results_dir: Path = RESULTS_DIR,
) -> int:
    parser = argparse.ArgumentParser(prog="tlapia-eval")
    parser.add_argument("--model", required=True)
    parser.add_argument("--subset", choices=["smoke"], default=None)
    args = parser.parse_args(argv)

    load_env_file()
    cases = load_cases(DATASET_V1)
    report = asyncio.run(run_eval(cases, extractor_factory(args.model), subset=args.subset))
    path = write_report(report, results_dir)
    print(to_markdown(report))
    print(f"\nWritten: {path}")
    return 0
