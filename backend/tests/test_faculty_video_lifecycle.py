"""Faculty video storage lifecycle regression tests."""

import io
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.services import academician_service


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("failure_stage", "retain_file"),
    [
        ("flush", False),
        ("commit", True),
        ("refresh", True),
        ("none", True),
    ],
)
async def test_faculty_video_storage_lifecycle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
    retain_file: bool,
) -> None:
    storage_root = tmp_path / "uploads"
    video_root = storage_root / "videos"
    video_root.mkdir(parents=True)

    existing = video_root / "existing.mp4"
    existing.write_bytes(b"existing media")

    def isolated_path(value: str) -> Path:
        if value == "/app/uploads":
            return storage_root

        if value == "/app/uploads/videos":
            return video_root

        return Path(value)

    monkeypatch.setattr(
        academician_service,
        "Path",
        isolated_path,
    )

    faculty_id = uuid4()

    faculty = SimpleNamespace(
        id=faculty_id,
        full_name="Synthetic Faculty",
        institution_name="Synthetic Institution",
        designation="Professor",
        department="Computer Science",
    )

    session = MagicMock()
    session.get = AsyncMock(return_value=faculty)
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()

    response = MagicMock()

    monkeypatch.setattr(
        academician_service,
        "_to_faculty_video_response",
        lambda video: response,
    )

    if failure_stage != "none":
        operation = getattr(session, failure_stage)
        operation.side_effect = RuntimeError(
            "Synthetic database failure"
        )

    async def upload():
        return await academician_service.upload_faculty_video_file(
            validator_transport=_accepted_transport(),
            session=session,
            faculty_id=faculty_id,
            source=io.BytesIO(b"synthetic video fixture"),
            max_upload_bytes=1024,
            original_filename="fixture.mp4",
            title="Lifecycle regression",
        )

    if failure_stage == "none":
        assert await upload() is response
    else:
        with pytest.raises(
            RuntimeError,
            match="Synthetic database failure",
        ):
            await upload()

    assert existing.read_bytes() == b"existing media"

    assert not list(video_root.glob("*.part"))

    new_files = [
        item for item in video_root.iterdir()
        if item != existing
    ]

    if retain_file:
        assert len(new_files) == 1
        assert new_files[0].read_bytes() == (
            b"synthetic video fixture"
        )

        record = session.add.call_args.args[0]

        assert record.storage_key == new_files[0].name
        assert record.faculty_id == faculty_id
    else:
        assert not new_files

    session.flush.assert_awaited_once()

    if failure_stage == "flush":
        session.commit.assert_not_awaited()
        session.refresh.assert_not_awaited()

    elif failure_stage == "commit":
        session.commit.assert_awaited_once()
        session.refresh.assert_not_awaited()

    else:
        session.commit.assert_awaited_once()
        session.refresh.assert_awaited_once()



def _accepted_transport():
    from unittest.mock import AsyncMock, Mock

    from app.services.private_video_validator_client import ValidatorResult

    transport = Mock()
    transport.validate = AsyncMock(
        return_value=ValidatorResult(
            response=(
                b'{"status":"accepted",'
                b'"extension":".mp4",'
                b'"content_type":"video/mp4"}'
            ),
            exit_code=0,
        )
    )
    return transport
