"""Unit tests for bounded private upload storage."""

import io
from pathlib import Path

import pytest

from app.services.private_upload_service import (
    EmptyUploadError,
    UploadTooLargeError,
    stage_private_upload,
)


@pytest.mark.parametrize(
    ("payload", "max_bytes", "chunk_bytes"),
    [
        (b"hello", 64, 16),
        (b"x" * 100, 128, 16),
        (b"x" * 64, 64, 16),
    ],
)
def test_stage_private_upload_preserves_content(
    tmp_path: Path,
    payload: bytes,
    max_bytes: int,
    chunk_bytes: int,
) -> None:
    staged = stage_private_upload(
        io.BytesIO(payload),
        tmp_path,
        max_bytes=max_bytes,
        chunk_bytes=chunk_bytes,
    )

    assert staged.path.parent == tmp_path.resolve()
    assert staged.path.is_file()
    assert staged.path.name.startswith(".upload-")
    assert staged.path.suffix == ".part"
    assert staged.size_bytes == len(payload)
    assert staged.path.read_bytes() == payload


def test_empty_upload_leaves_no_temporary_file(
    tmp_path: Path,
) -> None:
    with pytest.raises(EmptyUploadError):
        stage_private_upload(
            io.BytesIO(b""),
            tmp_path,
            max_bytes=64,
        )

    assert not list(tmp_path.iterdir())


def test_oversized_upload_leaves_no_temporary_file(
    tmp_path: Path,
) -> None:
    with pytest.raises(UploadTooLargeError):
        stage_private_upload(
            io.BytesIO(b"x" * 65),
            tmp_path,
            max_bytes=64,
            chunk_bytes=16,
        )

    assert not list(tmp_path.iterdir())


class InterruptedStream(io.BytesIO):
    def read(self, size: int = -1) -> bytes:
        if self.tell() > 0:
            raise OSError("Synthetic input interruption")

        return super().read(size)


def test_interrupted_upload_removes_partial_file(
    tmp_path: Path,
) -> None:
    stream = InterruptedStream(b"x" * 64)

    with pytest.raises(OSError, match="Synthetic input interruption"):
        stage_private_upload(
            stream,
            tmp_path,
            max_bytes=128,
            chunk_bytes=16,
        )

    assert not list(tmp_path.iterdir())


def test_existing_files_remain_unchanged(
    tmp_path: Path,
) -> None:
    existing = tmp_path / "existing-media.mp4"
    existing.write_bytes(b"existing content")

    with pytest.raises(UploadTooLargeError):
        stage_private_upload(
            io.BytesIO(b"x" * 65),
            tmp_path,
            max_bytes=64,
            chunk_bytes=16,
        )

    assert existing.read_bytes() == b"existing content"
    assert set(tmp_path.iterdir()) == {existing}


@pytest.mark.parametrize(
    ("max_bytes", "chunk_bytes"),
    [
        (0, 16),
        (-1, 16),
        (64, 0),
        (64, -1),
    ],
)
def test_invalid_upload_configuration_is_rejected(
    tmp_path: Path,
    max_bytes: int,
    chunk_bytes: int,
) -> None:
    with pytest.raises(ValueError):
        stage_private_upload(
            io.BytesIO(b"content"),
            tmp_path,
            max_bytes=max_bytes,
            chunk_bytes=chunk_bytes,
        )

    assert not list(tmp_path.iterdir())


class RecordingStream(io.BytesIO):
    def __init__(self, payload: bytes) -> None:
        super().__init__(payload)
        self.read_sizes: list[int] = []

    def read(self, size: int = -1) -> bytes:
        self.read_sizes.append(size)
        return super().read(size)


def test_upload_reads_only_bounded_chunks(
    tmp_path: Path,
) -> None:
    stream = RecordingStream(b"x" * 100)

    staged = stage_private_upload(
        stream,
        tmp_path,
        max_bytes=128,
        chunk_bytes=16,
    )

    assert staged.size_bytes == 100
    assert staged.path.read_bytes() == b"x" * 100
    assert len(stream.read_sizes) > 1
    assert all(
        0 < size <= 16
        for size in stream.read_sizes
    )
