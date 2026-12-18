from pathlib import Path

import pytest

from tests.evals.test_runner import GoldExtractor
from tlapia.evals.cli import main


def test_cli_writes_report_and_prints_markdown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = main(
        ["--model", "fake-gold", "--subset", "smoke"],
        extractor_factory=lambda _model: GoldExtractor(),
        results_dir=tmp_path,
    )
    assert exit_code == 0
    written = list(tmp_path.glob("*-fake-gold-*-smoke.json"))
    assert len(written) == 1
    assert "| Overall field accuracy | 100.0% |" in capsys.readouterr().out
