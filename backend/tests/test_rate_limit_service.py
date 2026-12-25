from types import SimpleNamespace
from typing import ClassVar

import pytest
from fastapi import HTTPException
from redis.exceptions import RedisError

from app.services import rate_limit_service


class FakePipeline:
    def __init__(self, values: dict[str, int], calls: list[tuple[str, object]]) -> None:
        self.values = values
        self.calls = calls
        self.key = ""

    def incr(self, key: str) -> None:
        self.key = key
        self.calls.append(("incr", key))

    def expire(self, key: str, seconds: int, *, nx: bool) -> None:
        assert nx
        assert seconds == 60
        self.calls.append(("expire", (key, seconds, nx)))

    async def execute(self) -> list[object]:
        self.values[self.key] = self.values.get(self.key, 0) + 1
        self.calls.append(("execute", self.values[self.key]))
        return [self.values[self.key], True]


class FakeRedis:
    values: ClassVar[dict[str, int]] = {}
    calls: ClassVar[list[tuple[str, object]]] = []
    closed_count: ClassVar[int] = 0
    close_error: ClassVar[Exception | None] = None

    @classmethod
    def reset(cls) -> None:
        cls.values = {}
        cls.calls = []
        cls.closed_count = 0
        cls.close_error = None

    @classmethod
    def from_url(cls, _url: str, **_kwargs: object) -> "FakeRedis":
        return cls()

    def pipeline(self, *, transaction: bool) -> FakePipeline:
        assert transaction
        self.calls.append(("pipeline", transaction))
        return FakePipeline(self.values, self.calls)

    async def aclose(self) -> None:
        type(self).closed_count += 1
        if self.close_error is not None:
            raise self.close_error


class UnavailableRedis(FakeRedis):
    def pipeline(self, *, transaction: bool) -> FakePipeline:
        raise RedisError("unavailable")


class UnexpectedErrorRedis(FakeRedis):
    def pipeline(self, *, transaction: bool) -> FakePipeline:
        raise RuntimeError("unexpected programming error")


def _enabled_settings(*, environment: str = "test", redis_url: str | None = "redis://test") -> SimpleNamespace:
    return SimpleNamespace(rate_limiting_enabled=True, redis_url=redis_url, environment=environment)


def _freeze_time(monkeypatch: pytest.MonkeyPatch, now: float = 1_700_000_040.0) -> None:
    monkeypatch.setattr(rate_limit_service, "time", SimpleNamespace(time=lambda: now))


@pytest.mark.asyncio
async def test_redis_rate_limit_returns_429_after_configured_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeRedis.reset()
    _freeze_time(monkeypatch)
    monkeypatch.setattr(rate_limit_service, "Redis", FakeRedis)
    monkeypatch.setattr(rate_limit_service, "get_settings", lambda: _enabled_settings())

    await rate_limit_service.enforce_rate_limit("login", "127.0.0.1", 1)
    with pytest.raises(HTTPException) as raised:
        await rate_limit_service.enforce_rate_limit("login", "127.0.0.1", 1)

    assert raised.value.status_code == 429
    assert raised.value.detail == "Too many requests. Please try again shortly."
    assert raised.value.headers == {"Retry-After": "60"}
    assert FakeRedis.closed_count == 2


@pytest.mark.unisolated_rate_limit
@pytest.mark.asyncio
async def test_rate_limit_allows_below_and_at_limit_then_blocks_and_uses_transaction_expiry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    FakeRedis.reset()
    _freeze_time(monkeypatch, 1_700_000_040.0)
    monkeypatch.setattr(rate_limit_service, "Redis", FakeRedis)
    monkeypatch.setattr(rate_limit_service, "get_settings", lambda: _enabled_settings())

    await rate_limit_service.enforce_rate_limit("login", "198.51.100.1", 3)
    await rate_limit_service.enforce_rate_limit("login", "198.51.100.1", 3)
    await rate_limit_service.enforce_rate_limit("login", "198.51.100.1", 3)

    with pytest.raises(HTTPException) as raised:
        await rate_limit_service.enforce_rate_limit("login", "198.51.100.1", 3)

    assert raised.value.status_code == 429
    assert raised.value.headers == {"Retry-After": "60"}
    assert ("pipeline", True) in FakeRedis.calls
    expected_window = int(1_700_000_040.0 // 60)
    expected_key = (
        f"skill-passport:rate-limit:login:"
        f"{rate_limit_service._safe_subject('198.51.100.1')}:{expected_window}"
    )
    assert ("expire", (expected_key, 60, True)) in FakeRedis.calls
    assert "198.51.100.1" not in expected_key
    assert FakeRedis.closed_count == 4


@pytest.mark.asyncio
async def test_rate_limit_isolates_subjects_categories_and_fixed_minute_windows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    FakeRedis.reset()
    _freeze_time(monkeypatch, 1_700_000_040.0)
    monkeypatch.setattr(rate_limit_service, "Redis", FakeRedis)
    monkeypatch.setattr(rate_limit_service, "get_settings", lambda: _enabled_settings())

    await rate_limit_service.enforce_rate_limit("login", "198.51.100.1", 1)
    # Different subject in same category and window is allowed
    await rate_limit_service.enforce_rate_limit("login", "198.51.100.2", 1)
    # Same subject in different category and window is allowed
    await rate_limit_service.enforce_rate_limit("extraction", "198.51.100.1", 1)
    # Same subject and category in the next fixed-minute window is allowed
    _freeze_time(monkeypatch, 1_700_000_100.0)
    await rate_limit_service.enforce_rate_limit("login", "198.51.100.1", 1)

    with pytest.raises(HTTPException) as raised:
        await rate_limit_service.enforce_rate_limit("login", "198.51.100.1", 1)

    assert raised.value.status_code == 429


class FailIfConstructedRedis:
    @classmethod
    def from_url(cls, _url: str, **_kwargs: object) -> "FailIfConstructedRedis":
        raise AssertionError("Redis.from_url must not be called when rate limiting is disabled")


@pytest.mark.asyncio
async def test_rate_limit_disabled_skips_redis(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rate_limit_service, "Redis", FailIfConstructedRedis)
    monkeypatch.setattr(
        rate_limit_service,
        "get_settings",
        lambda: SimpleNamespace(rate_limiting_enabled=False, redis_url="redis://test", environment="test"),
    )

    await rate_limit_service.enforce_rate_limit("login", "127.0.0.1", 5)


@pytest.mark.asyncio
async def test_rate_limit_is_not_required_without_redis_in_development(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        rate_limit_service,
        "get_settings",
        lambda: SimpleNamespace(rate_limiting_enabled=True, redis_url=None, environment="development"),
    )

    await rate_limit_service.enforce_rate_limit("login", "127.0.0.1", 1)


@pytest.mark.asyncio
async def test_rate_limit_fails_open_when_configured_redis_is_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    UnavailableRedis.reset()
    monkeypatch.setattr(rate_limit_service, "Redis", UnavailableRedis)
    monkeypatch.setattr(
        rate_limit_service,
        "get_settings",
        lambda: _enabled_settings(environment="production", redis_url="redis://test"),
    )

    await rate_limit_service.enforce_rate_limit("login", "127.0.0.1", 1)
    assert UnavailableRedis.closed_count == 1


@pytest.mark.asyncio
async def test_rate_limit_does_not_swallow_unexpected_non_redis_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    UnexpectedErrorRedis.reset()
    monkeypatch.setattr(rate_limit_service, "Redis", UnexpectedErrorRedis)
    monkeypatch.setattr(rate_limit_service, "get_settings", lambda: _enabled_settings())

    with pytest.raises(RuntimeError, match="unexpected programming error"):
        await rate_limit_service.enforce_rate_limit("login", "127.0.0.1", 1)
    assert UnexpectedErrorRedis.closed_count == 1


@pytest.mark.asyncio
async def test_over_limit_rejection_survives_redis_cleanup_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeRedis.reset()
    _freeze_time(monkeypatch)
    monkeypatch.setattr(rate_limit_service, "Redis", FakeRedis)
    monkeypatch.setattr(rate_limit_service, "get_settings", lambda: _enabled_settings())

    await rate_limit_service.enforce_rate_limit("login", "127.0.0.1", 1)
    FakeRedis.close_error = RedisError("close failed")

    with pytest.raises(HTTPException) as raised:
        await rate_limit_service.enforce_rate_limit("login", "127.0.0.1", 1)

    assert raised.value.status_code == 429
    assert raised.value.headers == {"Retry-After": "60"}
    assert FakeRedis.closed_count == 2
