"""Regression coverage for private lecture authorization."""

from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.models import Academician, FacultyVideo, Institution
from app.services.academician_service import get_private_faculty_video


@pytest.mark.asyncio
@pytest.mark.parametrize("published", [True, False])
async def test_institution_metadata_does_not_grant_media_access(
    published: bool,
) -> None:
    institution = Institution(
        id=uuid4(),
        institution_name="Synthetic University",
    )

    video = FacultyVideo(
        id=uuid4(),
        faculty_id=uuid4(),
        faculty_institution=institution.institution_name,
        is_published=published,
        storage_key="synthetic.mp4",
    )

    session = AsyncMock()
    session.get.return_value = video

    with pytest.raises(HTTPException) as error:
        await get_private_faculty_video(
            session,
            video.id,
            institution,
        )

    assert error.value.status_code == 404
    assert error.value.detail == "Media not available"


@pytest.mark.asyncio
@pytest.mark.parametrize("published", [True, False])
async def test_non_owner_faculty_is_denied(
    published: bool,
) -> None:
    principal = Academician(
        id=uuid4(),
        institution_name="Synthetic University",
    )

    video = FacultyVideo(
        id=uuid4(),
        faculty_id=uuid4(),
        faculty_institution=principal.institution_name,
        is_published=published,
        storage_key="synthetic.mp4",
    )

    session = AsyncMock()
    session.get.return_value = video

    with pytest.raises(HTTPException) as error:
        await get_private_faculty_video(
            session,
            video.id,
            principal,
        )

    assert error.value.status_code == 404
    assert error.value.detail == "Media not available"
