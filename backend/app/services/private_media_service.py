from pathlib import Path

from fastapi import HTTPException, status
from fastapi.responses import FileResponse


def resolve_private_file(
    storage_root: Path,
    stored_filename: str,
) -> Path:
    """Resolve an authorized file reference inside private storage."""

    def unavailable() -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Media not available",
        )

    if (
        not stored_filename
        or stored_filename in {".", ".."}
        or "/" in stored_filename
        or "\\" in stored_filename
        or "\x00" in stored_filename
    ):
        raise unavailable()

    try:
        if storage_root.is_symlink():
            raise unavailable()

        root = storage_root.resolve(strict=True)
        candidate = root / stored_filename

        if candidate.is_symlink():
            raise unavailable()

        resolved = candidate.resolve(strict=True)

        if not resolved.is_relative_to(root):
            raise unavailable()

        if not resolved.is_file():
            raise unavailable()

        return resolved

    except (OSError, RuntimeError, ValueError) as error:
        raise unavailable() from error


def private_media_response(
    file_path: Path,
    media_type: str,
) -> FileResponse:
    """Construct a response for an already-authorized media file."""

    return FileResponse(
        path=file_path,
        media_type=media_type,
        content_disposition_type="inline",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Disposition": "inline",
        },
    )