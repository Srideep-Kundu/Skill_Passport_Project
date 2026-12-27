"""API Router for Academician & Faculty Ecosystem (Passport, Applications, Workspaces, Events, Advising)."""
import os
from datetime import datetime
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session
from app.core.security import current_principal, require_role
from app.models import Academician, Recruiter
from app.schemas.contracts import (
    CollaborationWorkspaceResponse,
    FacultyAdvisedProjectResponse,
    FacultyApplicationRequest,
    FacultyApplicationResponse,
    FacultyApplicationStatusUpdateRequest,
    FacultyApplicationUpdateRequest,
    FacultyCollaborationHistoryItem,
    FacultyEventRegistrationCreate,
    FacultyEventRegistrationResponse,
    FacultyJobApplicationCreate,
    FacultyJobApplicationListResponse,
    FacultyJobApplicationResponse,
    FacultyNotificationResponse,
    FacultyOpportunityResponse,
    FacultyPassportResponse,
    FacultyPassportUpdateRequest,
    FacultyProjectFeedbackRequest,
    FacultyVideoCreate,
    FacultyVideoResponse,
    InstitutionFacultyJobListResponse,
    TrainingOutcomeCreateRequest,
    TrainingProgramCreateRequest,
    TrainingProgramListResponse,
    TrainingProgramResponse,
    TrainingProgramUpdateRequest,
    TrainingRecommendationResponse,
    WorkspaceDeliverableSubmit,
    WorkspaceDiscussionPostCreate,
    WorkspaceFeedbackSubmit,
    WorkspaceMilestoneUpdate,
    WorkspaceTaskCreate,
    WorkspaceTaskUpdate,
)
from app.services import academician_service, training_planner_service
from app.services import faculty_recruitment_service as recruit_svc
from app.services.private_upload_service import (
    EmptyUploadError,
    InsufficientStorageError,
    UploadTooLargeError,
)
from app.services.private_video_validation import (
    UnsupportedVideoFormatError,
    VideoValidationUnavailableError,
)
from app.services.private_video_validator_client import (
    UnixSocketValidatorTransport,
    VideoValidatorTransport,
)

router = APIRouter(prefix="/academician", tags=["academician"])


def get_faculty_video_validator() -> VideoValidatorTransport | None:
    """Resolve the configured private validator transport."""

    socket_path = os.environ.get(
        "SKILL_PASSPORT_VIDEO_VALIDATOR_SOCKET"
    )

    if not socket_path:
        return None

    path = Path(socket_path)

    if not path.is_absolute():
        return None

    return UnixSocketValidatorTransport(
        socket_path=path,
    )



# ============================================================================
# 1. Faculty Passport Endpoints
# ============================================================================

@router.get("/passport/me", response_model=FacultyPassportResponse)
async def get_my_passport(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyPassportResponse:
    try:
        return await academician_service.get_faculty_passport(session, faculty.id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.put("/passport/me", response_model=FacultyPassportResponse)
async def update_my_passport(
    payload: FacultyPassportUpdateRequest,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyPassportResponse:
    try:
        return await academician_service.update_faculty_passport(session, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.get("/passport/{faculty_id}", response_model=FacultyPassportResponse)
async def get_faculty_public_passport(
    faculty_id: UUID,
    principal: Annotated[Academician | Recruiter, Depends(current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyPassportResponse:
    try:
        return await academician_service.get_faculty_passport(session, faculty_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


# ============================================================================
# 2. Opportunity Discovery & Details
# ============================================================================

@router.get("/hub/opportunities", response_model=list[FacultyOpportunityResponse])
async def get_collaboration_funding_hub(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
    search: str | None = Query(default=None, max_length=120),
    discovery_type: str | None = Query(default=None, max_length=32),
    domain: str | None = Query(default=None, max_length=120),
    deadline_from: datetime | None = None,
    deadline_to: datetime | None = None,
    minimum_funding: float | None = Query(default=None, ge=0),
    maximum_funding: float | None = Query(default=None, ge=0),
    expertise: str | None = Query(default=None, max_length=120),
    collaboration_type: str | None = Query(default=None, max_length=64),
    saved_only: bool = False,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[FacultyOpportunityResponse]:
    if minimum_funding is not None and maximum_funding is not None and minimum_funding > maximum_funding:
        raise HTTPException(422, "minimum_funding cannot exceed maximum_funding")
    if deadline_from and deadline_to and deadline_from > deadline_to:
        raise HTTPException(422, "deadline_from cannot be after deadline_to")
    return await academician_service.list_faculty_hub_opportunities(
        session,
        faculty.id,
        search=search,
        discovery_type=discovery_type,
        domain=domain,
        deadline_from=deadline_from,
        deadline_to=deadline_to,
        minimum_funding=minimum_funding,
        maximum_funding=maximum_funding,
        expertise=expertise,
        collaboration_type=collaboration_type,
        saved_only=saved_only,
        offset=offset,
        limit=limit,
    )


@router.get("/hub/opportunities/{opportunity_id}", response_model=FacultyOpportunityResponse)
async def get_collaboration_funding_hub_detail(
    opportunity_id: UUID,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyOpportunityResponse:
    try:
        return await academician_service.get_faculty_hub_opportunity(session, faculty.id, opportunity_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.put("/hub/opportunities/{opportunity_id}/saved", response_model=FacultyOpportunityResponse)
async def save_collaboration_funding_hub_item(
    opportunity_id: UUID,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyOpportunityResponse:
    try:
        return await academician_service.save_faculty_hub_opportunity(session, faculty.id, opportunity_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.delete("/hub/opportunities/{opportunity_id}/saved", status_code=status.HTTP_204_NO_CONTENT)
async def unsave_collaboration_funding_hub_item(
    opportunity_id: UUID,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    await academician_service.unsave_faculty_hub_opportunity(session, faculty.id, opportunity_id)

@router.get("/opportunities", response_model=list[FacultyOpportunityResponse])
async def get_opportunities(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
    opportunity_type: str | None = Query(default=None),
) -> list[FacultyOpportunityResponse]:
    return await academician_service.list_faculty_opportunities(session, faculty.id, opportunity_type)


@router.get("/opportunities/{opportunity_id}", response_model=FacultyOpportunityResponse)
async def get_opportunity_detail(
    opportunity_id: UUID,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyOpportunityResponse:
    try:
        return await academician_service.get_faculty_opportunity_detail(session, opportunity_id, faculty.id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


# ============================================================================
# 3. Application & Proposal Submission Lifecycle
# ============================================================================

@router.get("/applications/me", response_model=list[FacultyApplicationResponse])
async def get_my_applications(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
    status_filter: str | None = Query(default=None, alias="status"),
) -> list[FacultyApplicationResponse]:
    return await academician_service.list_faculty_applications(session, faculty.id, status_filter)


@router.post("/applications", response_model=FacultyApplicationResponse)
async def create_or_save_application(
    payload: FacultyApplicationRequest,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyApplicationResponse:
    try:
        return await academician_service.create_or_save_faculty_application(session, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.post("/apply", response_model=FacultyApplicationResponse)
async def apply_opportunity_legacy(
    payload: FacultyApplicationRequest,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyApplicationResponse:
    """Legacy compatibility endpoint."""
    try:
        return await academician_service.create_or_save_faculty_application(session, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.get("/applications/{application_id}", response_model=FacultyApplicationResponse)
async def get_application_detail(
    application_id: UUID,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyApplicationResponse:
    try:
        return await academician_service.get_faculty_application(session, application_id, faculty.id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.put("/applications/{application_id}", response_model=FacultyApplicationResponse)
async def update_application(
    application_id: UUID,
    payload: FacultyApplicationUpdateRequest,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyApplicationResponse:
    try:
        return await academician_service.update_faculty_application(session, application_id, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.post("/applications/{application_id}/submit", response_model=FacultyApplicationResponse)
async def submit_application(
    application_id: UUID,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyApplicationResponse:
    try:
        return await academician_service.submit_faculty_application(session, application_id, faculty.id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.post("/applications/{application_id}/withdraw", response_model=FacultyApplicationResponse)
async def withdraw_application(
    application_id: UUID,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyApplicationResponse:
    try:
        return await academician_service.withdraw_faculty_application(session, application_id, faculty.id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


# ============================================================================
# 4. Collaboration Workspaces (Phase 2)
# ============================================================================

@router.get("/workspaces", response_model=list[CollaborationWorkspaceResponse])
async def get_workspaces(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[CollaborationWorkspaceResponse]:
    return await academician_service.list_faculty_workspaces(session, faculty.id)


@router.get("/workspaces/{workspace_id}", response_model=CollaborationWorkspaceResponse)
async def get_workspace(
    workspace_id: UUID,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CollaborationWorkspaceResponse:
    try:
        return await academician_service.get_faculty_workspace(session, workspace_id, faculty.id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.put("/workspaces/{workspace_id}/milestones", response_model=CollaborationWorkspaceResponse)
async def update_workspace_milestones(
    workspace_id: UUID,
    payload: WorkspaceMilestoneUpdate,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CollaborationWorkspaceResponse:
    try:
        return await academician_service.update_workspace_milestone(session, workspace_id, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.post("/workspaces/{workspace_id}/tasks", response_model=CollaborationWorkspaceResponse)
async def create_workspace_task(
    workspace_id: UUID,
    payload: WorkspaceTaskCreate,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CollaborationWorkspaceResponse:
    try:
        return await academician_service.add_workspace_task(session, workspace_id, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.put("/workspaces/{workspace_id}/tasks", response_model=CollaborationWorkspaceResponse)
async def update_workspace_task(
    workspace_id: UUID,
    payload: WorkspaceTaskUpdate,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CollaborationWorkspaceResponse:
    try:
        return await academician_service.update_workspace_task_status(session, workspace_id, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.post("/workspaces/{workspace_id}/discussions", response_model=CollaborationWorkspaceResponse)
async def create_workspace_discussion(
    workspace_id: UUID,
    payload: WorkspaceDiscussionPostCreate,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CollaborationWorkspaceResponse:
    try:
        return await academician_service.add_workspace_discussion(session, workspace_id, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.post("/workspaces/{workspace_id}/deliverables", response_model=CollaborationWorkspaceResponse)
async def submit_deliverable(
    workspace_id: UUID,
    payload: WorkspaceDeliverableSubmit,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CollaborationWorkspaceResponse:
    try:
        return await academician_service.submit_workspace_deliverable(session, workspace_id, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.post("/workspaces/{workspace_id}/feedback", response_model=CollaborationWorkspaceResponse)
async def submit_feedback(
    workspace_id: UUID,
    payload: WorkspaceFeedbackSubmit,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CollaborationWorkspaceResponse:
    try:
        return await academician_service.submit_workspace_feedback(session, workspace_id, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.post("/workspaces/{workspace_id}/complete", response_model=CollaborationWorkspaceResponse)
async def complete_workspace_action(
    workspace_id: UUID,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
    outcome_summary: str | None = Query(default=None),
) -> CollaborationWorkspaceResponse:
    try:
        return await academician_service.complete_workspace(session, workspace_id, faculty.id, outcome_summary)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


# ============================================================================
# 5. Events & Workshops (Phase 2)
# ============================================================================

@router.post("/events/register", response_model=FacultyEventRegistrationResponse)
async def register_event(
    payload: FacultyEventRegistrationCreate,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyEventRegistrationResponse:
    try:
        return await academician_service.register_faculty_event(session, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.get("/events/me", response_model=list[FacultyEventRegistrationResponse])
async def get_my_events(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[FacultyEventRegistrationResponse]:
    return await academician_service.list_faculty_events(session, faculty.id)


# ============================================================================
# 6. Notifications & History
# ============================================================================

@router.get("/notifications", response_model=list[FacultyNotificationResponse])
async def get_notifications(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[FacultyNotificationResponse]:
    return await academician_service.list_faculty_notifications(session, faculty.id)


@router.put("/notifications/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_notif_read(
    notification_id: UUID,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    await academician_service.mark_notification_read(session, notification_id, faculty.id)


@router.get("/history/me", response_model=list[FacultyCollaborationHistoryItem])
async def get_my_history(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[FacultyCollaborationHistoryItem]:
    return await academician_service.get_faculty_collaboration_history(session, faculty.id)


# ============================================================================
# 7. Live Project Advising
# ============================================================================

@router.get("/live-projects/advising", response_model=list[FacultyAdvisedProjectResponse])
async def get_advised_projects(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[FacultyAdvisedProjectResponse]:
    return await academician_service.list_advised_projects(session, faculty.id)


@router.post("/live-projects/feedback", status_code=status.HTTP_200_OK)
async def submit_advising_feedback(
    payload: FacultyProjectFeedbackRequest,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    try:
        await academician_service.submit_project_advising_feedback(session, faculty.id, payload)
        return {"status": "success", "message": "Advising feedback recorded"}
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


# ============================================================================
# 8. Recruiter / Industry Review Flow
# ============================================================================

@router.get("/recruiter/applications", response_model=list[FacultyApplicationResponse])
async def get_recruiter_faculty_applications(
    recruiter: Annotated[Recruiter, Depends(require_role("recruiter"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[FacultyApplicationResponse]:
    return await academician_service.list_recruiter_faculty_applications(session, recruiter.id)


@router.put("/recruiter/applications/{application_id}/status", response_model=FacultyApplicationResponse)
async def update_faculty_application_status(
    application_id: UUID,
    payload: FacultyApplicationStatusUpdateRequest,
    recruiter: Annotated[Recruiter, Depends(require_role("recruiter"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyApplicationResponse:
    try:
        return await academician_service.update_faculty_application_status_recruiter(
            session, application_id, payload, recruiter.id
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


# ============================================================================
# 9. Faculty Video Lectures (Upload / Manage)
# ============================================================================

@router.post("/videos", response_model=FacultyVideoResponse, status_code=status.HTTP_201_CREATED)
async def publish_faculty_video(
    payload: FacultyVideoCreate,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyVideoResponse:
    try:
        return await academician_service.create_faculty_video(session, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.get("/videos", response_model=list[FacultyVideoResponse])
async def get_own_faculty_videos(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[FacultyVideoResponse]:
    return await academician_service.list_faculty_own_videos(session, faculty.id)


@router.post("/videos/upload", response_model=FacultyVideoResponse, status_code=status.HTTP_201_CREATED)
async def upload_faculty_video(
    file: Annotated[UploadFile, File()],
    title: Annotated[str, Form()],
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
    validator_transport: Annotated[
        VideoValidatorTransport | None,
        Depends(get_faculty_video_validator),
    ],
    description: Annotated[str, Form()] = "",
    subject: Annotated[str, Form()] = "General",
    department: Annotated[str, Form()] = "",
    duration_minutes: Annotated[int, Form()] = 30,
    skills_covered: Annotated[str, Form()] = "",
    notes_markdown: Annotated[str | None, Form()] = None,
) -> FacultyVideoResponse:
    if not file.filename:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No file provided")

    settings = get_settings()
    max_upload_bytes = settings.faculty_video_max_upload_bytes
    min_free_bytes = settings.faculty_video_min_free_disk_bytes

    skills_list = [s.strip() for s in skills_covered.split(",") if s.strip()] if skills_covered else []

    try:
        return await academician_service.upload_faculty_video_file(
            session=session,
            faculty_id=faculty.id,
            source=file.file,
            max_upload_bytes=max_upload_bytes,
            min_free_bytes=min_free_bytes,
            validator_transport=validator_transport,
            original_filename=file.filename,
            title=title,
            description=description,
            subject=subject,
            department=department or None,
            duration_minutes=duration_minutes,
            skills_covered=skills_list,
            notes_markdown=notes_markdown,
        )
    except UnsupportedVideoFormatError as exc:
        raise HTTPException(
            status_code=415,
            detail="Unsupported video format.",
        ) from exc
    except VideoValidationUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail="Video validation service unavailable.",
        ) from exc
    except EmptyUploadError as exc:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "File is empty",
        ) from exc
    except InsufficientStorageError as exc:
        raise HTTPException(
            status_code=507,
            detail="Insufficient storage capacity.",
        ) from exc
    except UploadTooLargeError as exc:
        raise HTTPException(
            status_code=413,
            detail="Faculty video exceeds the maximum allowed upload size.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.delete("/videos/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_faculty_video(
    video_id: UUID,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    try:
        await academician_service.delete_faculty_video(session, faculty.id, video_id)
    except PermissionError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


# Training & Workshop Planner
@router.get("/training-recommendations", response_model=list[TrainingRecommendationResponse])
async def get_training_recommendations(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[TrainingRecommendationResponse]:
    return await training_planner_service.recommendations(session, faculty.id)


@router.get("/trainings", response_model=TrainingProgramListResponse)
async def get_training_programs(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
    status_filter: str | None = Query(default=None, alias="status", max_length=32),
) -> TrainingProgramListResponse:
    return await training_planner_service.list_all(session, faculty.id, status_filter)


@router.post("/trainings", response_model=TrainingProgramResponse, status_code=status.HTTP_201_CREATED)
async def create_training_program(
    payload: TrainingProgramCreateRequest,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TrainingProgramResponse:
    try:
        return await training_planner_service.create(session, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


@router.get("/trainings/{training_id}", response_model=TrainingProgramResponse)
async def get_training_program(
    training_id: UUID,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TrainingProgramResponse:
    try:
        return await training_planner_service.get(session, faculty.id, training_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.patch("/trainings/{training_id}", response_model=TrainingProgramResponse)
async def update_training_program(
    training_id: UUID,
    payload: TrainingProgramUpdateRequest,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TrainingProgramResponse:
    try:
        return await training_planner_service.update(session, faculty.id, training_id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.post("/trainings/{training_id}/record-outcomes", response_model=TrainingProgramResponse)
async def record_training_outcomes(
    training_id: UUID,
    payload: TrainingOutcomeCreateRequest,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TrainingProgramResponse:
    try:
        return await training_planner_service.record_outcomes(session, faculty.id, training_id, payload)
    except ValueError as exc:
        code = status.HTTP_404_NOT_FOUND if "not found" in str(exc) else status.HTTP_422_UNPROCESSABLE_ENTITY
        raise HTTPException(code, str(exc)) from exc


# ============================================================================
# 8. Faculty Job Openings & Interview Applications
# ============================================================================

@router.get("/faculty-jobs", response_model=InstitutionFacultyJobListResponse)
async def list_faculty_vacancies(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
    department: str | None = Query(None),
    designation: str | None = Query(None),
    institution_name: str | None = Query(None),
    search: str | None = Query(None),
) -> InstitutionFacultyJobListResponse:
    """Browse open university faculty positions across institutions with application status."""
    return await recruit_svc.list_open_faculty_jobs(
        session=session,
        department=department,
        designation=designation,
        institution_name=institution_name,
        search=search,
        faculty_id=faculty.id,
    )


@router.post("/faculty-jobs/apply", response_model=FacultyJobApplicationResponse, status_code=status.HTTP_201_CREATED)
async def apply_for_faculty_position(
    payload: FacultyJobApplicationCreate,
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyJobApplicationResponse:
    """Apply for an open university faculty position with Statement of Purpose and credentials."""
    try:
        return await recruit_svc.apply_for_faculty_job(session, faculty.id, payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.get("/faculty-jobs/my-applications", response_model=FacultyJobApplicationListResponse)
async def get_my_faculty_applications(
    faculty: Annotated[Academician, Depends(require_role("academician"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FacultyJobApplicationListResponse:
    """View all positions applied to by this faculty member, along with scheduled interviews and decisions."""
    return await recruit_svc.list_faculty_own_applications(session, faculty.id)
