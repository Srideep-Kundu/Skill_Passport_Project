import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db import Base, create_matching_view, get_session
from app.main import app


@pytest_asyncio.fixture
async def client() -> httpx.AsyncClient:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await create_matching_view(connection)

    async def override_session():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as result:
        yield result
    app.dependency_overrides.clear()
    await engine.dispose()


async def register(client: httpx.AsyncClient, role: str, email: str) -> str:
    payload = {"email": email, "password": "StrongPassword123"}
    payload.update({"full_name": "Student"} if role == "student" else {"company_name": "Company"})
    response = await client.post(f"/auth/register/{role}", json=payload)
    assert response.status_code == 201
    return response.json()["access_token"]


@pytest.mark.asyncio
async def test_profile_is_student_private_and_never_selects_another_student(client: httpx.AsyncClient) -> None:
    first = await register(client, "student", "first-profile@example.test")
    second = await register(client, "student", "second-profile@example.test")
    recruiter = await register(client, "recruiter", "profile-recruiter@example.test")
    first_response = await client.get("/passport/profile", headers={"Authorization": f"Bearer {first}"})
    second_response = await client.get("/passport/profile?student_id=ignored", headers={"Authorization": f"Bearer {second}"})
    assert first_response.status_code == 200 and second_response.status_code == 200
    assert first_response.json()["student_id"] != second_response.json()["student_id"]
    assert "full_name" not in first_response.text and "email" not in first_response.text
    assert (await client.get("/passport/profile", headers={"Authorization": f"Bearer {recruiter}"})).status_code == 403


@pytest.mark.asyncio
async def test_preferred_locale_is_validated_and_owned_by_authenticated_account(client: httpx.AsyncClient) -> None:
    first = await register(client, "student", "locale-first@example.test")
    second = await register(client, "student", "locale-second@example.test")

    updated = await client.patch(
        "/auth/me/preferences",
        json={"preferred_locale": "hi"},
        headers={"Authorization": f"Bearer {first}"},
    )
    assert updated.status_code == 200
    assert updated.json() == {"preferred_locale": "hi"}

    first_preferences = await client.get("/auth/me/preferences", headers={"Authorization": f"Bearer {first}"})
    second_preferences = await client.get("/auth/me/preferences", headers={"Authorization": f"Bearer {second}"})
    assert first_preferences.json() == {"preferred_locale": "hi"}
    assert second_preferences.json() == {"preferred_locale": None}
    assert (await client.get("/auth/me", headers={"Authorization": f"Bearer {first}"})).json()["preferred_locale"] == "hi"

    invalid = await client.patch(
        "/auth/me/preferences",
        json={"preferred_locale": "fr"},
        headers={"Authorization": f"Bearer {first}"},
    )
    assert invalid.status_code == 422

    removed = await client.patch(
        "/auth/me/preferences",
        json={"preferred_locale": "ur"},
        headers={"Authorization": f"Bearer {first}"},
    )
    assert removed.status_code == 422


@pytest.mark.asyncio
async def test_student_can_update_profile_and_manage_avatar(client: httpx.AsyncClient) -> None:
    token = await register(client, "student", "avatar-student@example.test")

    me = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["full_name"] == "Student"
    assert me.json()["profile_picture_url"] is None

    updated = await client.patch(
        "/auth/me",
        json={"full_name": "Maya Rivera", "university": "State Tech", "graduation_year": 2027},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Maya Rivera"
    assert updated.json()["university"] == "State Tech"
    assert updated.json()["graduation_year"] == 2027

    invalid_avatar = await client.post(
        "/auth/me/avatar",
        files={"file": ("evil.txt", b"not-an-image", "text/plain")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert invalid_avatar.status_code == 422

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    uploaded = await client.post(
        "/auth/me/avatar",
        files={"file": ("avatar.png", png_bytes, "image/png")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert uploaded.status_code == 200
    avatar_url = uploaded.json()["profile_picture_url"]
    assert isinstance(avatar_url, str) and avatar_url.startswith("/uploads/avatars/")

    deleted = await client.delete("/auth/me/avatar", headers={"Authorization": f"Bearer {token}"})
    assert deleted.status_code == 200
    assert deleted.json()["profile_picture_url"] is None


@pytest.mark.asyncio
async def test_recruiter_can_update_profile_organization_and_avatar(client: httpx.AsyncClient) -> None:
    token = await register(client, "recruiter", "jordan.blake@acmelabs.example")

    me = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["company_name"] == "Company"
    assert me.json()["full_name"] is None
    assert me.json()["profile_picture_url"] is None

    updated = await client.patch(
        "/auth/me",
        json={"full_name": "Jordan Blake", "company_name": "Acme Robotics"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Jordan Blake"
    assert updated.json()["company_name"] == "Acme Robotics"

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    uploaded = await client.post(
        "/auth/me/avatar",
        files={"file": ("recruiter.png", png_bytes, "image/png")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert uploaded.status_code == 200
    assert isinstance(uploaded.json()["profile_picture_url"], str)
    assert uploaded.json()["profile_picture_url"].startswith("/uploads/avatars/")

    deleted = await client.delete("/auth/me/avatar", headers={"Authorization": f"Bearer {token}"})
    assert deleted.status_code == 200
    assert deleted.json()["profile_picture_url"] is None

@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["student", "recruiter"])
async def test_owner_can_retrieve_private_avatar(
    client: httpx.AsyncClient,
    role: str,
) -> None:
    token = await register(
        client,
        role,
        f"private-avatar-{role}@example.test",
    )
    headers = {"Authorization": f"Bearer {token}"}

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32

    uploaded = await client.post(
        "/auth/me/avatar",
        files={
            "file": ("avatar.png", png_bytes, "image/png")
        },
        headers=headers,
    )

    assert uploaded.status_code == 200

    try:
        response = await client.get(
            "/auth/me/avatar",
            headers=headers,
        )

        assert response.status_code == 200
        assert response.content == png_bytes
        assert response.headers["content-type"] == "image/png"
        assert response.headers["cache-control"] == "private, no-store"
        assert response.headers["x-content-type-options"] == "nosniff"

    finally:
        deleted = await client.delete(
            "/auth/me/avatar",
            headers=headers,
        )
        assert deleted.status_code == 200

@pytest.mark.asyncio
async def test_student_can_view_permitted_profile_avatar(
    client: httpx.AsyncClient,
) -> None:
    owner_token = await register(
        client,
        "student",
        "avatar-owner@example.test",
    )

    viewer_token = await register(
        client,
        "student",
        "avatar-viewer@example.test",
    )

    owner_headers = {
        "Authorization": f"Bearer {owner_token}"
    }

    viewer_headers = {
        "Authorization": f"Bearer {viewer_token}"
    }

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32

    uploaded = await client.post(
        "/auth/me/avatar",
        files={
            "file": ("avatar.png", png_bytes, "image/png")
        },
        headers=owner_headers,
    )

    assert uploaded.status_code == 200
    owner_id = uploaded.json()["id"]

    privacy = await client.patch(
        "/social/privacy",
        json={
            "profile_visibility": "public",
            "avatar_visibility": "public",
        },
        headers=owner_headers,
    )

    assert privacy.status_code == 200
    assert privacy.json()["avatar_visibility"] == "public"

    try:
        response = await client.get(
            f"/auth/profiles/{owner_id}/avatar",
            headers=viewer_headers,
        )

        assert response.status_code == 200
        assert response.content == png_bytes
        assert response.headers["content-type"] == "image/png"
        assert response.headers["cache-control"] == "private, no-store"

    finally:
        deleted = await client.delete(
            "/auth/me/avatar",
            headers=owner_headers,
        )
        assert deleted.status_code == 200