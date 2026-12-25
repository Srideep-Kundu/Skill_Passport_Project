"""HTTP integration tests for LSA-004A / LUM-011 rate-limit enforcement."""

from collections.abc import AsyncGenerator
from types import SimpleNamespace
from typing import ClassVar

import httpx
import pytest
import pytest_asyncio
from fastapi import HTTPException, status
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api import auth as auth_api
from app.core.db import Base, create_matching_view, get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import Evidence, Student
from app.services import rate_limit_service


class FakePipeline:
    def __init__(self, values: dict[str, int]) -> None:
        self.values = values
        self.key = ""

    def incr(self, key: str) -> None:
        self.key = key

    def expire(self, _key: str, _seconds: int, *, nx: bool) -> None:
        assert nx

    async def execute(self) -> list[object]:
        self.values[self.key] = self.values.get(self.key, 0) + 1
        return [self.values[self.key], True]


class FakeRedis:
    values: ClassVar[dict[str, int]] = {}

    @classmethod
    def reset(cls) -> None:
        cls.values = {}

    @classmethod
    def from_url(cls, _url: str, **_kwargs: object) -> "FakeRedis":
        return cls()

    def pipeline(self, *, transaction: bool) -> FakePipeline:
        assert transaction
        return FakePipeline(self.values)

    async def aclose(self) -> None:
        return None


@pytest_asyncio.fixture
async def api_client() -> AsyncGenerator[
    tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]], None
]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await create_matching_view(connection)

    async def override_session() -> AsyncGenerator[AsyncSession, None]:
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client, factory
    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.mark.asyncio
async def test_login_returns_429_with_retry_after_and_skips_password_verification(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api_client
    FakeRedis.reset()
    monkeypatch.setattr(rate_limit_service, "time", SimpleNamespace(time=lambda: 1_700_000_040.0))
    monkeypatch.setattr(rate_limit_service, "Redis", FakeRedis)
    monkeypatch.setattr(
        rate_limit_service,
        "get_settings",
        lambda: SimpleNamespace(
            rate_limiting_enabled=True,
            redis_url="redis://test",
            environment="test",
        ),
    )
    monkeypatch.setattr(
        auth_api,
        "get_settings",
        lambda: SimpleNamespace(login_rate_limit_per_minute=2),
    )

    password = "SyntheticPassword!123"
    async with factory() as session:
        session.add(
            Student(
                email="ratelimit.student@example.test",
                password_hash=hash_password(password),
                full_name="Synthetic Student",
            )
        )
        await session.commit()

    verify_calls = 0
    original_verify = auth_api.verify_password

    def tracked_verify(pw: str, pw_hash: str) -> bool:
        nonlocal verify_calls
        verify_calls += 1
        return original_verify(pw, pw_hash)

    monkeypatch.setattr(auth_api, "verify_password", tracked_verify)

    for _ in range(2):
        res = await client.post(
            "/auth/login",
            json={"email": "ratelimit.student@example.test", "password": "WrongPassword!"},
        )
        assert res.status_code == 401
    assert verify_calls == 2

    executed_queries: list[str] = []
    sync_engine = factory.kw["bind"].sync_engine

    def record_query(
        _conn: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        executed_queries.append(statement)

    event.listen(sync_engine, "before_cursor_execute", record_query)
    try:
        blocked = await client.post(
            "/auth/login",
            json={"email": "ratelimit.student@example.test", "password": password},
        )
    finally:
        event.remove(sync_engine, "before_cursor_execute", record_query)

    assert blocked.status_code == 429
    assert blocked.headers.get("Retry-After") == "60"
    assert blocked.json()["detail"] == "Too many requests. Please try again shortly."
    # Must short-circuit before account lookup queries and password verification once blocked
    assert executed_queries == []
    assert verify_calls == 2


@pytest.mark.asyncio
async def test_login_propagates_http_exception_from_rate_limiter(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _ = api_client

    async def always_reject(_category: str, _subject: str, _limit: int) -> None:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many requests. Please try again shortly.",
            headers={"Retry-After": "60"},
        )

    monkeypatch.setattr(auth_api, "enforce_rate_limit", always_reject)

    response = await client.post(
        "/auth/login",
        json={"email": "isolated@example.test", "password": "SyntheticPassword!1"},
    )
    assert response.status_code == 429
    assert response.headers.get("Retry-After") == "60"
    assert response.json()["detail"] == "Too many requests. Please try again shortly."


@pytest.mark.asyncio
async def test_submit_evidence_rejects_over_limit_before_creating_records(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api_client
    FakeRedis.reset()
    monkeypatch.setattr(rate_limit_service, "time", SimpleNamespace(time=lambda: 1_700_000_040.0))
    monkeypatch.setattr(rate_limit_service, "Redis", FakeRedis)
    monkeypatch.setattr(
        rate_limit_service,
        "get_settings",
        lambda: SimpleNamespace(
            rate_limiting_enabled=True,
            redis_url="redis://test",
            environment="test",
        ),
    )

    from app.api import evidence as evidence_api

    monkeypatch.setattr(
        evidence_api,
        "get_settings",
        lambda: SimpleNamespace(extraction_rate_limit_per_minute=1),
    )

    async with factory() as session:
        student = Student(
            email="evidence.limit@example.test",
            password_hash=hash_password("SyntheticPassword!123"),
            full_name="Synthetic Student",
        )
        session.add(student)
        await session.commit()
        token = create_access_token(student.id, "student")
        student_id = student.id

    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "evidence_type": "project",
        "title": "Synthetic Project",
        "description": "Built a synthetic FastAPI service for rate-limit testing.",
    }

    async def fake_enqueue(_session: AsyncSession, _evidence_id: object) -> bool:
        return True

    monkeypatch.setattr(evidence_api, "enqueue_extraction", fake_enqueue)

    first = await client.post("/evidence", json=payload, headers=headers)
    assert first.status_code == 201, first.text

    second = await client.post("/evidence", json=payload, headers=headers)
    assert second.status_code == 429
    assert second.headers.get("Retry-After") == "60"
    assert second.json()["detail"] == "Too many requests. Please try again shortly."

    async with factory() as session:
        rows = list((await session.scalars(select(Evidence).where(Evidence.student_id == student_id))).all())
        assert len(rows) == 1
