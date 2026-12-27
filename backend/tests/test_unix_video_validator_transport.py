"""Regression tests for the Unix socket validator transport."""

import asyncio
import struct
from pathlib import Path

import pytest

from app.services.private_video_validation import (
    UnsupportedVideoFormatError,
    VideoValidationUnavailableError,
)
from app.services.private_video_validator_client import (
    MAX_VALIDATOR_RESPONSE_BYTES,
    UnixSocketValidatorTransport,
    validate_private_video,
)

ACCEPTED_RESPONSE = (
    b'{"status":"accepted",'
    b'"extension":".mp4",'
    b'"content_type":"video/mp4"}'
)


@pytest.mark.asyncio
async def test_unix_transport_round_trip(
    tmp_path: Path,
) -> None:
    socket_path = tmp_path / "validator.sock"
    media = tmp_path / "media"

    original = b"synthetic-media" * 10000
    media.write_bytes(original)

    received = []

    async def handle(reader, writer):
        try:
            header = await reader.readexactly(8)
            size = struct.unpack("!Q", header)[0]

            content = await reader.readexactly(size)
            received.append(content)

            writer.write(
                struct.pack(
                    "!BI", 0, len(ACCEPTED_RESPONSE)
                )
            )
            writer.write(ACCEPTED_RESPONSE)

            await writer.drain()

        finally:
            writer.close()
            await writer.wait_closed()

    server = await asyncio.start_unix_server(
        handle,
        path=socket_path,
    )

    async with server:
        result = await validate_private_video(
            media,
            transport=UnixSocketValidatorTransport(
                socket_path=socket_path,
            ),
        )

    assert result.extension == ".mp4"
    assert received == [original]
    assert media.read_bytes() == original


@pytest.mark.asyncio
async def test_unix_transport_unavailable(
    tmp_path: Path,
) -> None:
    media = tmp_path / "media"
    media.write_bytes(b"synthetic")

    transport = UnixSocketValidatorTransport(
        socket_path=tmp_path / "missing.sock"
    )

    with pytest.raises(VideoValidationUnavailableError):
        await validate_private_video(
            media,
            transport=transport,
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [0, 65])
async def test_unix_transport_input_boundary(
    tmp_path: Path,
    size: int,
) -> None:
    media = tmp_path / "media"
    media.write_bytes(b"x" * size)

    transport = UnixSocketValidatorTransport(
        socket_path=tmp_path / "validator.sock",
        max_input_bytes=64,
    )

    with pytest.raises(UnsupportedVideoFormatError):
        await validate_private_video(
            media,
            transport=transport,
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("response_size", [0, 4097])
async def test_unix_transport_response_boundary(
    tmp_path: Path,
    response_size: int,
) -> None:
    socket_path = tmp_path / "validator.sock"
    media = tmp_path / "media"
    media.write_bytes(b"synthetic")

    assert (
        response_size == 0
        or response_size > MAX_VALIDATOR_RESPONSE_BYTES
    )

    async def handle(reader, writer):
        try:
            header = await reader.readexactly(8)
            size = struct.unpack("!Q", header)[0]
            await reader.readexactly(size)

            writer.write(
                struct.pack("!BI", 0, response_size)
            )

            await writer.drain()

        finally:
            writer.close()
            await writer.wait_closed()

    server = await asyncio.start_unix_server(
        handle,
        path=socket_path,
    )

    async with server:
        with pytest.raises(
            VideoValidationUnavailableError,
            match="response size",
        ):
            await validate_private_video(
                media,
                transport=UnixSocketValidatorTransport(
                    socket_path=socket_path,
                ),
            )


@pytest.mark.asyncio
async def test_unix_transport_incomplete_response(
    tmp_path: Path,
) -> None:
    socket_path = tmp_path / "validator.sock"
    media = tmp_path / "media"
    media.write_bytes(b"synthetic")

    async def handle(reader, writer):
        try:
            header = await reader.readexactly(8)
            size = struct.unpack("!Q", header)[0]
            await reader.readexactly(size)

            writer.write(struct.pack("!BI", 0, 10))
            writer.write(b"{}")

            await writer.drain()

        finally:
            writer.close()
            await writer.wait_closed()

    server = await asyncio.start_unix_server(
        handle,
        path=socket_path,
    )

    async with server:
        with pytest.raises(
            VideoValidationUnavailableError,
            match="Incomplete",
        ):
            await validate_private_video(
                media,
                transport=UnixSocketValidatorTransport(
                    socket_path=socket_path,
                ),
            )
