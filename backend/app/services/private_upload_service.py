"""Bounded temporary storage for private media uploads."""

import asyncio
import logging
import shutil
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import BinaryIO

logger = logging.getLogger(__name__)

UPLOAD_CHUNK_BYTES = 1024 * 1024


class PrivateUploadError(Exception):
    """Base exception for private upload processing."""


class EmptyUploadError(PrivateUploadError):
    """The uploaded file contains no bytes."""


class UploadTooLargeError(PrivateUploadError):
    """The uploaded file exceeds its configured limit."""


class InsufficientStorageError(PrivateUploadError):
    """The storage filesystem cannot satisfy the free-space reserve."""


def _ensure_storage_capacity(
    root: Path,
    *,
    required_bytes: int,
    min_free_bytes: int,
) -> None:
    available = shutil.disk_usage(root).free

    if available < required_bytes + min_free_bytes:
        raise InsufficientStorageError(
            "Insufficient storage capacity"
        )


@dataclass(frozen=True)
class StagedUpload:
    path: Path
    size_bytes: int


def stage_private_upload(
    source: BinaryIO,
    storage_root: Path,
    *,
    max_bytes: int,
    chunk_bytes: int = UPLOAD_CHUNK_BYTES,
    min_free_bytes: int = 0,
) -> StagedUpload:
    """Write a bounded binary stream to a private temporary file."""

    if max_bytes <= 0:
        raise ValueError("Maximum upload size must be positive")

    if chunk_bytes <= 0:
        raise ValueError("Chunk size must be positive")

    if min_free_bytes < 0:
        raise ValueError("Minimum free space cannot be negative")

    if storage_root.is_symlink():
        raise PrivateUploadError("Invalid upload storage directory")

    storage_root.mkdir(parents=True, exist_ok=True)
    root = storage_root.resolve(strict=True)

    _ensure_storage_capacity(
        root,
        required_bytes=0,
        min_free_bytes=min_free_bytes,
    )

    temporary_path: Path | None = None
    total = 0

    try:
        with NamedTemporaryFile(
            mode="wb",
            prefix=".upload-",
            suffix=".part",
            dir=root,
            delete=False,
        ) as destination:
            temporary_path = Path(destination.name)

            while True:
                remaining = max_bytes - total
                read_size = min(chunk_bytes, remaining + 1)

                chunk = source.read(read_size)

                if not chunk:
                    break

                total += len(chunk)

                if total > max_bytes:
                    raise UploadTooLargeError(
                        "Upload exceeds the configured size limit"
                    )

                _ensure_storage_capacity(
                    root,
                    required_bytes=len(chunk),
                    min_free_bytes=min_free_bytes,
                )

                destination.write(chunk)
                destination.flush()

            if total == 0:
                raise EmptyUploadError("Uploaded file is empty")

        return StagedUpload(
            path=temporary_path,
            size_bytes=total,
        )

    except BaseException:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                logger.exception(
                    "Failed to remove incomplete staged upload"
                )
        raise


async def stage_private_upload_async(
    source: BinaryIO,
    storage_root: Path,
    *,
    max_bytes: int,
    chunk_bytes: int = UPLOAD_CHUNK_BYTES,
    min_free_bytes: int = 0,
) -> StagedUpload:
    """Stage an upload outside the event loop."""

    worker = asyncio.create_task(
        asyncio.to_thread(
            stage_private_upload,
            source,
            storage_root,
            max_bytes=max_bytes,
            chunk_bytes=chunk_bytes,
            min_free_bytes=min_free_bytes,
        )
    )

    try:
        return await asyncio.shield(worker)

    except asyncio.CancelledError:
        while not worker.done():
            try:
                await asyncio.wait({worker})
            except asyncio.CancelledError:
                continue

        if not worker.cancelled():
            failure = worker.exception()

            if failure is not None:
                logger.error(
                    "Upload worker failed during cancellation",
                    exc_info=failure,
                )
            else:
                staged = worker.result()

                try:
                    staged.path.unlink(missing_ok=True)
                except OSError:
                    logger.exception(
                        "Failed to remove cancelled staged upload"
                    )

        raise
