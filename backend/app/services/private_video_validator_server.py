"""Private Unix socket media validation service."""

import json
import os
import signal
import socket
import socketserver
import struct
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from app.services.private_video_validation import (
    UnsupportedVideoFormatError,
    VideoValidationUnavailableError,
    validate_video_structure,
)

MAX_INPUT_BYTES = 200 * 1024 * 1024
CHUNK_BYTES = 65536
TRANSFER_TIMEOUT = 30
SOCKET_PATH = Path("/run/validator/validator.sock")


def receive_exact(
    connection: socket.socket,
    size: int,
    deadline: float,
) -> bytes:
    result = bytearray()

    while len(result) < size:
        remaining = deadline - time.monotonic()

        if remaining <= 0:
            raise TimeoutError("Transfer timed out")

        connection.settimeout(remaining)

        chunk = connection.recv(size - len(result))

        if not chunk:
            raise ConnectionError("Incomplete input")

        result.extend(chunk)

    return bytes(result)


def send_response(
    connection: socket.socket,
    exit_code: int,
    payload: dict[str, str],
) -> None:
    response = json.dumps(
        payload,
        separators=(",", ":"),
    ).encode()

    connection.settimeout(2)

    connection.sendall(
        struct.pack("!BI", exit_code, len(response))
        + response
    )


class ValidatorHandler(socketserver.BaseRequestHandler):

    def handle(self) -> None:
        connection = self.request
        deadline = time.monotonic() + TRANSFER_TIMEOUT

        exit_code = 2
        payload = {
            "status": "unavailable",
            "code": "VALIDATION_UNAVAILABLE",
        }

        try:
            header = receive_exact(
                connection,
                8,
                deadline,
            )

            size = struct.unpack("!Q", header)[0]

            if not 0 < size <= MAX_INPUT_BYTES:
                raise UnsupportedVideoFormatError(
                    "Invalid media size"
                )

            with TemporaryDirectory() as directory:
                path = Path(directory) / "media"

                remaining = size

                with path.open("wb") as destination:
                    while remaining:
                        chunk = receive_exact(
                            connection,
                            min(remaining, CHUNK_BYTES),
                            deadline,
                        )

                        destination.write(chunk)
                        remaining -= len(chunk)

                media_format = validate_video_structure(
                    path
                )

                exit_code = 0
                payload = {
                    "status": "accepted",
                    "extension": media_format.extension,
                    "content_type": media_format.content_type,
                }

        except UnsupportedVideoFormatError:
            exit_code = 1
            payload = {
                "status": "rejected",
                "code": "UNSUPPORTED_MEDIA",
            }

        except (VideoValidationUnavailableError, OSError):
            pass

        try:
            send_response(
                connection,
                exit_code,
                payload,
            )
        except OSError:
            pass


class ValidatorServer(socketserver.UnixStreamServer):
    request_queue_size = 2


def main() -> None:
    os.umask(0o007)

    if SOCKET_PATH.exists() or SOCKET_PATH.is_symlink():
        raise RuntimeError("Validator socket already exists")

    with ValidatorServer(
        str(SOCKET_PATH),
        ValidatorHandler,
    ) as server:
        SOCKET_PATH.chmod(0o660)

        def terminate(
            signum: int,
            frame: object,
        ) -> None:
            raise SystemExit(0)

        previous_sigterm = signal.signal(
            signal.SIGTERM,
            terminate,
        )

        try:
            print("Validator service ready", flush=True)
            server.serve_forever()
        finally:
            signal.signal(
                signal.SIGTERM,
                previous_sigterm,
            )
            SOCKET_PATH.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
