"""Strict response handling for isolated media validation."""

import asyncio
import json
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.services.private_video_validation import (
    IdentifiedVideoFormat,
    UnsupportedVideoFormatError,
    VideoValidationUnavailableError,
)

MAX_VALIDATOR_RESPONSE_BYTES = 4096

SUPPORTED_FORMATS = {
    ".mp4": "video/mp4",
    ".webm": "video/webm",
}


def parse_validator_response(
    response: bytes,
    *,
    exit_code: int,
) -> IdentifiedVideoFormat:
    """Accept only a recognized and internally consistent response."""

    if not response or len(response) > MAX_VALIDATOR_RESPONSE_BYTES:
        raise VideoValidationUnavailableError(
            "Invalid validator response"
        )

    try:
        payload = json.loads(response)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise VideoValidationUnavailableError(
            "Invalid validator response"
        ) from exc

    if not isinstance(payload, dict):
        raise VideoValidationUnavailableError(
            "Invalid validator response"
        )

    status = payload.get("status")

    if (
        exit_code == 1
        and status == "rejected"
        and set(payload) == {"status", "code"}
        and payload.get("code") == "UNSUPPORTED_MEDIA"
    ):
        raise UnsupportedVideoFormatError(
            "Unsupported video format"
        )

    if exit_code != 0 or status != "accepted":
        raise VideoValidationUnavailableError(
            "Video validation service unavailable"
        )

    if set(payload) != {
        "status",
        "extension",
        "content_type",
    }:
        raise VideoValidationUnavailableError(
            "Invalid validator response"
        )

    extension = payload.get("extension")
    content_type = payload.get("content_type")

    if (
        not isinstance(extension, str)
        or not isinstance(content_type, str)
        or extension not in SUPPORTED_FORMATS
        or SUPPORTED_FORMATS[extension] != content_type
    ):
        raise VideoValidationUnavailableError(
            "Invalid validator format descriptor"
        )

    return IdentifiedVideoFormat(
        extension=extension,
        content_type=content_type,
    )


VALIDATOR_REQUEST_TIMEOUT_SECONDS = 15


@dataclass(frozen=True)
class ValidatorResult:
    response: bytes
    exit_code: int


class VideoValidatorTransport(Protocol):
    """Transport boundary for an independently isolated validator."""

    async def validate(
        self,
        path: Path,
    ) -> ValidatorResult:
        ...


async def validate_private_video(
    path: Path,
    *,
    transport: VideoValidatorTransport,
) -> IdentifiedVideoFormat:
    """Request isolated validation and verify its response."""

    if path.is_symlink() or not path.is_file():
        raise VideoValidationUnavailableError(
            "Video validation input unavailable"
        )

    try:
        async with asyncio.timeout(
            VALIDATOR_REQUEST_TIMEOUT_SECONDS
        ):
            result = await transport.validate(path)

    except TimeoutError as exc:
        raise VideoValidationUnavailableError(
            "Video validation request timed out"
        ) from exc

    except OSError as exc:
        raise VideoValidationUnavailableError(
            "Video validation service unavailable"
        ) from exc

    if not isinstance(result, ValidatorResult):
        raise VideoValidationUnavailableError(
            "Invalid validator result"
        )

    return parse_validator_response(
        result.response,
        exit_code=result.exit_code,
    )


VALIDATOR_TRANSFER_CHUNK_BYTES = 65536
VALIDATOR_MAX_INPUT_BYTES = 200 * 1024 * 1024


@dataclass(frozen=True)
class UnixSocketValidatorTransport:
    """Transfer staged media through a private Unix socket."""

    socket_path: Path
    max_input_bytes: int = VALIDATOR_MAX_INPUT_BYTES

    async def validate(
        self,
        path: Path,
    ) -> ValidatorResult:
        if not 0 < self.max_input_bytes <= VALIDATOR_MAX_INPUT_BYTES:
            raise VideoValidationUnavailableError(
                "Invalid validator transport configuration"
            )

        if path.is_symlink() or not path.is_file():
            raise VideoValidationUnavailableError(
                "Video validation input unavailable"
            )

        size = path.stat().st_size

        if size <= 0 or size > self.max_input_bytes:
            raise UnsupportedVideoFormatError(
                "Invalid video input size"
            )

        reader, writer = await asyncio.open_unix_connection(
            str(self.socket_path)
        )

        try:
            writer.write(struct.pack("!Q", size))
            await writer.drain()

            remaining = size

            with path.open("rb") as source:
                while remaining:
                    chunk = source.read(
                        min(
                            remaining,
                            VALIDATOR_TRANSFER_CHUNK_BYTES,
                        )
                    )

                    if not chunk:
                        raise VideoValidationUnavailableError(
                            "Video input changed during transfer"
                        )

                    writer.write(chunk)
                    await writer.drain()
                    remaining -= len(chunk)

                if source.read(1):
                    raise VideoValidationUnavailableError(
                        "Video input changed during transfer"
                    )

            header = await reader.readexactly(5)

            exit_code, response_size = struct.unpack(
                "!BI", header
            )

            if not 0 < response_size <= MAX_VALIDATOR_RESPONSE_BYTES:
                raise VideoValidationUnavailableError(
                    "Invalid validator response size"
                )

            response = await reader.readexactly(
                response_size
            )

            return ValidatorResult(
                response=response,
                exit_code=exit_code,
            )

        except asyncio.IncompleteReadError as exc:
            raise VideoValidationUnavailableError(
                "Incomplete validator response"
            ) from exc

        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass
