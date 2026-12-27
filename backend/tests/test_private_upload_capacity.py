"""Free-space reserve tests for private upload storage."""

import io
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.services import private_upload_service
from app.services.private_upload_service import (
    InsufficientStorageError,
    stage_private_upload,
    stage_private_upload_async,
)


@pytest.mark.parametrize(
    ("available", "reserve", "accepted"),
    [
        (128, 64, True),
        (80, 64, True),
        (79, 64, False),
        (63, 64, False),
        (16, 0, True),
    ],
)
def test_storage_capacity_boundary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    available: int,
    reserve: int,
    accepted: bool,
) -> None:
    monkeypatch.setattr(
        private_upload_service.shutil,
        "disk_usage",
        lambda path: SimpleNamespace(free=available),
    )

    existing = tmp_path / "existing.mp4"
    existing.write_bytes(b"existing media")

    def upload():
        return stage_private_upload(
            io.BytesIO(b"x" * 16),
            tmp_path,
            max_bytes=64,
            chunk_bytes=16,
            min_free_bytes=reserve,
        )

    if accepted:
        staged = upload()
        assert staged.size_bytes == 16
        assert staged.path.read_bytes() == b"x" * 16
        staged.path.unlink()
    else:
        with pytest.raises(InsufficientStorageError):
            upload()

    assert existing.read_bytes() == b"existing media"
    assert set(tmp_path.iterdir()) == {existing}


def test_decreasing_capacity_removes_partial_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    capacity = Mock(
        side_effect=[
            SimpleNamespace(free=128),
            SimpleNamespace(free=128),
            SimpleNamespace(free=70),
        ],
    )

    monkeypatch.setattr(
        private_upload_service.shutil,
        "disk_usage",
        capacity,
    )

    with pytest.raises(InsufficientStorageError):
        stage_private_upload(
            io.BytesIO(b"x" * 32),
            tmp_path,
            max_bytes=64,
            chunk_bytes=16,
            min_free_bytes=64,
        )

    assert capacity.call_count == 3
    assert not list(tmp_path.iterdir())


def test_negative_reserve_is_rejected(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="cannot be negative"):
        stage_private_upload(
            io.BytesIO(b"content"),
            tmp_path,
            max_bytes=64,
            min_free_bytes=-1,
        )

    assert not list(tmp_path.iterdir())


@pytest.mark.asyncio
async def test_async_adapter_enforces_reserve(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        private_upload_service.shutil,
        "disk_usage",
        lambda path: SimpleNamespace(free=63),
    )

    with pytest.raises(InsufficientStorageError):
        await stage_private_upload_async(
            io.BytesIO(b"content"),
            tmp_path,
            max_bytes=64,
            min_free_bytes=64,
        )

    assert not list(tmp_path.iterdir())
