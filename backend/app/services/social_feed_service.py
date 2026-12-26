from __future__ import annotations

import base64
import re
import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from fastapi import HTTPException, status
from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.domain import (
    Assessment,
    AssessmentAttempt,
    CourseEnrollment,
    Evidence,
    Internship,
    InternshipEngagement,
    LearningCourse,
    LinkedInImport,
    PlacementDrive,
    PlacementRegistration,
    ResumeDocument,
    Skill,
    Student,
    StudentAchievement,
    StudentDigiLockerAccount,
    StudentSkill,
    VerificationTier,
)
from app.models.social import (
    SocialBookmark,
    SocialCollaborationApplication,
    SocialCollaborationDetail,
    SocialComment,
    SocialCommentReaction,
    SocialDiscussionFollow,
    SocialFeedbackRequest,
    SocialFollow,
    SocialHiddenPost,
    SocialMediaAttachment,
    SocialPollOption,
    SocialPollVote,
    SocialPost,
    SocialPostEvidence,
    SocialPostReaction,
    SocialSkillExchangeOffer,
    SocialSkillExchangeRequest,
)
from app.schemas.social import (
    SocialAuthorSummary,
    SocialCareerMilestoneSelectableOut,
    SocialCollaborationApplicationOut,
    SocialCollaborationDetailOut,
    SocialCommentCreate,
    SocialCommentOut,
    SocialCommentUpdate,
    SocialDiscoveryPanelOut,
    SocialEvidenceAttachmentInput,
    SocialEvidenceCardOut,
    SocialEvidenceSelectableOut,
    SocialFeedbackRequestOut,
    SocialFeedPageOut,
    SocialPollOptionOut,
    SocialPostCreate,
    SocialPostOut,
    SocialPostRepostPreviewOut,
    SocialPostUpdate,
    SocialSkillExchangeOfferOut,
    SocialSkillExchangeRequestOut,
)
from app.services.digilocker_service import (
    is_simulated_digilocker_allowed,
    is_unproven_digilocker_evidence,
)
from app.services.social_media_service import serialize_media_attachment
from app.services.social_network_service import get_network_overview
from app.services.social_notification_service import create_social_notification
from app.services.social_privacy_service import (
    can_view_post_visibility,
    get_blocked_user_ids,
    get_connected_user_ids,
    get_or_create_privacy_preferences,
    is_blocked_between,
    utc_now,
)
from app.services.social_realtime import realtime_hub

HASHTAG_RE = re.compile(r"#([A-Za-z0-9_]{2,40})")
MENTION_RE = re.compile(r"@([A-Za-z0-9_.\-]{2,60})")


def _encode_cursor(created_at: datetime, post_id: uuid.UUID) -> str:
    raw = f"{created_at.isoformat()}|{post_id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode_cursor(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
    if not cursor:
        return None
    try:
        decoded = base64.urlsafe_b64decode(cursor.encode()).decode()
        ts_str, id_str = decoded.split("|", 1)
        return datetime.fromisoformat(ts_str), uuid.UUID(id_str)
    except Exception as exc:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Invalid pagination cursor."
        ) from exc


def _build_link_preview(url: str | None) -> dict[str, Any] | None:
    if not url:
        return None
    parsed = urlparse(url)
    domain = parsed.netloc.lower()
    path_hint = parsed.path.strip("/").replace("-", " ").replace("_", " ")
    title = f"{domain}" if not path_hint else f"{domain} — {path_hint[:80]}"
    return {
        "url": url,
        "domain": domain,
        "title": title[:160],
        "description": f"Shared external resource from {domain}",
    }


def _extract_hashtags(content: str) -> list[str]:
    seen: set[str] = set()
    tags: list[str] = []
    for match in HASHTAG_RE.findall(content or ""):
        lowered = match.lower()
        if lowered not in seen:
            seen.add(lowered)
            tags.append(lowered)
    return tags[:20]


async def _resolve_mentions(
    session: AsyncSession,
    author_id: uuid.UUID,
    content: str,
    blocked_ids: set[uuid.UUID],
) -> list[uuid.UUID]:
    tokens = {m.lower() for m in MENTION_RE.findall(content or "")}
    if not tokens:
        return []
    students = (await session.scalars(select(Student))).all()
    matched: list[uuid.UUID] = []
    seen: set[uuid.UUID] = set()
    for st in students:
        if st.id == author_id or st.id in blocked_ids or st.id in seen:
            continue
        handle_candidates = {
            st.full_name.lower().replace(" ", "_"),
            st.full_name.lower().replace(" ", "."),
            st.full_name.lower().replace(" ", ""),
            (st.github_username or "").lower(),
        }
        if tokens & handle_candidates:
            seen.add(st.id)
            matched.append(st.id)
    return matched[:15]


async def _author_summaries_map(
    session: AsyncSession, student_ids: set[uuid.UUID]
) -> dict[uuid.UUID, SocialAuthorSummary]:
    if not student_ids:
        return {}
    students = (
        await session.scalars(select(Student).where(Student.id.in_(student_ids)))
    ).all()
    verified_skill_rows = (
        await session.execute(
            select(StudentSkill.student_id, Evidence)
            .join(Evidence, Evidence.id == StudentSkill.source_evidence_id)
            .where(
                and_(
                    StudentSkill.student_id.in_(student_ids),
                    StudentSkill.verification_tier.in_(
                        [VerificationTier.verified, VerificationTier.partially_verified]
                    ),
                )
            )
        )
    ).all()
    verified_counts: dict[uuid.UUID, int] = defaultdict(int)
    for sid, source_ev in verified_skill_rows:
        if not is_unproven_digilocker_evidence(source_ev):
            verified_counts[sid] += 1
    online_map = await realtime_hub.batch_online_status(list(student_ids))
    result: dict[uuid.UUID, SocialAuthorSummary] = {}
    for st in students:
        goals = st.career_goals if isinstance(st.career_goals, dict) else {}
        roles = goals.get("target_roles") or goals.get("targetRoles") or []
        headline = str(goals.get("headline")).strip() if goals.get("headline") else None
        if not headline and isinstance(roles, list) and roles:
            headline = f"Aspiring {roles[0]}"
        result[st.id] = SocialAuthorSummary(
            id=st.id,
            full_name=st.full_name,
            profile_picture_url=st.profile_picture_url,
            university=st.university,
            graduation_year=st.graduation_year,
            headline=headline,
            verified_skills_count=verified_counts.get(st.id, 0),
            is_online=online_map.get(st.id, False),
        )
    return result


async def list_selectable_verified_evidence(
    session: AsyncSession, student_id: uuid.UUID
) -> list[SocialEvidenceSelectableOut]:
    items: list[SocialEvidenceSelectableOut] = []

    ev_rows = (
        await session.scalars(
            select(Evidence)
            .where(Evidence.student_id == student_id)
            .order_by(Evidence.submitted_at.desc())
            .limit(30)
        )
    ).all()
    sk_rows = (
        await session.execute(
            select(StudentSkill, Skill, Evidence)
            .join(Skill, Skill.id == StudentSkill.skill_id)
            .outerjoin(Evidence, Evidence.id == StudentSkill.source_evidence_id)
            .where(StudentSkill.student_id == student_id)
            .limit(40)
        )
    ).all()

    tier_by_ev: dict[uuid.UUID, str] = {}
    for st_sk, _, source_ev in sk_rows:
        tier_str = (
            "unverified"
            if is_unproven_digilocker_evidence(source_ev)
            else (
                st_sk.verification_tier.value
                if hasattr(st_sk.verification_tier, "value")
                else str(st_sk.verification_tier)
            )
        )
        prev = tier_by_ev.get(st_sk.source_evidence_id)
        if prev != "verified":
            tier_by_ev[st_sk.source_evidence_id] = tier_str

    for ev in ev_rows:
        ev_type_val = (
            ev.evidence_type.value
            if hasattr(ev.evidence_type, "value")
            else str(ev.evidence_type)
        )
        is_digilocker_ev = is_unproven_digilocker_evidence(ev)
        kind = (
            "digilocker"
            if is_digilocker_ev
            else ("github" if ev.external_url and "github.com" in ev.external_url.lower() else "evidence")
        )
        # Legacy and simulated DigiLocker records lack genuine provider cryptographic verification.
        ev_tier = "unverified" if is_digilocker_ev else tier_by_ev.get(ev.id, "unverified")
        ev_subtitle = (
            "DigiLocker Credential (Unverified)"
            if is_digilocker_ev
            else ev_type_val.replace("_", " ").title()
        )
        items.append(
            SocialEvidenceSelectableOut(
                source_kind=kind,
                source_id=ev.id,
                title=ev.title,
                subtitle=ev_subtitle,
                verification_tier=ev_tier,
                external_url=ev.external_url,
                verified_date=ev.submitted_at,
            )
        )

    for st_sk, sk, source_ev in sk_rows:
        is_digilocker_skill = is_unproven_digilocker_evidence(source_ev)
        tier_str = (
            "unverified"
            if is_digilocker_skill
            else (
                st_sk.verification_tier.value
                if hasattr(st_sk.verification_tier, "value")
                else str(st_sk.verification_tier)
            )
        )
        skill_subtitle = (
            f"{sk.category} · Unverified DigiLocker Source"
            if is_digilocker_skill
            else sk.category
        )
        items.append(
            SocialEvidenceSelectableOut(
                source_kind="skill",
                source_id=st_sk.id,
                title=f"Skill Passport: {sk.canonical_name}",
                subtitle=skill_subtitle,
                verification_tier=tier_str,
                verified_date=st_sk.created_at,
                skill_name=sk.canonical_name,
            )
        )

    ach_rows = (
        await session.scalars(
            select(StudentAchievement)
            .where(StudentAchievement.student_id == student_id)
            .order_by(StudentAchievement.issue_date.desc())
            .limit(20)
        )
    ).all()
    for ach in ach_rows:
        tier_str = "verified" if ach.verification_status in ("verified", "endorsed") else "partially_verified"
        items.append(
            SocialEvidenceSelectableOut(
                source_kind="achievement",
                source_id=ach.id,
                title=ach.title,
                subtitle=f"{ach.achievement_type.title()} · {ach.issuer_organization}",
                verification_tier=tier_str,
                external_url=ach.proof_url,
                verified_date=ach.issue_date,
            )
        )

    attempt_rows = (
        await session.execute(
            select(AssessmentAttempt, Assessment)
            .join(Assessment, Assessment.id == AssessmentAttempt.assessment_id)
            .where(
                and_(
                    AssessmentAttempt.student_id == student_id,
                    AssessmentAttempt.passed.is_(True),
                )
            )
            .order_by(AssessmentAttempt.completed_at.desc())
            .limit(20)
        )
    ).all()
    for attempt, assessment in attempt_rows:
        items.append(
            SocialEvidenceSelectableOut(
                source_kind="assessment",
                source_id=attempt.id,
                title=f"Passed Assessment: {assessment.title}",
                subtitle=f"Score {float(attempt.score):.0f}% · {assessment.canonical_skill_name}",
                verification_tier="verified",
                verified_date=attempt.completed_at,
                skill_name=assessment.canonical_skill_name,
            )
        )

    resumes = (
        await session.scalars(
            select(ResumeDocument)
            .where(
                and_(
                    ResumeDocument.student_id == student_id,
                    ResumeDocument.parse_status == "parsed",
                )
            )
            .order_by(ResumeDocument.uploaded_at.desc())
            .limit(5)
        )
    ).all()
    for res in resumes:
        items.append(
            SocialEvidenceSelectableOut(
                source_kind="resume",
                source_id=res.id,
                title=f"Verified Resume Profile ({res.original_filename})",
                subtitle="Parsed project & experience summary",
                verification_tier="partially_verified",
                verified_date=res.parsed_at or res.uploaded_at,
            )
        )

    linkedin_rows = (
        await session.scalars(
            select(LinkedInImport)
            .where(
                and_(
                    LinkedInImport.student_id == student_id,
                    LinkedInImport.parse_status == "parsed",
                )
            )
            .order_by(LinkedInImport.uploaded_at.desc())
            .limit(5)
        )
    ).all()
    for li in linkedin_rows:
        items.append(
            SocialEvidenceSelectableOut(
                source_kind="linkedin",
                source_id=li.id,
                title="Verified LinkedIn Import Summary",
                subtitle="Imported career & skill profile",
                verification_tier="partially_verified",
                verified_date=li.parsed_at or li.uploaded_at,
            )
        )

    dl = await session.scalar(
        select(StudentDigiLockerAccount).where(
            and_(
                StudentDigiLockerAccount.student_id == student_id,
                StudentDigiLockerAccount.is_linked.is_(True),
            )
        )
    )
    if dl is not None and is_simulated_digilocker_allowed():
        items.append(
            SocialEvidenceSelectableOut(
                source_kind="digilocker",
                source_id=dl.id,
                title="DigiLocker Wallet Linked (Simulated Demo)",
                subtitle="Simulated demonstration linkage (not government-verified)",
                verification_tier="unverified",
                verified_date=dl.linked_at,
            )
        )

    return items


async def list_selectable_career_milestones(
    session: AsyncSession, student_id: uuid.UUID
) -> list[SocialCareerMilestoneSelectableOut]:
    milestones: list[SocialCareerMilestoneSelectableOut] = []

    courses = (
        await session.execute(
            select(CourseEnrollment, LearningCourse)
            .join(LearningCourse, LearningCourse.id == CourseEnrollment.course_id)
            .where(
                and_(
                    CourseEnrollment.student_id == student_id,
                    or_(
                        CourseEnrollment.status == "completed",
                        CourseEnrollment.progress >= 100,
                    ),
                )
            )
            .limit(20)
        )
    ).all()
    for enrollment, course in courses:
        milestones.append(
            SocialCareerMilestoneSelectableOut(
                milestone_kind="course_completed",
                source_id=enrollment.id,
                title=f"Completed {course.title}",
                subtitle=f"{course.provider} · {course.category}",
                achieved_at=enrollment.completed_at or enrollment.enrolled_at,
                verification_tier="verified",
            )
        )

    achievements = (
        await session.scalars(
            select(StudentAchievement)
            .where(StudentAchievement.student_id == student_id)
            .order_by(StudentAchievement.issue_date.desc())
            .limit(20)
        )
    ).all()
    for ach in achievements:
        milestones.append(
            SocialCareerMilestoneSelectableOut(
                milestone_kind=ach.achievement_type or "achievement",
                source_id=ach.id,
                title=ach.title,
                subtitle=ach.issuer_organization,
                achieved_at=ach.issue_date,
                verification_tier="verified"
                if ach.verification_status in ("verified", "endorsed")
                else "partially_verified",
                external_url=ach.proof_url,
            )
        )

    assessments = (
        await session.execute(
            select(AssessmentAttempt, Assessment)
            .join(Assessment, Assessment.id == AssessmentAttempt.assessment_id)
            .where(
                and_(
                    AssessmentAttempt.student_id == student_id,
                    AssessmentAttempt.passed.is_(True),
                )
            )
            .limit(20)
        )
    ).all()
    for attempt, assessment in assessments:
        milestones.append(
            SocialCareerMilestoneSelectableOut(
                milestone_kind="skill_assessment",
                source_id=attempt.id,
                title=f"Earned {assessment.canonical_skill_name} Verification",
                subtitle=f"{assessment.title} ({float(attempt.score):.0f}%)",
                achieved_at=attempt.completed_at,
                verification_tier="verified",
            )
        )

    internships = (
        await session.execute(
            select(InternshipEngagement, Internship)
            .join(Internship, Internship.id == InternshipEngagement.internship_id)
            .where(
                and_(
                    InternshipEngagement.student_id == student_id,
                    InternshipEngagement.status.in_(["selected", "active", "completed"]),
                )
            )
            .limit(10)
        )
    ).all()
    for eng, internship in internships:
        milestones.append(
            SocialCareerMilestoneSelectableOut(
                milestone_kind="internship",
                source_id=eng.id,
                title=f"Internship Milestone: {internship.title}",
                subtitle=f"Status: {eng.status.title()}",
                achieved_at=eng.end_date or eng.start_date or eng.created_at,
                verification_tier="verified",
            )
        )

    placements = (
        await session.execute(
            select(PlacementRegistration, PlacementDrive)
            .join(
                PlacementDrive,
                PlacementDrive.id == PlacementRegistration.placement_drive_id,
            )
            .where(
                and_(
                    PlacementRegistration.student_id == student_id,
                    PlacementRegistration.status.in_(["offered", "accepted"]),
                )
            )
            .limit(10)
        )
    ).all()
    for reg, drive in placements:
        milestones.append(
            SocialCareerMilestoneSelectableOut(
                milestone_kind="placement",
                source_id=reg.id,
                title=f"Placement Offer: {drive.title} at {drive.company_name}",
                subtitle=f"Drive status: {reg.status.title()}",
                achieved_at=reg.registered_at,
                verification_tier="verified",
            )
        )

    return milestones


async def _validate_and_snapshot_evidence(
    session: AsyncSession,
    student_id: uuid.UUID,
    refs: list[SocialEvidenceAttachmentInput],
) -> list[SocialPostEvidence]:
    if not refs:
        return []
    selectable = await list_selectable_verified_evidence(session, student_id)
    by_key = {(item.source_kind, item.source_id): item for item in selectable}
    by_id = {item.source_id: item for item in selectable}

    created: list[SocialPostEvidence] = []
    seen: set[uuid.UUID] = set()
    for ref in refs:
        matched = by_key.get((ref.source_kind, ref.source_id)) or by_id.get(
            ref.source_id
        )
        if matched is None:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Attached evidence must belong to your own Lumina Intel profile.",
            )
        if matched.source_id in seen:
            continue
        seen.add(matched.source_id)
        created.append(
            SocialPostEvidence(
                source_kind=matched.source_kind,
                source_id=matched.source_id,
                verification_tier=matched.verification_tier,
                snapshot_json={
                    "title": matched.title,
                    "subtitle": matched.subtitle,
                    "verification_tier": matched.verification_tier,
                    "source_kind": matched.source_kind,
                    "external_url": matched.external_url,
                    "skill_name": matched.skill_name,
                    "verified_date": matched.verified_date.isoformat()
                    if matched.verified_date
                    else None,
                },
            )
        )
    return created


def _snapshot_claims_digilocker(snapshot: dict[str, Any], source_kind: str) -> bool:
    if source_kind == "digilocker":
        return True
    if str(snapshot.get("source_kind") or "") == "digilocker":
        return True
    if str(snapshot.get("external_url") or "").startswith("in.gov.digilocker"):
        return True
    if snapshot.get("simulated") is True or snapshot.get("verification_source") == "simulated_demo":
        return True
    title = str(snapshot.get("title") or "").lower()
    subtitle = str(snapshot.get("subtitle") or "").lower()
    return "digilocker" in title or "digilocker" in subtitle


async def _serialize_contained_evidence_cards(
    session: AsyncSession,
    ev_rows: Sequence[SocialPostEvidence],
) -> dict[uuid.UUID, SocialEvidenceCardOut]:
    """Read-time containment for historical DigiLocker SocialPostEvidence snapshots.

    Never mutates persisted database rows. Unrelated evidence snapshots are returned unchanged.
    """
    if not ev_rows:
        return {}

    evidence_ids = {
        ev.source_id
        for ev in ev_rows
        if ev.source_id is not None and ev.source_kind in ("digilocker", "evidence", "github")
    }
    skill_ids = {
        ev.source_id
        for ev in ev_rows
        if ev.source_id is not None and ev.source_kind == "skill"
    }

    evidence_by_id: dict[uuid.UUID, Evidence] = {}
    if evidence_ids:
        found_evidence = (
            await session.scalars(select(Evidence).where(Evidence.id.in_(evidence_ids)))
        ).all()
        evidence_by_id = {item.id: item for item in found_evidence}

    skill_source_by_id: dict[uuid.UUID, Evidence | None] = {}
    if skill_ids:
        found_skills = (
            await session.execute(
                select(StudentSkill.id, Evidence)
                .outerjoin(Evidence, Evidence.id == StudentSkill.source_evidence_id)
                .where(StudentSkill.id.in_(skill_ids))
            )
        ).all()
        skill_source_by_id = {sid: source_ev for sid, source_ev in found_skills}

    dl_wallet_ids: set[uuid.UUID] = set()
    missing_digilocker_ids = {
        ev.source_id
        for ev in ev_rows
        if ev.source_id is not None
        and ev.source_kind == "digilocker"
        and ev.source_id not in evidence_by_id
    }
    if missing_digilocker_ids:
        found_wallets = (
            await session.scalars(
                select(StudentDigiLockerAccount.id).where(
                    StudentDigiLockerAccount.id.in_(missing_digilocker_ids)
                )
            )
        ).all()
        dl_wallet_ids = set(found_wallets)

    cards: dict[uuid.UUID, SocialEvidenceCardOut] = {}
    for ev in ev_rows:
        snapshot = dict(ev.snapshot_json or {})
        snapshot_is_dl = _snapshot_claims_digilocker(snapshot, ev.source_kind)
        is_dl_evidence = (
            ev.source_id is not None
            and ev.source_id in evidence_by_id
            and is_unproven_digilocker_evidence(evidence_by_id[ev.source_id])
        )
        is_dl_skill = (
            ev.source_kind == "skill"
            and ev.source_id is not None
            and (
                (
                    ev.source_id in skill_source_by_id
                    and is_unproven_digilocker_evidence(skill_source_by_id[ev.source_id])
                )
                or (ev.source_id not in skill_source_by_id and snapshot_is_dl)
            )
        )
        is_dl_wallet = ev.source_id is not None and ev.source_id in dl_wallet_ids
        should_contain = snapshot_is_dl or is_dl_evidence or is_dl_skill or is_dl_wallet

        if not should_contain:
            cards[ev.id] = SocialEvidenceCardOut(
                id=ev.id,
                source_kind=ev.source_kind,
                source_id=ev.source_id,
                verification_tier=ev.verification_tier,
                snapshot_json=snapshot,
            )
            continue

        snapshot["verification_tier"] = "unverified"
        title = str(snapshot.get("title") or "")
        subtitle = str(snapshot.get("subtitle") or "")
        title_lower = title.lower()
        subtitle_lower = subtitle.lower()

        if is_dl_wallet or "wallet" in title_lower or "government" in subtitle_lower:
            if "simulated" not in title_lower and "unverified" not in title_lower:
                snapshot["title"] = (
                    f"{title} (Unverified)" if title else "DigiLocker Wallet Linked (Unverified)"
                )
            snapshot["subtitle"] = "DigiLocker linkage (unverified; not government-verified)"
        elif is_dl_skill:
            if "government" in subtitle_lower or "unverified" not in subtitle_lower:
                base_sub = subtitle.replace("Government-backed", "").strip(" ·-")
                snapshot["subtitle"] = (
                    f"{base_sub} · Unverified DigiLocker Source"
                    if base_sub
                    else "Unverified DigiLocker Source"
                )
        else:
            snapshot["subtitle"] = "DigiLocker Credential (Unverified)"

        cards[ev.id] = SocialEvidenceCardOut(
            id=ev.id,
            source_kind=ev.source_kind,
            source_id=ev.source_id,
            verification_tier="unverified",
            snapshot_json=snapshot,
        )

    return cards


async def _hydrate_posts(
    session: AsyncSession,
    viewer: Student,
    posts: list[SocialPost],
) -> list[SocialPostOut]:
    if not posts:
        return []
    post_ids = [p.id for p in posts]
    author_ids = {p.author_id for p in posts}

    repost_ids = {p.repost_of_id for p in posts if p.repost_of_id is not None}
    repost_map: dict[uuid.UUID, SocialPost] = {}
    if repost_ids:
        reposts = (
            await session.scalars(
                select(SocialPost).where(SocialPost.id.in_(repost_ids))
            )
        ).all()
        for rp in reposts:
            if not rp.is_deleted and not rp.is_draft:
                repost_map[rp.id] = rp
                author_ids.add(rp.author_id)

    media_rows = (
        await session.scalars(
            select(SocialMediaAttachment)
            .where(SocialMediaAttachment.post_id.in_(post_ids))
            .order_by(SocialMediaAttachment.created_at.asc())
        )
    ).all()
    media_by_post: dict[uuid.UUID, list[SocialMediaAttachment]] = defaultdict(list)
    for m in media_rows:
        if m.post_id:
            media_by_post[m.post_id].append(m)

    ev_rows = (
        await session.scalars(
            select(SocialPostEvidence).where(SocialPostEvidence.post_id.in_(post_ids))
        )
    ).all()
    ev_by_post: dict[uuid.UUID, list[SocialPostEvidence]] = defaultdict(list)
    for ev in ev_rows:
        ev_by_post[ev.post_id].append(ev)
    contained_ev_cards = await _serialize_contained_evidence_cards(session, ev_rows)

    reaction_rows = (
        await session.scalars(
            select(SocialPostReaction).where(SocialPostReaction.post_id.in_(post_ids))
        )
    ).all()
    reaction_counts: dict[uuid.UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    my_reaction: dict[uuid.UUID, str] = {}
    for rx in reaction_rows:
        reaction_counts[rx.post_id][rx.reaction_type] += 1
        if rx.user_id == viewer.id:
            my_reaction[rx.post_id] = rx.reaction_type

    comment_counts_rows = (
        await session.execute(
            select(SocialComment.post_id, func.count(SocialComment.id))
            .where(
                and_(
                    SocialComment.post_id.in_(post_ids),
                    SocialComment.is_deleted.is_(False),
                )
            )
            .group_by(SocialComment.post_id)
        )
    ).all()
    comment_counts = {pid: int(cnt) for pid, cnt in comment_counts_rows}

    repost_counts_rows = (
        await session.execute(
            select(SocialPost.repost_of_id, func.count(SocialPost.id))
            .where(
                and_(
                    SocialPost.repost_of_id.in_(post_ids),
                    SocialPost.is_deleted.is_(False),
                    SocialPost.is_draft.is_(False),
                )
            )
            .group_by(SocialPost.repost_of_id)
        )
    ).all()
    repost_counts = {pid: int(cnt) for pid, cnt in repost_counts_rows if pid}

    bookmarked_ids = set(
        (
            await session.scalars(
                select(SocialBookmark.post_id).where(
                    and_(
                        SocialBookmark.post_id.in_(post_ids),
                        SocialBookmark.user_id == viewer.id,
                    )
                )
            )
        ).all()
    )
    following_disc_ids = set(
        (
            await session.scalars(
                select(SocialDiscussionFollow.post_id).where(
                    and_(
                        SocialDiscussionFollow.post_id.in_(post_ids),
                        SocialDiscussionFollow.user_id == viewer.id,
                    )
                )
            )
        ).all()
    )

    poll_options = (
        await session.scalars(
            select(SocialPollOption)
            .where(SocialPollOption.post_id.in_(post_ids))
            .order_by(SocialPollOption.option_index.asc())
        )
    ).all()
    poll_votes = (
        await session.scalars(
            select(SocialPollVote).where(SocialPollVote.post_id.in_(post_ids))
        )
    ).all()
    votes_per_option: dict[uuid.UUID, int] = defaultdict(int)
    my_vote_option: dict[uuid.UUID, uuid.UUID] = {}
    for pv in poll_votes:
        votes_per_option[pv.option_id] += 1
        if pv.user_id == viewer.id:
            my_vote_option[pv.post_id] = pv.option_id
    poll_options_by_post: dict[uuid.UUID, list[SocialPollOptionOut]] = defaultdict(list)
    for opt in poll_options:
        poll_options_by_post[opt.post_id].append(
            SocialPollOptionOut(
                id=opt.id,
                option_index=opt.option_index,
                label=opt.label,
                votes_count=votes_per_option.get(opt.id, 0),
                voted_by_me=my_vote_option.get(opt.post_id) == opt.id,
            )
        )

    collab_rows = (
        await session.scalars(
            select(SocialCollaborationDetail).where(
                SocialCollaborationDetail.post_id.in_(post_ids)
            )
        )
    ).all()
    collab_by_post = {c.post_id: c for c in collab_rows}
    collab_ids = [c.id for c in collab_rows]
    collab_apps_by_collab: dict[uuid.UUID, list[SocialCollaborationApplication]] = defaultdict(
        list
    )
    if collab_ids:
        app_rows = (
            await session.scalars(
                select(SocialCollaborationApplication)
                .where(SocialCollaborationApplication.collaboration_id.in_(collab_ids))
                .order_by(SocialCollaborationApplication.created_at.desc())
            )
        ).all()
        for app_row in app_rows:
            collab_apps_by_collab[app_row.collaboration_id].append(app_row)
            author_ids.add(app_row.applicant_id)

    sx_rows = (
        await session.scalars(
            select(SocialSkillExchangeOffer).where(
                SocialSkillExchangeOffer.post_id.in_(post_ids)
            )
        )
    ).all()
    sx_by_post = {s.post_id: s for s in sx_rows if s.post_id}
    sx_ids = [s.id for s in sx_rows]
    sx_reqs_by_offer: dict[uuid.UUID, list[SocialSkillExchangeRequest]] = defaultdict(list)
    if sx_ids:
        req_rows = (
            await session.scalars(
                select(SocialSkillExchangeRequest)
                .where(SocialSkillExchangeRequest.offer_id.in_(sx_ids))
                .order_by(SocialSkillExchangeRequest.created_at.desc())
            )
        ).all()
        for rq in req_rows:
            sx_reqs_by_offer[rq.offer_id].append(rq)
            author_ids.add(rq.requester_id)

    fb_rows = (
        await session.scalars(
            select(SocialFeedbackRequest).where(SocialFeedbackRequest.post_id.in_(post_ids))
        )
    ).all()
    fb_by_post = {f.post_id: f for f in fb_rows}

    author_map = await _author_summaries_map(session, author_ids)

    hydrated: list[SocialPostOut] = []
    for post in posts:
        author = author_map.get(post.author_id)
        if author is None:
            continue
        is_owner = post.author_id == viewer.id

        collab_out: SocialCollaborationDetailOut | None = None
        if post.id in collab_by_post:
            cd = collab_by_post[post.id]
            apps = collab_apps_by_collab.get(cd.id, [])
            my_app = next((a for a in apps if a.applicant_id == viewer.id), None)
            serialized_apps: list[SocialCollaborationApplicationOut] = []
            if is_owner:
                for a in apps:
                    ap_summary = author_map.get(a.applicant_id)
                    if ap_summary:
                        serialized_apps.append(
                            SocialCollaborationApplicationOut(
                                id=a.id,
                                collaboration_id=a.collaboration_id,
                                applicant=ap_summary,
                                desired_role=a.desired_role,
                                pitch=a.pitch,
                                status=a.status,
                                reviewer_note=a.reviewer_note,
                                created_at=a.created_at,
                            )
                        )
            collab_out = SocialCollaborationDetailOut(
                id=cd.id,
                post_id=cd.post_id,
                project_title=cd.project_title,
                collaboration_type=cd.collaboration_type,
                required_skills=list(cd.required_skills or []),
                available_roles=list(cd.available_roles or []),
                team_size=cd.team_size,
                deadline=cd.deadline,
                existing_members=list(cd.existing_members or []),
                status=cd.status,
                applications_count=len(apps),
                my_application_status=my_app.status if my_app else None,
                applications=serialized_apps,
            )

        sx_out: SocialSkillExchangeOfferOut | None = None
        if post.id in sx_by_post:
            offer = sx_by_post[post.id]
            reqs = sx_reqs_by_offer.get(offer.id, [])
            my_req = next((r for r in reqs if r.requester_id == viewer.id), None)
            serialized_reqs: list[SocialSkillExchangeRequestOut] = []
            if is_owner:
                for r in reqs:
                    rq_author = author_map.get(r.requester_id)
                    if rq_author:
                        serialized_reqs.append(
                            SocialSkillExchangeRequestOut(
                                id=r.id,
                                offer_id=r.offer_id,
                                requester=rq_author,
                                offered_skill=r.offered_skill,
                                requested_skill=r.requested_skill,
                                message=r.message,
                                status=r.status,
                                created_at=r.created_at,
                            )
                        )
            sx_out = SocialSkillExchangeOfferOut(
                id=offer.id,
                post_id=offer.post_id,
                student=author,
                teach_skills=list(offer.teach_skills or []),
                learn_skills=list(offer.learn_skills or []),
                experience_level=offer.experience_level,
                availability=offer.availability,
                preferred_contact=offer.preferred_contact,
                status=offer.status,
                my_request_status=my_req.status if my_req else None,
                requests=serialized_reqs,
            )

        fb_out: SocialFeedbackRequestOut | None = None
        if post.id in fb_by_post:
            fb = fb_by_post[post.id]
            fb_out = SocialFeedbackRequestOut(
                id=fb.id,
                post_id=fb.post_id,
                category=fb.category,
                target_ref_id=fb.target_ref_id,
                target_url=fb.target_url,
                status=fb.status,
                helpful_comment_id=fb.helpful_comment_id,
            )

        repost_preview: SocialPostRepostPreviewOut | None = None
        if post.repost_of_id and post.repost_of_id in repost_map:
            orig = repost_map[post.repost_of_id]
            orig_author = author_map.get(orig.author_id)
            if orig_author:
                repost_preview = SocialPostRepostPreviewOut(
                    id=orig.id,
                    author=orig_author,
                    post_type=orig.post_type,
                    title=orig.title,
                    content=orig.content,
                    created_at=orig.created_at,
                    metadata_json=dict(orig.metadata_json or {}),
                )

        rc = dict(reaction_counts.get(post.id, {}))
        hydrated.append(
            SocialPostOut(
                id=post.id,
                author=author,
                post_type=post.post_type,
                title=post.title,
                content=post.content,
                visibility=post.visibility,
                is_draft=post.is_draft,
                hashtags=list(post.hashtags or []),
                mentions=[uuid.UUID(str(m)) for m in (post.mentions or [])],
                link_url=post.link_url,
                link_preview=post.link_preview,
                metadata_json=dict(post.metadata_json or {}),
                media=[serialize_media_attachment(m) for m in media_by_post.get(post.id, [])],
                evidence_items=[
                    contained_ev_cards[ev.id]
                    for ev in ev_by_post.get(post.id, [])
                ],
                poll_options=poll_options_by_post.get(post.id, []),
                collaboration=collab_out,
                skill_exchange=sx_out,
                feedback_request=fb_out,
                repost_of=repost_preview,
                reaction_counts=rc,
                total_reactions=sum(rc.values()),
                my_reaction=my_reaction.get(post.id),
                comments_count=comment_counts.get(post.id, 0),
                reposts_count=repost_counts.get(post.id, 0),
                is_bookmarked=post.id in bookmarked_ids,
                is_following_discussion=post.id in following_disc_ids,
                created_at=post.created_at,
                updated_at=post.updated_at,
            )
        )
    return hydrated


async def create_post(
    session: AsyncSession,
    author: Student,
    payload: SocialPostCreate,
) -> SocialPostOut:
    prefs = await get_or_create_privacy_preferences(session, author.id)
    visibility = payload.visibility or prefs.default_post_visibility

    if (
        not payload.content
        and not payload.media_ids
        and not payload.poll_options
        and not payload.collaboration
        and not payload.skill_exchange
        and not payload.feedback_request
        and not payload.repost_of_id
        and not payload.link_url
        and not payload.evidence_attachments
    ):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Post must contain text, media, link, poll, evidence, or structured details.",
        )

    if payload.post_type == "poll" and len(payload.poll_options) < 2:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Polls require at least 2 options.",
        )
    if payload.post_type == "collaboration" and payload.collaboration is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Collaboration posts require project title, roles, and skills.",
        )
    if payload.post_type == "skill_exchange" and payload.skill_exchange is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Skill exchange posts require teach and learn skills.",
        )
    if payload.post_type == "feedback_request" and payload.feedback_request is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Feedback requests require a feedback category.",
        )

    if payload.repost_of_id is not None:
        orig = await session.get(SocialPost, payload.repost_of_id)
        if orig is None or orig.is_deleted or orig.is_draft:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Original post not found.")
        if await is_blocked_between(session, author.id, orig.author_id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Cannot repost this content.")

    _, _, blocked_ids = await get_blocked_user_ids(session, author.id)
    mentions = await _resolve_mentions(session, author.id, payload.content, blocked_ids)
    hashtags = _extract_hashtags(payload.content)
    link_preview = _build_link_preview(payload.link_url)

    post = SocialPost(
        author_id=author.id,
        post_type=payload.post_type,
        title=payload.title,
        content=payload.content,
        visibility=visibility,
        is_draft=payload.is_draft,
        repost_of_id=payload.repost_of_id,
        hashtags=hashtags,
        mentions=[str(m) for m in mentions],
        link_url=payload.link_url,
        link_preview=link_preview,
        metadata_json=dict(payload.metadata_json or {}),
    )
    session.add(post)
    await session.flush()

    if payload.media_ids:
        attachments = (
            await session.scalars(
                select(SocialMediaAttachment).where(
                    and_(
                        SocialMediaAttachment.id.in_(payload.media_ids),
                        SocialMediaAttachment.uploader_id == author.id,
                    )
                )
            )
        ).all()
        if len(attachments) != len(set(payload.media_ids)):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "All media attachments must belong to your account.",
            )
        for att in attachments:
            att.post_id = post.id

    evidence_records = await _validate_and_snapshot_evidence(
        session, author.id, payload.evidence_attachments
    )
    for ev_rec in evidence_records:
        ev_rec.post_id = post.id
        session.add(ev_rec)

    if payload.poll_options:
        for idx, opt_label in enumerate(payload.poll_options):
            cleaned = opt_label.strip()[:160]
            if cleaned:
                session.add(
                    SocialPollOption(
                        post_id=post.id, option_index=idx, label=cleaned
                    )
                )

    if payload.collaboration is not None:
        c = payload.collaboration
        members = list(c.existing_members or [])
        if not members:
            members = [
                {
                    "id": str(author.id),
                    "name": author.full_name,
                    "role": "Lead",
                }
            ]
        session.add(
            SocialCollaborationDetail(
                post_id=post.id,
                project_title=c.project_title,
                collaboration_type=c.collaboration_type,
                required_skills=[s.strip() for s in c.required_skills if s.strip()],
                available_roles=[r.strip() for r in c.available_roles if r.strip()],
                team_size=c.team_size,
                deadline=c.deadline,
                existing_members=members,
                status="open",
            )
        )

    if payload.skill_exchange is not None:
        sx = payload.skill_exchange
        session.add(
            SocialSkillExchangeOffer(
                post_id=post.id,
                student_id=author.id,
                teach_skills=[s.strip() for s in sx.teach_skills if s.strip()],
                learn_skills=[s.strip() for s in sx.learn_skills if s.strip()],
                experience_level=sx.experience_level,
                availability=sx.availability,
                preferred_contact=sx.preferred_contact,
                status="open",
            )
        )

    if payload.feedback_request is not None:
        fb = payload.feedback_request
        session.add(
            SocialFeedbackRequest(
                post_id=post.id,
                category=fb.category,
                target_ref_id=fb.target_ref_id,
                target_url=fb.target_url,
                status="open",
            )
        )

    await session.flush()

    if not post.is_draft:
        for mentioned_id in mentions:
            await create_social_notification(
                session,
                recipient_id=mentioned_id,
                actor_id=author.id,
                notification_type="mention",
                title="You were mentioned in a post",
                body=f"{author.full_name} mentioned you: {(post.content or post.title or '')[:120]}",
                entity_type="post",
                entity_id=post.id,
                action_url=f"/social/feed?post={post.id}",
                dedupe_key=f"mention:{post.id}:{mentioned_id}",
            )

    hydrated = await _hydrate_posts(session, author, [post])
    return hydrated[0]


async def get_feed(
    session: AsyncSession,
    viewer: Student,
    *,
    feed_filter: str = "for_you",
    tag: str | None = None,
    search: str | None = None,
    author_id: uuid.UUID | None = None,
    cursor: str | None = None,
    limit: int = 20,
) -> SocialFeedPageOut:
    limit = min(max(limit, 1), 50)
    _, _, blocked_ids = await get_blocked_user_ids(session, viewer.id)
    connected_ids = await get_connected_user_ids(session, viewer.id)
    following_ids = set(
        (
            await session.scalars(
                select(SocialFollow.following_id).where(
                    SocialFollow.follower_id == viewer.id
                )
            )
        ).all()
    )
    hidden_ids = set(
        (
            await session.scalars(
                select(SocialHiddenPost.post_id).where(
                    SocialHiddenPost.user_id == viewer.id
                )
            )
        ).all()
    )
    bookmarked_ids: set[uuid.UUID] | None = None
    if feed_filter == "saved":
        bookmarked_ids = set(
            (
                await session.scalars(
                    select(SocialBookmark.post_id).where(
                        SocialBookmark.user_id == viewer.id
                    )
                )
            ).all()
        )

    stmt = select(SocialPost).where(SocialPost.is_deleted.is_(False))
    if feed_filter == "drafts":
        stmt = stmt.where(
            and_(
                SocialPost.author_id == viewer.id,
                SocialPost.is_draft.is_(True),
            )
        )
    else:
        stmt = stmt.where(SocialPost.is_draft.is_(False))
        if feed_filter == "mine":
            stmt = stmt.where(SocialPost.author_id == viewer.id)
        elif author_id is not None:
            stmt = stmt.where(SocialPost.author_id == author_id)

        if feed_filter == "projects":
            stmt = stmt.where(SocialPost.post_type == "project_showcase")
        elif feed_filter == "collaborations":
            stmt = stmt.where(SocialPost.post_type == "collaboration")
        elif feed_filter == "achievements":
            stmt = stmt.where(SocialPost.post_type == "achievement")
        elif feed_filter == "skill_exchange":
            stmt = stmt.where(SocialPost.post_type == "skill_exchange")
        elif feed_filter == "feedback":
            stmt = stmt.where(SocialPost.post_type == "feedback_request")

    decoded = _decode_cursor(cursor)
    if decoded and feed_filter != "for_you":
        cur_ts, cur_id = decoded
        stmt = stmt.where(
            or_(
                SocialPost.created_at < cur_ts,
                and_(SocialPost.created_at == cur_ts, SocialPost.id < cur_id),
            )
        )

    stmt = stmt.order_by(desc(SocialPost.created_at), desc(SocialPost.id)).limit(250)
    raw_posts = list((await session.scalars(stmt)).all())

    author_ids = {p.author_id for p in raw_posts}
    authors_rows = (
        await session.scalars(select(Student).where(Student.id.in_(author_ids)))
    ).all() if author_ids else []
    author_univ_map = {a.id: a.university for a in authors_rows}

    tag_clean = (tag or "").strip().lstrip("#").lower()
    search_clean = (search or "").strip().lower()

    visible_posts: list[SocialPost] = []
    for p in raw_posts:
        if p.id in hidden_ids:
            continue
        if bookmarked_ids is not None and p.id not in bookmarked_ids:
            continue
        if not can_view_post_visibility(
            viewer_id=viewer.id,
            viewer_university=viewer.university,
            post=p,
            author_university=author_univ_map.get(p.author_id),
            connected_ids=connected_ids,
            blocked_ids=blocked_ids,
        ):
            continue
        if (
            feed_filter == "following"
            and p.author_id != viewer.id
            and p.author_id not in (following_ids | connected_ids)
        ):
            continue
        if feed_filter == "campus":
            auth_univ = author_univ_map.get(p.author_id)
            if not (
                viewer.university
                and auth_univ
                and viewer.university.strip().lower() == auth_univ.strip().lower()
            ):
                continue
        if tag_clean and tag_clean not in [str(h).lower() for h in (p.hashtags or [])]:
            continue
        if search_clean:
            blob = f"{p.title or ''} {p.content} {' '.join(p.hashtags or [])}".lower()
            if search_clean not in blob:
                continue
        visible_posts.append(p)

    if feed_filter == "for_you":
        # Relevance-weighted ordering preserving determinism
        viewer_skills = set(
            (
                await session.scalars(
                    select(Skill.canonical_name)
                    .join(StudentSkill, StudentSkill.skill_id == Skill.id)
                    .where(StudentSkill.student_id == viewer.id)
                )
            ).all()
        )
        viewer_skills_lower = {s.lower() for s in viewer_skills}
        now = utc_now()

        def _score_post(post: SocialPost) -> float:
            created = (
                post.created_at
                if post.created_at.tzinfo
                else post.created_at.replace(tzinfo=UTC)
            )
            age_hours = max(0.0, (now - created).total_seconds() / 3600.0)
            recency = 1.0 / (1.0 + age_hours / 36.0)
            affinity = 0.0
            if post.author_id in connected_ids:
                affinity += 0.35
            elif post.author_id in following_ids:
                affinity += 0.25
            if (
                viewer.university
                and author_univ_map.get(post.author_id)
                and viewer.university.lower()
                == str(author_univ_map.get(post.author_id)).lower()
            ):
                affinity += 0.15
            tags_overlap = len({str(t).lower() for t in (post.hashtags or [])} & viewer_skills_lower)
            return recency + affinity + min(0.25, 0.08 * tags_overlap)

        visible_posts.sort(
            key=lambda p: (_score_post(p), p.created_at, str(p.id)), reverse=True
        )
        offset = 0
        if cursor and cursor.isdigit():
            offset = int(cursor)
        page_slice = visible_posts[offset : offset + limit]
        has_more = len(visible_posts) > offset + limit
        next_cursor = str(offset + limit) if has_more else None
    else:
        page_slice = visible_posts[:limit]
        has_more = len(visible_posts) > limit
        next_cursor = (
            _encode_cursor(page_slice[-1].created_at, page_slice[-1].id)
            if has_more and page_slice
            else None
        )

    hydrated = await _hydrate_posts(session, viewer, page_slice)
    return SocialFeedPageOut(items=hydrated, next_cursor=next_cursor, has_more=has_more)


async def get_single_post(
    session: AsyncSession, viewer: Student, post_id: uuid.UUID
) -> SocialPostOut:
    post = await session.get(SocialPost, post_id)
    if post is None or post.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Post not found.")
    author = await session.get(Student, post.author_id)
    _, _, blocked_ids = await get_blocked_user_ids(session, viewer.id)
    connected_ids = await get_connected_user_ids(session, viewer.id)
    if not can_view_post_visibility(
        viewer_id=viewer.id,
        viewer_university=viewer.university,
        post=post,
        author_university=author.university if author else None,
        connected_ids=connected_ids,
        blocked_ids=blocked_ids,
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not authorized to view this post.")
    items = await _hydrate_posts(session, viewer, [post])
    return items[0]


async def update_post(
    session: AsyncSession,
    viewer: Student,
    post_id: uuid.UUID,
    payload: SocialPostUpdate,
) -> SocialPostOut:
    post = await session.get(SocialPost, post_id)
    if post is None or post.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Post not found.")
    if post.author_id != viewer.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the author can edit this post.")

    if payload.title is not None:
        post.title = payload.title
    if payload.content is not None:
        post.content = payload.content
        post.hashtags = _extract_hashtags(payload.content)
        _, _, blocked_ids = await get_blocked_user_ids(session, viewer.id)
        mentions = await _resolve_mentions(session, viewer.id, payload.content, blocked_ids)
        post.mentions = [str(m) for m in mentions]
    if payload.visibility is not None:
        post.visibility = payload.visibility
    if payload.is_draft is not None:
        post.is_draft = payload.is_draft
    if payload.link_url is not None:
        post.link_url = payload.link_url
        post.link_preview = _build_link_preview(payload.link_url)
    if payload.metadata_json is not None:
        merged = dict(post.metadata_json or {})
        merged.update(payload.metadata_json)
        post.metadata_json = merged
    post.updated_at = utc_now()
    await session.flush()
    hydrated = await _hydrate_posts(session, viewer, [post])
    return hydrated[0]


async def delete_post(
    session: AsyncSession, viewer: Student, post_id: uuid.UUID
) -> None:
    post = await session.get(SocialPost, post_id)
    if post is None or post.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Post not found.")
    if post.author_id != viewer.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the author can delete this post.")
    post.is_deleted = True
    post.updated_at = utc_now()
    await session.flush()


async def toggle_post_reaction(
    session: AsyncSession,
    viewer: Student,
    post_id: uuid.UUID,
    reaction_type: str,
) -> dict[str, Any]:
    post_out = await get_single_post(session, viewer, post_id)
    existing = await session.scalar(
        select(SocialPostReaction).where(
            and_(
                SocialPostReaction.post_id == post_id,
                SocialPostReaction.user_id == viewer.id,
            )
        )
    )
    if existing is not None and existing.reaction_type == reaction_type:
        await session.delete(existing)
        active = None
    elif existing is not None:
        existing.reaction_type = reaction_type
        existing.updated_at = utc_now()
        active = reaction_type
    else:
        session.add(
            SocialPostReaction(
                post_id=post_id, user_id=viewer.id, reaction_type=reaction_type
            )
        )
        active = reaction_type
        await create_social_notification(
            session,
            recipient_id=post_out.author.id,
            actor_id=viewer.id,
            notification_type="post_reaction",
            title=f"{viewer.full_name} reacted to your post",
            body=f"Reacted with {reaction_type.title()}: {(post_out.title or post_out.content)[:100]}",
            entity_type="post",
            entity_id=post_id,
            action_url=f"/social/feed?post={post_id}",
            dedupe_key=f"rx:{post_id}:{viewer.id}",
        )
    await session.flush()
    updated = await get_single_post(session, viewer, post_id)
    return {
        "post_id": str(post_id),
        "my_reaction": active,
        "reaction_counts": updated.reaction_counts,
        "total_reactions": updated.total_reactions,
    }


async def vote_poll(
    session: AsyncSession,
    viewer: Student,
    post_id: uuid.UUID,
    option_id: uuid.UUID,
) -> list[SocialPollOptionOut]:
    await get_single_post(session, viewer, post_id)
    option = await session.scalar(
        select(SocialPollOption).where(
            and_(SocialPollOption.id == option_id, SocialPollOption.post_id == post_id)
        )
    )
    if option is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Poll option not found.")

    existing = await session.scalar(
        select(SocialPollVote).where(
            and_(SocialPollVote.post_id == post_id, SocialPollVote.user_id == viewer.id)
        )
    )
    if existing is not None:
        existing.option_id = option_id
    else:
        session.add(
            SocialPollVote(post_id=post_id, option_id=option_id, user_id=viewer.id)
        )
    await session.flush()
    updated = await get_single_post(session, viewer, post_id)
    return updated.poll_options


async def toggle_bookmark(
    session: AsyncSession, viewer: Student, post_id: uuid.UUID
) -> bool:
    await get_single_post(session, viewer, post_id)
    existing = await session.scalar(
        select(SocialBookmark).where(
            and_(SocialBookmark.post_id == post_id, SocialBookmark.user_id == viewer.id)
        )
    )
    if existing:
        await session.delete(existing)
        await session.flush()
        return False
    session.add(SocialBookmark(post_id=post_id, user_id=viewer.id))
    await session.flush()
    return True


async def hide_post(session: AsyncSession, viewer: Student, post_id: uuid.UUID) -> None:
    existing = await session.scalar(
        select(SocialHiddenPost).where(
            and_(SocialHiddenPost.post_id == post_id, SocialHiddenPost.user_id == viewer.id)
        )
    )
    if not existing:
        session.add(SocialHiddenPost(post_id=post_id, user_id=viewer.id))
        await session.flush()


async def toggle_follow_discussion(
    session: AsyncSession, viewer: Student, post_id: uuid.UUID
) -> bool:
    await get_single_post(session, viewer, post_id)
    existing = await session.scalar(
        select(SocialDiscussionFollow).where(
            and_(
                SocialDiscussionFollow.post_id == post_id,
                SocialDiscussionFollow.user_id == viewer.id,
            )
        )
    )
    if existing:
        await session.delete(existing)
        await session.flush()
        return False
    session.add(SocialDiscussionFollow(post_id=post_id, user_id=viewer.id))
    await session.flush()
    return True


async def list_comments(
    session: AsyncSession, viewer: Student, post_id: uuid.UUID
) -> list[SocialCommentOut]:
    await get_single_post(session, viewer, post_id)
    _, _, blocked_ids = await get_blocked_user_ids(session, viewer.id)
    rows = (
        await session.scalars(
            select(SocialComment)
            .where(
                and_(
                    SocialComment.post_id == post_id,
                    SocialComment.is_deleted.is_(False),
                )
            )
            .order_by(SocialComment.created_at.asc())
        )
    ).all()
    visible_rows = [r for r in rows if r.author_id not in blocked_ids]
    comment_ids = [r.id for r in visible_rows]
    author_ids = {r.author_id for r in visible_rows}
    author_map = await _author_summaries_map(session, author_ids)

    rx_rows = (
        await session.scalars(
            select(SocialCommentReaction).where(
                SocialCommentReaction.comment_id.in_(comment_ids)
            )
        )
    ).all() if comment_ids else []
    rx_counts: dict[uuid.UUID, int] = defaultdict(int)
    reacted_by_me: set[uuid.UUID] = set()
    for rx in rx_rows:
        rx_counts[rx.comment_id] += 1
        if rx.user_id == viewer.id:
            reacted_by_me.add(rx.comment_id)

    nodes: dict[uuid.UUID, SocialCommentOut] = {}
    roots: list[SocialCommentOut] = []
    for row in visible_rows:
        author = author_map.get(row.author_id)
        if author is None:
            continue
        node = SocialCommentOut(
            id=row.id,
            post_id=row.post_id,
            author=author,
            parent_comment_id=row.parent_comment_id,
            content=row.content,
            is_helpful=row.is_helpful,
            reaction_counts={"appreciate": rx_counts.get(row.id, 0)},
            reacted_by_me=row.id in reacted_by_me,
            replies=[],
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
        nodes[row.id] = node

    for row in visible_rows:
        comment_node = nodes.get(row.id)
        if comment_node is None:
            continue
        if row.parent_comment_id and row.parent_comment_id in nodes:
            nodes[row.parent_comment_id].replies.append(comment_node)
        else:
            roots.append(comment_node)
    return roots


async def create_comment(
    session: AsyncSession,
    viewer: Student,
    post_id: uuid.UUID,
    payload: SocialCommentCreate,
) -> SocialCommentOut:
    post_out = await get_single_post(session, viewer, post_id)
    parent: SocialComment | None = None
    if payload.parent_comment_id is not None:
        parent = await session.get(SocialComment, payload.parent_comment_id)
        if parent is None or parent.post_id != post_id or parent.is_deleted:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Parent comment not found.")
        if await is_blocked_between(session, viewer.id, parent.author_id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Cannot reply to this comment.")

    comment = SocialComment(
        post_id=post_id,
        author_id=viewer.id,
        parent_comment_id=payload.parent_comment_id,
        content=payload.content,
    )
    session.add(comment)
    await session.flush()

    await create_social_notification(
        session,
        recipient_id=post_out.author.id,
        actor_id=viewer.id,
        notification_type="post_comment",
        title=f"{viewer.full_name} commented on your post",
        body=payload.content[:140],
        entity_type="post",
        entity_id=post_id,
        action_url=f"/social/feed?post={post_id}",
        dedupe_key=f"comment:{post_id}:{comment.id}",
    )
    if parent is not None and parent.author_id != post_out.author.id:
        await create_social_notification(
            session,
            recipient_id=parent.author_id,
            actor_id=viewer.id,
            notification_type="comment_reply",
            title=f"{viewer.full_name} replied to your comment",
            body=payload.content[:140],
            entity_type="post",
            entity_id=post_id,
            action_url=f"/social/feed?post={post_id}",
            dedupe_key=f"reply:{comment.id}",
        )

    # Notify discussion followers (except author/viewer)
    followers = (
        await session.scalars(
            select(SocialDiscussionFollow.user_id).where(
                SocialDiscussionFollow.post_id == post_id
            )
        )
    ).all()
    for fid in followers:
        if fid not in (viewer.id, post_out.author.id, parent.author_id if parent else None):
            await create_social_notification(
                session,
                recipient_id=fid,
                actor_id=viewer.id,
                notification_type="post_comment",
                title="New activity in followed discussion",
                body=f"{viewer.full_name}: {payload.content[:120]}",
                entity_type="post",
                entity_id=post_id,
                action_url=f"/social/feed?post={post_id}",
                dedupe_key=f"disc:{post_id}:{comment.id}:{fid}",
            )

    author_map = await _author_summaries_map(session, {viewer.id})
    return SocialCommentOut(
        id=comment.id,
        post_id=comment.post_id,
        author=author_map[viewer.id],
        parent_comment_id=comment.parent_comment_id,
        content=comment.content,
        is_helpful=comment.is_helpful,
        reaction_counts={"appreciate": 0},
        reacted_by_me=False,
        replies=[],
        created_at=comment.created_at,
        updated_at=comment.updated_at,
    )


async def update_comment(
    session: AsyncSession,
    viewer: Student,
    comment_id: uuid.UUID,
    payload: SocialCommentUpdate,
) -> SocialCommentOut:
    comment = await session.get(SocialComment, comment_id)
    if comment is None or comment.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Comment not found.")
    if comment.author_id != viewer.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the author can edit this comment.")
    comment.content = payload.content
    comment.updated_at = utc_now()
    await session.flush()
    author_map = await _author_summaries_map(session, {viewer.id})
    return SocialCommentOut(
        id=comment.id,
        post_id=comment.post_id,
        author=author_map[viewer.id],
        parent_comment_id=comment.parent_comment_id,
        content=comment.content,
        is_helpful=comment.is_helpful,
        reaction_counts={"appreciate": 0},
        reacted_by_me=False,
        replies=[],
        created_at=comment.created_at,
        updated_at=comment.updated_at,
    )


async def delete_comment(
    session: AsyncSession, viewer: Student, comment_id: uuid.UUID
) -> None:
    comment = await session.get(SocialComment, comment_id)
    if comment is None or comment.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Comment not found.")
    post = await session.get(SocialPost, comment.post_id)
    if comment.author_id != viewer.id and (post is None or post.author_id != viewer.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not authorized to delete comment.")
    comment.is_deleted = True
    comment.updated_at = utc_now()
    await session.flush()


async def mark_feedback_comment_helpful(
    session: AsyncSession,
    viewer: Student,
    post_id: uuid.UUID,
    comment_id: uuid.UUID,
) -> SocialFeedbackRequestOut:
    post = await session.get(SocialPost, post_id)
    if post is None or post.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Post not found.")
    if post.author_id != viewer.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the requester can mark feedback helpful.")
    fb = await session.scalar(
        select(SocialFeedbackRequest).where(SocialFeedbackRequest.post_id == post_id)
    )
    if fb is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Feedback request details not found.")
    comment = await session.scalar(
        select(SocialComment).where(
            and_(
                SocialComment.id == comment_id,
                SocialComment.post_id == post_id,
                SocialComment.is_deleted.is_(False),
            )
        )
    )
    if comment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Comment not found.")
    comment.is_helpful = True
    fb.helpful_comment_id = comment.id
    fb.updated_at = utc_now()
    await session.flush()
    return SocialFeedbackRequestOut(
        id=fb.id,
        post_id=fb.post_id,
        category=fb.category,
        target_ref_id=fb.target_ref_id,
        target_url=fb.target_url,
        status=fb.status,
        helpful_comment_id=fb.helpful_comment_id,
    )


async def set_feedback_request_status(
    session: AsyncSession,
    viewer: Student,
    post_id: uuid.UUID,
    new_status: str,
) -> SocialFeedbackRequestOut:
    post = await session.get(SocialPost, post_id)
    if post is None or post.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Post not found.")
    if post.author_id != viewer.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the owner can update this request.")
    fb = await session.scalar(
        select(SocialFeedbackRequest).where(SocialFeedbackRequest.post_id == post_id)
    )
    if fb is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Feedback request not found.")
    fb.status = "closed" if new_status == "closed" else "open"
    fb.updated_at = utc_now()
    await session.flush()
    return SocialFeedbackRequestOut(
        id=fb.id,
        post_id=fb.post_id,
        category=fb.category,
        target_ref_id=fb.target_ref_id,
        target_url=fb.target_url,
        status=fb.status,
        helpful_comment_id=fb.helpful_comment_id,
    )


async def apply_to_collaboration(
    session: AsyncSession,
    viewer: Student,
    post_id: uuid.UUID,
    desired_role: str,
    pitch: str,
) -> SocialCollaborationDetailOut:
    post_out = await get_single_post(session, viewer, post_id)
    if post_out.author.id == viewer.id:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Cannot apply to your own collaboration."
        )
    cd = await session.scalar(
        select(SocialCollaborationDetail).where(
            SocialCollaborationDetail.post_id == post_id
        )
    )
    if cd is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Collaboration details not found.")
    if cd.status != "open":
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Recruitment for this collaboration is closed."
        )
    existing = await session.scalar(
        select(SocialCollaborationApplication).where(
            and_(
                SocialCollaborationApplication.collaboration_id == cd.id,
                SocialCollaborationApplication.applicant_id == viewer.id,
            )
        )
    )
    if existing is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "You already applied to this collaboration."
        )
    session.add(
        SocialCollaborationApplication(
            collaboration_id=cd.id,
            applicant_id=viewer.id,
            desired_role=desired_role,
            pitch=pitch,
            status="pending",
        )
    )
    await session.flush()
    await create_social_notification(
        session,
        recipient_id=post_out.author.id,
        actor_id=viewer.id,
        notification_type="collaboration_request",
        title="New collaboration application",
        body=f"{viewer.full_name} applied for {desired_role} in {cd.project_title}.",
        entity_type="post",
        entity_id=post_id,
        action_url=f"/social/feed?post={post_id}",
        dedupe_key=f"collab_app:{cd.id}:{viewer.id}",
    )
    refreshed = await get_single_post(session, viewer, post_id)
    assert refreshed.collaboration is not None
    return refreshed.collaboration


async def decide_collaboration_application(
    session: AsyncSession,
    viewer: Student,
    application_id: uuid.UUID,
    decision: str,
    reviewer_note: str | None = None,
) -> SocialCollaborationDetailOut:
    app_row = await session.get(SocialCollaborationApplication, application_id)
    if app_row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found.")
    cd = await session.get(SocialCollaborationDetail, app_row.collaboration_id)
    if cd is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Collaboration not found.")
    post = await session.get(SocialPost, cd.post_id)
    if post is None or post.author_id != viewer.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the project owner can decide.")

    app_row.status = decision
    app_row.reviewer_note = reviewer_note
    app_row.updated_at = utc_now()
    if decision == "accepted":
        applicant = await session.get(Student, app_row.applicant_id)
        members = list(cd.existing_members or [])
        if applicant and not any(
            str(m.get("id")) == str(applicant.id) for m in members
        ):
            members.append(
                {
                    "id": str(applicant.id),
                    "name": applicant.full_name,
                    "role": app_row.desired_role,
                }
            )
            cd.existing_members = members
    await session.flush()

    await create_social_notification(
        session,
        recipient_id=app_row.applicant_id,
        actor_id=viewer.id,
        notification_type="collaboration_decision",
        title=f"Collaboration application {decision}",
        body=f"Your application for {cd.project_title} was {decision}.",
        entity_type="post",
        entity_id=post.id,
        action_url=f"/social/feed?post={post.id}",
        dedupe_key=f"collab_dec:{app_row.id}:{decision}",
    )
    refreshed = await get_single_post(session, viewer, post.id)
    assert refreshed.collaboration is not None
    return refreshed.collaboration


async def set_collaboration_status(
    session: AsyncSession,
    viewer: Student,
    post_id: uuid.UUID,
    new_status: str,
) -> SocialCollaborationDetailOut:
    post = await session.get(SocialPost, post_id)
    if post is None or post.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Post not found.")
    if post.author_id != viewer.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the owner can update recruitment.")
    cd = await session.scalar(
        select(SocialCollaborationDetail).where(
            SocialCollaborationDetail.post_id == post_id
        )
    )
    if cd is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Collaboration details not found.")
    cd.status = "closed" if new_status == "closed" else "open"
    cd.updated_at = utc_now()
    await session.flush()
    refreshed = await get_single_post(session, viewer, post_id)
    assert refreshed.collaboration is not None
    return refreshed.collaboration


async def list_compatible_skill_exchanges(
    session: AsyncSession, viewer: Student, *, limit: int = 12
) -> list[SocialSkillExchangeOfferOut]:
    _, _, blocked_ids = await get_blocked_user_ids(session, viewer.id)
    connected_ids = await get_connected_user_ids(session, viewer.id)
    viewer_skill_names = set(
        (
            await session.scalars(
                select(Skill.canonical_name)
                .join(StudentSkill, StudentSkill.skill_id == Skill.id)
                .where(StudentSkill.student_id == viewer.id)
            )
        ).all()
    )
    viewer_skill_display = {s.lower(): s for s in viewer_skill_names}
    viewer_skills_lower = set(viewer_skill_display.keys())
    goals = viewer.career_goals if isinstance(viewer.career_goals, dict) else {}
    learn_interests = {
        str(x).strip().lower()
        for x in (goals.get("learning_objectives") or goals.get("interests") or [])
        if str(x).strip()
    }

    offers = (
        await session.scalars(
            select(SocialSkillExchangeOffer)
            .where(
                and_(
                    SocialSkillExchangeOffer.status == "open",
                    SocialSkillExchangeOffer.student_id != viewer.id,
                )
            )
            .order_by(SocialSkillExchangeOffer.created_at.desc())
            .limit(80)
        )
    ).all()

    post_ids = [o.post_id for o in offers if o.post_id]
    posts_map = {
        p.id: p
        for p in (
            await session.scalars(select(SocialPost).where(SocialPost.id.in_(post_ids)))
        ).all()
    } if post_ids else {}
    student_ids = {o.student_id for o in offers}
    author_map = await _author_summaries_map(session, student_ids)
    students_rows = (
        await session.scalars(select(Student).where(Student.id.in_(student_ids)))
    ).all() if student_ids else []
    univ_map = {s.id: s.university for s in students_rows}

    offer_ids = [o.id for o in offers]
    my_reqs = {
        r.offer_id: r.status
        for r in (
            await session.scalars(
                select(SocialSkillExchangeRequest).where(
                    and_(
                        SocialSkillExchangeRequest.offer_id.in_(offer_ids),
                        SocialSkillExchangeRequest.requester_id == viewer.id,
                    )
                )
            )
        ).all()
    } if offer_ids else {}

    scored: list[tuple[int, SocialSkillExchangeOfferOut]] = []
    for off in offers:
        if off.student_id in blocked_ids:
            continue
        post = posts_map.get(off.post_id) if off.post_id else None
        if post and not can_view_post_visibility(
            viewer_id=viewer.id,
            viewer_university=viewer.university,
            post=post,
            author_university=univ_map.get(off.student_id),
            connected_ids=connected_ids,
            blocked_ids=blocked_ids,
        ):
            continue
        teach_lower = {str(s).lower() for s in (off.teach_skills or [])}
        learn_lower = {str(s).lower() for s in (off.learn_skills or [])}
        can_teach_them = [
            viewer_skill_display.get(k, k)
            for k in sorted(viewer_skills_lower & learn_lower)
        ]
        overlap_score = len(can_teach_them) * 3 + len(learn_interests & teach_lower) * 2
        if can_teach_them:
            reason = f"You can teach {', '.join(can_teach_them[:2])}; they teach {', '.join(list(off.teach_skills)[:2])}"
        else:
            reason = f"Offers {', '.join(list(off.teach_skills)[:2])} · wants {', '.join(list(off.learn_skills)[:2])}"
        scored.append(
            (
                overlap_score,
                SocialSkillExchangeOfferOut(
                    id=off.id,
                    post_id=off.post_id,
                    student=author_map.get(off.student_id),
                    teach_skills=list(off.teach_skills or []),
                    learn_skills=list(off.learn_skills or []),
                    experience_level=off.experience_level,
                    availability=off.availability,
                    preferred_contact=off.preferred_contact,
                    status=off.status,
                    compatibility_reason=reason,
                    my_request_status=my_reqs.get(off.id),
                ),
            )
        )
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in scored[:limit]]


async def request_skill_exchange(
    session: AsyncSession,
    viewer: Student,
    offer_id: uuid.UUID,
    offered_skill: str,
    requested_skill: str,
    message: str,
) -> SocialSkillExchangeOfferOut:
    offer = await session.get(SocialSkillExchangeOffer, offer_id)
    if offer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Skill exchange offer not found.")
    if offer.student_id == viewer.id:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Cannot request your own skill exchange."
        )
    if await is_blocked_between(session, viewer.id, offer.student_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Action blocked.")
    existing = await session.scalar(
        select(SocialSkillExchangeRequest).where(
            and_(
                SocialSkillExchangeRequest.offer_id == offer_id,
                SocialSkillExchangeRequest.requester_id == viewer.id,
            )
        )
    )
    if existing is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Skill exchange request already submitted."
        )

    session.add(
        SocialSkillExchangeRequest(
            offer_id=offer_id,
            requester_id=viewer.id,
            offered_skill=offered_skill,
            requested_skill=requested_skill,
            message=message,
            status="pending",
        )
    )
    await session.flush()

    await create_social_notification(
        session,
        recipient_id=offer.student_id,
        actor_id=viewer.id,
        notification_type="skill_exchange_request",
        title="New skill exchange request",
        body=f"{viewer.full_name} wants to swap {offered_skill} for {requested_skill}.",
        entity_type="post",
        entity_id=offer.post_id or offer.id,
        action_url="/social/feed",
        dedupe_key=f"sx_req:{offer.id}:{viewer.id}",
    )

    author_map = await _author_summaries_map(session, {offer.student_id})
    return SocialSkillExchangeOfferOut(
        id=offer.id,
        post_id=offer.post_id,
        student=author_map.get(offer.student_id),
        teach_skills=list(offer.teach_skills or []),
        learn_skills=list(offer.learn_skills or []),
        experience_level=offer.experience_level,
        availability=offer.availability,
        preferred_contact=offer.preferred_contact,
        status=offer.status,
        my_request_status="pending",
    )


async def decide_skill_exchange_request(
    session: AsyncSession,
    viewer: Student,
    request_id: uuid.UUID,
    decision: str,
) -> dict[str, Any]:
    req = await session.get(SocialSkillExchangeRequest, request_id)
    if req is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Skill exchange request not found.")
    offer = await session.get(SocialSkillExchangeOffer, req.offer_id)
    if offer is None or offer.student_id != viewer.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the offer owner can decide.")
    req.status = decision
    req.updated_at = utc_now()
    await session.flush()
    await create_social_notification(
        session,
        recipient_id=req.requester_id,
        actor_id=viewer.id,
        notification_type="skill_exchange_decision",
        title=f"Skill exchange {decision}",
        body=f"{viewer.full_name} {decision} your {req.offered_skill} ↔ {req.requested_skill} exchange.",
        entity_type="post",
        entity_id=offer.post_id or offer.id,
        action_url="/social/messages",
        dedupe_key=f"sx_dec:{req.id}:{decision}",
    )
    return {"id": str(req.id), "status": req.status, "peer_id": str(req.requester_id)}


async def get_discovery_panel(
    session: AsyncSession, viewer: Student
) -> SocialDiscoveryPanelOut:
    network_overview = await get_network_overview(session, viewer)
    collab_page = await get_feed(
        session, viewer, feed_filter="collaborations", limit=3
    )
    compatible_sx = await list_compatible_skill_exchanges(session, viewer, limit=3)
    trending_page = await get_feed(session, viewer, feed_filter="for_you", limit=5)

    trending = sorted(
        trending_page.items,
        key=lambda p: (p.total_reactions + p.comments_count * 2, p.created_at),
        reverse=True,
    )[:3]

    return SocialDiscoveryPanelOut(
        suggested_connections=network_overview.suggested[:3],
        collaboration_opportunities=collab_page.items,
        compatible_skill_exchanges=compatible_sx,
        trending_discussions=trending,
    )
