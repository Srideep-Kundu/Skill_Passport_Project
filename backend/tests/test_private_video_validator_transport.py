"""Regression tests for the asynchronous validator interface."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from app.services import private_video_validator_client
from app.services.private_video_validation import (
    UnsupportedVideoFormatError,
    VideoValidationUnavailableError,
)
from app.services.private_video_validator_client import (
    ValidatorResult,
    validate_private_video,
)


@pytest.fixture
def staged_file(tmp_path: Path) -> Path:
    path = tmp_path / "staged-media"
    path.write_bytes(b"synthetic transport fixture")
    return path


def accepted_result() -> ValidatorResult:
    return ValidatorResult(
        response=(
            b'{"status":"accepted",'
            b'"extension":".mp4",'
            b'"content_type":"video/mp4"}'
        ),
        exit_code=0,
    )


@pytest.mark.asyncio
async def test_transport_acceptance(
    staged_file: Path,
) -> None:
    transport = Mock()
    transport.validate = AsyncMock(
        return_value=accepted_result()
    )

    original = staged_file.read_bytes()

    result = await validate_private_video(
        staged_file,
        transport=transport,
    )

    assert result.extension == ".mp4"
    assert result.content_type == "video/mp4"

    transport.validate.assert_awaited_once_with(
        staged_file
    )

    assert staged_file.read_bytes() == original


@pytest.mark.asyncio
async def test_transport_rejection(
    staged_file: Path,
) -> None:
    transport = Mock()
    transport.validate = AsyncMock(
        return_value=ValidatorResult(
            response=(
                b'{"status":"rejected",'
                b'"code":"UNSUPPORTED_MEDIA"}'
            ),
            exit_code=1,
        )
    )

    with pytest.raises(UnsupportedVideoFormatError):
        await validate_private_video(
            staged_file,
            transport=transport,
        )

    assert staged_file.is_file()


@pytest.mark.asyncio
async def test_transport_unavailable(
    staged_file: Path,
) -> None:
    transport = Mock()
    transport.validate = AsyncMock(
        side_effect=OSError("Synthetic transport failure")
    )

    with pytest.raises(VideoValidationUnavailableError):
        await validate_private_video(
            staged_file,
            transport=transport,
        )


@pytest.mark.asyncio
async def test_transport_timeout(
    staged_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        private_video_validator_client,
        "VALIDATOR_REQUEST_TIMEOUT_SECONDS",
        0.05,
    )

    async def delayed_validation(path: Path):
        await asyncio.sleep(1)
        return accepted_result()

    transport = Mock()
    transport.validate = AsyncMock(
        side_effect=delayed_validation
    )

    with pytest.raises(
        VideoValidationUnavailableError,
        match="timed out",
    ):
        await validate_private_video(
            staged_file,
            transport=transport,
        )

    assert staged_file.is_file()


@pytest.mark.asyncio
async def test_missing_staged_file(
    tmp_path: Path,
) -> None:
    transport = Mock()
    transport.validate = AsyncMock()

    with pytest.raises(VideoValidationUnavailableError):
        await validate_private_video(
            tmp_path / "missing",
            transport=transport,
        )

    transport.validate.assert_not_awaited()


@pytest.mark.asyncio
async def test_invalid_transport_result(
    staged_file: Path,
) -> None:
    transport = Mock()
    transport.validate = AsyncMock(
        return_value=None
    )

    with pytest.raises(VideoValidationUnavailableError):
        await validate_private_video(
            staged_file,
            transport=transport,
        )


@pytest.mark.asyncio
async def test_transport_cancellation_propagates(
    staged_file: Path,
) -> None:
    transport = Mock()
    transport.validate = AsyncMock(
        side_effect=asyncio.CancelledError()
    )

    with pytest.raises(asyncio.CancelledError):
        await validate_private_video(
            staged_file,
            transport=transport,
        )

    assert staged_file.is_file()
