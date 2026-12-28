"""Regression tests for per-test Redis rate-limit subject isolation."""

import hashlib
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services import rate_limit_service
from tests.conftest import install_rate_limit_subject_namespace


class FakePipeline:
    def __init__(self, values: dict[str, int]) -> None:
        self.values = values
        self.key = ""

    def incr(self, key: str) -> None:
        self.key = key

    def expire(self, _key: str, seconds: int, *, nx: bool) -> None:
        assert seconds == 60
        assert nx

    async def execute(self) -> list[object]:
        self.values[self.key] = self.values.get(self.key, 0) + 1
        return [self.values[self.key], True]


def _make_fake_redis(store: dict[str, int]) -> type:
    class LocalFakeRedis:
        @classmethod
        def from_url(cls, _url: str, **_kwargs: object) -> "LocalFakeRedis":
            return cls()

        def pipeline(self, *, transaction: bool) -> FakePipeline:
            assert transaction
            return FakePipeline(store)

        async def aclose(self) -> None:
            return None

    return LocalFakeRedis


def _configure_limiter(
    monkeypatch: pytest.MonkeyPatch,
    store: dict[str, int],
    now: float = 1_700_000_040.0,
) -> None:
    monkeypatch.setattr(rate_limit_service, "time", SimpleNamespace(time=lambda: now))
    monkeypatch.setattr(rate_limit_service, "Redis", _make_fake_redis(store))
    monkeypatch.setattr(
        rate_limit_service,
        "get_settings",
        lambda: SimpleNamespace(
            rate_limiting_enabled=True,
            redis_url="redis://test",
            environment="test",
        ),
    )


@pytest.mark.unisolated_rate_limit
@pytest.mark.asyncio
async def test_same_subject_receives_independent_counters_across_isolation_contexts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    shared_store: dict[str, int] = {}
    _configure_limiter(monkeypatch, shared_store)

    with pytest.MonkeyPatch.context() as mp_first:
        install_rate_limit_subject_namespace(mp_first)
        await rate_limit_service.enforce_rate_limit("registration", "127.0.0.1", 2)
        await rate_limit_service.enforce_rate_limit("registration", "127.0.0.1", 2)
        with pytest.raises(HTTPException) as first_raised:
            await rate_limit_service.enforce_rate_limit("registration", "127.0.0.1", 2)
        assert first_raised.value.status_code == 429
        assert first_raised.value.headers == {"Retry-After": "60"}
        first_keys = set(shared_store.keys())
        assert len(first_keys) == 1

    with pytest.MonkeyPatch.context() as mp_second:
        install_rate_limit_subject_namespace(mp_second)
        await rate_limit_service.enforce_rate_limit("registration", "127.0.0.1", 2)
        await rate_limit_service.enforce_rate_limit("registration", "127.0.0.1", 2)
        with pytest.raises(HTTPException) as second_raised:
            await rate_limit_service.enforce_rate_limit("registration", "127.0.0.1", 2)
        assert second_raised.value.status_code == 429
        assert second_raised.value.headers == {"Retry-After": "60"}

    assert len(shared_store) == 2
    assert first_keys.isdisjoint(set(shared_store.keys()) - first_keys)


@pytest.mark.asyncio
async def test_isolation_preserves_subject_and_category_separation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store: dict[str, int] = {}
    _configure_limiter(monkeypatch, store)

    await rate_limit_service.enforce_rate_limit("login", "198.51.100.10", 1)
    await rate_limit_service.enforce_rate_limit("login", "198.51.100.20", 1)
    await rate_limit_service.enforce_rate_limit("registration", "198.51.100.10", 1)

    assert len(store) == 3
    with pytest.raises(HTTPException) as raised:
        await rate_limit_service.enforce_rate_limit("login", "198.51.100.10", 1)
    assert raised.value.status_code == 429


@pytest.mark.unisolated_rate_limit
@pytest.mark.asyncio
async def test_unisolated_marker_preserves_original_production_key_format(
    monkeypatch: pytest.MonkeyPatch,
    isolate_rate_limit_subjects: str | None,
) -> None:
    assert isolate_rate_limit_subjects is None
    store: dict[str, int] = {}
    frozen_now = 1_700_000_040.0
    _configure_limiter(monkeypatch, store, now=frozen_now)

    subject = "198.51.100.99"
    await rate_limit_service.enforce_rate_limit("login", subject, 1)

    expected_hash = hashlib.sha256(subject.encode()).hexdigest()
    expected_window = int(frozen_now // 60)
    expected_key = f"skill-passport:rate-limit:login:{expected_hash}:{expected_window}"
    assert list(store.keys()) == [expected_key]
    assert rate_limit_service._safe_subject(subject) == expected_hash


@pytest.mark.unisolated_rate_limit
def test_original_safe_subject_is_restored_when_monkeypatch_context_exits() -> None:
    original = rate_limit_service._safe_subject
    subject = "synthetic.account@example.test"

    with pytest.MonkeyPatch.context() as mp:
        install_rate_limit_subject_namespace(mp)
        assert rate_limit_service._safe_subject is not original
        assert rate_limit_service._safe_subject(subject) != original(subject)

    assert rate_limit_service._safe_subject is original
    assert rate_limit_service._safe_subject(subject) == hashlib.sha256(subject.encode()).hexdigest()
