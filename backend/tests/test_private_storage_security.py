
"""Regression tests for LSA-026 private storage isolation."""

from pathlib import Path

import pytest

from app.core.config import Settings


@pytest.mark.parametrize(
    "field",
    [
        "resume_storage_dir",
        "linkedin_storage_dir",
        "social_media_storage_dir",
    ],
)
def test_independent_private_storage_is_allowed(
    tmp_path: Path,
    field: str,
) -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="development",
    )

    setattr(settings, field, tmp_path / "private")

    settings.validate_for_runtime()


def test_default_storage_isolation_is_valid() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="development",
    )

    settings.validate_storage_isolation()


def test_storage_validation_runs_in_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="development",
    )

    observed = []

    def validate_storage(self: Settings) -> None:
        observed.append(True)

    monkeypatch.setattr(
        Settings,
        "validate_storage_isolation",
        validate_storage,
    )

    settings.validate_for_runtime()

    assert observed == [True]


def test_public_storage_policy_is_explicit() -> None:
    from starlette.routing import Mount

    from app.main import app

    upload_mounts = {
        route.path
        for route in app.routes
        if isinstance(route, Mount)
        and route.path.startswith("/uploads")
    }

    assert upload_mounts == {
        "/uploads/avatars",
        "/uploads/videos",
    }


@pytest.mark.parametrize(
    "field",
    [
        "resume_storage_dir",
        "linkedin_storage_dir",
        "social_media_storage_dir",
    ],
)
@pytest.mark.parametrize("category", ["avatars", "videos"])
@pytest.mark.parametrize(
    "relationship",
    ["same", "child", "parent"],
)
def test_overlapping_storage_is_rejected(
    field: str,
    category: str,
    relationship: str,
) -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="development",
    )

    uploads_root = (
        Path("/app/uploads")
        if Path("/app/uploads").exists()
        else Path("./uploads")
    ).resolve()

    public_root = uploads_root / category

    invalid_paths = {
        "same": public_root,
        "child": public_root / "private",
        "parent": public_root.parent,
    }

    setattr(settings, field, invalid_paths[relationship])

    with pytest.raises(
        RuntimeError,
        match="must not overlap public asset storage",
    ):
        settings.validate_for_runtime()


def test_public_static_mounts_disable_symlink_following() -> None:
    from starlette.routing import Mount
    from starlette.staticfiles import StaticFiles

    from app.main import app

    mounts = [
        route
        for route in app.routes
        if isinstance(route, Mount)
        and route.path.startswith("/uploads/")
    ]

    assert len(mounts) == 2

    for route in mounts:
        assert isinstance(route.app, StaticFiles)
        assert route.app.follow_symlink is False
