from __future__ import annotations

import hashlib
import logging
import os
import uuid
from datetime import UTC
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.domain import Student
from app.models.social import (
    SocialConversation,
    SocialMediaAttachment,
    SocialMessage,
    SocialPost,
)
from app.schemas.social import SocialMediaAttachmentOut
from app.services.social_privacy_service import (
    can_view_post_visibility,
    get_blocked_user_ids,
    get_connected_user_ids,
    is_blocked_between,
)

logger = logging.getLogger(__name__)

IMAGE_MIME_EXTENSIONS = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
VIDEO_MIME_EXTENSIONS = {
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "video/quicktime": ".mov",
}
DOC_MIME_EXTENSIONS = {
    "application/pdf": ".pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "text/plain": ".txt",
}


def _detect_media_kind_and_ext(
    content_type: str, filename: str, raw: bytes
) -> tuple[str, str, str]:
    normalized_mime = (content_type or "").split(";")[0].strip().lower()
    lower_name = (filename or "").lower()

    # Validate magic bytes strictly to reject disguised executables/HTML scripts
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image", "image/png", ".png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "image", "image/jpeg", ".jpg"
    if raw.startswith((b"GIF87a", b"GIF89a")):
        return "image", "image/gif", ".gif"
    if raw.startswith(b"RIFF") and len(raw) >= 12 and raw[8:12] == b"WEBP":
        return "image", "image/webp", ".webp"

    if len(raw) >= 12 and raw[4:8] == b"ftyp":
        ext = ".mov" if normalized_mime == "video/quicktime" or lower_name.endswith(".mov") else ".mp4"
        mime = "video/quicktime" if ext == ".mov" else "video/mp4"
        return "video", mime, ext
    if raw.startswith(b"\x1a\x45\xdf\xa3"):
        return "video", "video/webm", ".webm"

    if raw.startswith(b"%PDF-"):
        return "document", "application/pdf", ".pdf"
    if raw.startswith(b"PK\x03\x04") and (
        normalized_mime
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        or lower_name.endswith(".docx")
    ):
        return (
            "document",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".docx",
        )
    if (
        normalized_mime == "text/plain"
        and lower_name.endswith(".txt")
        and b"\x00" not in raw
        and b"<script" not in raw[:4096].lower()
    ):
        return "document", "text/plain", ".txt"

    raise HTTPException(
        status.HTTP_400_BAD_REQUEST,
        "Unsupported or unsafe file format. Allowed: PNG, JPG, WEBP, GIF, MP4, WEBM, MOV, PDF, DOCX, TXT.",
    )


def _storage_root() -> Path:
    root = get_settings().social_media_storage_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _safe_media_path(storage_key: str) -> Path:
    root = _storage_root()
    candidate = (root / storage_key).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid media storage key.") from exc
    return candidate


def serialize_media_attachment(att: SocialMediaAttachment) -> SocialMediaAttachmentOut:
    return SocialMediaAttachmentOut(
        id=att.id,
        media_kind=att.media_kind,  # type: ignore[arg-type]
        original_filename=att.original_filename,
        mime_type=att.mime_type,
        size_bytes=att.size_bytes,
        download_url=f"/social/media/{att.id}",
        thumbnail_url=f"/social/media/{att.id}?variant=thumb"
        if att.media_kind == "image"
        else None,
        created_at=att.created_at,
    )


async def upload_social_media(
    session: AsyncSession,
    uploader_id: uuid.UUID,
    file: UploadFile,
) -> SocialMediaAttachmentOut:
    settings = get_settings()
    max_cap = max(
        settings.social_media_max_image_bytes,
        settings.social_media_max_video_bytes,
        settings.social_media_max_doc_bytes,
    )
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_cap:
            raise HTTPException(
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                "Uploaded media exceeds the maximum allowed size.",
            )
        chunks.append(chunk)
    raw = b"".join(chunks)
    if not raw:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Uploaded file is empty.")

    media_kind, canonical_mime, ext = _detect_media_kind_and_ext(
        file.content_type or "", file.filename or "upload", raw
    )
    kind_limit = {
        "image": settings.social_media_max_image_bytes,
        "video": settings.social_media_max_video_bytes,
        "document": settings.social_media_max_doc_bytes,
    }[media_kind]
    if len(raw) > kind_limit:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"{media_kind.capitalize()} exceeds limit of {kind_limit // (1024 * 1024)} MB.",
        )

    storage_key = f"{uuid.uuid4().hex}{ext}"
    path = _safe_media_path(storage_key)
    path.write_bytes(raw)
    checksum = hashlib.sha256(raw).hexdigest()
    safe_name = os.path.basename(file.filename or f"attachment{ext}")[:250]

    record = SocialMediaAttachment(
        uploader_id=uploader_id,
        media_kind=media_kind,
        storage_key=storage_key,
        thumbnail_key=storage_key if media_kind == "image" else None,
        original_filename=safe_name,
        mime_type=canonical_mime,
        size_bytes=len(raw),
        checksum=checksum,
    )
    session.add(record)
    await session.flush()
    return serialize_media_attachment(record)


async def authorize_and_serve_media(
    session: AsyncSession,
    viewer: Student,
    media_id: uuid.UUID,
) -> FileResponse:
    media = await session.get(SocialMediaAttachment, media_id)
    if media is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Media attachment not found.")

    if media.uploader_id != viewer.id:
        if media.post_id is not None:
            post = await session.get(SocialPost, media.post_id)
            if post is None or post.is_deleted:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Media not found.")
            author = await session.get(Student, post.author_id)
            _, _, blocked_ids = await get_blocked_user_ids(session, viewer.id)
            connected_ids = await get_connected_user_ids(session, viewer.id)
            if not can_view_post_visibility(
                viewer_id=viewer.id,
                viewer_university=viewer.university,
                post=post,
                author_university=author.university if author else None,
                connected_ids=connected_ids,
                blocked_ids=blocked_ids,
            ):
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Not authorized to access this media.")
        elif media.message_id is not None:
            msg = await session.get(SocialMessage, media.message_id)
            if msg is None or msg.deleted_for_everyone_at is not None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Media not found.")
            conv = await session.get(SocialConversation, msg.conversation_id)
            if conv is None or viewer.id not in (conv.user_a_id, conv.user_b_id):
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Not authorized to access this media.")
            peer_id = conv.user_b_id if conv.user_a_id == viewer.id else conv.user_a_id
            if await is_blocked_between(session, viewer.id, peer_id):
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Media access blocked.")
        else:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Media has not been published.")

    path = _safe_media_path(media.storage_key)
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Media binary not found on disk.")

    headers = {"X-Content-Type-Options": "nosniff"}
    return FileResponse(
        path=path,
        media_type=media.mime_type,
        filename=media.original_filename,
        headers=headers,
    )


async def cleanup_orphaned_social_media(
    session: AsyncSession, *, older_than_seconds: int = 86400
) -> int:
    """Remove unattached uploaded media records older than retention threshold."""
    from datetime import datetime, timedelta

    cutoff = datetime.now(UTC) - timedelta(seconds=older_than_seconds)
    orphans = (
        await session.scalars(
            select(SocialMediaAttachment).where(
                and_(
                    SocialMediaAttachment.post_id.is_(None),
                    SocialMediaAttachment.message_id.is_(None),
                    SocialMediaAttachment.created_at < cutoff,
                )
            )
        )
    ).all()
    removed = 0
    for item in orphans:
        try:
            path = _safe_media_path(item.storage_key)
            if path.exists():
                path.unlink()
        except OSError as exc:
            logger.warning("social_media_orphan_unlink_failed", extra={"error": type(exc).__name__})
        await session.delete(item)
        removed += 1
    await session.flush()
    return removed
