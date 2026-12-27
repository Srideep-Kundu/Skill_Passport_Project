"""Tests for preliminary video format identification."""

from pathlib import Path

import pytest

from app.services.private_video_validation import (
    IdentifiedVideoFormat,
    UnsupportedVideoFormatError,
    generate_video_storage_key,
    identify_video_format,
)


@pytest.mark.parametrize(
    ("content", "extension", "content_type"),
    [
        (
            bytes.fromhex("000000146674797069736f6d0000000069736f6d"),
            ".mp4",
            "video/mp4",
        ),
        (
            bytes.fromhex("1a45dfa3") + b"synthetic fixture",
            ".webm",
            "video/webm",
        ),
    ],
)
def test_identify_candidate_format(
    tmp_path: Path,
    content: bytes,
    extension: str,
    content_type: str,
) -> None:
    path = tmp_path / "fixture"

    path.write_bytes(content)

    result = identify_video_format(path)

    assert result.extension == extension
    assert result.content_type == content_type


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"ordinary text",
        b"short",
        bytes.fromhex("0000000866747970"),
        bytes.fromhex("000001006674797069736f6d00000000"),
    ],
)
def test_unrecognized_candidate_format(
    tmp_path: Path,
    content: bytes,
) -> None:
    path = tmp_path / "fixture"

    path.write_bytes(content)

    with pytest.raises(UnsupportedVideoFormatError):
        identify_video_format(path)

    assert path.read_bytes() == content


def test_identification_preserves_source(
    tmp_path: Path,
) -> None:
    path = tmp_path / "fixture"

    content = bytes.fromhex(
        "000000146674797069736f6d0000000069736f6d"
    )

    path.write_bytes(content)

    identify_video_format(path)

    assert path.read_bytes() == content


@pytest.mark.parametrize(
    ("extension", "content_type"),
    [
        (".mp4", "video/mp4"),
        (".webm", "video/webm"),
    ],
)
def test_generated_video_storage_key(
    extension: str,
    content_type: str,
) -> None:
    from uuid import UUID

    media_format = IdentifiedVideoFormat(
        extension=extension,
        content_type=content_type,
    )

    key = generate_video_storage_key(media_format)

    assert key.endswith(extension)

    identifier = key.removesuffix(extension)

    assert len(identifier) == 32
    assert UUID(hex=identifier).version == 4
    assert UUID(hex=identifier).hex == identifier
    assert Path(key).name == key


def test_generated_storage_keys_are_distinct() -> None:
    media_format = IdentifiedVideoFormat(
        extension=".mp4",
        content_type="video/mp4",
    )

    keys = {
        generate_video_storage_key(media_format)
        for _ in range(100)
    }

    assert len(keys) == 100


@pytest.mark.parametrize(
    ("extension", "content_type"),
    [
        (".mp4", "video/webm"),
        (".webm", "video/mp4"),
        (".unknown", "application/octet-stream"),
        ("", ""),
    ],
)
def test_inconsistent_format_descriptor_is_rejected(
    extension: str,
    content_type: str,
) -> None:
    media_format = IdentifiedVideoFormat(
        extension=extension,
        content_type=content_type,
    )

    with pytest.raises(UnsupportedVideoFormatError):
        generate_video_storage_key(media_format)
