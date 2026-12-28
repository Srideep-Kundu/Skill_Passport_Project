"""Comprehensive tests for the Lumina Intel Intelligent Aptitude Platform."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.db import Base, get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.aptitude import (
    AptitudeCategory,
    AptitudeCompanyPattern,
    AptitudeQuestionVersion,
    AptitudeTopic,
    AptitudeTournament,
)
from app.models.domain import (
    Academician,
    Evidence,
    ProctoringRiskLevel,
    ProctoringSession,
    ProctoringSessionStatus,
    Recruiter,
    Role,
    Student,
)
from app.models.social import SocialBlock
from app.services.aptitude_arena_service import compute_elo_delta
from app.services.aptitude_generators import generate_batch
from app.services.aptitude_providers import (
    sync_aptitude_api,
    sync_gsm8k_dataset,
    sync_opentdb,
    sync_quizapi,
)
from app.services.aptitude_validator import validate_question_candidate
from seed.seed_aptitude import seed_aptitude


@pytest_asyncio.fixture
async def aptitude_env(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async def override_get_session():
        async with session_factory() as session:
            yield session

    monkeypatch.setenv("SKILL_PASSPORT_RATE_LIMITING_ENABLED", "false")
    monkeypatch.setenv("SKILL_PASSPORT_APTITUDE_PROVIDER_APTITUDE_API_ENABLED", "false")
    monkeypatch.setenv("SKILL_PASSPORT_APTITUDE_PROVIDER_GSM8K_ENABLED", "false")
    monkeypatch.setenv("SKILL_PASSPORT_APTITUDE_PROVIDER_OPENTDB_ENABLED", "false")
    monkeypatch.setenv("SKILL_PASSPORT_APTITUDE_PROVIDER_QUIZAPI_ENABLED", "false")
    get_settings.cache_clear()
    app.dependency_overrides[get_session] = override_get_session

    alice_id = uuid.uuid4()
    bob_id = uuid.uuid4()
    faculty_id = uuid.uuid4()
    recruiter_id = uuid.uuid4()

    async with session_factory() as db:
        db.add_all(
            [
                Student(
                    id=alice_id,
                    email="alice.apt@example.com",
                    password_hash=hash_password("Pass123!"),
                    full_name="Alice Aptitude",
                    university="IIT Delhi",
                    recruiter_evidence_consent=True,
                ),
                Student(
                    id=bob_id,
                    email="bob.apt@example.com",
                    password_hash=hash_password("Pass123!"),
                    full_name="Bob Aptitude",
                    university="NIT Trichy",
                    recruiter_evidence_consent=False,
                ),
                Academician(
                    id=faculty_id,
                    email="fac.apt@example.com",
                    password_hash=hash_password("Pass123!"),
                    full_name="Dr. Faculty",
                    institution_name="IIT Delhi",
                    department="Computer Science",
                    designation="Professor",
                ),
                Recruiter(
                    id=recruiter_id,
                    email="rec.apt@example.com",
                    password_hash=hash_password("Pass123!"),
                    full_name="Recruiter Apt",
                    company_name="Acme Corp",
                ),
            ]
        )
        await db.commit()
        await seed_aptitude(db)

    yield {
        "alice_id": alice_id,
        "bob_id": bob_id,
        "faculty_id": faculty_id,
        "recruiter_id": recruiter_id,
        "alice_token": create_access_token(alice_id, Role.student.value),
        "bob_token": create_access_token(bob_id, Role.student.value),
        "faculty_token": create_access_token(faculty_id, Role.academician.value),
        "recruiter_token": create_access_token(recruiter_id, Role.recruiter.value),
        "session_factory": session_factory,
    }

    app.dependency_overrides.clear()
    get_settings.cache_clear()
    await engine.dispose()


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_taxonomy_generators_validation_and_providers(aptitude_env):
    sf = aptitude_env["session_factory"]
    async with sf() as db:
        cats = (await db.scalars(select(AptitudeCategory))).all()
        topics = (await db.scalars(select(AptitudeTopic))).all()
        assert len(cats) == 5
        assert len(topics) == 90
        assert all("psychometric" not in c.name.casefold() for c in cats)

        # Deterministic batch generation produces unique valid items
        batch = generate_batch(count=25, seed=42)
        assert len(batch) == 25
        for item in batch:
            if item.question_type == "mcq":
                assert len(item.options) == 4
                assert sum(1 for _k, _l, ok in item.options if ok) == 1
                labels = [lbl for _k, lbl, _ok in item.options]
                assert len(set(labels)) == 4

        # Anti-psychometric screening rejects personality prompts
        bad = await validate_question_candidate(
            db,
            category_slug="verbal-ability",
            topic_slug="grammar",
            difficulty=2,
            question_type="mcq",
            prompt="According to the MBTI personality trait scale, which type prefers crowds?",
            options=[("A", "E", True), ("B", "I", False), ("C", "N", False), ("D", "S", False)],
            correct_answer={"key": "A"},
            explanation="Personality test item.",
            license_name="Internal",
            source_slug="curated-internal",
        )
        assert bad.status == "rejected"

        # Disabled external providers fail soft cleanly without network calls
        for res in [
            await sync_aptitude_api(db),
            await sync_gsm8k_dataset(db),
            await sync_opentdb(db),
            await sync_quizapi(db),
        ]:
            assert res.questions == []
            assert res.skipped_reason is not None


@pytest.mark.asyncio
async def test_practice_dashboard_tutor_revision_and_analytics(aptitude_env):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        # Empty onboarding state
        dash0 = await client.get("/aptitude/dashboard", headers=_hdr(aptitude_env["alice_token"]))
        assert dash0.status_code == 200
        assert dash0.json()["has_activity"] is False
        assert dash0.json()["placement_readiness"]["status"] == "insufficient_data"

        # Start practice session
        prac = await client.post(
            "/aptitude/practice/start",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"question_count": 3, "adaptive": True, "filter_mode": "unattempted"},
        )
        assert prac.status_code == 200
        sess = prac.json()
        assert len(sess["questions"]) == 3
        first_q = sess["questions"][0]

        # Pre-submit safe schema does not leak answers
        assert "correct_answer" not in first_q
        assert "explanation" not in first_q

        # Tutor works during practice
        tutor = await client.post(
            "/aptitude/tutor",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"question_id": first_q["id"], "mode": "hint"},
        )
        assert tutor.status_code == 200
        assert tutor.json()["content"]

        # Bookmark & report question
        bm = await client.post(
            f"/aptitude/questions/{first_q['id']}/bookmark",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"note": "Review shortcut"},
        )
        assert bm.status_code == 200 and bm.json()["bookmarked"] is True

        rep = await client.post(
            f"/aptitude/questions/{first_q['id']}/report",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"reason": "typo_formatting", "details": "Check spacing"},
        )
        assert rep.status_code == 201

        # Submit answer and get immediate feedback
        ans_payload = {"value": 0} if first_q["question_type"] == "numerical" else {"key": first_q["options"][0]["option_key"]}
        ans = await client.post(
            f"/aptitude/sessions/{sess['id']}/answer",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"question_id": first_q["id"], "answer_payload": ans_payload, "response_time_ms": 12000},
        )
        assert ans.status_code == 200
        assert ans.json()["explanation"] is not None

        # Revision queue contains bookmarked/attempted item
        rev = await client.get("/aptitude/revision?filter_by=all", headers=_hdr(aptitude_env["alice_token"]))
        assert rev.status_code == 200
        assert rev.json()["total"] >= 1

        # Analytics returns real null percentile when cohort < 3
        analytics = await client.get("/aptitude/analytics", headers=_hdr(aptitude_env["alice_token"]))
        assert analytics.status_code == 200
        assert analytics.json()["percentile"] is None


@pytest.mark.asyncio
async def test_mock_test_no_leak_idempotency_company_gate_and_verified_score(aptitude_env):
    sf = aptitude_env["session_factory"]
    proc_id = uuid.uuid4()
    async with sf() as db:
        db.add(
            ProctoringSession(
                id=proc_id,
                student_id=aptitude_env["alice_id"],
                status=ProctoringSessionStatus.completed,
                integrity_score=96.0,
                risk_level=ProctoringRiskLevel.low,
                total_violations=0,
            )
        )
        await db.commit()

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        # Unverified company pattern must be blocked
        patterns = (await client.get("/aptitude/company-patterns", headers=_hdr(aptitude_env["alice_token"]))).json()
        assert len(patterns) == 10
        assert patterns[0]["is_verified"] is False
        blocked_pat = await client.post(
            "/aptitude/tests/start",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"company_pattern_id": patterns[0]["id"], "test_type": "company_style"},
        )
        assert blocked_pat.status_code == 400

        # Launch verified proctored test
        mock = await client.post(
            "/aptitude/tests/start",
            headers=_hdr(aptitude_env["alice_token"]),
            json={
                "test_type": "verified",
                "question_count": 5,
                "duration_minutes": 10,
                "is_verified_assessment": True,
                "requires_proctoring": True,
                "proctoring_session_id": str(proc_id),
            },
        )
        assert mock.status_code == 200
        msess = mock.json()
        mq = msess["questions"][0]

        # Autosave MUST NOT reveal answer/explanation before submission
        ans_payload = {"value": 1} if mq["question_type"] == "numerical" else {"key": mq["options"][0]["option_key"]}
        saved = await client.post(
            f"/aptitude/sessions/{msess['id']}/answer",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"question_id": mq["id"], "answer_payload": ans_payload, "response_time_ms": 5000},
        )
        assert saved.status_code == 200
        assert saved.json()["correct_answer"] is None
        assert saved.json()["explanation"] is None

        # AI Tutor MUST be blocked (403) during active scored/proctored test
        tutor_blocked = await client.post(
            "/aptitude/tutor",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"question_id": mq["id"], "mode": "hint"},
        )
        assert tutor_blocked.status_code == 403

        # Idempotent submit attaches verified Evidence to Skill Passport
        sub1 = await client.post(
            f"/aptitude/sessions/{msess['id']}/submit",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"idempotency_key": f"idem-{msess['id']}", "proctoring_session_id": str(proc_id)},
        )
        sub2 = await client.post(
            f"/aptitude/sessions/{msess['id']}/submit",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"idempotency_key": f"idem-{msess['id']}", "proctoring_session_id": str(proc_id)},
        )
        assert sub1.status_code == 200 and sub2.status_code == 200
        assert sub1.json()["verification_status"] == "verified"
        assert sub1.json()["evidence_id"] is not None
        assert sub1.json()["evidence_id"] == sub2.json()["evidence_id"]

        # Verify Evidence row exists
        async with sf() as db:
            ev = await db.get(Evidence, uuid.UUID(sub1.json()["evidence_id"]))
            assert ev is not None
            assert ev.raw_metadata["provenance"] == "lumina_aptitude_verified"

        # Recruiter sees verified aptitude evidence ONLY when student consented
        rec_yes = await client.get(
            f"/aptitude/recruiter/candidates/{aptitude_env['alice_id']}/verified",
            headers=_hdr(aptitude_env["recruiter_token"]),
        )
        assert rec_yes.status_code == 200
        assert rec_yes.json()["consent_granted"] is True
        assert len(rec_yes.json()["verified_assessments"]) == 1

        rec_no = await client.get(
            f"/aptitude/recruiter/candidates/{aptitude_env['bob_id']}/verified",
            headers=_hdr(aptitude_env["recruiter_token"]),
        )
        assert rec_no.status_code == 200
        assert rec_no.json()["consent_granted"] is False
        assert rec_no.json()["verified_assessments"] == []


@pytest.mark.asyncio
async def test_arena_blocking_elo_rooms_and_faculty_rbac(aptitude_env):
    assert compute_elo_delta(1200, 1200, 1.0, 32) == 16
    assert compute_elo_delta(1200, 1200, 0.0, 32) == -16

    sf = aptitude_env["session_factory"]
    async with sf() as db:
        db.add(SocialBlock(blocker_id=aptitude_env["bob_id"], blocked_id=aptitude_env["alice_id"]))
        tourn = await db.scalar(select(AptitudeTournament).limit(1))
        if tourn:
            tourn.ends_at = datetime.now(UTC) + timedelta(hours=2)
        await db.commit()

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        # SocialBlock prevents 1v1 challenge
        blk_chal = await client.post(
            "/aptitude/arena/challenge",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"opponent_id": str(aptitude_env["bob_id"])},
        )
        assert blk_chal.status_code == 403

        # Private room create & start
        room = await client.post(
            "/aptitude/arena/rooms",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"name": "Sprint Room", "question_count": 3, "duration_minutes": 5},
        )
        assert room.status_code == 200
        started = await client.post(
            f"/aptitude/arena/rooms/{room.json()['id']}/start",
            headers=_hdr(aptitude_env["alice_token"]),
        )
        assert started.status_code == 200
        match_data = started.json()
        q0 = match_data["questions"][0]

        # Arena answer submission + duplicate rejection (409)
        ans_payload = {"value": 1} if q0["question_type"] == "numerical" else {"key": q0["options"][0]["option_key"]}
        a1 = await client.post(
            f"/aptitude/arena/matches/{match_data['id']}/answer",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"question_id": q0["id"], "answer_payload": ans_payload, "response_time_ms": 4000},
        )
        a2 = await client.post(
            f"/aptitude/arena/matches/{match_data['id']}/answer",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"question_id": q0["id"], "answer_payload": ans_payload, "response_time_ms": 4000},
        )
        assert a1.status_code == 200
        assert a2.status_code == 409

        # Student cannot access faculty/admin question management (403)
        denied = await client.get("/aptitude/admin/questions", headers=_hdr(aptitude_env["alice_token"]))
        assert denied.status_code == 403

        # Faculty can create, version-update, and CSV-preview questions
        created = await client.post(
            "/aptitude/admin/questions",
            headers=_hdr(aptitude_env["faculty_token"]),
            json={
                "category_slug": "technical-aptitude",
                "topic_slug": "sql",
                "difficulty": 2,
                "question_type": "mcq",
                "prompt": "Which SQL clause filters grouped aggregate rows after GROUP BY?",
                "options": [
                    {"option_key": "A", "label": "WHERE", "is_correct": False},
                    {"option_key": "B", "label": "HAVING", "is_correct": True},
                    {"option_key": "C", "label": "ORDER BY", "is_correct": False},
                    {"option_key": "D", "label": "DISTINCT", "is_correct": False},
                ],
                "correct_answer": {"key": "B"},
                "explanation": "HAVING filters aggregate groups formed by GROUP BY.",
            },
        )
        assert created.status_code == 201
        qid = created.json()["id"]

        patched = await client.patch(
            f"/aptitude/admin/questions/{qid}",
            headers=_hdr(aptitude_env["faculty_token"]),
            json={"difficulty": 3, "change_note": "Adjusted difficulty"},
        )
        assert patched.status_code == 200
        assert patched.json()["version"] == 2

        async with sf() as db:
            versions = (
                await db.scalars(
                    select(AptitudeQuestionVersion).where(AptitudeQuestionVersion.question_id == uuid.UUID(qid))
                )
            ).all()
            assert len(versions) == 1

        csv_prev = await client.post(
            "/aptitude/admin/questions/import-csv",
            headers=_hdr(aptitude_env["faculty_token"]),
            json={
                "csv_text": "prompt,category_slug,topic_slug,difficulty,question_type,option_a,option_b,option_c,option_d,correct_key,explanation\nWhat is 10 + 15 in base 10?,quantitative-aptitude,simplification,1,mcq,20,25,30,35,B,Basic addition equals 25.",
                "commit": False,
            },
        )
        assert csv_prev.status_code == 200
        assert len(csv_prev.json()["preview"]) == 1
        assert csv_prev.json()["preview"][0]["valid"] is True

        # Ensure company patterns remain editable only by faculty/admin
        async with sf() as db:
            pat = await db.scalar(select(AptitudeCompanyPattern).limit(1))
            assert pat is not None
            assert (
                await client.patch(
                    f"/aptitude/admin/company-patterns/{pat.id}",
                    headers=_hdr(aptitude_env["alice_token"]),
                    json={"is_enabled": True},
                )
            ).status_code == 403

        # Admin stats & version history accessible to faculty
        stats = await client.get("/aptitude/admin/stats", headers=_hdr(aptitude_env["faculty_token"]))
        assert stats.status_code == 200
        assert stats.json()["approved_questions"] > 0
        vers = await client.get(f"/aptitude/admin/questions/{qid}/versions", headers=_hdr(aptitude_env["faculty_token"]))
        assert vers.status_code == 200 and len(vers.json()) == 1


@pytest.mark.asyncio
async def test_two_student_arena_matchmaking_elo_incomplete_proctoring_and_seed_idempotency(aptitude_env):
    sf = aptitude_env["session_factory"]

    # 1. Seed idempotency: second run creates 0 new items
    async with sf() as db:
        second = await seed_aptitude(db)
        assert second["created"] == 0
        assert second["rejected"] == 0

    # 2. Incomplete (in_progress) proctoring session MUST NOT auto-verify
    proc_incomplete_id = uuid.uuid4()
    async with sf() as db:
        db.add(
            ProctoringSession(
                id=proc_incomplete_id,
                student_id=aptitude_env["alice_id"],
                status=ProctoringSessionStatus.in_progress,
                integrity_score=100.0,
                risk_level=ProctoringRiskLevel.low,
                total_violations=0,
            )
        )
        await db.commit()

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        mock = await client.post(
            "/aptitude/tests/start",
            headers=_hdr(aptitude_env["alice_token"]),
            json={
                "test_type": "verified",
                "question_count": 5,
                "duration_minutes": 10,
                "is_verified_assessment": True,
                "requires_proctoring": True,
                "proctoring_session_id": str(proc_incomplete_id),
            },
        )
        assert mock.status_code == 200
        msess = mock.json()
        sub = await client.post(
            f"/aptitude/sessions/{msess['id']}/submit",
            headers=_hdr(aptitude_env["alice_token"]),
            json={"proctoring_session_id": str(proc_incomplete_id)},
        )
        assert sub.status_code == 200
        assert sub.json()["verification_status"] == "pending_review"
        assert sub.json()["evidence_id"] is None

        # 3. Student cannot call recruiter verified evidence endpoint (403)
        assert (
            await client.get(
                f"/aptitude/recruiter/candidates/{aptitude_env['alice_id']}/verified",
                headers=_hdr(aptitude_env["bob_token"]),
            )
        ).status_code == 403

        # 4. Unauthenticated API call rejected (401)
        assert (await client.get("/aptitude/dashboard")).status_code == 401

        # 5. Two independent students ranked matchmaking + Elo update
        q1 = await client.post("/aptitude/arena/matchmaking/join", headers=_hdr(aptitude_env["alice_token"]))
        assert q1.status_code == 200 and q1.json()["status"] == "queued"
        q2 = await client.post("/aptitude/arena/matchmaking/join", headers=_hdr(aptitude_env["bob_token"]))
        assert q2.status_code == 200 and q2.json()["status"] == "matched"
        match = q2.json()["match"]
        assert match["mode"] == "ranked"

        for q in match["questions"]:
            ans_p = {"value": 1} if q["question_type"] == "numerical" else {"key": q["options"][0]["option_key"]}
            r_a = await client.post(
                f"/aptitude/arena/matches/{match['id']}/answer",
                headers=_hdr(aptitude_env["alice_token"]),
                json={"question_id": q["id"], "answer_payload": ans_p, "response_time_ms": 3000},
            )
            r_b = await client.post(
                f"/aptitude/arena/matches/{match['id']}/answer",
                headers=_hdr(aptitude_env["bob_token"]),
                json={"question_id": q["id"], "answer_payload": ans_p, "response_time_ms": 15000},
            )
            assert r_a.status_code == 200 and r_b.status_code == 200

        done = await client.get(f"/aptitude/arena/matches/{match['id']}", headers=_hdr(aptitude_env["alice_token"]))
        assert done.status_code == 200 and done.json()["status"] == "completed"
        alice_part = next(p for p in done.json()["participants"] if p["student_id"] == str(aptitude_env["alice_id"]))
        assert alice_part["rating_after"] is not None

        # 6. Tournament registration
        ov = (await client.get("/aptitude/arena/overview", headers=_hdr(aptitude_env["alice_token"]))).json()
        assert len(ov["tournaments"]) >= 1
        t_reg = await client.post(
            f"/aptitude/arena/tournaments/{ov['tournaments'][0]['id']}/register",
            headers=_hdr(aptitude_env["alice_token"]),
        )
        assert t_reg.status_code == 200 and t_reg.json()["registered"] is True


@pytest.mark.asyncio
async def test_external_provider_outage_circuit_breaker_and_source_toggle(aptitude_env, monkeypatch):
    import httpx as _httpx

    async def boom(*_args, **_kwargs):
        raise _httpx.ConnectError("simulated outage")

    monkeypatch.setattr(_httpx.AsyncClient, "get", boom)
    monkeypatch.setenv("SKILL_PASSPORT_APTITUDE_PROVIDER_GSM8K_ENABLED", "true")
    get_settings.cache_clear()

    sf = aptitude_env["session_factory"]
    async with sf() as db:
        from app.models.aptitude import QuestionSource

        src = await db.scalar(select(QuestionSource).where(QuestionSource.slug == "huggingface-gsm8k"))
        assert src is not None
        src.is_enabled = True
        src.consecutive_failures = 0
        src.circuit_open_until = None
        await db.commit()

        # Three consecutive failures open the circuit breaker gracefully without crashing
        for _ in range(3):
            res = await sync_gsm8k_dataset(db, limit=2)
            assert res.questions == []
            assert len(res.errors) >= 1
            await db.commit()
        res4 = await sync_gsm8k_dataset(db, limit=2)
        assert res4.skipped_reason == "circuit_open"


@pytest.mark.asyncio
async def test_difficulty_classifier_external_screening_and_competitive_generators(aptitude_env):
    from app.services.aptitude_difficulty import (
        DEFAULT_PRACTICE_DIFFICULTY,
        classify_question_difficulty,
        recalibrate_difficulty_from_responses,
        screen_external_question,
    )
    from app.services.aptitude_generators_competitive import (
        generate_competitive_quant_logic_di,
    )
    from app.services.aptitude_question_bank_service import (
        audit_and_reclassify_question_bank,
        ensure_taxonomy_and_registries,
        ingest_generated_question,
    )
    from app.services.aptitude_verbal_tech_bank import (
        generate_competitive_verbal_and_tech,
    )

    assert DEFAULT_PRACTICE_DIFFICULTY == 3

    # Large raw numbers alone must NOT inflate difficulty to Hard/Expert
    trivial_big_nums = classify_question_difficulty(
        category_slug="quantitative-aptitude",
        topic_slug="percentages",
        question_type="mcq",
        prompt="What is 10% of 9876543210?",
        options=[("A", "987654321", True), ("B", "100", False), ("C", "5000", False), ("D", "99", False)],
        explanation="Divide by 10.",
        estimated_seconds=25,
    )
    assert trivial_big_nums.provisional_difficulty <= 2
    assert "weak_explanation" in trivial_big_nums.quality_flags

    # External screening rejects irrelevant trivia and caps GSM8K
    rejected_trivia = screen_external_question(
        source_slug="open-trivia-db",
        category_slug="technical-aptitude",
        topic_slug="programming-fundamentals",
        question_type="mcq",
        prompt="In the video game Minecraft, what is the default player skin name?",
        options=[("A", "Steve", True), ("B", "Alex", False), ("C", "Bob", False), ("D", "Max", False)],
        explanation="Basic trivia answer.",
        declared_difficulty=4,
        license_name="CC BY-SA 4.0",
    )
    assert rejected_trivia.accepted is False

    gsm8k_screen = screen_external_question(
        source_slug="huggingface-gsm8k",
        category_slug="quantitative-aptitude",
        topic_slug="algebra",
        question_type="numerical",
        prompt="A baker bakes 12 loaves per hour for 3 hours and sells 20 loaves. How many loaves remain?",
        options=[],
        explanation="Total baked = 12 * 3 = 36. Remaining = 36 - 20 = 16.",
        declared_difficulty=5,
        license_name="MIT",
    )
    assert gsm8k_screen.accepted is True
    assert gsm8k_screen.capped_difficulty <= 3
    assert gsm8k_screen.supplementary_only is True

    # Empirical recalibration waits for >= 20 real responses
    assert (
        recalibrate_difficulty_from_responses(
            current_difficulty=3, total_attempts=10, accuracy=0.1, avg_time_seconds=120, estimated_seconds=60
        )
        == 3
    )
    assert (
        recalibrate_difficulty_from_responses(
            current_difficulty=3, total_attempts=25, accuracy=0.9, avg_time_seconds=35, estimated_seconds=60
        )
        == 2
    )

    # Competitive generators produce unique distractors and valid answers across all 5 categories
    comp_items = [
        *generate_competitive_quant_logic_di(seed=99, per_template=2),
        *generate_competitive_verbal_and_tech(seed=99),
    ]
    assert len(comp_items) >= 120
    cats = {q.category_slug for q in comp_items}
    assert cats == {
        "quantitative-aptitude",
        "logical-reasoning",
        "verbal-ability",
        "data-interpretation",
        "technical-aptitude",
    }
    for q in comp_items:
        labels = [lbl.strip().casefold() for _k, lbl, _ok in q.options]
        assert len(labels) == len(set(labels)), f"Duplicate option in {q.template_slug}"
        if q.question_type == "mcq":
            assert sum(1 for _k, _l, ok in q.options if ok) == 1

    # Ingest subset & run audit/reclassification cleanly
    async with aptitude_env["session_factory"]() as db:
        cat_map, topic_map, source_map = await ensure_taxonomy_and_registries(db)
        for q in comp_items[:25]:
            await ingest_generated_question(db, q, cat_map=cat_map, topic_map=topic_map, source_map=source_map)
        await db.commit()

        report = await audit_and_reclassify_question_bank(db, archive_excess_elementary=False)
        assert report["audited_count"] >= 25
        assert "before_difficulty" in report and "after_difficulty" in report

