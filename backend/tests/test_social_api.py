from __future__ import annotations

import uuid

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from starlette.testclient import TestClient

from app.api import social as social_api
from app.core.config import get_settings
from app.core.db import Base, get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.domain import (
    Evidence,
    EvidenceType,
    ExtractionStatus,
    Role,
    Skill,
    Student,
    StudentAchievement,
    StudentDigiLockerAccount,
    StudentSkill,
    VerificationTier,
)
from app.models.social import SocialPost, SocialPostEvidence
from app.services import digilocker_service


@pytest_asyncio.fixture
async def social_env(monkeypatch, tmp_path):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    SessionFactory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async def override_get_session():
        async with SessionFactory() as session:
            yield session

    monkeypatch.setenv("SKILL_PASSPORT_SOCIAL_MEDIA_STORAGE_DIR", str(tmp_path / "social_media"))
    monkeypatch.setenv("SKILL_PASSPORT_RATE_LIMITING_ENABLED", "false")
    get_settings.cache_clear()

    app.dependency_overrides[get_session] = override_get_session
    monkeypatch.setattr(social_api, "SessionLocal", SessionFactory)

    alice_id = uuid.uuid4()
    bob_id = uuid.uuid4()
    carol_id = uuid.uuid4()
    skill_py_id = uuid.uuid4()
    skill_react_id = uuid.uuid4()
    ev_id = uuid.uuid4()
    st_skill_id = uuid.uuid4()

    async with SessionFactory() as db:
        alice = Student(
            id=alice_id,
            email="alice.social@example.com",
            password_hash=hash_password("Pass123!"),
            full_name="Alice Verma",
            university="IIT Delhi",
            graduation_year=2026,
            career_goals={"target_roles": ["Backend Engineer"], "interests": ["AI/ML", "Distributed Systems"]},
        )
        bob = Student(
            id=bob_id,
            email="bob.social@example.com",
            password_hash=hash_password("Pass123!"),
            full_name="Bob Sharma",
            university="IIT Delhi",
            graduation_year=2026,
            career_goals={"target_roles": ["Frontend Engineer"], "interests": ["AI/ML", "React"]},
        )
        carol = Student(
            id=carol_id,
            email="carol.social@example.com",
            password_hash=hash_password("Pass123!"),
            full_name="Carol Nair",
            university="NIT Trichy",
            graduation_year=2027,
            career_goals={"target_roles": ["ML Engineer"], "interests": ["NLP"]},
        )
        py_skill = Skill(id=skill_py_id, canonical_name="FastAPI", category="Backend", aliases=[])
        react_skill = Skill(id=skill_react_id, canonical_name="React", category="Frontend", aliases=[])
        db.add_all([alice, bob, carol, py_skill, react_skill])
        await db.flush()

        ev = Evidence(
            id=ev_id,
            student_id=alice_id,
            evidence_type=EvidenceType.project,
            title="Async Distributed Queue",
            description="Built Redis-backed worker queue in Python.",
            external_url="https://github.com/alice/queue",
            extraction_status=ExtractionStatus.extracted,
        )
        db.add(ev)
        await db.flush()

        db.add(
            StudentSkill(
                id=st_skill_id,
                student_id=alice_id,
                skill_id=skill_py_id,
                source_evidence_id=ev_id,
                extraction_confidence=0.94,
                verification_tier=VerificationTier.verified,
                evidence_span="Built Redis-backed worker queue in Python",
            )
        )
        db.add(
            StudentSkill(
                id=uuid.uuid4(),
                student_id=bob_id,
                skill_id=skill_react_id,
                source_evidence_id=ev_id,
                extraction_confidence=0.88,
                verification_tier=VerificationTier.partially_verified,
                evidence_span="React UI components",
            )
        )
        db.add(
            StudentAchievement(
                id=uuid.uuid4(),
                student_id=alice_id,
                title="National AI Hackathon Winner",
                achievement_type="hackathon",
                issuer_organization="IIT Delhi TechFest",
                issue_date=alice.created_at if alice.created_at else __import__("datetime").datetime.now(__import__("datetime").timezone.utc),
                description="First place in AI systems track",
                verification_status="verified",
            )
        )
        await db.commit()

    yield {
        "alice_id": alice_id,
        "bob_id": bob_id,
        "carol_id": carol_id,
        "alice_token": create_access_token(alice_id, Role.student.value),
        "bob_token": create_access_token(bob_id, Role.student.value),
        "carol_token": create_access_token(carol_id, Role.student.value),
        "evidence_id": ev_id,
        "student_skill_id": st_skill_id,
        "session_factory": SessionFactory,
    }

    app.dependency_overrides.clear()
    get_settings.cache_clear()
    await engine.dispose()


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_feed_posts_media_evidence_polls_reactions_comments_and_visibility(social_env):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        # Unauthenticated rejected
        unauth = await client.get("/social/feed")
        assert unauth.status_code == 401

        # Evidence options strictly scoped to Alice
        ev_opts = await client.get("/social/evidence-options", headers=_headers(social_env["alice_token"]))
        assert ev_opts.status_code == 200
        assert len(ev_opts.json()) >= 2

        # PNG image upload with valid magic bytes & malicious file rejection
        png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRfakeimagecontent"
        up_ok = await client.post(
            "/social/media",
            headers=_headers(social_env["alice_token"]),
            files={"file": ("diagram.png", png_bytes, "image/png")},
        )
        assert up_ok.status_code == 201
        media_id = up_ok.json()["id"]

        up_bad = await client.post(
            "/social/media",
            headers=_headers(social_env["alice_token"]),
            files={"file": ("evil.html", b"<script>alert(1)</script>", "text/html")},
        )
        assert up_bad.status_code == 400

        # Create project showcase with attached verified evidence + uploaded media
        create_showcase = await client.post(
            "/social/posts",
            headers=_headers(social_env["alice_token"]),
            json={
                "post_type": "project_showcase",
                "title": "Lumina Distributed Queue",
                "content": "Released v1 with @Bob_Sharma #FastAPI #Systems",
                "visibility": "public",
                "media_ids": [media_id],
                "evidence_attachments": [
                    {"source_kind": "github", "source_id": str(social_env["evidence_id"])}
                ],
                "metadata_json": {
                    "project_name": "Lumina Queue",
                    "tech_stack": ["Python", "FastAPI", "Redis"],
                    "github_url": "https://github.com/alice/queue",
                    "completion_status": "Live v1.0",
                },
            },
        )
        assert create_showcase.status_code == 201
        post_data = create_showcase.json()
        post_id = post_data["id"]
        assert post_data["evidence_items"][0]["verification_tier"] == "verified"
        assert "fastapi" in post_data["hashtags"]

        # Bob can view public post media; cannot impersonate Alice's evidence
        media_dl = await client.get(
            f"/social/media/{media_id}",
            headers=_headers(social_env["bob_token"]),
        )
        assert media_dl.status_code == 200
        assert media_dl.content == png_bytes

        forged_ev = await client.post(
            "/social/posts",
            headers=_headers(social_env["bob_token"]),
            json={
                "post_type": "text",
                "content": "Trying to attach Alice evidence",
                "evidence_attachments": [
                    {"source_kind": "github", "source_id": str(social_env["evidence_id"])}
                ],
            },
        )
        assert forged_ev.status_code == 403

        # Reactions, nested comments, bookmark
        rx = await client.post(
            f"/social/posts/{post_id}/reactions",
            headers=_headers(social_env["bob_token"]),
            json={"reaction_type": "celebrate"},
        )
        assert rx.status_code == 200
        assert rx.json()["total_reactions"] == 1

        c1 = await client.post(
            f"/social/posts/{post_id}/comments",
            headers=_headers(social_env["bob_token"]),
            json={"content": "Impressive architecture!"},
        )
        assert c1.status_code == 201
        c1_id = c1.json()["id"]

        c2 = await client.post(
            f"/social/posts/{post_id}/comments",
            headers=_headers(social_env["alice_token"]),
            json={"content": "Thank you Bob!", "parent_comment_id": c1_id},
        )
        assert c2.status_code == 201

        comments = await client.get(
            f"/social/posts/{post_id}/comments",
            headers=_headers(social_env["bob_token"]),
        )
        assert comments.status_code == 200
        assert len(comments.json()) == 1
        assert len(comments.json()[0]["replies"]) == 1

        # Poll creation & voting
        poll = await client.post(
            "/social/posts",
            headers=_headers(social_env["alice_token"]),
            json={
                "post_type": "poll",
                "content": "Which backend stack next?",
                "poll_options": ["FastAPI", "Go", "Rust"],
            },
        )
        assert poll.status_code == 201
        poll_id = poll.json()["id"]
        opt_id = poll.json()["poll_options"][0]["id"]
        voted = await client.post(
            f"/social/posts/{poll_id}/vote",
            headers=_headers(social_env["bob_token"]),
            json={"option_id": opt_id},
        )
        assert voted.status_code == 200
        assert voted.json()[0]["votes_count"] == 1

        # Institution-only post visible to Bob (IIT Delhi), hidden from Carol (NIT Trichy)
        inst_post = await client.post(
            "/social/posts",
            headers=_headers(social_env["alice_token"]),
            json={
                "post_type": "text",
                "content": "IIT Delhi campus hackathon room 302",
                "visibility": "institution",
            },
        )
        assert inst_post.status_code == 201
        inst_post_id = inst_post.json()["id"]

        bob_view = await client.get(f"/social/posts/{inst_post_id}", headers=_headers(social_env["bob_token"]))
        assert bob_view.status_code == 200
        carol_view = await client.get(f"/social/posts/{inst_post_id}", headers=_headers(social_env["carol_token"]))
        assert carol_view.status_code == 403


@pytest.mark.asyncio
async def test_innovative_features_collaboration_skill_exchange_feedback_and_network(social_env):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        # 1. Collaboration Request flow
        collab_post = await client.post(
            "/social/posts",
            headers=_headers(social_env["alice_token"]),
            json={
                "post_type": "collaboration",
                "content": "Looking for a React developer for SIH finals",
                "collaboration": {
                    "project_title": "AI Placement Copilot",
                    "collaboration_type": "hackathon",
                    "required_skills": ["React", "TypeScript"],
                    "available_roles": ["Frontend Lead"],
                    "team_size": 4,
                },
            },
        )
        assert collab_post.status_code == 201
        collab_post_id = collab_post.json()["id"]

        apply_res = await client.post(
            f"/social/posts/{collab_post_id}/collaborations/apply",
            headers=_headers(social_env["bob_token"]),
            json={"desired_role": "Frontend Lead", "pitch": "Built React dashboards"},
        )
        assert apply_res.status_code == 200
        assert apply_res.json()["my_application_status"] == "pending"

        alice_post = await client.get(
            f"/social/posts/{collab_post_id}",
            headers=_headers(social_env["alice_token"]),
        )
        app_id = alice_post.json()["collaboration"]["applications"][0]["id"]
        dec_res = await client.post(
            f"/social/collaborations/applications/{app_id}/decide",
            headers=_headers(social_env["alice_token"]),
            json={"status": "accepted", "reviewer_note": "Welcome aboard!"},
        )
        assert dec_res.status_code == 200
        assert len(dec_res.json()["existing_members"]) == 2

        # 2. Skill Exchange flow
        sx_post = await client.post(
            "/social/posts",
            headers=_headers(social_env["alice_token"]),
            json={
                "post_type": "skill_exchange",
                "content": "Happy to swap FastAPI mentoring for React hooks",
                "skill_exchange": {
                    "teach_skills": ["FastAPI"],
                    "learn_skills": ["React"],
                    "experience_level": "advanced",
                    "availability": "Weekends",
                    "preferred_contact": "lumina_messages",
                },
            },
        )
        assert sx_post.status_code == 201
        offer_id = sx_post.json()["skill_exchange"]["id"]

        comp_res = await client.get(
            "/social/skill-exchanges/compatible",
            headers=_headers(social_env["bob_token"]),
        )
        assert comp_res.status_code == 200
        assert len(comp_res.json()) >= 1
        assert "React" in (comp_res.json()[0]["compatibility_reason"] or "")

        sx_req = await client.post(
            f"/social/skill-exchanges/{offer_id}/request",
            headers=_headers(social_env["bob_token"]),
            json={"offered_skill": "React", "requested_skill": "FastAPI", "message": "Let's pair!"},
        )
        assert sx_req.status_code == 200
        assert sx_req.json()["my_request_status"] == "pending"

        # 3. Feedback request flow
        fb_post = await client.post(
            "/social/posts",
            headers=_headers(social_env["alice_token"]),
            json={
                "post_type": "feedback_request",
                "content": "Please critique my backend API design",
                "feedback_request": {
                    "category": "github_project",
                    "target_url": "https://github.com/alice/queue",
                },
            },
        )
        assert fb_post.status_code == 201
        fb_post_id = fb_post.json()["id"]
        fb_comment = await client.post(
            f"/social/posts/{fb_post_id}/comments",
            headers=_headers(social_env["bob_token"]),
            json={"content": "Add idempotency keys to worker retries."},
        )
        fb_comment_id = fb_comment.json()["id"]
        helpful = await client.post(
            f"/social/posts/{fb_post_id}/feedback/helpful/{fb_comment_id}",
            headers=_headers(social_env["alice_token"]),
        )
        assert helpful.status_code == 200
        assert helpful.json()["helpful_comment_id"] == fb_comment_id

        # 4. Network & Intelligent recommendations & Notifications
        net_bob = await client.get("/social/network", headers=_headers(social_env["bob_token"]))
        assert net_bob.status_code == 200
        suggested_ids = [u["id"] for u in net_bob.json()["suggested"]]
        assert str(social_env["alice_id"]) in suggested_ids

        conn_res = await client.post(
            "/social/connections",
            headers=_headers(social_env["bob_token"]),
            json={"recipient_id": str(social_env["alice_id"]), "message": "Let's collaborate"},
        )
        assert conn_res.status_code == 201
        conn_id = conn_res.json()["id"]

        acc_res = await client.post(
            f"/social/connections/{conn_id}/accept",
            headers=_headers(social_env["alice_token"]),
        )
        assert acc_res.status_code == 200

        alice_notifs = await client.get("/social/notifications", headers=_headers(social_env["alice_token"]))
        assert alice_notifs.status_code == 200
        assert alice_notifs.json()["unread_count"] >= 2


@pytest.mark.asyncio
async def test_messaging_blocking_and_privacy_enforcement(social_env):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        # Carol updates privacy to restrict profile visibility to connections
        priv = await client.patch(
            "/social/privacy",
            headers=_headers(social_env["carol_token"]),
            json={"profile_visibility": "connections", "message_policy": "message_requests"},
        )
        assert priv.status_code == 200

        carol_prof = await client.get(
            f"/social/profile/{social_env['carol_id']}",
            headers=_headers(social_env["alice_token"]),
        )
        assert carol_prof.status_code == 200
        assert carol_prof.json()["restricted_notice"] is not None
        assert carol_prof.json()["verified_skills"] == []

        # Alice starts conversation with Carol -> pending message request
        conv_res = await client.post(
            "/social/conversations",
            headers=_headers(social_env["alice_token"]),
            json={"recipient_id": str(social_env["carol_id"])},
        )
        assert conv_res.status_code == 200
        assert conv_res.json()["request_status"] == "pending"
        conv_id = conv_res.json()["id"]

        # Idempotent send message
        m1 = await client.post(
            f"/social/conversations/{conv_id}/messages",
            headers=_headers(social_env["alice_token"]),
            json={"body": "Hi Carol!", "client_message_id": "msg-idem-1"},
        )
        m2 = await client.post(
            f"/social/conversations/{conv_id}/messages",
            headers=_headers(social_env["alice_token"]),
            json={"body": "Hi Carol!", "client_message_id": "msg-idem-1"},
        )
        assert m1.status_code == 201
        assert m2.status_code == 201
        assert m1.json()["id"] == m2.json()["id"]
        msg_id = m1.json()["id"]

        # Carol accepts request & reads
        dec = await client.post(
            f"/social/conversations/{conv_id}/request-decision",
            headers=_headers(social_env["carol_token"]),
            json={"decision": "accept"},
        )
        assert dec.status_code == 200
        read_res = await client.post(
            f"/social/conversations/{conv_id}/read",
            headers=_headers(social_env["carol_token"]),
        )
        assert read_res.status_code == 200

        # Alice edits message & adds reaction
        edited = await client.patch(
            f"/social/messages/{msg_id}",
            headers=_headers(social_env["alice_token"]),
            json={"body": "Hi Carol, updated!"},
        )
        assert edited.status_code == 200
        assert edited.json()["edited_at"] is not None

        # Alice posts something public, then Carol blocks Alice -> bidirectional block enforcement
        alice_post = await client.post(
            "/social/posts",
            headers=_headers(social_env["alice_token"]),
            json={"post_type": "text", "content": "Public note by Alice"},
        )
        alice_post_id = alice_post.json()["id"]

        blk = await client.post(
            f"/social/blocks/{social_env['alice_id']}",
            headers=_headers(social_env["carol_token"]),
        )
        assert blk.status_code == 200

        # Carol cannot see Alice's post; Alice cannot message Carol or view Carol's profile
        assert (
            await client.get(
                f"/social/posts/{alice_post_id}",
                headers=_headers(social_env["carol_token"]),
            )
        ).status_code == 403
        assert (
            await client.post(
                f"/social/conversations/{conv_id}/messages",
                headers=_headers(social_env["alice_token"]),
                json={"body": "Blocked check"},
            )
        ).status_code == 403
        assert (
            await client.get(
                f"/social/profile/{social_env['carol_id']}",
                headers=_headers(social_env["alice_token"]),
            )
        ).status_code == 404

        # Carol sees Alice in blocked list, no notification sent to Alice about block
        alice_notifs = await client.get("/social/notifications", headers=_headers(social_env["alice_token"]))
        assert all("block" not in n["notification_type"] for n in alice_notifs.json()["items"])
        blocks_list = await client.get("/social/blocks", headers=_headers(social_env["carol_token"]))
        assert any(b["student_id"] == str(social_env["alice_id"]) for b in blocks_list.json())


def test_websocket_realtime_messaging_and_presence(monkeypatch, tmp_path):
    import asyncio
    import gc
    from contextlib import asynccontextmanager

    from fastapi import FastAPI
    from sqlalchemy.pool import StaticPool

    db_file = tmp_path / "ws_test.db"
    alice_id = uuid.uuid4()
    bob_id = uuid.uuid4()

    async def _seed_ws():
        seed_engine = create_async_engine(
            f"sqlite+aiosqlite:///{db_file}",
            future=True,
            poolclass=StaticPool,
        )
        seed_session_factory = async_sessionmaker(seed_engine, expire_on_commit=False, class_=AsyncSession)
        async with seed_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with seed_session_factory() as db:
            db.add_all([
                Student(
                    id=alice_id,
                    email="alice.ws@example.com",
                    password_hash=hash_password("Pass123!"),
                    full_name="Alice WS",
                    university="IIT Delhi",
                ),
                Student(
                    id=bob_id,
                    email="bob.ws@example.com",
                    password_hash=hash_password("Pass123!"),
                    full_name="Bob WS",
                    university="IIT Delhi",
                ),
            ])
            await db.commit()
        await seed_engine.dispose()

    asyncio.run(_seed_ws())

    ws_state: dict[str, object] = {}

    @asynccontextmanager
    async def ws_lifespan(_app: FastAPI):
        ws_engine = create_async_engine(
            f"sqlite+aiosqlite:///{db_file}",
            future=True,
            poolclass=StaticPool,
        )
        session_factory = async_sessionmaker(ws_engine, expire_on_commit=False, class_=AsyncSession)
        ws_state["session_factory"] = session_factory
        monkeypatch.setattr(social_api, "SessionLocal", session_factory)
        try:
            yield
        finally:
            await ws_engine.dispose()
            gc.collect()
            await asyncio.sleep(0.05)

    ws_app = FastAPI(lifespan=ws_lifespan)
    ws_app.include_router(social_api.router)

    async def override_get_session():
        session_factory = ws_state["session_factory"]
        assert isinstance(session_factory, async_sessionmaker)
        async with session_factory() as session:
            yield session

    monkeypatch.setenv("SKILL_PASSPORT_RATE_LIMITING_ENABLED", "false")
    monkeypatch.setenv("SKILL_PASSPORT_REDIS_URL", "")
    monkeypatch.setenv("REDIS_URL", "")
    get_settings.cache_clear()
    ws_app.dependency_overrides[get_session] = override_get_session

    alice_token = create_access_token(alice_id, Role.student.value)
    bob_token = create_access_token(bob_id, Role.student.value)

    try:
        with TestClient(ws_app) as ws_client:
            conv = ws_client.post(
                "/social/conversations",
                headers=_headers(alice_token),
                json={"recipient_id": str(bob_id)},
            )
            assert conv.status_code == 200
            conv_id = conv.json()["id"]

            with ws_client.websocket_connect(f"/social/ws?token={alice_token}") as ws_alice:
                hello_a = ws_alice.receive_json()
                assert hello_a["type"] == "connected"
                with ws_client.websocket_connect(f"/social/ws?token={bob_token}") as ws_bob:
                    hello_b = ws_bob.receive_json()
                    assert hello_b["type"] == "connected"

                    ws_alice.send_json(
                        {
                            "type": "message.send",
                            "conversation_id": conv_id,
                            "body": "Hello Bob via WebSocket!",
                            "client_message_id": "ws-msg-1",
                        }
                    )
                    ev_a = ws_alice.receive_json()
                    ev_b = ws_bob.receive_json()
                    assert ev_a["type"] == "message.created"
                    assert ev_b["type"] == "message.created"
                    assert ev_b["payload"]["message"]["body"] == "Hello Bob via WebSocket!"
    finally:
        get_settings.cache_clear()


@pytest.mark.asyncio
@pytest.mark.parametrize("env_value", ["production", "development", "staging", "", "Demo"])
async def test_legacy_digilocker_linkage_cannot_produce_trusted_social_evidence_cards(
    social_env,
    monkeypatch: pytest.MonkeyPatch,
    env_value: str,
) -> None:
    """Unproven/legacy DigiLocker linkage and evidence never appear as government-verified cards."""
    base = get_settings()
    monkeypatch.setattr(
        digilocker_service,
        "get_settings",
        lambda: base.model_copy(update={"environment": env_value}),
    )

    session_factory = social_env["session_factory"]
    alice_id = social_env["alice_id"]
    dl_account_id = uuid.uuid4()
    dl_ev_id = uuid.uuid4()
    dl_skill_id = uuid.uuid4()
    dl_st_skill_id = uuid.uuid4()

    async with session_factory() as db:
        db.add(
            StudentDigiLockerAccount(
                id=dl_account_id,
                student_id=alice_id,
                digilocker_id_hash="b" * 64,
                is_linked=True,
            )
        )
        skill = Skill(id=dl_skill_id, canonical_name=f"DLSkill-{uuid.uuid4().hex[:6]}", category="AI", aliases=[])
        db.add(skill)
        db.add(
            Evidence(
                id=dl_ev_id,
                student_id=alice_id,
                evidence_type=EvidenceType.certification,
                title="Legacy DigiLocker Transcript",
                description="Simulated transcript",
                external_url="in.gov.digilocker.stateuniv.degree",
                extraction_status=ExtractionStatus.extracted,
                raw_metadata={"signature_verified": True},
            )
        )
        await db.flush()
        db.add(
            StudentSkill(
                id=dl_st_skill_id,
                student_id=alice_id,
                skill_id=dl_skill_id,
                source_evidence_id=dl_ev_id,
                extraction_confidence=0.95,
                verification_tier=VerificationTier.verified,
                evidence_span="Simulated transcript",
            )
        )
        await db.commit()

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        ev_opts = await client.get(
            "/social/evidence-options",
            headers=_headers(social_env["alice_token"]),
        )
        assert ev_opts.status_code == 200
        items = ev_opts.json()

        # Legacy StudentDigiLockerAccount must not be selectable outside demo/test
        assert all(item["source_id"] != str(dl_account_id) for item in items)

        # Legacy DigiLocker-derived Evidence must never claim verified tier
        legacy_ev_cards = [item for item in items if item["source_id"] == str(dl_ev_id)]
        assert len(legacy_ev_cards) == 1
        assert legacy_ev_cards[0]["verification_tier"] == "unverified"
        assert "government" not in (legacy_ev_cards[0]["subtitle"] or "").lower()

        # Derived StudentSkill card from legacy DigiLocker evidence must also be unverified
        derived_skill_cards = [item for item in items if item["source_id"] == str(dl_st_skill_id)]
        assert len(derived_skill_cards) == 1
        assert derived_skill_cards[0]["source_kind"] == "skill"
        assert derived_skill_cards[0]["verification_tier"] == "unverified"
        assert "government" not in (derived_skill_cards[0]["subtitle"] or "").lower()

        # Legitimate non-DigiLocker verified skill card remains verified
        legit_skill_cards = [
            item for item in items if item["source_id"] == str(social_env["student_skill_id"])
        ]
        assert len(legit_skill_cards) == 1
        assert legit_skill_cards[0]["verification_tier"] == "verified"


@pytest.mark.asyncio
async def test_older_digilocker_source_evidence_outside_recent_limit_caps_derived_skill(
    social_env,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Provenance check for StudentSkill must not rely on the 30-row recent Evidence query."""
    from datetime import UTC, datetime, timedelta

    base = get_settings()
    monkeypatch.setattr(
        digilocker_service,
        "get_settings",
        lambda: base.model_copy(update={"environment": "production"}),
    )

    session_factory = social_env["session_factory"]
    alice_id = social_env["alice_id"]
    old_dl_ev_id = uuid.uuid4()
    old_dl_skill_id = uuid.uuid4()
    old_dl_st_skill_id = uuid.uuid4()
    now = datetime.now(UTC)

    async with session_factory() as db:
        db.add(
            Evidence(
                id=old_dl_ev_id,
                student_id=alice_id,
                evidence_type=EvidenceType.digilocker_credential,
                title="Old DigiLocker Cert",
                description="Old simulated cert",
                external_url="in.gov.digilocker.aicte.cert",
                extraction_status=ExtractionStatus.extracted,
                submitted_at=now - timedelta(days=90),
            )
        )
        db.add(Skill(id=old_dl_skill_id, canonical_name="OldDLSkill", category="ML", aliases=[]))
        # Insert 35 newer unrelated evidence rows so old_dl_ev_id falls outside limit(30)
        for idx in range(35):
            db.add(
                Evidence(
                    student_id=alice_id,
                    evidence_type=EvidenceType.project,
                    title=f"Newer Project {idx}",
                    description="Unrelated project evidence",
                    submitted_at=now - timedelta(minutes=idx),
                    extraction_status=ExtractionStatus.extracted,
                )
            )
        await db.flush()
        db.add(
            StudentSkill(
                id=old_dl_st_skill_id,
                student_id=alice_id,
                skill_id=old_dl_skill_id,
                source_evidence_id=old_dl_ev_id,
                extraction_confidence=0.92,
                verification_tier=VerificationTier.verified,
                evidence_span="Old simulated cert",
            )
        )
        await db.commit()

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        ev_opts = await client.get(
            "/social/evidence-options",
            headers=_headers(social_env["alice_token"]),
        )
        assert ev_opts.status_code == 200
        items = ev_opts.json()
        assert all(item["source_id"] != str(old_dl_ev_id) for item in items)
        skill_cards = [item for item in items if item["source_id"] == str(old_dl_st_skill_id)]
        assert len(skill_cards) == 1
        assert skill_cards[0]["verification_tier"] == "unverified"


@pytest.mark.asyncio
async def test_historical_social_post_evidence_snapshots_contained_without_db_mutation(
    social_env,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Historical trusted DigiLocker SocialPostEvidence snapshots are downgraded at read time only."""
    from sqlalchemy import select

    base = get_settings()
    monkeypatch.setattr(
        digilocker_service,
        "get_settings",
        lambda: base.model_copy(update={"environment": "production"}),
    )

    session_factory = social_env["session_factory"]
    alice_id = social_env["alice_id"]
    post_id = uuid.uuid4()
    dl_ev_id = uuid.uuid4()
    dl_wallet_id = uuid.uuid4()
    dl_skill_id = uuid.uuid4()
    dl_st_skill_id = uuid.uuid4()
    deleted_dl_source_id = uuid.uuid4()

    card_dl_ev_id = uuid.uuid4()
    card_dl_wallet_id = uuid.uuid4()
    card_dl_skill_id = uuid.uuid4()
    card_missing_dl_id = uuid.uuid4()
    card_legit_id = uuid.uuid4()

    async with session_factory() as db:
        db.add(
            StudentDigiLockerAccount(
                id=dl_wallet_id,
                student_id=alice_id,
                digilocker_id_hash="d" * 64,
                is_linked=True,
            )
        )
        db.add(
            Evidence(
                id=dl_ev_id,
                student_id=alice_id,
                evidence_type=EvidenceType.certification,
                title="Historical DigiLocker Cert",
                description="Simulated cert",
                external_url="in.gov.digilocker.swayam.nptel",
                extraction_status=ExtractionStatus.extracted,
                raw_metadata={"signature_verified": True},
            )
        )
        db.add(Skill(id=dl_skill_id, canonical_name="HistDLSkill", category="DL", aliases=[]))
        await db.flush()
        db.add(
            StudentSkill(
                id=dl_st_skill_id,
                student_id=alice_id,
                skill_id=dl_skill_id,
                source_evidence_id=dl_ev_id,
                extraction_confidence=0.9,
                verification_tier=VerificationTier.verified,
                evidence_span="Simulated cert",
            )
        )
        db.add(
            SocialPost(
                id=post_id,
                author_id=alice_id,
                post_type="text",
                content="Historical evidence showcase",
                visibility="public",
            )
        )
        await db.flush()
        db.add_all(
            [
                SocialPostEvidence(
                    id=card_dl_ev_id,
                    post_id=post_id,
                    source_kind="evidence",
                    source_id=dl_ev_id,
                    verification_tier="verified",
                    snapshot_json={
                        "title": "Historical DigiLocker Cert",
                        "subtitle": "Certification",
                        "verification_tier": "verified",
                        "external_url": "in.gov.digilocker.swayam.nptel",
                    },
                ),
                SocialPostEvidence(
                    id=card_dl_wallet_id,
                    post_id=post_id,
                    source_kind="digilocker",
                    source_id=dl_wallet_id,
                    verification_tier="verified",
                    snapshot_json={
                        "title": "DigiLocker Academic Credential Wallet Linked",
                        "subtitle": "Government-backed credential status (no private IDs exposed)",
                        "verification_tier": "verified",
                        "source_kind": "digilocker",
                    },
                ),
                SocialPostEvidence(
                    id=card_dl_skill_id,
                    post_id=post_id,
                    source_kind="skill",
                    source_id=dl_st_skill_id,
                    verification_tier="verified",
                    snapshot_json={
                        "title": "Skill Passport: HistDLSkill",
                        "subtitle": "DL",
                        "verification_tier": "verified",
                        "source_kind": "skill",
                    },
                ),
                SocialPostEvidence(
                    id=card_missing_dl_id,
                    post_id=post_id,
                    source_kind="digilocker",
                    source_id=deleted_dl_source_id,
                    verification_tier="verified",
                    snapshot_json={
                        "title": "Deleted DigiLocker Credential",
                        "subtitle": "Government-backed credential",
                        "verification_tier": "verified",
                        "source_kind": "digilocker",
                    },
                ),
                SocialPostEvidence(
                    id=card_legit_id,
                    post_id=post_id,
                    source_kind="github",
                    source_id=social_env["evidence_id"],
                    verification_tier="verified",
                    snapshot_json={
                        "title": "Async Distributed Queue",
                        "subtitle": "Project",
                        "verification_tier": "verified",
                        "source_kind": "github",
                    },
                ),
            ]
        )
        await db.commit()

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        resp = await client.get(f"/social/posts/{post_id}", headers=_headers(social_env["alice_token"]))
        assert resp.status_code == 200
        by_card_id = {card["id"]: card for card in resp.json()["evidence_items"]}

        for dl_card_id in (card_dl_ev_id, card_dl_wallet_id, card_dl_skill_id, card_missing_dl_id):
            card = by_card_id[str(dl_card_id)]
            assert card["verification_tier"] == "unverified"
            assert card["snapshot_json"]["verification_tier"] == "unverified"
            assert "government-backed" not in str(card["snapshot_json"].get("subtitle") or "").lower()

        legit_card = by_card_id[str(card_legit_id)]
        assert legit_card["verification_tier"] == "verified"
        assert legit_card["snapshot_json"]["verification_tier"] == "verified"

    # Stored database rows must remain unmodified after read-time containment
    async with session_factory() as db:
        rows = (
            await db.scalars(
                select(SocialPostEvidence).where(SocialPostEvidence.post_id == post_id)
            )
        ).all()
        assert all(row.verification_tier == "verified" for row in rows)
        assert all(row.snapshot_json.get("verification_tier") == "verified" for row in rows)


@pytest.mark.asyncio
async def test_demo_digilocker_social_evidence_card_is_clearly_simulated(
    social_env,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """In authorized demo mode, DigiLocker wallet card is explicitly unverified/simulated."""
    base = get_settings()
    monkeypatch.setattr(
        digilocker_service,
        "get_settings",
        lambda: base.model_copy(update={"environment": "demo"}),
    )

    session_factory = social_env["session_factory"]
    dl_account_id = uuid.uuid4()
    async with session_factory() as db:
        db.add(
            StudentDigiLockerAccount(
                id=dl_account_id,
                student_id=social_env["alice_id"],
                digilocker_id_hash="c" * 64,
                is_linked=True,
            )
        )
        await db.commit()

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        ev_opts = await client.get(
            "/social/evidence-options",
            headers=_headers(social_env["alice_token"]),
        )
        assert ev_opts.status_code == 200
        wallet_cards = [item for item in ev_opts.json() if item["source_id"] == str(dl_account_id)]
        assert len(wallet_cards) == 1
        assert wallet_cards[0]["verification_tier"] == "unverified"
        assert "simulated" in wallet_cards[0]["title"].lower()
        assert "not government-verified" in (wallet_cards[0]["subtitle"] or "").lower()


@pytest.mark.asyncio
async def test_author_verified_skills_count_excludes_metadata_only_simulated_evidence(
    social_env,
) -> None:
    """Aggregate verified_skills_count applies the same provenance policy as individual cards."""
    session_factory = social_env["session_factory"]
    alice_id = social_env["alice_id"]
    post_id = uuid.uuid4()
    sim_ev_id = uuid.uuid4()
    sim_meta_ev_id = uuid.uuid4()
    sim_skill_a = uuid.uuid4()
    sim_skill_b = uuid.uuid4()

    async with session_factory() as db:
        db.add_all(
            [
                Skill(id=sim_skill_a, canonical_name="MetaSimSkillA", category="AI", aliases=[]),
                Skill(id=sim_skill_b, canonical_name="MetaSimSkillB", category="AI", aliases=[]),
                Evidence(
                    id=sim_ev_id,
                    student_id=alice_id,
                    evidence_type=EvidenceType.project,
                    title="Metadata-only simulated project",
                    description="No digilocker URL or type, only raw_metadata.simulated",
                    external_url="https://example.com/demo",
                    extraction_status=ExtractionStatus.extracted,
                    raw_metadata={"simulated": True},
                ),
                Evidence(
                    id=sim_meta_ev_id,
                    student_id=alice_id,
                    evidence_type=EvidenceType.certification,
                    title="Metadata-only simulated cert",
                    description="No digilocker URL or type, only verification_source",
                    external_url="https://example.com/demo-cert",
                    extraction_status=ExtractionStatus.extracted,
                    raw_metadata={"verification_source": "simulated_demo"},
                ),
            ]
        )
        await db.flush()
        db.add_all(
            [
                StudentSkill(
                    student_id=alice_id,
                    skill_id=sim_skill_a,
                    source_evidence_id=sim_ev_id,
                    extraction_confidence=0.9,
                    verification_tier=VerificationTier.verified,
                    evidence_span="simulated",
                ),
                StudentSkill(
                    student_id=alice_id,
                    skill_id=sim_skill_b,
                    source_evidence_id=sim_meta_ev_id,
                    extraction_confidence=0.9,
                    verification_tier=VerificationTier.partially_verified,
                    evidence_span="simulated_demo",
                ),
                SocialPost(
                    id=post_id,
                    author_id=alice_id,
                    post_type="text",
                    content="Check verified skill count consistency",
                    visibility="public",
                ),
            ]
        )
        await db.commit()

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        resp = await client.get(
            f"/social/posts/{post_id}",
            headers=_headers(social_env["alice_token"]),
        )
        assert resp.status_code == 200
        # Alice has exactly 1 legitimate verified skill from social_env; both metadata-only
        # simulated skills must be excluded from author.verified_skills_count.
        assert resp.json()["author"]["verified_skills_count"] == 1
