import os
from pathlib import Path

import pytest

from tlapia.settings import load_env_file


def test_load_env_file_sets_missing_values_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TLAPIA_EXISTING", "keep")
    monkeypatch.delenv("TLAPIA_NEW", raising=False)
    env = tmp_path / ".env"
    env.write_text("# comment\nTLAPIA_NEW=value\nTLAPIA_EXISTING=override\nEMPTY=\n")
    load_env_file(env)
    assert os.environ["TLAPIA_NEW"] == "value"
    assert os.environ["TLAPIA_EXISTING"] == "keep"
    assert "EMPTY" not in os.environ


def test_load_env_file_ignores_missing_file(tmp_path: Path) -> None:
    load_env_file(tmp_path / "absent.env")
