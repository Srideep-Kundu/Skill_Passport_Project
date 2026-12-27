"""Structural video validation regression tests."""

import shutil
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

from app.services import private_video_validation
from app.services.private_video_validation import (
    UnsupportedVideoFormatError,
    VideoValidationUnavailableError,
    generate_video_storage_key,
    validate_video_structure,
)


def make_video(path: Path, codec: str) -> None:
    executable = shutil.which("ffmpeg")
    assert executable is not None

    subprocess.run(
        [
            executable,
            "-nostdin",
            "-v", "error",
            "-f", "lavfi",
            "-i", "color=c=black:s=64x64:r=10",
            "-t", "1",
            "-an",
            "-c:v", codec,
            str(path),
        ],
        check=True,
        timeout=30,
    )


@pytest.mark.parametrize(
    ("extension", "codec"),
    [
        (".mp4", "mpeg4"),
        (".webm", "libvpx"),
    ],
)
def test_real_video_structure(
    tmp_path: Path,
    extension: str,
    codec: str,
) -> None:
    path = tmp_path / f"fixture{extension}"

    make_video(path, codec)

    original = path.read_bytes()

    result = validate_video_structure(path)

    assert result.extension == extension
    assert generate_video_storage_key(result).endswith(extension)
    assert path.read_bytes() == original


def test_non_media_file_rejected(
    tmp_path: Path,
) -> None:
    path = tmp_path / "fixture"

    path.write_bytes(b"ordinary text")

    with pytest.raises(UnsupportedVideoFormatError):
        validate_video_structure(path)


def test_audio_only_media_rejected(
    tmp_path: Path,
) -> None:
    path = tmp_path / "audio.mp4"

    executable = shutil.which("ffmpeg")
    assert executable is not None

    subprocess.run(
        [
            executable,
            "-nostdin",
            "-v", "error",
            "-f", "lavfi",
            "-i", "sine=frequency=440",
            "-t", "1",
            "-vn",
            "-c:a", "aac",
            str(path),
        ],
        check=True,
        timeout=30,
    )

    with pytest.raises(UnsupportedVideoFormatError):
        validate_video_structure(path)


def test_missing_parser(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "fixture.mp4"

    make_video(path, "mpeg4")

    monkeypatch.setattr(
        private_video_validation.shutil,
        "which",
        lambda name: None,
    )

    with pytest.raises(VideoValidationUnavailableError):
        validate_video_structure(path)


def test_parser_timeout(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "fixture.mp4"

    make_video(path, "mpeg4")

    monkeypatch.setattr(
        private_video_validation,
        "_run_bounded_probe",
        Mock(
            side_effect=subprocess.TimeoutExpired(
                cmd="ffprobe",
                timeout=10,
            )
        ),
    )

    with pytest.raises(
        VideoValidationUnavailableError,
        match="timed out",
    ):
        validate_video_structure(path)


def test_invalid_parser_response(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "fixture.mp4"

    make_video(path, "mpeg4")

    monkeypatch.setattr(
        private_video_validation,
        "_run_bounded_probe",
        Mock(
            return_value=subprocess.CompletedProcess(
                args=["ffprobe"],
                returncode=0,
                stdout="invalid JSON",
                stderr="",
            )
        ),
    )

    with pytest.raises(VideoValidationUnavailableError):
        validate_video_structure(path)


def test_parser_execution_policy(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "fixture.mp4"

    make_video(path, "mpeg4")

    monkeypatch.setenv(
        "SYNTHETIC_APPLICATION_SECRET",
        "test-only-secret",
    )

    parser = Mock(
        return_value=subprocess.CompletedProcess(
            args=["ffprobe"],
            returncode=0,
            stdout=(
                '{"streams":[{"codec_type":"video",'
                '"codec_name":"mpeg4",'
                '"width":64,"height":64}]}'
            ),
            stderr="",
        )
    )

    monkeypatch.setattr(
        private_video_validation,
        "_run_bounded_probe",
        parser,
    )

    result = validate_video_structure(path)

    assert result.extension == ".mp4"

    parser.assert_called_once()

    options = parser.call_args.kwargs

    assert "SYNTHETIC_APPLICATION_SECRET" not in options["env"]

    assert set(options["env"]) == {
        "PATH",
        "LANG",
        "LC_ALL",
    }

    assert options["cwd"] == tmp_path.resolve()
    assert options["timeout"] == 10

    assert path.is_file()


def test_parser_environment_is_not_mutated(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "fixture.mp4"

    make_video(path, "mpeg4")

    original = (
        private_video_validation.VIDEO_PROBE_ENVIRONMENT.copy()
    )

    def mock_parser(*args, **kwargs):
        kwargs["env"]["TEMPORARY_TEST_VALUE"] = "synthetic"

        return subprocess.CompletedProcess(
            args=["ffprobe"],
            returncode=0,
            stdout=(
                '{"streams":[{"codec_type":"video",'
                '"codec_name":"mpeg4",'
                '"width":64,"height":64}]}'
            ),
            stderr="",
        )

    monkeypatch.setattr(
        private_video_validation,
        "_run_bounded_probe",
        mock_parser,
    )

    validate_video_structure(path)

    assert (
        private_video_validation.VIDEO_PROBE_ENVIRONMENT
        == original
    )


def test_parser_capacity_exhausted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "fixture.mp4"
    make_video(path, "mpeg4")

    slots = private_video_validation._video_probe_slots
    limit = private_video_validation.VIDEO_PROBE_MAX_CONCURRENT

    parser = Mock()

    monkeypatch.setattr(
        private_video_validation,
        "_run_bounded_probe",
        parser,
    )

    acquired = 0

    try:
        for _ in range(limit):
            assert slots.acquire(blocking=False)
            acquired += 1

        with pytest.raises(
            VideoValidationUnavailableError,
            match="busy",
        ):
            validate_video_structure(path)

        parser.assert_not_called()

    finally:
        for _ in range(acquired):
            slots.release()


@pytest.mark.parametrize("output_stream", ["stdout", "stderr"])
def test_oversized_parser_response_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    output_stream: str,
) -> None:
    path = tmp_path / "fixture.mp4"
    make_video(path, "mpeg4")

    response = {
        "stdout": "",
        "stderr": "",
    }

    response[output_stream] = "x" * (
        private_video_validation.VIDEO_PROBE_MAX_RESPONSE_CHARS + 1
    )

    parser = Mock(
        return_value=subprocess.CompletedProcess(
            args=["ffprobe"],
            returncode=0,
            **response,
        )
    )

    monkeypatch.setattr(
        private_video_validation,
        "_run_bounded_probe",
        parser,
    )

    with pytest.raises(
        VideoValidationUnavailableError,
        match="exceeded",
    ):
        validate_video_structure(path)

    assert path.is_file()


@pytest.mark.parametrize("validation_succeeds", [True, False])
def test_parser_slot_released_after_validation(
    tmp_path: Path,
    validation_succeeds: bool,
) -> None:
    path = tmp_path / "fixture.mp4"

    if validation_succeeds:
        make_video(path, "mpeg4")
        validate_video_structure(path)
    else:
        path.write_bytes(b"ordinary text")

        with pytest.raises(UnsupportedVideoFormatError):
            validate_video_structure(path)

    slots = private_video_validation._video_probe_slots
    limit = private_video_validation.VIDEO_PROBE_MAX_CONCURRENT

    acquired = 0

    try:
        for _ in range(limit):
            assert slots.acquire(blocking=False)
            acquired += 1

        assert not slots.acquire(blocking=False)

    finally:
        for _ in range(acquired):
            slots.release()
