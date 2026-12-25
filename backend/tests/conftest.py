"""Shared pytest fixtures for test isolation."""

from uuid import uuid4

import pytest

from app.services import rate_limit_service


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "unisolated_rate_limit: opt out of per-test Redis rate-limit subject namespacing",
    )


def install_rate_limit_subject_namespace(monkeypatch: pytest.MonkeyPatch) -> str:
    """Install a unique per-context namespace onto ``rate_limit_service._safe_subject``."""
    namespace = uuid4().hex
    original_safe_subject = rate_limit_service._safe_subject

    def namespaced_safe_subject(subject: str) -> str:
        return original_safe_subject(f"{namespace}:{subject}")

    monkeypatch.setattr(rate_limit_service, "_safe_subject", namespaced_safe_subject)
    return namespace


@pytest.fixture(autouse=True)
def isolate_rate_limit_subjects(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> str | None:
    """Namespace Redis rate-limit subjects per test without disabling enforcement.

    Tests that verify the exact unnamespaced production key format may opt out
    with ``@pytest.mark.unisolated_rate_limit``.
    """
    if request.node.get_closest_marker("unisolated_rate_limit") is not None:
        return None
    return install_rate_limit_subject_namespace(monkeypatch)
