"""Standalone private media validation entry point."""

import json
import sys
from pathlib import Path

from app.services.private_video_validation import (
    UnsupportedVideoFormatError,
    VideoValidationUnavailableError,
    validate_video_structure,
)


def emit_response(payload: dict[str, str]) -> None:
    print(json.dumps(payload, separators=(",", ":")), flush=True)


def main() -> int:
    path = Path("/input/media")

    if path.is_symlink() or not path.is_file():
        emit_response({
            "status": "unavailable",
            "code": "INPUT_UNAVAILABLE",
        })
        return 2

    try:
        media_format = validate_video_structure(path)

    except UnsupportedVideoFormatError:
        emit_response({
            "status": "rejected",
            "code": "UNSUPPORTED_MEDIA",
        })
        return 1

    except (VideoValidationUnavailableError, OSError):
        emit_response({
            "status": "unavailable",
            "code": "VALIDATION_UNAVAILABLE",
        })
        return 2

    emit_response({
        "status": "accepted",
        "extension": media_format.extension,
        "content_type": media_format.content_type,
    })

    return 0


if __name__ == "__main__":
    sys.exit(main())
