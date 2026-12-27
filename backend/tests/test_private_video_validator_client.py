"""Regression tests for isolated validator response handling."""

import json

import pytest

from app.services.private_video_validation import (
    UnsupportedVideoFormatError,
    VideoValidationUnavailableError,
    generate_video_storage_key,
)
from app.services.private_video_validator_client import (
    MAX_VALIDATOR_RESPONSE_BYTES,
    parse_validator_response,
)


@pytest.mark.parametrize(
    ("extension", "content_type"),
    [
        (".mp4", "video/mp4"),
        (".webm", "video/webm"),
    ],
)
def test_valid_validator_response(
    extension: str,
    content_type: str,
) -> None:
    response = json.dumps({
        "status": "accepted",
        "extension": extension,
        "content_type": content_type,
    }).encode()

    result = parse_validator_response(
        response,
        exit_code=0,
    )

    assert result.extension == extension
    assert result.content_type == content_type

    key = generate_video_storage_key(result)

    assert key.endswith(extension)
    assert len(key.removesuffix(extension)) == 32


def test_unsupported_media_response() -> None:
    response = (
        b'{"status":"rejected",'
        b'"code":"UNSUPPORTED_MEDIA"}'
    )

    with pytest.raises(UnsupportedVideoFormatError):
        parse_validator_response(
            response,
            exit_code=1,
        )


@pytest.mark.parametrize(
    ("response", "exit_code"),
    [
        (
            (
                b'{"status":"unavailable",'
                b'"code":"INPUT_UNAVAILABLE"}'
            ),
            2,
        ),
        (
            (
                b'{"status":"unavailable",'
                b'"code":"VALIDATION_UNAVAILABLE"}'
            ),
            2,
        ),
        (b"", 0),
        (b"invalid JSON", 0),
        (b"[]", 0),
        (b"null", 0),
        (b'{"status":"accepted"}', 0),
        (b'{"status":"accepted"}', 2),
        (
            (
                b'{"status":"rejected",'
                b'"code":"UNSUPPORTED_MEDIA"}'
            ),
            0,
        ),
        (
            (
                b'{"status":"accepted",'
                b'"extension":".mp4",'
                b'"content_type":"video/webm"}'
            ),
            0,
        ),
        (
            (
                b'{"status":"accepted",'
                b'"extension":".unknown",'
                b'"content_type":"application/octet-stream"}'
            ),
            0,
        ),
        (
            (
                b'{"status":"accepted",'
                b'"extension":".mp4",'
                b'"content_type":"video/mp4",'
                b'"unexpected":"value"}'
            ),
            0,
        ),
        (
            (
                b'{"status":"accepted",'
                b'"extension":null,'
                b'"content_type":"video/mp4"}'
            ),
            0,
        ),
        (
            (
                b'{"status":"accepted",'
                b'"extension":".mp4",'
                b'"content_type":"video/mp4"}'
            ),
            137,
        ),
        (
            b"x" * (MAX_VALIDATOR_RESPONSE_BYTES + 1),
            0,
        ),
    ],
)
def test_invalid_validator_response(
    response: bytes,
    exit_code: int,
) -> None:
    with pytest.raises(VideoValidationUnavailableError):
        parse_validator_response(
            response,
            exit_code=exit_code,
        )
