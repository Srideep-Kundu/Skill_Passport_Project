"""Preliminary identification of supported private video formats."""

import json
import os
import selectors
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from threading import BoundedSemaphore
from uuid import uuid4

HEADER_READ_BYTES = 4096


class UnsupportedVideoFormatError(ValueError):
    """The staged file has no recognized supported video signature."""


@dataclass(frozen=True)
class IdentifiedVideoFormat:
    extension: str
    content_type: str


def identify_video_format(path: Path) -> IdentifiedVideoFormat:
    """Identify a candidate format, without asserting structural validity."""

    with path.open("rb") as stream:
        header = stream.read(HEADER_READ_BYTES)

    if len(header) >= 16 and header[4:8] == b"ftyp":
        box_size = int.from_bytes(header[:4], "big")

        if 16 <= box_size <= path.stat().st_size:
            return IdentifiedVideoFormat(
                extension=".mp4",
                content_type="video/mp4",
            )

    if header.startswith(bytes.fromhex("1a45dfa3")):
        return IdentifiedVideoFormat(
            extension=".webm",
            content_type="video/webm",
        )

    raise UnsupportedVideoFormatError(
        "Unsupported video format"
    )


def generate_video_storage_key(
    media_format: IdentifiedVideoFormat,
) -> str:
    """Generate a storage identifier independent of client filenames."""

    supported_formats = {
        ".mp4": "video/mp4",
        ".webm": "video/webm",
    }

    if (
        media_format.extension not in supported_formats
        or supported_formats[media_format.extension]
        != media_format.content_type
    ):
        raise UnsupportedVideoFormatError(
            "Unsupported video format"
        )

    return f"{uuid4().hex}{media_format.extension}"


VIDEO_PROBE_TIMEOUT_SECONDS = 10
VIDEO_PROBE_MAX_CONCURRENT = 2
VIDEO_PROBE_MAX_RESPONSE_CHARS = 65536

_video_probe_slots = BoundedSemaphore(
    VIDEO_PROBE_MAX_CONCURRENT
)

VIDEO_PROBE_ENVIRONMENT = {
    "PATH": "/usr/bin:/bin",
    "LANG": "C",
    "LC_ALL": "C",
}


class VideoValidationUnavailableError(RuntimeError):
    """Structural media validation could not be completed."""


def _run_bounded_probe(
    command: list[str],
    *,
    timeout: float,
    cwd: Path,
    env: dict[str, str],
) -> subprocess.CompletedProcess[str]:
    """Collect parser output within a fixed byte budget."""

    limit = VIDEO_PROBE_MAX_RESPONSE_CHARS
    deadline = time.monotonic() + timeout

    with subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        cwd=cwd,
        env=env,
        close_fds=True,
        start_new_session=True,
    ) as process:
        stdout = bytearray()
        stderr = bytearray()

        try:
            assert process.stdout is not None
            assert process.stderr is not None

            with selectors.DefaultSelector() as selector:
                selector.register(
                    process.stdout,
                    selectors.EVENT_READ,
                    stdout,
                )
                selector.register(
                    process.stderr,
                    selectors.EVENT_READ,
                    stderr,
                )

                while selector.get_map():
                    remaining = deadline - time.monotonic()

                    if remaining <= 0:
                        raise subprocess.TimeoutExpired(
                            command, timeout
                        )

                    events = selector.select(remaining)

                    for key, _ in events:
                        available = limit - len(stdout) - len(stderr)

                        chunk = os.read(
                            key.fd,
                            min(4096, available + 1),
                        )

                        if not chunk:
                            selector.unregister(key.fileobj)
                            continue

                        if len(chunk) > available:
                            raise VideoValidationUnavailableError(
                                "Media parser response exceeded "
                                "the allowed size"
                            )

                        key.data.extend(chunk)

            remaining = max(
                0.0, deadline - time.monotonic()
            )

            returncode = process.wait(timeout=remaining)

            return subprocess.CompletedProcess(
                args=command,
                returncode=returncode,
                stdout=stdout.decode("utf-8"),
                stderr=stderr.decode("utf-8"),
            )

        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


def _validate_video_structure(
    path: Path,
) -> IdentifiedVideoFormat:
    """Inspect the container and require a recognized video stream."""

    candidate = identify_video_format(path)

    executable = shutil.which("ffprobe")

    if executable is None:
        raise VideoValidationUnavailableError(
            "Video validation service unavailable"
        )

    demuxer = (
        "mov" if candidate.extension == ".mp4" else "matroska"
    )

    command = [
        executable,
        "-v", "error",
        "-protocol_whitelist", "file",
        "-format_whitelist", demuxer,
        "-max_alloc", "67108864",
        "-probesize", "1048576",
        "-analyzeduration", "2000000",
        "-f", demuxer,
        "-select_streams", "V",
        "-show_entries",
        "stream=codec_type,codec_name,width,height",
        "-of", "json",
        str(path.resolve(strict=True)),
    ]

    try:
        result = _run_bounded_probe(
            command,
            timeout=VIDEO_PROBE_TIMEOUT_SECONDS,
            env=VIDEO_PROBE_ENVIRONMENT.copy(),
            cwd=path.parent.resolve(strict=True),
        )
    except subprocess.TimeoutExpired as exc:
        raise VideoValidationUnavailableError(
            "Video validation timed out"
        ) from exc
    except (OSError, UnicodeError) as exc:
        raise VideoValidationUnavailableError(
            "Video validation service unavailable"
        ) from exc

    if (
        len(result.stdout) + len(result.stderr)
        > VIDEO_PROBE_MAX_RESPONSE_CHARS
    ):
        raise VideoValidationUnavailableError(
            "Media parser response exceeded the allowed size"
        )

    if result.returncode != 0 or result.stderr.strip():
        raise UnsupportedVideoFormatError(
            "Invalid video container"
        )

    try:
        metadata = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise VideoValidationUnavailableError(
            "Invalid media parser response"
        ) from exc

    if not isinstance(metadata, dict):
        raise VideoValidationUnavailableError(
            "Invalid media parser response"
        )

    streams = metadata.get("streams")

    if not isinstance(streams, list):
        raise VideoValidationUnavailableError(
            "Invalid media parser response"
        )

    for stream in streams:
        if not isinstance(stream, dict):
            continue

        width = stream.get("width")
        height = stream.get("height")
        codec = stream.get("codec_name")

        if (
            stream.get("codec_type") == "video"
            and isinstance(codec, str)
            and bool(codec)
            and codec != "unknown"
            and isinstance(width, int)
            and isinstance(height, int)
            and width > 0
            and height > 0
        ):
            return candidate

    raise UnsupportedVideoFormatError(
        "No supported video stream found"
    )


def validate_video_structure(
    path: Path,
) -> IdentifiedVideoFormat:
    """Validate media with bounded per-process parser concurrency."""

    if not _video_probe_slots.acquire(blocking=False):
        raise VideoValidationUnavailableError(
            "Video validation service is busy"
        )

    try:
        return _validate_video_structure(path)
    finally:
        _video_probe_slots.release()
