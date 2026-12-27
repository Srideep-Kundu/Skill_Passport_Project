"""Regression tests for bounded parser output collection."""

import subprocess
import sys
from pathlib import Path

import pytest

from app.services.private_video_validation import (
    VIDEO_PROBE_ENVIRONMENT,
    VIDEO_PROBE_MAX_RESPONSE_CHARS,
    VideoValidationUnavailableError,
    _run_bounded_probe,
)


def run_fixture(
    script: str,
    root: Path,
    timeout: float = 5.0,
) -> subprocess.CompletedProcess[str]:
    return _run_bounded_probe(
        [sys.executable, "-c", script],
        timeout=timeout,
        cwd=root,
        env=VIDEO_PROBE_ENVIRONMENT.copy(),
    )


def test_small_parser_response(
    tmp_path: Path,
) -> None:
    result = run_fixture(
        "print('synthetic response')",
        tmp_path,
    )

    assert result.returncode == 0
    assert result.stdout.strip() == "synthetic response"
    assert result.stderr == ""


def test_exact_output_boundary(
    tmp_path: Path,
) -> None:
    limit = VIDEO_PROBE_MAX_RESPONSE_CHARS

    result = run_fixture(
        f"import sys; sys.stdout.write('x' * {limit})",
        tmp_path,
    )

    assert len(result.stdout) == limit


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_output_budget_exceeded(
    tmp_path: Path,
    stream: str,
) -> None:
    size = VIDEO_PROBE_MAX_RESPONSE_CHARS + 1

    with pytest.raises(
        VideoValidationUnavailableError,
        match="exceeded",
    ):
        run_fixture(
            f"import sys; sys.{stream}.write('x' * {size})",
            tmp_path,
        )


def test_combined_output_budget(
    tmp_path: Path,
) -> None:
    half = VIDEO_PROBE_MAX_RESPONSE_CHARS // 2

    script = (
        "import sys; "
        f"sys.stdout.write('x' * {half}); "
        "sys.stdout.flush(); "
        f"sys.stderr.write('y' * {half + 1})"
    )

    with pytest.raises(
        VideoValidationUnavailableError,
        match="exceeded",
    ):
        run_fixture(script, tmp_path)


def test_bounded_probe_timeout(
    tmp_path: Path,
) -> None:
    with pytest.raises(subprocess.TimeoutExpired):
        run_fixture(
            "import time; time.sleep(2)",
            tmp_path,
            timeout=0.2,
        )


def test_nonzero_exit_preserved(
    tmp_path: Path,
) -> None:
    result = run_fixture(
        "import sys; sys.exit(3)",
        tmp_path,
    )

    assert result.returncode == 3
