"""Async lifecycle tests for private upload staging."""

import asyncio
import io
import threading
from pathlib import Path

import pytest

from app.services.private_upload_service import (
    EmptyUploadError,
    UploadTooLargeError,
    stage_private_upload_async,
)


class ThreadRecordingStream(io.BytesIO):
    def __init__(self, payload: bytes) -> None:
        super().__init__(payload)
        self.thread_ids: list[int] = []

    def read(self, size: int = -1) -> bytes:
        self.thread_ids.append(threading.get_ident())
        return super().read(size)


class InterruptedStream(io.BytesIO):
    def read(self, size: int = -1) -> bytes:
        if self.tell() > 0:
            raise OSError("Synthetic stream interruption")

        return super().read(size)


class ControlledStream(io.BytesIO):
    def __init__(self, payload: bytes) -> None:
        super().__init__(payload)
        self.started = threading.Event()
        self.release = threading.Event()
        self.finished = threading.Event()

    def read(self, size: int = -1) -> bytes:
        if not self.started.is_set():
            self.started.set()

            if not self.release.wait(timeout=5):
                raise TimeoutError("Synthetic worker timed out")

        result = super().read(size)

        if not result:
            self.finished.set()

        return result


@pytest.mark.asyncio
async def test_successful_async_staging(
    tmp_path: Path,
) -> None:
    staged = await stage_private_upload_async(
        io.BytesIO(b"synthetic content"),
        tmp_path,
        max_bytes=64,
        chunk_bytes=4,
    )

    assert staged.size_bytes == 17
    assert staged.path.read_bytes() == b"synthetic content"


@pytest.mark.asyncio
async def test_worker_runs_outside_event_loop(
    tmp_path: Path,
) -> None:
    main_thread = threading.get_ident()
    stream = ThreadRecordingStream(b"synthetic content")

    await stage_private_upload_async(
        stream,
        tmp_path,
        max_bytes=64,
        chunk_bytes=4,
    )

    assert stream.thread_ids
    assert all(
        thread_id != main_thread
        for thread_id in stream.thread_ids
    )


@pytest.mark.asyncio
async def test_empty_upload_exception_propagates(
    tmp_path: Path,
) -> None:
    with pytest.raises(EmptyUploadError):
        await stage_private_upload_async(
            io.BytesIO(b""),
            tmp_path,
            max_bytes=64,
        )

    assert not list(tmp_path.iterdir())


@pytest.mark.asyncio
async def test_oversized_upload_exception_propagates(
    tmp_path: Path,
) -> None:
    with pytest.raises(UploadTooLargeError):
        await stage_private_upload_async(
            io.BytesIO(b"x" * 65),
            tmp_path,
            max_bytes=64,
            chunk_bytes=16,
        )

    assert not list(tmp_path.iterdir())


@pytest.mark.asyncio
async def test_interrupted_async_upload_cleanup(
    tmp_path: Path,
) -> None:
    with pytest.raises(OSError, match="Synthetic stream interruption"):
        await stage_private_upload_async(
            InterruptedStream(b"x" * 64),
            tmp_path,
            max_bytes=128,
            chunk_bytes=16,
        )

    assert not list(tmp_path.iterdir())


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel_count", [1, 3])
async def test_cancelled_upload_waits_for_worker(
    tmp_path: Path,
    cancel_count: int,
) -> None:
    stream = ControlledStream(b"x" * 64)

    task = asyncio.create_task(
        stage_private_upload_async(
            stream,
            tmp_path,
            max_bytes=128,
            chunk_bytes=16,
        )
    )

    try:
        assert await asyncio.to_thread(
            stream.started.wait, 5
        )

        for _ in range(cancel_count):
            task.cancel()
            await asyncio.sleep(0)

            assert not task.done()
            assert not stream.finished.is_set()
            assert not stream.closed

    finally:
        stream.release.set()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, timeout=10)

    assert stream.finished.is_set()
    assert not stream.closed
    assert not list(tmp_path.iterdir())


@pytest.mark.asyncio
async def test_input_stream_remains_caller_owned(
    tmp_path: Path,
) -> None:
    stream = io.BytesIO(b"synthetic content")

    await stage_private_upload_async(
        stream,
        tmp_path,
        max_bytes=64,
    )

    assert not stream.closed

    stream.close()

    assert stream.closed


@pytest.mark.asyncio
async def test_cancelled_upload_preserves_existing_files(
    tmp_path: Path,
) -> None:
    existing = tmp_path / "existing-media.mp4"
    existing.write_bytes(b"existing content")

    stream = ControlledStream(b"x" * 64)

    task = asyncio.create_task(
        stage_private_upload_async(
            stream,
            tmp_path,
            max_bytes=128,
            chunk_bytes=16,
        )
    )

    try:
        assert await asyncio.to_thread(
            stream.started.wait, 5
        )

        task.cancel()
        await asyncio.sleep(0)

        assert not task.done()

    finally:
        stream.release.set()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, timeout=10)

    assert existing.read_bytes() == b"existing content"
    assert set(tmp_path.iterdir()) == {existing}
