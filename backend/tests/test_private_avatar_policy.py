from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.services import social_privacy_service


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("profile", "avatar", "blocked", "connected", "expected"),
    [
        (None, None, False, False, False),
        ("public", "private", False, False, False),
        ("public", "public", False, False, True),
        ("public", "public", True, False, False),
        ("public", "connections", False, True, True),
        ("public", "connections", False, False, False),
        ("connections", "public", False, True, True),
        ("connections", "public", False, False, False),
        ("connections", "connections", False, True, True),
        ("connections", "connections", False, False, False),
        ("connections", "connections", True, True, False),
        ("private", "public", False, False, False),
        ("private", "connections", False, True, False),
        ("institution", "public", False, True, False),
        ("public", "institution", False, True, False),
        ("public", "unknown", False, True, False),
        ("unknown", "public", False, True, False),
        ("public", None, False, False, False),
    ],
)
async def test_avatar_visibility_policy(
    monkeypatch,
    profile,
    avatar,
    blocked,
    connected,
    expected,
):
    viewer = SimpleNamespace(
        id=uuid4(),
        university="Test University",
    )

    target = SimpleNamespace(
        id=uuid4(),
        university="Test University",
    )

    session = AsyncMock()
    session.scalar.return_value = (
        None
        if profile is None
        else SimpleNamespace(
            profile_visibility=profile,
            avatar_visibility=avatar,
        )
    )

    monkeypatch.setattr(
        social_privacy_service,
        "is_blocked_between",
        AsyncMock(return_value=blocked),
    )

    monkeypatch.setattr(
        social_privacy_service,
        "get_connected_user_ids",
        AsyncMock(
            return_value={target.id} if connected else set()
        ),
    )

    result = await social_privacy_service.can_view_student_avatar(
        session,
        viewer=viewer,
        target=target,
    )

    assert result is expected


@pytest.mark.asyncio
async def test_avatar_owner_access_without_preferences():
    owner = SimpleNamespace(
        id=uuid4(),
        university="Test University",
    )

    session = AsyncMock()

    result = await social_privacy_service.can_view_student_avatar(
        session,
        viewer=owner,
        target=owner,
    )

    assert result is True
    session.scalar.assert_not_awaited()
