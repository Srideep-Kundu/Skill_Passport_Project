"""Institutional Analytics & Employability Intelligence Service.

Computes all institutional analytics strictly from persisted database records
scoped to the authorized institution tenant. Never fabricates fallback metrics,
never seeds demo plans on read endpoints, and never exposes another tenant's data.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.models import (
    Academician,
    Application,
    ApplicationTrackingStatus,
    AssessmentAttempt,
    CollaborationWorkspace,
    CourseEnrollment,
    FacultyApplication,
    FacultyEventRegistration,
    FacultyOpportunity,
    FacultyVideo,
    Institution,
    InstitutionActionPlan,
    InstitutionInterventionPlan,
    Internship,
    InternshipEngagement,
    InternshipRequirement,
    LearningCourse,
    PlacementDrive,
    PlacementRegistration,
    Recruiter,
    Skill,
    Student,
    StudentSkill,
    VerificationTier,
)
from app.schemas.contracts import (
    ActionPlanCreate,
    ActionPlanResponse,
    ActionPlanUpdate,
    AtRiskCohortGroup,
    AtRiskCohortSummary,
    CohortAnalyticsResponse,
    CohortSummaryItem,
    CollaborationRelationshipItem,
    CollaborationRelationshipsResponse,
    CourseEffectivenessMetric,
    CurriculumRecommendationItem,
    DepartmentDetailAnalytics,
    DepartmentMetric,
    FacultyEngagementOverview,
    FacultyMemberContributionSummary,
    FacultyVideoResponse,
    IndustryPartnerDetail,
    IndustryPartnershipOverview,
    IndustryPartnerSummary,
    InstitutionAlertItem,
    InstitutionAlertsResponse,
    InstitutionAnalyticsOverview,
    InstitutionFacultyVideosResponse,
    InstitutionReportResponse,
    InstitutionSkillDistribution,
    InternshipMonitoringOverview,
    InterventionPlanCreate,
    InterventionPlanResponse,
    InterventionPlanUpdate,
    InterventionRecommendation,
    LearningEffectivenessOverview,
    PlacementMonitoringOverview,
)


def _normalize_name(value: str | None) -> str:
    if not value:
        return ""
    return " ".join(value.split()).casefold()


async def _institution_student_scope(
    session: AsyncSession, institution_id: UUID
) -> tuple[Institution, ColumnElement[bool]]:
    institution = await session.get(Institution, institution_id)
    if institution is None:
        raise ValueError("Institution not found")
    normalized_name = _normalize_name(institution.institution_name)
    scope = or_(
        Student.institution_id == institution.id,
        (
            Student.institution_id.is_(None)
            & Student.university.is_not(None)
            & (func.lower(func.trim(Student.university)) == normalized_name)
        ),
    )
    return institution, scope


async def _institution_faculty_scope(
    session: AsyncSession, institution_id: UUID
) -> tuple[Institution, ColumnElement[bool]]:
    institution = await session.get(Institution, institution_id)
    if institution is None:
        raise ValueError("Institution not found")
    normalized_name = _normalize_name(institution.institution_name)
    scope = or_(
        Academician.institution_id == institution.id,
        (
            Academician.institution_id.is_(None)
            & (func.lower(func.trim(Academician.institution_name)) == normalized_name)
        ),
    )
    return institution, scope


async def _scoped_students(
    session: AsyncSession, institution_id: UUID | None
) -> tuple[Institution | None, list[Student]]:
    if institution_id is None:
        students = list((await session.scalars(select(Student).order_by(Student.created_at))).all())
        return None, students
    inst, scope = await _institution_student_scope(session, institution_id)
    students = list((await session.scalars(select(Student).where(scope).order_by(Student.created_at))).all())
    return inst, students


async def _scoped_faculty(
    session: AsyncSession, institution_id: UUID | None
) -> tuple[Institution | None, list[Academician]]:
    if institution_id is None:
        faculty = list((await session.scalars(select(Academician).order_by(Academician.created_at))).all())
        return None, faculty
    inst, scope = await _institution_faculty_scope(session, institution_id)
    faculty = list((await session.scalars(select(Academician).where(scope).order_by(Academician.created_at))).all())
    return inst, faculty


def _student_department(student: Student, institution: Institution | None) -> str:
    if student.department and student.department.strip():
        return student.department.strip()
    if institution and institution.departments:
        return institution.departments[0]
    return "General"


def _gap_severity(demand_index: float, supply_index: float) -> str:
    diff = demand_index - supply_index
    if diff >= 35.0:
        return "Critical"
    if diff >= 20.0:
        return "High"
    if diff >= 8.0:
        return "Medium"
    return "Low"


async def _compute_skill_gaps_for_students(
    session: AsyncSession,
    students: list[Student],
    institution: Institution | None,
) -> list[dict[str, Any]]:
    """Compute real industry skill demand vs student supply from persisted records."""
    req_rows = (
        await session.execute(
            select(
                Skill.id,
                Skill.canonical_name,
                Skill.category,
                func.count(InternshipRequirement.id).label("req_count"),
            )
            .join(InternshipRequirement, InternshipRequirement.skill_id == Skill.id)
            .where(InternshipRequirement.is_required.is_(True))
            .group_by(Skill.id, Skill.canonical_name, Skill.category)
            .order_by(func.count(InternshipRequirement.id).desc(), Skill.canonical_name)
            .limit(12)
        )
    ).all()
    if not req_rows:
        return []

    max_req = max(int(row[3]) for row in req_rows) or 1
    student_ids = [s.id for s in students]
    total_students = len(student_ids)

    supply_by_skill: dict[UUID, set[UUID]] = defaultdict(set)
    depts_by_skill: dict[UUID, set[str]] = defaultdict(set)
    dept_by_student = {s.id: _student_department(s, institution) for s in students}
    all_depts = sorted(set(dept_by_student.values()))

    if student_ids:
        skill_rows = (
            await session.execute(
                select(StudentSkill.skill_id, StudentSkill.student_id)
                .where(
                    StudentSkill.student_id.in_(student_ids),
                    StudentSkill.verification_tier == VerificationTier.verified,
                )
            )
        ).all()
        for sk_id, st_id in skill_rows:
            supply_by_skill[sk_id].add(st_id)
            depts_by_skill[sk_id].add(dept_by_student.get(st_id, "General"))

    gaps: list[dict[str, Any]] = []
    for sk_id, sk_name, sk_category, req_count in req_rows:
        demand_idx = round((int(req_count) / max_req) * 100.0, 1)
        possessed_count = len(supply_by_skill.get(sk_id, set()))
        supply_idx = round((possessed_count / total_students) * 100.0, 1) if total_students else 0.0
        affected_count = max(0, total_students - possessed_count)
        affected_depts = sorted(set(all_depts) - depts_by_skill.get(sk_id, set())) or all_depts
        gaps.append(
            {
                "skill": sk_name,
                "category": sk_category,
                "industry_demand_index": demand_idx,
                "student_supply_index": supply_idx,
                "gap_size": round(max(0.0, demand_idx - supply_idx), 1),
                "gap_severity": _gap_severity(demand_idx, supply_idx),
                "affected_students": affected_count,
                "affected_departments": affected_depts,
            }
        )
    gaps.sort(key=lambda item: (-float(item["gap_size"]), str(item["skill"])))
    return gaps


async def get_institution_analytics(
    session: AsyncSession,
    institution_id: UUID | None = None,
) -> InstitutionAnalyticsOverview:
    inst, students = await _scoped_students(session, institution_id)
    inst_name = inst.institution_name if inst is not None else "All Institutions"
    student_ids = [s.id for s in students]
    total_students = len(student_ids)

    if not student_ids:
        return InstitutionAnalyticsOverview(
            institution_name=inst_name,
            total_students=0,
            total_verified_skills=0,
            active_internships=0,
            placements_secured=0,
            overall_employability_index=0.0,
            department_metrics=[],
            top_skills_distribution=[],
            market_skill_demand_gaps=[],
        )

    verified_skill_rows = (
        await session.execute(
            select(
                StudentSkill.student_id,
                Skill.canonical_name,
                StudentSkill.extraction_confidence,
                StudentSkill.verification_tier,
            )
            .join(Skill, Skill.id == StudentSkill.skill_id)
            .where(StudentSkill.student_id.in_(student_ids))
        )
    ).all()

    verified_students_set: set[UUID] = set()
    verified_skills_by_student: dict[UUID, int] = defaultdict(int)
    skill_stats: dict[str, dict[str, Any]] = {}
    total_verified = 0

    for st_id, skill_name, conf, tier in verified_skill_rows:
        entry = skill_stats.setdefault(
            skill_name,
            {"students": set(), "confs": [], "verified": 0, "total": 0},
        )
        entry["students"].add(st_id)
        entry["confs"].append(float(conf or 0.0))
        entry["total"] += 1
        if tier == VerificationTier.verified:
            verified_students_set.add(st_id)
            verified_skills_by_student[st_id] += 1
            entry["verified"] += 1
            total_verified += 1

    engagement_rows = (
        await session.execute(
            select(InternshipEngagement.student_id, InternshipEngagement.status)
            .where(InternshipEngagement.student_id.in_(student_ids))
        )
    ).all()
    intern_students_active: set[UUID] = set()
    intern_students_any: set[UUID] = set()
    for st_id, st_status in engagement_rows:
        intern_students_any.add(st_id)
        if st_status in {"selected", "active", "completed"}:
            intern_students_active.add(st_id)

    app_rows = (
        await session.execute(
            select(Application.student_id, Application.tracking_status)
            .where(
                Application.student_id.in_(student_ids),
                Application.tracking_status.in_(
                    [
                        ApplicationTrackingStatus.interview,
                        ApplicationTrackingStatus.offer,
                        ApplicationTrackingStatus.hired,
                    ]
                ),
            )
        )
    ).all()
    for st_id, _trk in app_rows:
        intern_students_active.add(st_id)
        intern_students_any.add(st_id)

    placement_rows = (
        await session.execute(
            select(PlacementRegistration.student_id, PlacementRegistration.status)
            .where(PlacementRegistration.student_id.in_(student_ids))
        )
    ).all()
    placed_students: set[UUID] = set()
    placements_count = 0
    for st_id, reg_status in placement_rows:
        if reg_status in {"offered", "accepted", "shortlisted"}:
            placements_count += 1
        if reg_status in {"offered", "accepted"}:
            placed_students.add(st_id)

    # Department metrics grouped strictly from persisted scoped students
    dept_students: dict[str, list[UUID]] = defaultdict(list)
    for student in students:
        dept_students[_student_department(student, inst)].append(student.id)

    dept_metrics: list[DepartmentMetric] = []
    for dept_name, dept_ids in sorted(dept_students.items()):
        dept_id_set = set(dept_ids)
        dept_total = len(dept_ids)
        avg_ver_skills = round(
            sum(verified_skills_by_student.get(sid, 0) for sid in dept_ids) / max(dept_total, 1),
            2,
        )
        placed_in_dept = len(dept_id_set & placed_students)
        intern_in_dept = len(dept_id_set & intern_students_active)
        dept_metrics.append(
            DepartmentMetric(
                department=dept_name,
                total_students=dept_total,
                verified_skills_average=avg_ver_skills,
                placement_rate=round(100.0 * placed_in_dept / max(dept_total, 1), 1),
                internship_rate=round(100.0 * intern_in_dept / max(dept_total, 1), 1),
            )
        )

    top_skills: list[InstitutionSkillDistribution] = [
        InstitutionSkillDistribution(
            skill_name=name,
            student_count=len(stats["students"]),
            average_proficiency=round(sum(stats["confs"]) / max(len(stats["confs"]), 1), 2),
            verified_ratio=round(stats["verified"] / max(stats["total"], 1), 2),
        )
        for name, stats in sorted(
            skill_stats.items(),
            key=lambda kv: (-len(kv[1]["students"]), kv[0]),
        )[:8]
    ]

    market_gaps = await _compute_skill_gaps_for_students(session, students, inst)

    return InstitutionAnalyticsOverview(
        institution_name=inst_name,
        total_students=total_students,
        total_verified_skills=total_verified,
        active_internships=len(intern_students_active),
        placements_secured=placements_count,
        overall_employability_index=round(100.0 * len(verified_students_set) / max(total_students, 1), 1),
        department_metrics=dept_metrics,
        top_skills_distribution=top_skills,
        market_skill_demand_gaps=market_gaps,
    )


async def get_department_detail(
    session: AsyncSession,
    department_name: str,
    institution_id: UUID | None = None,
) -> DepartmentDetailAnalytics:
    dept_clean = department_name.strip()
    dept_norm = _normalize_name(dept_clean)
    inst, all_students = await _scoped_students(session, institution_id)
    _, all_faculty = await _scoped_faculty(session, institution_id)

    matching_students = [
        s for s in all_students if _normalize_name(_student_department(s, inst)) == dept_norm
    ]
    total = len(matching_students)
    student_ids = [s.id for s in matching_students]

    if not student_ids:
        return DepartmentDetailAnalytics(
            department=dept_clean,
            total_students=0,
            verified_skills_average=0.0,
            assessment_completion_rate=0.0,
            average_readiness=0.0,
            internship_participation_rate=0.0,
            internship_completion_rate=0.0,
            placement_eligibility_rate=0.0,
            placement_conversion_rate=0.0,
            active_applications=0,
            top_verified_skills=[],
            top_technical_gaps=[],
            top_soft_skill_gaps=[],
            curriculum_vs_industry_demand=[],
            learning_participation={
                "enrolled_students": 0,
                "completed_students": 0,
                "completion_rate": 0.0,
                "active_programs": 0,
            },
            faculty_industry_engagement={
                "active_faculty": sum(
                    1 for f in all_faculty if _normalize_name(f.department) == dept_norm
                ),
                "research_grants_count": 0,
                "total_grant_value": 0.0,
                "industry_fdps": 0,
            },
            recommended_actions=[],
        )

    skill_rows = (
        await session.execute(
            select(
                StudentSkill.student_id,
                Skill.canonical_name,
                StudentSkill.extraction_confidence,
                StudentSkill.verification_tier,
            )
            .join(Skill, Skill.id == StudentSkill.skill_id)
            .where(StudentSkill.student_id.in_(student_ids))
        )
    ).all()

    verified_count_total = 0
    skill_agg: dict[str, dict[str, Any]] = {}
    verified_by_student: dict[UUID, int] = defaultdict(int)
    for st_id, sk_name, conf, tier in skill_rows:
        if tier == VerificationTier.verified:
            verified_count_total += 1
            verified_by_student[st_id] += 1
            item = skill_agg.setdefault(sk_name, {"students": set(), "confs": []})
            item["students"].add(st_id)
            item["confs"].append(float(conf or 0.0))

    avg_skills = round(verified_count_total / max(total, 1), 2)
    avg_readiness = round(
        sum(min(100.0, verified_by_student.get(sid, 0) * 20.0) for sid in student_ids) / max(total, 1),
        1,
    )

    attempted_students = set(
        (
            await session.scalars(
                select(AssessmentAttempt.student_id)
                .where(AssessmentAttempt.student_id.in_(student_ids))
                .distinct()
            )
        ).all()
    )
    assess_rate = round(100.0 * len(attempted_students) / max(total, 1), 1)

    engagements = list(
        (
            await session.scalars(
                select(InternshipEngagement).where(InternshipEngagement.student_id.in_(student_ids))
            )
        ).all()
    )
    participating_students = {e.student_id for e in engagements if e.status in {"selected", "active", "completed"}}
    completed_interns = {e.student_id for e in engagements if e.status == "completed"}
    intern_part = round(100.0 * len(participating_students) / max(total, 1), 1)
    intern_comp = round(
        100.0 * len(completed_interns) / max(len(participating_students), 1), 1
    ) if participating_students else 0.0

    placement_regs = list(
        (
            await session.scalars(
                select(PlacementRegistration).where(PlacementRegistration.student_id.in_(student_ids))
            )
        ).all()
    )
    eligible_students = {sid for sid in student_ids if verified_by_student.get(sid, 0) >= 1}
    placed_students = {r.student_id for r in placement_regs if r.status in {"offered", "accepted"}}
    place_elig = round(100.0 * len(eligible_students) / max(total, 1), 1)
    place_conv = round(
        100.0 * len(placed_students) / max(len(placement_regs), 1), 1
    ) if placement_regs else 0.0

    active_apps = int(
        (
            await session.scalar(
                select(func.count(Application.id)).where(Application.student_id.in_(student_ids))
            )
        )
        or 0
    )

    enrollments = list(
        (
            await session.scalars(
                select(CourseEnrollment).where(CourseEnrollment.student_id.in_(student_ids))
            )
        ).all()
    )
    enrolled_students = len({e.student_id for e in enrollments})
    completed_students = len({e.student_id for e in enrollments if e.status == "completed"})
    active_programs = len({e.course_id for e in enrollments})

    dept_faculty = [f for f in all_faculty if _normalize_name(f.department) == dept_norm]
    dept_faculty_ids = [f.id for f in dept_faculty]
    grant_count = 0
    grant_value = 0.0
    fdp_count = 0
    if dept_faculty_ids:
        fac_apps = list(
            (
                await session.scalars(
                    select(FacultyApplication).where(
                        FacultyApplication.faculty_id.in_(dept_faculty_ids),
                        FacultyApplication.status.in_(["accepted", "active", "completed"]),
                    )
                )
            ).all()
        )
        for fa in fac_apps:
            if fa.budget_requested:
                grant_count += 1
                grant_value += float(fa.budget_requested)
            if fa.application_type == "fdp":
                fdp_count += 1

    action_stmt = select(InstitutionActionPlan.title).where(
        func.lower(func.trim(InstitutionActionPlan.related_department)) == dept_norm
    )
    if institution_id is not None:
        action_stmt = action_stmt.where(InstitutionActionPlan.institution_id == institution_id)
    recommended_actions = list((await session.scalars(action_stmt)).all())

    gaps = await _compute_skill_gaps_for_students(session, matching_students, inst)
    tech_gaps = [
        {
            "skill": g["skill"],
            "industry_demand": g["industry_demand_index"],
            "student_supply": g["student_supply_index"],
            "gap_severity": g["gap_severity"],
            "affected_students": g["affected_students"],
        }
        for g in gaps[:5]
    ]
    curriculum_radar = [
        {
            "skill": g["skill"],
            "curriculum_coverage": g["student_supply_index"],
            "industry_demand": g["industry_demand_index"],
        }
        for g in gaps[:5]
    ]

    top_verified = [
        {
            "skill": sk,
            "students": len(vals["students"]),
            "avg_proficiency": round(sum(vals["confs"]) / max(len(vals["confs"]), 1), 2),
        }
        for sk, vals in sorted(skill_agg.items(), key=lambda kv: (-len(kv[1]["students"]), kv[0]))[:5]
    ]

    return DepartmentDetailAnalytics(
        department=dept_clean,
        total_students=total,
        verified_skills_average=avg_skills,
        assessment_completion_rate=assess_rate,
        average_readiness=avg_readiness,
        internship_participation_rate=intern_part,
        internship_completion_rate=intern_comp,
        placement_eligibility_rate=place_elig,
        placement_conversion_rate=place_conv,
        active_applications=active_apps,
        top_verified_skills=top_verified,
        top_technical_gaps=tech_gaps,
        top_soft_skill_gaps=[],
        curriculum_vs_industry_demand=curriculum_radar,
        learning_participation={
            "enrolled_students": enrolled_students,
            "completed_students": completed_students,
            "completion_rate": round(100.0 * completed_students / max(enrolled_students, 1), 1)
            if enrolled_students
            else 0.0,
            "active_programs": active_programs,
        },
        faculty_industry_engagement={
            "active_faculty": len(dept_faculty),
            "research_grants_count": grant_count,
            "total_grant_value": round(grant_value, 2),
            "industry_fdps": fdp_count,
        },
        recommended_actions=recommended_actions,
    )


async def get_cohort_analytics(
    session: AsyncSession,
    department: str | None = None,
    graduation_year: str | None = None,
    readiness_band: str | None = None,
    internship_status: str | None = None,
    placement_status: str | None = None,
    institution_id: UUID | None = None,
) -> CohortAnalyticsResponse:
    del internship_status, placement_status
    inst, students = await _scoped_students(session, institution_id)
    if not students:
        return CohortAnalyticsResponse(total_cohorts=0, total_students_monitored=0, cohorts=[])

    student_ids = [s.id for s in students]
    attempted_students = set(
        (
            await session.scalars(
                select(AssessmentAttempt.student_id)
                .where(AssessmentAttempt.student_id.in_(student_ids))
                .distinct()
            )
        ).all()
    )
    verified_rows = (
        await session.execute(
            select(StudentSkill.student_id, func.count(StudentSkill.id))
            .where(
                StudentSkill.student_id.in_(student_ids),
                StudentSkill.verification_tier == VerificationTier.verified,
            )
            .group_by(StudentSkill.student_id)
        )
    ).all()
    verified_counts = {sid: int(cnt) for sid, cnt in verified_rows}

    intern_students = set(
        (
            await session.scalars(
                select(InternshipEngagement.student_id)
                .where(
                    InternshipEngagement.student_id.in_(student_ids),
                    InternshipEngagement.status.in_(["selected", "active", "completed"]),
                )
                .distinct()
            )
        ).all()
    )
    placed_students = set(
        (
            await session.scalars(
                select(PlacementRegistration.student_id)
                .where(
                    PlacementRegistration.student_id.in_(student_ids),
                    PlacementRegistration.status.in_(["offered", "accepted"]),
                )
                .distinct()
            )
        ).all()
    )
    enrolled_students = set(
        (
            await session.scalars(
                select(CourseEnrollment.student_id)
                .where(CourseEnrollment.student_id.in_(student_ids))
                .distinct()
            )
        ).all()
    )

    grouped: dict[tuple[str, int], list[Student]] = defaultdict(list)
    current_year = datetime.now(UTC).year
    for student in students:
        dept = _student_department(student, inst)
        year = student.graduation_year or current_year
        grouped[(dept, year)].append(student)

    all_gaps = await _compute_skill_gaps_for_students(session, students, inst)
    critical_gap_names = [
        str(g["skill"])
        for g in all_gaps
        if g["gap_severity"] in {"Critical", "High"}
    ][:3]

    cohorts: list[CohortSummaryItem] = []
    scope_prefix = str(institution_id) if institution_id is not None else "global"
    for (dept_name, year), cohort_students in sorted(grouped.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        cohort_ids = {s.id for s in cohort_students}
        total = len(cohort_ids)
        verified_avg = round(
            sum(verified_counts.get(sid, 0) for sid in cohort_ids) / max(total, 1), 1
        )
        readiness = round(min(100.0, verified_avg * 20.0), 1)
        if readiness >= 80:
            band = "High Readiness (>=80%)"
        elif readiness >= 50:
            band = "Moderate Readiness (50-79%)"
        else:
            band = "Low Readiness (<50%)"

        eligible_cnt = sum(1 for sid in cohort_ids if verified_counts.get(sid, 0) >= 1)
        cohorts.append(
            CohortSummaryItem(
                cohort_id=f"{scope_prefix}-{_normalize_name(dept_name)}-{year}",
                cohort_name=f"{dept_name} ({year})",
                department=dept_name,
                graduation_year=year,
                readiness_band=band,
                total_students=total,
                average_readiness=readiness,
                assessment_completion_pct=round(
                    100.0 * len(cohort_ids & attempted_students) / max(total, 1), 1
                ),
                verified_skills_average=verified_avg,
                internship_participation_pct=round(
                    100.0 * len(cohort_ids & intern_students) / max(total, 1), 1
                ),
                placement_eligibility_pct=round(100.0 * eligible_cnt / max(total, 1), 1),
                placement_conversion_pct=round(
                    100.0 * len(cohort_ids & placed_students) / max(total, 1), 1
                ),
                active_learning_enrollment=len(cohort_ids & enrolled_students),
                critical_skill_gaps=critical_gap_names,
            )
        )

    filtered = cohorts
    if department and department.lower() != "all":
        d_lower = department.lower()
        filtered = [
            c
            for c in filtered
            if d_lower in c.department.lower()
            or d_lower in c.cohort_name.lower()
            or ("cse" in d_lower and "computer" in c.department.lower())
            or ("it" in d_lower and "information" in c.department.lower())
            or ("ece" in d_lower and "electronics" in c.department.lower())
            or ("mech" in d_lower and "mechanical" in c.department.lower())
        ]
    if graduation_year and graduation_year.lower() != "all":
        filtered = [c for c in filtered if str(c.graduation_year) == str(graduation_year)]
    if readiness_band and readiness_band.lower() != "all":
        rb = readiness_band.lower()
        if "high" in rb:
            filtered = [c for c in filtered if c.average_readiness >= 80]
        elif "mod" in rb:
            filtered = [c for c in filtered if 50 <= c.average_readiness < 80]
        elif "low" in rb:
            filtered = [c for c in filtered if c.average_readiness < 50]

    return CohortAnalyticsResponse(
        total_cohorts=len(filtered),
        total_students_monitored=sum(c.total_students for c in filtered),
        cohorts=filtered,
    )


async def get_intervention_recommendations(
    session: AsyncSession,
    institution_id: UUID | None = None,
) -> list[InterventionRecommendation]:
    inst, students = await _scoped_students(session, institution_id)
    gaps = await _compute_skill_gaps_for_students(session, students, inst)
    if not gaps:
        return []

    courses = list(
        (await session.scalars(select(LearningCourse).where(LearningCourse.is_published.is_(True)))).all()
    )
    recs: list[InterventionRecommendation] = []
    for g in gaps:
        if float(g["gap_size"]) <= 0.0:
            continue
        sk_lower = str(g["skill"]).casefold()
        matched_courses = [
            {
                "title": c.title,
                "provider": c.provider,
                "duration_weeks": max(1, round(c.duration_hours / 10)),
                "format": c.delivery_mode,
            }
            for c in courses
            if any(sk_lower == str(cs).casefold() for cs in (c.skills or []))
        ][:3]
        recs.append(
            InterventionRecommendation(
                skill=str(g["skill"]),
                skill_cluster=str(g["category"]),
                industry_demand_index=float(g["industry_demand_index"]),
                student_supply_index=float(g["student_supply_index"]),
                gap_severity=str(g["gap_severity"]),
                affected_student_count=int(g["affected_students"]),
                affected_departments=list(g["affected_departments"]),
                recommended_courses=matched_courses,
                recommended_workshops=[],
                recommended_mentorship=[],
            )
        )
    return recs


async def list_intervention_plans(
    session: AsyncSession,
    institution_id: UUID | None = None,
) -> list[InterventionPlanResponse]:
    stmt = select(InstitutionInterventionPlan).order_by(InstitutionInterventionPlan.created_at.desc())
    if institution_id is not None:
        stmt = stmt.where(InstitutionInterventionPlan.institution_id == institution_id)
    plans = (await session.scalars(stmt)).all()

    return [
        InterventionPlanResponse(
            id=p.id,
            institution_id=p.institution_id,
            title=p.title,
            skill_cluster=p.skill_cluster,
            department=p.department,
            target_students_count=p.target_students_count,
            baseline_supply_index=float(p.baseline_supply_index),
            target_supply_index=float(p.target_supply_index),
            selected_learning_programs=p.selected_learning_programs or [],
            selected_workshops=p.selected_workshops or [],
            selected_mentorship=p.selected_mentorship or [],
            start_date=p.start_date,
            target_date=p.target_date,
            status=p.status,
            notes=p.notes,
            created_at=p.created_at,
            updated_at=p.created_at,
        )
        for p in plans
    ]


async def create_intervention_plan(
    session: AsyncSession,
    payload: InterventionPlanCreate,
    institution_id: UUID | None = None,
) -> InterventionPlanResponse:
    plan = InstitutionInterventionPlan(
        institution_id=institution_id,
        title=payload.title,
        skill_cluster=payload.skill_cluster,
        department=payload.department,
        target_students_count=payload.target_students_count,
        baseline_supply_index=payload.baseline_supply_index,
        target_supply_index=payload.target_supply_index,
        selected_learning_programs=payload.selected_learning_programs,
        selected_workshops=payload.selected_workshops,
        selected_mentorship=payload.selected_mentorship,
        start_date=payload.start_date,
        target_date=payload.target_date,
        status=payload.status,
        notes=payload.notes,
    )
    session.add(plan)
    await session.commit()
    await session.refresh(plan)

    return InterventionPlanResponse(
        id=plan.id,
        institution_id=plan.institution_id,
        title=plan.title,
        skill_cluster=plan.skill_cluster,
        department=plan.department,
        target_students_count=plan.target_students_count,
        baseline_supply_index=float(plan.baseline_supply_index),
        target_supply_index=float(plan.target_supply_index),
        selected_learning_programs=plan.selected_learning_programs or [],
        selected_workshops=plan.selected_workshops or [],
        selected_mentorship=plan.selected_mentorship or [],
        start_date=plan.start_date,
        target_date=plan.target_date,
        status=plan.status,
        notes=plan.notes,
        created_at=plan.created_at,
        updated_at=plan.created_at,
    )


async def update_intervention_plan(
    session: AsyncSession,
    plan_id: UUID,
    payload: InterventionPlanUpdate,
    institution_id: UUID | None = None,
) -> InterventionPlanResponse | None:
    plan = await session.get(InstitutionInterventionPlan, plan_id)
    if not plan or (institution_id is not None and plan.institution_id != institution_id):
        return None

    if payload.title is not None:
        plan.title = payload.title
    if payload.target_students_count is not None:
        plan.target_students_count = payload.target_students_count
    if payload.target_supply_index is not None:
        plan.target_supply_index = payload.target_supply_index
    if payload.selected_learning_programs is not None:
        plan.selected_learning_programs = payload.selected_learning_programs
    if payload.selected_workshops is not None:
        plan.selected_workshops = payload.selected_workshops
    if payload.selected_mentorship is not None:
        plan.selected_mentorship = payload.selected_mentorship
    if payload.start_date is not None:
        plan.start_date = payload.start_date
    if payload.target_date is not None:
        plan.target_date = payload.target_date
    if payload.status is not None:
        plan.status = payload.status
    if payload.notes is not None:
        plan.notes = payload.notes

    await session.commit()
    await session.refresh(plan)

    return InterventionPlanResponse(
        id=plan.id,
        institution_id=plan.institution_id,
        title=plan.title,
        skill_cluster=plan.skill_cluster,
        department=plan.department,
        target_students_count=plan.target_students_count,
        baseline_supply_index=float(plan.baseline_supply_index),
        target_supply_index=float(plan.target_supply_index),
        selected_learning_programs=plan.selected_learning_programs or [],
        selected_workshops=plan.selected_workshops or [],
        selected_mentorship=plan.selected_mentorship or [],
        start_date=plan.start_date,
        target_date=plan.target_date,
        status=plan.status,
        notes=plan.notes,
        created_at=plan.created_at,
        updated_at=plan.created_at,
    )


async def delete_intervention_plan(
    session: AsyncSession,
    plan_id: UUID,
    institution_id: UUID | None = None,
) -> bool:
    plan = await session.get(InstitutionInterventionPlan, plan_id)
    if not plan or (institution_id is not None and plan.institution_id != institution_id):
        return False
    await session.delete(plan)
    await session.commit()
    return True


async def get_internship_monitoring(
    session: AsyncSession,
    institution_id: UUID | None = None,
) -> InternshipMonitoringOverview:
    inst, students = await _scoped_students(session, institution_id)
    student_ids = [s.id for s in students]
    if not student_ids:
        return InternshipMonitoringOverview(
            eligible_students=0,
            applicants=0,
            selected_students=0,
            active_internships=0,
            completed_internships=0,
            completion_rate=0.0,
            mentor_feedback_completion_rate=0.0,
            ppo_conversions=0,
            ppo_conversion_rate=0.0,
            by_department=[],
            by_graduation_year=[],
            by_opportunity_type=[],
            by_industry=[],
            by_skill_cluster=[],
        )

    verified_students = set(
        (
            await session.scalars(
                select(StudentSkill.student_id)
                .where(
                    StudentSkill.student_id.in_(student_ids),
                    StudentSkill.verification_tier == VerificationTier.verified,
                )
                .distinct()
            )
        ).all()
    )
    rows = (
        await session.execute(
            select(InternshipEngagement, Internship, Recruiter)
            .join(Internship, Internship.id == InternshipEngagement.internship_id)
            .join(Recruiter, Recruiter.id == Internship.recruiter_id)
            .where(InternshipEngagement.student_id.in_(student_ids))
        )
    ).all()

    student_map = {s.id: s for s in students}
    applicants_set = {e.student_id for e, _, _ in rows}
    selected_set = {e.student_id for e, _, _ in rows if e.status in {"selected", "active", "completed"}}
    active_list = [e for e, _, _ in rows if e.status == "active"]
    completed_list = [e for e, _, _ in rows if e.status == "completed"]
    feedback_done = [e for e, _, _ in rows if e.mentor_feedback is not None]
    total_started = len(active_list) + len(completed_list)
    completion_rate = round(100.0 * len(completed_list) / max(total_started, 1), 1) if total_started else 0.0
    feedback_rate = round(100.0 * len(feedback_done) / max(len(rows), 1), 1) if rows else 0.0

    # Department breakdown
    dept_buckets: dict[str, dict[str, Any]] = {}
    for student in students:
        dept = _student_department(student, inst)
        b = dept_buckets.setdefault(dept, {"eligible": 0, "active": 0, "completed": 0})
        if student.id in verified_students:
            b["eligible"] += 1
    for e, _, _ in rows:
        st = student_map.get(e.student_id)
        if st:
            dept = _student_department(st, inst)
            b = dept_buckets.setdefault(dept, {"eligible": 0, "active": 0, "completed": 0})
            if e.status == "active":
                b["active"] += 1
            elif e.status == "completed":
                b["completed"] += 1

    by_department = [
        {
            "department": dept,
            "eligible": vals["eligible"],
            "active": vals["active"],
            "completed": vals["completed"],
            "rate": round(100.0 * (vals["active"] + vals["completed"]) / max(vals["eligible"], 1), 1)
            if vals["eligible"]
            else 0.0,
        }
        for dept, vals in sorted(dept_buckets.items())
    ]

    # Graduation year breakdown
    year_buckets: dict[int, dict[str, Any]] = {}
    cur_year = datetime.now(UTC).year
    for student in students:
        yr = student.graduation_year or cur_year
        yb = year_buckets.setdefault(yr, {"eligible": 0, "active": 0, "completed": 0})
        if student.id in verified_students:
            yb["eligible"] += 1
    for e, _, _ in rows:
        st = student_map.get(e.student_id)
        if st:
            yr = st.graduation_year or cur_year
            yb = year_buckets.setdefault(yr, {"eligible": 0, "active": 0, "completed": 0})
            if e.status == "active":
                yb["active"] += 1
            elif e.status == "completed":
                yb["completed"] += 1

    by_year = [
        {
            "year": str(yr),
            "eligible": vals["eligible"],
            "active": vals["active"],
            "completed": vals["completed"],
            "rate": round(100.0 * (vals["active"] + vals["completed"]) / max(vals["eligible"], 1), 1)
            if vals["eligible"]
            else 0.0,
        }
        for yr, vals in sorted(year_buckets.items())
    ]

    # Industry / company breakdown from real internship engagements
    company_selected: dict[str, int] = defaultdict(int)
    for e, _, rec in rows:
        if e.status in {"selected", "active", "completed"}:
            company_selected[rec.company_name] += 1
    by_industry = [
        {"industry": comp, "selected": cnt, "companies": [comp]}
        for comp, cnt in sorted(company_selected.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    return InternshipMonitoringOverview(
        eligible_students=len(verified_students),
        applicants=len(applicants_set),
        selected_students=len(selected_set),
        active_internships=len(active_list),
        completed_internships=len(completed_list),
        completion_rate=completion_rate,
        mentor_feedback_completion_rate=feedback_rate,
        ppo_conversions=0,
        ppo_conversion_rate=0.0,
        by_department=by_department,
        by_graduation_year=by_year,
        by_opportunity_type=[],
        by_industry=by_industry,
        by_skill_cluster=[],
    )


async def get_placement_monitoring(
    session: AsyncSession,
    institution_id: UUID | None = None,
) -> PlacementMonitoringOverview:
    inst, students = await _scoped_students(session, institution_id)
    student_ids = [s.id for s in students]
    if not student_ids:
        return PlacementMonitoringOverview(
            eligible_students=0,
            applications=0,
            shortlisted=0,
            interviews_scheduled=0,
            offers_extended=0,
            placements_secured=0,
            conversion_rate=0.0,
            average_readiness=0.0,
            average_compatibility=0.0,
            top_placement_skill_gaps=[],
            top_recruiting_skill_demand=[],
            by_department=[],
            by_role=[],
            by_company=[],
            by_graduation_year=[],
        )

    verified_counts_rows = (
        await session.execute(
            select(StudentSkill.student_id, func.count(StudentSkill.id))
            .where(
                StudentSkill.student_id.in_(student_ids),
                StudentSkill.verification_tier == VerificationTier.verified,
            )
            .group_by(StudentSkill.student_id)
        )
    ).all()
    verified_counts = {sid: int(cnt) for sid, cnt in verified_counts_rows}
    eligible_set = {sid for sid in student_ids if verified_counts.get(sid, 0) >= 1}
    avg_readiness = round(
        sum(min(100.0, verified_counts.get(sid, 0) * 20.0) for sid in student_ids) / max(len(student_ids), 1),
        1,
    )

    reg_rows = (
        await session.execute(
            select(PlacementRegistration, PlacementDrive)
            .join(PlacementDrive, PlacementDrive.id == PlacementRegistration.placement_drive_id)
            .where(PlacementRegistration.student_id.in_(student_ids))
        )
    ).all()

    shortlisted = sum(
        1 for reg, _ in reg_rows if reg.status in {"shortlisted", "interview_scheduled", "interviewed", "offered", "accepted"}
    )
    interviews = sum(1 for reg, _ in reg_rows if reg.status in {"interview_scheduled", "interviewed"})
    offers = sum(1 for reg, _ in reg_rows if reg.status in {"offered", "accepted"})
    compat_scores = [float(reg.match_score) for reg, _ in reg_rows if reg.match_score is not None]
    avg_compat = round(sum(compat_scores) / max(len(compat_scores), 1), 2) if compat_scores else 0.0
    conversion = round(100.0 * offers / max(len(reg_rows), 1), 1) if reg_rows else 0.0

    student_map = {s.id: s for s in students}
    dept_stats: dict[str, dict[str, Any]] = {}
    for student in students:
        dept = _student_department(student, inst)
        entry = dept_stats.setdefault(dept, {"eligible": 0, "offers": 0, "ctcs": []})
        if student.id in eligible_set:
            entry["eligible"] += 1
    for reg, drive in reg_rows:
        st = student_map.get(reg.student_id)
        if st and reg.status in {"offered", "accepted"}:
            dept = _student_department(st, inst)
            entry = dept_stats.setdefault(dept, {"eligible": 0, "offers": 0, "ctcs": []})
            entry["offers"] += 1
            entry["ctcs"].append(float(drive.ctc_lpa))

    by_department = [
        {
            "department": dept,
            "eligible": vals["eligible"],
            "offers": vals["offers"],
            "placed_pct": round(100.0 * vals["offers"] / max(vals["eligible"], 1), 1)
            if vals["eligible"]
            else 0.0,
            "avg_ctc": f"{round(sum(vals['ctcs']) / len(vals['ctcs']), 1)} LPA" if vals["ctcs"] else "N/A",
        }
        for dept, vals in sorted(dept_stats.items())
    ]

    role_stats: dict[str, dict[str, Any]] = {}
    company_stats: dict[str, dict[str, Any]] = {}
    year_stats: dict[int, int] = defaultdict(int)
    demand_counts: dict[str, int] = defaultdict(int)
    for reg, drive in reg_rows:
        for req_sk in drive.required_skills or []:
            demand_counts[str(req_sk)] += 1
        if reg.status in {"offered", "accepted"}:
            r_entry = role_stats.setdefault(drive.role_type, {"count": 0, "max_ctc": 0.0})
            r_entry["count"] += 1
            r_entry["max_ctc"] = max(r_entry["max_ctc"], float(drive.ctc_lpa))

            c_entry = company_stats.setdefault(drive.company_name, {"drives": set(), "offers": 0, "max_ctc": 0.0})
            c_entry["drives"].add(drive.id)
            c_entry["offers"] += 1
            c_entry["max_ctc"] = max(c_entry["max_ctc"], float(drive.ctc_lpa))

            st = student_map.get(reg.student_id)
            if st:
                year_stats[st.graduation_year or drive.passing_year] += 1

    gaps = await _compute_skill_gaps_for_students(session, students, inst)

    return PlacementMonitoringOverview(
        eligible_students=len(eligible_set),
        applications=len(reg_rows),
        shortlisted=shortlisted,
        interviews_scheduled=interviews,
        offers_extended=offers,
        placements_secured=offers,
        conversion_rate=conversion,
        average_readiness=avg_readiness,
        average_compatibility=avg_compat,
        top_placement_skill_gaps=[
            {"skill": g["skill"], "frequency_flagged": g["affected_students"]} for g in gaps[:5]
        ],
        top_recruiting_skill_demand=[
            {"skill": sk, "openings_count": cnt}
            for sk, cnt in sorted(demand_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
        ],
        by_department=by_department,
        by_role=[
            {"role": r, "count": vals["count"], "max_ctc": f"{vals['max_ctc']} LPA"}
            for r, vals in sorted(role_stats.items(), key=lambda kv: (-kv[1]["count"], kv[0]))
        ],
        by_company=[
            {
                "company": comp,
                "drives": len(vals["drives"]),
                "offers": vals["offers"],
                "highest_ctc": f"{vals['max_ctc']} LPA",
            }
            for comp, vals in sorted(company_stats.items(), key=lambda kv: (-kv[1]["offers"], kv[0]))
        ],
        by_graduation_year=[
            {
                "year": yr,
                "placed_count": cnt,
                "target_count": len(eligible_set),
                "completion_pct": round(100.0 * cnt / max(len(eligible_set), 1), 1) if eligible_set else 0.0,
            }
            for yr, cnt in sorted(year_stats.items())
        ],
    )


async def get_faculty_engagement_analytics(
    session: AsyncSession,
    institution_id: UUID | None = None,
) -> FacultyEngagementOverview:
    _, faculty_list = await _scoped_faculty(session, institution_id)
    if not faculty_list:
        return FacultyEngagementOverview(
            total_participating_faculty=0,
            active_faculty_internships=0,
            active_industrial_training=0,
            active_fdps=0,
            research_collaborations=0,
            consultancy_projects=0,
            workshops_guest_lectures=0,
            total_research_grant_value=0.0,
            active_industry_partners_count=0,
            by_department=[],
            by_opportunity_type=[],
            by_industry_partner=[],
            by_status=[],
        )

    faculty_ids = [f.id for f in faculty_list]
    faculty_map = {f.id: f for f in faculty_list}

    apps = (
        await session.execute(
            select(FacultyApplication, FacultyOpportunity)
            .join(FacultyOpportunity, FacultyOpportunity.id == FacultyApplication.opportunity_id)
            .where(FacultyApplication.faculty_id.in_(faculty_ids))
        )
    ).all()
    workspaces = list(
        (
            await session.scalars(
                select(CollaborationWorkspace).where(CollaborationWorkspace.faculty_lead_id.in_(faculty_ids))
            )
        ).all()
    )
    event_regs = list(
        (
            await session.scalars(
                select(FacultyEventRegistration).where(FacultyEventRegistration.faculty_id.in_(faculty_ids))
            )
        ).all()
    )

    active_internships = sum(
        1 for fa, opp in apps if opp.opportunity_type == "faculty_internship" and fa.status in {"accepted", "active"}
    )
    active_training = sum(
        1 for fa, opp in apps if opp.opportunity_type == "industrial_training" and fa.status in {"accepted", "active"}
    )
    active_fdps = sum(1 for fa, opp in apps if opp.opportunity_type == "fdp" and fa.status in {"accepted", "active"})
    research_count = sum(1 for w in workspaces if w.collaboration_type == "research_collaboration")
    consultancy_count = sum(1 for w in workspaces if w.collaboration_type == "consultancy")
    workshops_count = len(event_regs)
    grant_total = round(
        sum(float(fa.budget_requested or 0.0) for fa, _ in apps if fa.status in {"accepted", "active", "completed"}),
        2,
    )
    partners_set = {opp.organization_name for _, opp in apps} | {w.organization_name for w in workspaces}

    dept_buckets: dict[str, dict[str, Any]] = {}
    for fac in faculty_list:
        dept_buckets.setdefault(fac.department, {"faculty_count": 0, "grants_value": 0.0, "fdps": 0})
        dept_buckets[fac.department]["faculty_count"] += 1
    for fa, opp in apps:
        fac_entry: Academician | None = faculty_map.get(fa.faculty_id)
        if fac_entry is not None:
            if fa.budget_requested and fa.status in {"accepted", "active", "completed"}:
                dept_buckets[fac_entry.department]["grants_value"] += float(fa.budget_requested)
            if opp.opportunity_type == "fdp" and fa.status in {"accepted", "active"}:
                dept_buckets[fac_entry.department]["fdps"] += 1

    opp_counts: dict[str, int] = defaultdict(int)
    partner_engagements: dict[str, dict[str, Any]] = {}
    status_counts: dict[str, int] = defaultdict(int)
    for fa, opp in apps:
        opp_counts[opp.opportunity_type] += 1
        status_counts[fa.status] += 1
        pe = partner_engagements.setdefault(opp.organization_name, {"engagements": 0, "focus": opp.domain})
        pe["engagements"] += 1

    return FacultyEngagementOverview(
        total_participating_faculty=len(faculty_list),
        active_faculty_internships=active_internships,
        active_industrial_training=active_training,
        active_fdps=active_fdps,
        research_collaborations=research_count,
        consultancy_projects=consultancy_count,
        workshops_guest_lectures=workshops_count,
        total_research_grant_value=grant_total,
        active_industry_partners_count=len(partners_set),
        by_department=[
            {"department": dept, **vals} for dept, vals in sorted(dept_buckets.items())
        ],
        by_opportunity_type=[
            {"type": t, "count": c, "partner_funded": c} for t, c in sorted(opp_counts.items())
        ],
        by_industry_partner=[
            {"partner": p, "engagements": v["engagements"], "focus": v["focus"]}
            for p, v in sorted(partner_engagements.items(), key=lambda kv: (-kv[1]["engagements"], kv[0]))
        ],
        by_status=[{"status": s, "count": c} for s, c in sorted(status_counts.items())],
    )


async def get_curriculum_recommendations(
    session: AsyncSession,
    institution_id: UUID | None = None,
) -> list[CurriculumRecommendationItem]:
    inst, students = await _scoped_students(session, institution_id)
    gaps = await _compute_skill_gaps_for_students(session, students, inst)
    if not gaps:
        return []

    plans_stmt = select(InstitutionInterventionPlan)
    if institution_id is not None:
        plans_stmt = plans_stmt.where(InstitutionInterventionPlan.institution_id == institution_id)
    plans = list((await session.scalars(plans_stmt)).all())
    courses = list(
        (await session.scalars(select(LearningCourse).where(LearningCourse.is_published.is_(True)))).all()
    )

    items: list[CurriculumRecommendationItem] = []
    for g in gaps:
        if float(g["gap_size"]) <= 0.0:
            continue
        sk_lower = str(g["skill"]).casefold()
        linked_plan = next(
            (p for p in plans if sk_lower in p.skill_cluster.casefold()),
            None,
        )
        matching_modules = [
            c.title for c in courses if any(sk_lower == str(s).casefold() for s in (c.skills or []))
        ][:3]
        items.append(
            CurriculumRecommendationItem(
                id=f"cur-{_normalize_name(str(g['skill'])).replace(' ', '-')}",
                skill_area=str(g["skill"]),
                industry_demand_index=float(g["industry_demand_index"]),
                student_supply_index=float(g["student_supply_index"]),
                gap_size=float(g["gap_size"]),
                gap_severity=str(g["gap_severity"]),
                departments_affected=list(g["affected_departments"]),
                recommended_modules=matching_modules,
                suggested_labs=[],
                bootcamp_tracks=[],
                linked_intervention_id=str(linked_plan.id) if linked_plan else None,
            )
        )
    return items


async def get_industry_partnerships(
    session: AsyncSession,
    institution_id: UUID | None = None,
) -> IndustryPartnershipOverview:
    _, students = await _scoped_students(session, institution_id)
    _, faculty = await _scoped_faculty(session, institution_id)
    student_ids = [s.id for s in students]
    faculty_ids = [f.id for f in faculty]

    partners_map: dict[str, dict[str, Any]] = {}

    if student_ids:
        intern_rows = (
            await session.execute(
                select(InternshipEngagement, Internship, Recruiter)
                .join(Internship, Internship.id == InternshipEngagement.internship_id)
                .join(Recruiter, Recruiter.id == Internship.recruiter_id)
                .where(InternshipEngagement.student_id.in_(student_ids))
            )
        ).all()
        for e, intern, rec in intern_rows:
            p = partners_map.setdefault(
                rec.company_name,
                {
                    "domain": "Internship & Talent Partner",
                    "types": set(),
                    "internships": set(),
                    "selected": 0,
                    "placements": 0,
                    "faculty_eng": 0,
                    "research": 0,
                },
            )
            p["types"].add("internship")
            p["internships"].add(intern.id)
            if e.status in {"selected", "active", "completed"}:
                p["selected"] += 1

        place_rows = (
            await session.execute(
                select(PlacementRegistration, PlacementDrive)
                .join(PlacementDrive, PlacementDrive.id == PlacementRegistration.placement_drive_id)
                .where(PlacementRegistration.student_id.in_(student_ids))
            )
        ).all()
        for reg, drive in place_rows:
            p = partners_map.setdefault(
                drive.company_name,
                {
                    "domain": drive.role_type,
                    "types": set(),
                    "internships": set(),
                    "selected": 0,
                    "placements": 0,
                    "faculty_eng": 0,
                    "research": 0,
                },
            )
            p["types"].add("placement")
            if reg.status in {"offered", "accepted"}:
                p["placements"] += 1

    if faculty_ids:
        fac_apps = (
            await session.execute(
                select(FacultyApplication, FacultyOpportunity)
                .join(FacultyOpportunity, FacultyOpportunity.id == FacultyApplication.opportunity_id)
                .where(FacultyApplication.faculty_id.in_(faculty_ids))
            )
        ).all()
        for _fa, opp in fac_apps:
            p = partners_map.setdefault(
                opp.organization_name,
                {
                    "domain": opp.domain,
                    "types": set(),
                    "internships": set(),
                    "selected": 0,
                    "placements": 0,
                    "faculty_eng": 0,
                    "research": 0,
                },
            )
            p["types"].add("research")
            p["faculty_eng"] += 1

        workspaces = list(
            (
                await session.scalars(
                    select(CollaborationWorkspace).where(CollaborationWorkspace.faculty_lead_id.in_(faculty_ids))
                )
            ).all()
        )
        for ws in workspaces:
            p = partners_map.setdefault(
                ws.organization_name,
                {
                    "domain": ws.collaboration_type,
                    "types": set(),
                    "internships": set(),
                    "selected": 0,
                    "placements": 0,
                    "faculty_eng": 0,
                    "research": 0,
                },
            )
            p["types"].add("research")
            p["research"] += 1

    partners = [
        IndustryPartnerSummary(
            partner_name=name,
            domain=vals["domain"],
            partner_types=sorted(vals["types"]),
            internships_posted=len(vals["internships"]),
            students_selected=vals["selected"],
            placements_offered=vals["placements"],
            learning_programs_count=0,
            faculty_engagements_count=vals["faculty_eng"],
            research_collaborations_count=vals["research"],
            status="Active Partner",
        )
        for name, vals in sorted(partners_map.items())
    ]

    return IndustryPartnershipOverview(
        total_partners=len(partners),
        internship_partners=sum(1 for p in partners if "internship" in p.partner_types),
        placement_partners=sum(1 for p in partners if "placement" in p.partner_types),
        training_partners=sum(1 for p in partners if "training" in p.partner_types),
        research_partners=sum(1 for p in partners if "research" in p.partner_types),
        mentorship_partners=sum(1 for p in partners if "mentorship" in p.partner_types),
        partners=partners,
    )


async def get_industry_partner_detail(
    session: AsyncSession,
    partner_name: str,
    institution_id: UUID | None = None,
) -> IndustryPartnerDetail:
    clean_name = partner_name.strip()
    norm_partner = _normalize_name(clean_name)
    _, students = await _scoped_students(session, institution_id)
    _, faculty = await _scoped_faculty(session, institution_id)
    student_ids = [s.id for s in students]
    faculty_ids = [f.id for f in faculty]
    faculty_map = {f.id: f for f in faculty}

    student_engagements: list[dict[str, Any]] = []
    faculty_engagements: list[dict[str, Any]] = []
    posted_opportunities: list[dict[str, Any]] = []
    placement_drives: list[dict[str, Any]] = []
    research_and_consultancy: list[dict[str, Any]] = []

    if student_ids:
        intern_rows = (
            await session.execute(
                select(InternshipEngagement, Internship)
                .join(Internship, Internship.id == InternshipEngagement.internship_id)
                .join(Recruiter, Recruiter.id == Internship.recruiter_id)
                .where(
                    InternshipEngagement.student_id.in_(student_ids),
                    func.lower(func.trim(Recruiter.company_name)) == norm_partner,
                )
            )
        ).all()
        by_internship: dict[UUID, dict[str, Any]] = {}
        for e, intern in intern_rows:
            entry = by_internship.setdefault(
                intern.id,
                {"title": intern.title, "enrolled": 0, "status": e.status},
            )
            entry["enrolled"] += 1
        for vals in by_internship.values():
            student_engagements.append(
                {"program": vals["title"], "students_enrolled": vals["enrolled"], "status": vals["status"]}
            )
            posted_opportunities.append({"title": vals["title"], "type": "internship"})

        place_rows = (
            await session.execute(
                select(PlacementRegistration, PlacementDrive)
                .join(PlacementDrive, PlacementDrive.id == PlacementRegistration.placement_drive_id)
                .where(
                    PlacementRegistration.student_id.in_(student_ids),
                    func.lower(func.trim(PlacementDrive.company_name)) == norm_partner,
                )
            )
        ).all()
        drives_agg: dict[UUID, dict[str, Any]] = {}
        for reg, drive in place_rows:
            d = drives_agg.setdefault(
                drive.id,
                {"drive_title": drive.title, "passing_year": drive.passing_year, "offers_made": 0, "status": drive.status},
            )
            if reg.status in {"offered", "accepted"}:
                d["offers_made"] += 1
        placement_drives.extend(drives_agg.values())

    if faculty_ids:
        fac_apps = (
            await session.execute(
                select(FacultyApplication, FacultyOpportunity)
                .join(FacultyOpportunity, FacultyOpportunity.id == FacultyApplication.opportunity_id)
                .where(
                    FacultyApplication.faculty_id.in_(faculty_ids),
                    func.lower(func.trim(FacultyOpportunity.organization_name)) == norm_partner,
                )
            )
        ).all()
        for fa, opp in fac_apps:
            fac = faculty_map.get(fa.faculty_id)
            faculty_engagements.append(
                {
                    "faculty": fac.full_name if fac else "Faculty",
                    "department": fac.department if fac else "",
                    "role": opp.title,
                    "status": fa.status,
                }
            )
        workspaces = list(
            (
                await session.scalars(
                    select(CollaborationWorkspace).where(
                        CollaborationWorkspace.faculty_lead_id.in_(faculty_ids),
                        func.lower(func.trim(CollaborationWorkspace.organization_name)) == norm_partner,
                    )
                )
            ).all()
        )
        for ws in workspaces:
            research_and_consultancy.append(
                {"title": ws.title, "type": ws.collaboration_type, "status": ws.status}
            )

    return IndustryPartnerDetail(
        partner_name=clean_name,
        domain="Industry Partner" if (student_engagements or faculty_engagements or placement_drives or research_and_consultancy) else "Unavailable",
        partner_overview=(
            f"Recorded academic and placement engagement metrics with {clean_name}."
            if (student_engagements or faculty_engagements or placement_drives or research_and_consultancy)
            else f"No persisted engagements recorded yet for {clean_name}."
        ),
        student_engagements=student_engagements,
        faculty_engagements=faculty_engagements,
        posted_opportunities=posted_opportunities,
        placement_drives=placement_drives,
        research_and_consultancy=research_and_consultancy,
        outcome_metrics={
            "student_engagements_count": len(student_engagements),
            "faculty_engagements_count": len(faculty_engagements),
            "placement_drives_count": len(placement_drives),
        },
    )


async def get_learning_effectiveness(
    session: AsyncSession,
    institution_id: UUID | None = None,
) -> LearningEffectivenessOverview:
    inst, students = await _scoped_students(session, institution_id)
    student_ids = [s.id for s in students]
    if not student_ids:
        return LearningEffectivenessOverview(
            total_enrolled=0,
            total_completed=0,
            overall_completion_rate=0.0,
            average_readiness_gain=0.0,
            courses=[],
        )

    rows = (
        await session.execute(
            select(CourseEnrollment, LearningCourse)
            .join(LearningCourse, LearningCourse.id == CourseEnrollment.course_id)
            .where(CourseEnrollment.student_id.in_(student_ids))
        )
    ).all()
    if not rows:
        return LearningEffectivenessOverview(
            total_enrolled=0,
            total_completed=0,
            overall_completion_rate=0.0,
            average_readiness_gain=0.0,
            courses=[],
        )

    student_map = {s.id: s for s in students}
    by_course: dict[UUID, dict[str, Any]] = {}
    for enr, course in rows:
        item = by_course.setdefault(
            course.id,
            {"course": course, "enrolled": set(), "completed": set(), "dept_students": defaultdict(set)},
        )
        item["enrolled"].add(enr.student_id)
        if enr.status == "completed":
            item["completed"].add(enr.student_id)
        st = student_map.get(enr.student_id)
        if st:
            item["dept_students"][_student_department(st, inst)].add(enr.student_id)

    course_metrics: list[CourseEffectivenessMetric] = []
    for c_id, vals in sorted(by_course.items(), key=lambda kv: (-len(kv[1]["enrolled"]), kv[1]["course"].title)):
        course = vals["course"]
        enr_cnt = len(vals["enrolled"])
        cmp_cnt = len(vals["completed"])
        course_metrics.append(
            CourseEffectivenessMetric(
                course_id=str(c_id),
                title=course.title,
                category=course.category,
                provider=course.provider,
                enrolled_count=enr_cnt,
                completed_count=cmp_cnt,
                completion_rate=round(100.0 * cmp_cnt / max(enr_cnt, 1), 1),
                targeted_skills=list(course.skills or []),
                baseline_readiness_avg=0.0,
                post_completion_readiness_avg=0.0,
                readiness_gain=0.0,
                placement_correlation_rate=0.0,
                department_participation=[
                    {"department": d, "students": len(sids)}
                    for d, sids in sorted(vals["dept_students"].items())
                ],
            )
        )

    total_enr = sum(c.enrolled_count for c in course_metrics)
    total_cmp = sum(c.completed_count for c in course_metrics)
    return LearningEffectivenessOverview(
        total_enrolled=total_enr,
        total_completed=total_cmp,
        overall_completion_rate=round(100.0 * total_cmp / max(total_enr, 1), 1) if total_enr else 0.0,
        average_readiness_gain=0.0,
        courses=course_metrics,
    )


async def get_at_risk_cohorts(
    session: AsyncSession,
    institution_id: UUID | None = None,
) -> AtRiskCohortSummary:
    inst, students = await _scoped_students(session, institution_id)
    student_ids = [s.id for s in students]
    if not student_ids:
        return AtRiskCohortSummary(total_at_risk_students=0, risk_groups=[])

    verified_rows = (
        await session.execute(
            select(StudentSkill.student_id, func.count(StudentSkill.id))
            .where(
                StudentSkill.student_id.in_(student_ids),
                StudentSkill.verification_tier == VerificationTier.verified,
            )
            .group_by(StudentSkill.student_id)
        )
    ).all()
    verified_counts = {sid: int(cnt) for sid, cnt in verified_rows}

    assessed_students = set(
        (
            await session.scalars(
                select(AssessmentAttempt.student_id)
                .where(AssessmentAttempt.student_id.in_(student_ids))
                .distinct()
            )
        ).all()
    )

    cur_year = datetime.now(UTC).year
    low_readiness: dict[tuple[str, int], int] = defaultdict(int)
    missing_assessments: dict[tuple[str, int], int] = defaultdict(int)
    at_risk_ids: set[UUID] = set()

    for student in students:
        dept = _student_department(student, inst)
        yr = student.graduation_year or cur_year
        ver_cnt = verified_counts.get(student.id, 0)
        if ver_cnt == 0:
            low_readiness[(dept, yr)] += 1
            at_risk_ids.add(student.id)
        if student.id not in assessed_students:
            missing_assessments[(dept, yr)] += 1
            at_risk_ids.add(student.id)

    risk_groups: list[AtRiskCohortGroup] = []
    for (dept, yr), cnt in sorted(low_readiness.items()):
        risk_groups.append(
            AtRiskCohortGroup(
                risk_category="Zero Verified Passport Skills",
                severity="Critical",
                affected_students_count=cnt,
                department=dept,
                graduation_year=yr,
                key_signals=["No verified technical skill evidence on record"],
                recommended_action="Collect evidence submissions and trigger verification extraction.",
            )
        )
    for (dept, yr), cnt in sorted(missing_assessments.items()):
        risk_groups.append(
            AtRiskCohortGroup(
                risk_category="No Skill Assessments Attempted",
                severity="Warning",
                affected_students_count=cnt,
                department=dept,
                graduation_year=yr,
                key_signals=["Zero completed assessment attempts"],
                recommended_action="Assign baseline skill assessments to unassessed students.",
            )
        )

    return AtRiskCohortSummary(
        total_at_risk_students=len(at_risk_ids),
        risk_groups=risk_groups,
    )


async def list_action_plans(
    session: AsyncSession,
    institution_id: UUID | None = None,
) -> list[ActionPlanResponse]:
    stmt = select(InstitutionActionPlan).order_by(InstitutionActionPlan.created_at.desc())
    if institution_id is not None:
        stmt = stmt.where(InstitutionActionPlan.institution_id == institution_id)
    plans = (await session.scalars(stmt)).all()

    return [
        ActionPlanResponse(
            id=a.id,
            institution_id=a.institution_id,
            title=a.title,
            action_type=a.action_type,
            related_department=a.related_department,
            source_insight=a.source_insight,
            priority=a.priority,
            owner=a.owner,
            target_date=a.target_date,
            status=a.status,
            linked_intervention_id=a.linked_intervention_id,
            outcome_notes=a.outcome_notes,
            created_at=a.created_at,
            updated_at=a.created_at,
        )
        for a in plans
    ]


async def create_action_plan(
    session: AsyncSession,
    payload: ActionPlanCreate,
    institution_id: UUID | None = None,
) -> ActionPlanResponse:
    plan = InstitutionActionPlan(
        institution_id=institution_id,
        title=payload.title,
        action_type=payload.action_type,
        related_department=payload.related_department,
        source_insight=payload.source_insight,
        priority=payload.priority,
        owner=payload.owner,
        target_date=payload.target_date,
        status=payload.status,
        linked_intervention_id=payload.linked_intervention_id,
        outcome_notes=payload.outcome_notes,
    )
    session.add(plan)
    await session.commit()
    await session.refresh(plan)

    return ActionPlanResponse(
        id=plan.id,
        institution_id=plan.institution_id,
        title=plan.title,
        action_type=plan.action_type,
        related_department=plan.related_department,
        source_insight=plan.source_insight,
        priority=plan.priority,
        owner=plan.owner,
        target_date=plan.target_date,
        status=plan.status,
        linked_intervention_id=plan.linked_intervention_id,
        outcome_notes=plan.outcome_notes,
        created_at=plan.created_at,
        updated_at=plan.created_at,
    )


async def update_action_plan(
    session: AsyncSession,
    plan_id: UUID,
    payload: ActionPlanUpdate,
    institution_id: UUID | None = None,
) -> ActionPlanResponse | None:
    plan = await session.get(InstitutionActionPlan, plan_id)
    if not plan or (institution_id is not None and plan.institution_id != institution_id):
        return None

    if payload.title is not None:
        plan.title = payload.title
    if payload.priority is not None:
        plan.priority = payload.priority
    if payload.owner is not None:
        plan.owner = payload.owner
    if payload.target_date is not None:
        plan.target_date = payload.target_date
    if payload.status is not None:
        plan.status = payload.status
    if payload.outcome_notes is not None:
        plan.outcome_notes = payload.outcome_notes

    await session.commit()
    await session.refresh(plan)

    return ActionPlanResponse(
        id=plan.id,
        institution_id=plan.institution_id,
        title=plan.title,
        action_type=plan.action_type,
        related_department=plan.related_department,
        source_insight=plan.source_insight,
        priority=plan.priority,
        owner=plan.owner,
        target_date=plan.target_date,
        status=plan.status,
        linked_intervention_id=plan.linked_intervention_id,
        outcome_notes=plan.outcome_notes,
        created_at=plan.created_at,
        updated_at=plan.created_at,
    )


async def delete_action_plan(
    session: AsyncSession,
    plan_id: UUID,
    institution_id: UUID | None = None,
) -> bool:
    plan = await session.get(InstitutionActionPlan, plan_id)
    if not plan or (institution_id is not None and plan.institution_id != institution_id):
        return False
    await session.delete(plan)
    await session.commit()
    return True


async def get_institution_alerts(
    session: AsyncSession,
    institution_id: UUID | None = None,
) -> InstitutionAlertsResponse:
    alerts: list[InstitutionAlertItem] = []
    at_risk = await get_at_risk_cohorts(session, institution_id)
    for idx, grp in enumerate(at_risk.risk_groups):
        if grp.affected_students_count > 0:
            alerts.append(
                InstitutionAlertItem(
                    id=f"alt-risk-{idx}",
                    alert_type="at_risk_cohort",
                    severity=grp.severity.lower(),
                    title=f"{grp.affected_students_count} student(s): {grp.risk_category}",
                    message=grp.recommended_action,
                    department=grp.department,
                    target_tab="cohorts",
                    action_label="Review At-Risk Cohort",
                )
            )
    recs = await get_intervention_recommendations(session, institution_id)
    for idx, rec in enumerate(recs):
        if rec.gap_severity in {"Critical", "High"}:
            alerts.append(
                InstitutionAlertItem(
                    id=f"alt-gap-{idx}",
                    alert_type="skill_gap",
                    severity=rec.gap_severity.lower(),
                    title=f"{rec.gap_severity} Skill Gap in {rec.skill}",
                    message=(
                        f"Student supply ({rec.student_supply_index}%) trails demand "
                        f"({rec.industry_demand_index}%) across {rec.affected_student_count} student(s)."
                    ),
                    department=", ".join(rec.affected_departments[:2]) if rec.affected_departments else None,
                    target_tab="interventions",
                    action_label="Plan Intervention",
                )
            )
    return InstitutionAlertsResponse(alerts=alerts)


async def get_collaboration_relationships(
    session: AsyncSession,
    institution_id: UUID | None = None,
) -> CollaborationRelationshipsResponse:
    _, faculty_list = await _scoped_faculty(session, institution_id)
    faculty_ids = [f.id for f in faculty_list]
    if not faculty_ids:
        return CollaborationRelationshipsResponse(total_collaborations=0, relationships=[])

    faculty_map = {f.id: f for f in faculty_list}
    workspaces = list(
        (
            await session.scalars(
                select(CollaborationWorkspace)
                .where(CollaborationWorkspace.faculty_lead_id.in_(faculty_ids))
                .order_by(CollaborationWorkspace.created_at.desc())
            )
        ).all()
    )
    relationships: list[CollaborationRelationshipItem] = []
    for ws in workspaces:
        fac = faculty_map.get(ws.faculty_lead_id)
        relationships.append(
            CollaborationRelationshipItem(
                id=str(ws.id),
                industry_partner=ws.organization_name,
                faculty_lead=fac.full_name if fac else "Faculty Lead",
                faculty_department=fac.department if fac else "General",
                student_team_or_cohort=f"{len(ws.participants or [])} Participant(s)",
                initiative_title=ws.title,
                initiative_type=ws.collaboration_type,
                status=ws.status,
                outcome_metric=ws.outcome_summary or f"{ws.progress_percentage}% complete",
            )
        )

    return CollaborationRelationshipsResponse(
        total_collaborations=len(relationships),
        relationships=relationships,
    )


async def generate_institution_report(
    session: AsyncSession,
    report_type: str,
    institution_id: UUID | None = None,
) -> InstitutionReportResponse:
    rtype = report_type.lower().strip()
    now = datetime.now(UTC)

    if rtype in {"skill_gap", "skill_gaps", "gaps"}:
        title = "Institutional Skill Gap & Industry Demand Audit Report"
        columns = [
            "Skill Area",
            "Category",
            "Industry Demand Index",
            "Student Supply Index",
            "Gap Severity",
            "Affected Students",
        ]
        recs = await get_intervention_recommendations(session, institution_id)
        rows = [
            {
                "Skill Area": r.skill,
                "Category": r.skill_cluster,
                "Industry Demand Index": f"{r.industry_demand_index}%",
                "Student Supply Index": f"{r.student_supply_index}%",
                "Gap Severity": r.gap_severity,
                "Affected Students": r.affected_student_count,
            }
            for r in recs
        ]
    elif rtype in {"department_readiness", "department", "departments"}:
        title = "Department-Wise Employability & Competency Report"
        columns = [
            "Department",
            "Total Enrolled",
            "Avg Verified Skills",
            "Placement Rate",
            "Internship Rate",
        ]
        overview = await get_institution_analytics(session, institution_id)
        rows = [
            {
                "Department": d.department,
                "Total Enrolled": d.total_students,
                "Avg Verified Skills": d.verified_skills_average,
                "Placement Rate": f"{d.placement_rate}%",
                "Internship Rate": f"{d.internship_rate}%",
            }
            for d in overview.department_metrics
        ]
    elif rtype in {"internship", "internships"}:
        title = "Institutional Internship & Apprenticeship Lifecycle Report"
        columns = ["Department", "Eligible Students", "Active Internships", "Completed", "Participation Rate"]
        monitoring = await get_internship_monitoring(session, institution_id)
        rows = [
            {
                "Department": item["department"],
                "Eligible Students": item["eligible"],
                "Active Internships": item["active"],
                "Completed": item["completed"],
                "Participation Rate": f"{item['rate']}%",
            }
            for item in monitoring.by_department
        ]
    elif rtype in {"placement", "placements"}:
        title = "Campus Placement Outcomes & Recruiter Compatibility Report"
        columns = ["Host Company", "Drives", "Offers Secured", "Highest CTC"]
        place_mon = await get_placement_monitoring(session, institution_id)
        rows = [
            {
                "Host Company": item["company"],
                "Drives": item["drives"],
                "Offers Secured": item["offers"],
                "Highest CTC": item["highest_ctc"],
            }
            for item in place_mon.by_company
        ]
    elif rtype in {"faculty_engagement", "faculty"}:
        title = "Faculty-Industry Immersion & Collaboration Report"
        columns = ["Department", "Faculty Count", "Grants Value", "FDPs"]
        fac_mon = await get_faculty_engagement_analytics(session, institution_id)
        rows = [
            {
                "Department": item["department"],
                "Faculty Count": item["faculty_count"],
                "Grants Value": item["grants_value"],
                "FDPs": item["fdps"],
            }
            for item in fac_mon.by_department
        ]
    elif rtype in {"learning_adoption", "learning"}:
        title = "Learning Hub & Certification Effectiveness Report"
        columns = ["Course Title", "Category", "Provider", "Enrolled", "Completed", "Completion Rate"]
        learn_mon = await get_learning_effectiveness(session, institution_id)
        rows = [
            {
                "Course Title": c.title,
                "Category": c.category,
                "Provider": c.provider,
                "Enrolled": c.enrolled_count,
                "Completed": c.completed_count,
                "Completion Rate": f"{c.completion_rate}%",
            }
            for c in learn_mon.courses
        ]
    elif rtype in {"industry_partnerships", "partnerships", "partners"}:
        title = "Corporate & Industrial Partnership Network Report"
        columns = [
            "Partner Name",
            "Domain",
            "Partnership Types",
            "Internships Posted",
            "Students Selected",
            "Offers Secured",
            "Faculty Engagements",
            "Status",
        ]
        part_mon = await get_industry_partnerships(session, institution_id)
        rows = [
            {
                "Partner Name": p.partner_name,
                "Domain": p.domain,
                "Partnership Types": ", ".join(p.partner_types),
                "Internships Posted": p.internships_posted,
                "Students Selected": p.students_selected,
                "Offers Secured": p.placements_offered,
                "Faculty Engagements": p.faculty_engagements_count,
                "Status": p.status,
            }
            for p in part_mon.partners
        ]
    else:
        title = "Industry Skill Demand & Curriculum Alignment Report"
        columns = ["Skill Area", "Market Demand Index", "Institutional Supply", "Gap Size", "Severity"]
        cur_items = await get_curriculum_recommendations(session, institution_id)
        rows = [
            {
                "Skill Area": c.skill_area,
                "Market Demand Index": f"{c.industry_demand_index}%",
                "Institutional Supply": f"{c.student_supply_index}%",
                "Gap Size": f"{c.gap_size}%",
                "Severity": c.gap_severity,
            }
            for c in cur_items
        ]

    return InstitutionReportResponse(
        report_type=rtype,
        report_title=title,
        generated_at=now,
        columns=columns,
        rows=rows,
        csv_export_url=None,
    )


async def get_institution_faculty_video_contributions(
    session: AsyncSession,
    institution_id: UUID | None = None,
    institution_name: str | None = None,
) -> InstitutionFacultyVideosResponse:
    """Retrieve and rank faculty video lectures strictly scoped to one institution."""
    resolved_inst_name = "All Institutions"
    scoped_faculty_ids: set[UUID] | None = None
    norm_name = ""

    if institution_id is not None:
        inst, fac_list = await _scoped_faculty(session, institution_id)
        if inst is not None:
            resolved_inst_name = inst.institution_name
            norm_name = _normalize_name(inst.institution_name)
        scoped_faculty_ids = {f.id for f in fac_list}
    elif institution_name and institution_name.strip():
        resolved_inst_name = institution_name.strip()
        norm_name = _normalize_name(resolved_inst_name)

    stmt = select(FacultyVideo).where(FacultyVideo.is_published.is_(True))
    if institution_id is not None:
        filters: list[ColumnElement[bool]] = []
        if scoped_faculty_ids:
            filters.append(FacultyVideo.faculty_id.in_(scoped_faculty_ids))
        if norm_name:
            filters.append(func.lower(func.trim(FacultyVideo.faculty_institution)) == norm_name)
        if filters:
            stmt = stmt.where(or_(*filters))
        else:
            return InstitutionFacultyVideosResponse(
                institution_name=resolved_inst_name,
                total_videos=0,
                total_faculty_contributors=0,
                total_video_views=0,
                avg_views_per_faculty=0.0,
                top_faculty_contributor=None,
                faculty_contributions=[],
                all_videos=[],
            )
    elif norm_name:
        stmt = stmt.where(func.lower(func.trim(FacultyVideo.faculty_institution)) == norm_name)

    active_videos = list(
        (await session.scalars(stmt.order_by(FacultyVideo.created_at.desc()))).all()
    )

    faculty_groups: dict[str, list[FacultyVideo]] = defaultdict(list)
    for v in active_videos:
        key = v.faculty_name.strip() if v.faculty_name else "Faculty Member"
        faculty_groups[key].append(v)

    faculty_contributions: list[FacultyMemberContributionSummary] = []
    for f_name, f_videos in faculty_groups.items():
        total_vids = len(f_videos)
        total_views = sum(v.views_count for v in f_videos)
        avg_views = round(total_views / total_vids, 1) if total_vids > 0 else 0.0

        all_skills: set[str] = {
            s.strip() for v in f_videos for s in (v.skills_covered or []) if s and s.strip()
        }
        skills_taught = sorted(all_skills)
        value_score = round((total_views * 1.0) + (total_vids * 50.0) + (len(skills_taught) * 15.0), 1)

        first_v = f_videos[0]
        dept = first_v.department or "General"
        desig = first_v.faculty_designation or "Faculty Member"
        inst_affiliation = first_v.faculty_institution or resolved_inst_name
        latest_date = max((v.created_at for v in f_videos if v.created_at), default=None)

        converted_videos = [
            FacultyVideoResponse(
                id=v.id,
                faculty_id=v.faculty_id,
                faculty_name=v.faculty_name,
                faculty_institution=v.faculty_institution,
                faculty_designation=v.faculty_designation,
                title=v.title,
                description=v.description,
                video_url=v.video_url,
                thumbnail_url=v.thumbnail_url,
                duration_minutes=v.duration_minutes,
                subject=v.subject,
                department=v.department,
                skills_covered=v.skills_covered or [],
                notes_markdown=v.notes_markdown,
                views_count=v.views_count,
                is_published=v.is_published,
                created_at=v.created_at,
            )
            for v in f_videos
        ]

        faculty_contributions.append(
            FacultyMemberContributionSummary(
                faculty_id=first_v.faculty_id,
                faculty_name=f_name,
                faculty_institution=inst_affiliation,
                faculty_designation=desig,
                department=dept,
                total_videos=total_vids,
                total_views=total_views,
                avg_views_per_video=avg_views,
                skills_taught=skills_taught,
                value_score=value_score,
                value_rank=0,
                value_tier="",
                latest_upload_at=latest_date,
                videos=converted_videos,
            )
        )

    faculty_contributions.sort(key=lambda f: (f.value_score, f.total_views, f.total_videos), reverse=True)
    for idx, f_contrib in enumerate(faculty_contributions, start=1):
        f_contrib.value_rank = idx
        if idx == 1:
            f_contrib.value_tier = "Top Value Faculty Leader ⭐"
        elif idx == 2:
            f_contrib.value_tier = "Distinguished Academic Contributor 🎖️"
        elif idx == 3:
            f_contrib.value_tier = "High Impact Educator 🚀"
        else:
            f_contrib.value_tier = "Active Knowledge Creator 💡"

    total_views_sum = sum(v.views_count for v in active_videos)
    total_faculty_count = len(faculty_contributions)
    avg_views_per_fac = round(total_views_sum / total_faculty_count, 1) if total_faculty_count > 0 else 0.0

    all_converted_videos = [
        FacultyVideoResponse(
            id=v.id,
            faculty_id=v.faculty_id,
            faculty_name=v.faculty_name,
            faculty_institution=v.faculty_institution,
            faculty_designation=v.faculty_designation,
            title=v.title,
            description=v.description,
            video_url=v.video_url,
            thumbnail_url=v.thumbnail_url,
            duration_minutes=v.duration_minutes,
            subject=v.subject,
            department=v.department,
            skills_covered=v.skills_covered or [],
            notes_markdown=v.notes_markdown,
            views_count=v.views_count,
            is_published=v.is_published,
            created_at=v.created_at,
        )
        for v in active_videos
    ]

    return InstitutionFacultyVideosResponse(
        institution_name=resolved_inst_name,
        total_videos=len(active_videos),
        total_faculty_contributors=total_faculty_count,
        total_video_views=total_views_sum,
        avg_views_per_faculty=avg_views_per_fac,
        top_faculty_contributor=faculty_contributions[0].faculty_name if faculty_contributions else None,
        faculty_contributions=faculty_contributions,
        all_videos=all_converted_videos,
    )
