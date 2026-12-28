import { apiUrl, request } from "./client";
import type {
  AcademicianRegistration,
  Application,
  ApplicationForm,
  ApplicationStatusEvent,
  ApplicationSubmissionAttempt,
  Assessment,
  AssessmentAttempt,
  AuthenticatedUser,
  AuthSession,
  AccountPreferences,
  AutomationPolicy,
  AutomationQueueItem,
  CandidateMatch,
  CandidateProfile,
  CareerGoals,
  CareerGuidanceOverview,
  CourseEnrollment,
  AadhaarOtpGenerateResponse,
  DigiLockerAuthParams,
  DigiLockerDocument,
  DigiLockerImportResult,
  DigiLockerStatus,
  EvidenceDetail,
  EvidenceSubmission,
  EvidenceSummary,
  EvidenceUpdate,
  CollaborationWorkspace,
  ExternalJob,
  ExternalJobMatch,
  ExternalJobSyncAllResponse,
  FacultyAdvisedProject,
  FacultyApplication,
  FacultyApplicationCreate,
  FacultyCollaborationHistoryItem,
  FacultyEventRegistration,
  FacultyNotification,
  FacultyOpportunity,
  FacultyHubFilters,
  FacultyPassport,
  FacultyPassportUpdate,
  FacultyVideo,
  FacultyVideoCreateInput,
  FacultyVideoListResponse,
  ForgotPasswordRequest,
  ForgotPasswordResponse,
  GitHubAuthExchangeRequest,
  GitHubIdentity,
  GitHubOAuthURLResponse,
  GoogleAuthRequest,
  InnovationChallenge,
  InstitutionAnalyticsOverview,
  InstitutionRegistration,
  Internship,
  InternshipCreate,
  InternshipEngagement,
  InternshipUpdate,
  JobDiscovery,
  JobDiscoveryRun,
  LearningCourse,
  LinkedInImport,
  LoginRequest,
  MatchExplanation,
  MentorFeedbackRequest,
  MentorshipSession,
  PaginatedResponse,
  Passport,
  PlacementCandidateRanking,
  PlacementDrive,
  ProjectApplication,
  ProjectAssessmentSummary,
  ProviderStatusItem,
  RecruiterAnalyticsOverview,
  RecruiterEvidenceConsent,
  RecruiterRegistration,
  ResetPasswordRequest,
  ResetPasswordResponse,
  ResumeDocument,
  StudentAchievement,
  StudentAchievementCreate,
  StudentProfileUpdate,
  UserDocument,
  UserDocumentCreate,
  Skill,
  SkillGapAnalysis,
  StudentMatch,
  StudentRegistration,
  TeamSuggestion,
  TeamSuggestionRequest,
  TrainingProgram,
  TrainingProgramCreateInput,
  TrainingProgramUpdateInput,
  TrainingRecommendation,
  RecordOutcomesInput,
  VerificationResult,
  VerifyResetTokenRequest,
  VerifyResetTokenResponse,
  CopilotResponse,
  ProfessionalProfile,
  ActionPlanPayload,
  AtRiskCohortSummary,
  CohortAnalyticsResponse,
  CollaborationRelationshipsResponse,
  CurriculumRecommendationItem,
  DepartmentDetailAnalytics,
  FacultyEngagementOverview,
  IndustryPartnerDetail,
  IndustryPartnershipOverview,
  InstitutionActionPlan,
  InstitutionAlertsResponse,
  InstitutionFacultyVideosResponse,
  InstitutionReportResponse,
  InternshipMonitoringOverview,
  InterventionPlan,
  InterventionPlanPayload,
  ProctoringSession,
  ProctoringViolationEvent,
  KeystrokeDynamicsMetrics,
  ProctoringReport,
  InterventionRecommendation,
  LearningEffectivenessOverview,
  PlacementMonitoringOverview,
  CandidateOption,
  ProjectAssessment,
  ProjectAssessmentCreatePayload,
  ProjectAssessmentList,
  ProjectAssessmentQuestion,
  ProjectAssessmentShortlistPayload,
  ProjectAssessmentSubmitPayload,
  InstitutionFacultyJob,
  InstitutionFacultyJobListResponse,
  InstitutionFacultyJobCreatePayload,
  FacultyJobApplication,
  FacultyJobApplicationListResponse,
  FacultyJobApplicationCreatePayload,
  InterviewSchedulePayload,
  InterviewDecisionPayload,
  SocialBlockedUser,
  SocialCareerMilestoneSelectable,
  SocialCollaborationDetail,
  SocialComment,
  SocialConnectionRequestItem,
  SocialConversation,
  SocialDiscoveryPanel,
  SocialEvidenceSelectable,
  SocialFeedbackRequest,
  SocialFeedPage,
  SocialMediaAttachment,
  SocialMessage,
  SocialMessagesPage,
  SocialNetworkOverview,
  SocialNotificationsList,
  SocialPollOption,
  SocialPost,
  SocialPostCreateInput,
  SocialPrivacyPreferences,
  SocialPrivacyPreferencesUpdate,
  SocialPublicProfile,
  SocialReactionType,
  SocialSkillExchangeOffer,
} from "./types";

export const api = {
  getMe: (token: string) => request<AuthenticatedUser>("/auth/me", {}, token),
  updateMe: (input: StudentProfileUpdate, token: string) =>
    request<AuthenticatedUser>("/auth/me", { method: "PATCH", body: JSON.stringify(input) }, token),
  uploadAvatar: (file: File, token: string) => {
    const body = new FormData();
    body.append("file", file);
    return request<AuthenticatedUser>("/auth/me/avatar", { method: "POST", body }, token);
  },
  deleteAvatar: (token: string) => request<AuthenticatedUser>("/auth/me/avatar", { method: "DELETE" }, token),
  getPreferences: (token: string) => request<AccountPreferences>("/auth/me/preferences", {}, token),
  updatePreferences: (input: { preferred_locale: string }, token: string) => request<AccountPreferences>("/auth/me/preferences", { method: "PATCH", body: JSON.stringify(input) }, token),
  registerStudent: (input: StudentRegistration) => request<AuthSession>("/auth/register/student", { method: "POST", body: JSON.stringify(input) }),
  registerRecruiter: (input: RecruiterRegistration) => request<AuthSession>("/auth/register/recruiter", { method: "POST", body: JSON.stringify(input) }),
  registerAcademician: (input: AcademicianRegistration) => request<AuthSession>("/auth/register/academician", { method: "POST", body: JSON.stringify(input) }),
  registerInstitution: (input: InstitutionRegistration) => request<AuthSession>("/auth/register/institution", { method: "POST", body: JSON.stringify(input) }),
  login: (input: LoginRequest) => request<AuthSession>("/auth/login", { method: "POST", body: JSON.stringify(input) }),
  loginGoogle: (input: GoogleAuthRequest) => request<AuthSession>("/auth/google", { method: "POST", body: JSON.stringify(input) }),
  getGitHubLoginUrl: (role: "student" | "recruiter" | "academician" | "institution" = "student") => request<GitHubOAuthURLResponse>(`/auth/github/login?role=${encodeURIComponent(role)}`),
  exchangeGitHubCode: (input: GitHubAuthExchangeRequest) => request<AuthSession>("/auth/github/exchange", { method: "POST", body: JSON.stringify(input) }),
  forgotPassword: (input: ForgotPasswordRequest) => request<ForgotPasswordResponse>("/auth/forgot-password", { method: "POST", body: JSON.stringify(input) }),
  verifyResetToken: (input: VerifyResetTokenRequest) => request<VerifyResetTokenResponse>("/auth/verify-reset-token", { method: "POST", body: JSON.stringify(input) }),
  resetPassword: (input: ResetPasswordRequest) => request<ResetPasswordResponse>("/auth/reset-password", { method: "POST", body: JSON.stringify(input) }),
  passport: (token: string) => request<Passport>("/passport/me", {}, token),
  candidateProfile: (token: string) => request<CandidateProfile>("/passport/profile", {}, token),
  submitEvidence: (input: EvidenceSubmission, token: string) => request<EvidenceSummary>("/evidence", { method: "POST", body: JSON.stringify(input) }, token),
  evidence: (id: string, token: string) => request<EvidenceDetail>(`/evidence/${encodeURIComponent(id)}`, {}, token),
  evidences: (token: string, page = 1, pageSize = 20) => request<PaginatedResponse<EvidenceSummary>>(`/evidence?page=${page}&page_size=${pageSize}`, {}, token),
  updateEvidence: (id: string, input: EvidenceUpdate, token: string) => request<EvidenceDetail>(`/evidence/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(input) }, token),
  deleteEvidence: (id: string, token: string) => request<void>(`/evidence/${encodeURIComponent(id)}`, { method: "DELETE" }, token),
  resumes: (token: string) => request<PaginatedResponse<ResumeDocument>>("/resumes", {}, token),
  uploadResume: (file: File, token: string) => { const body = new FormData(); body.append("file", file); return request<ResumeDocument>("/resumes", { method: "POST", body }, token); },
  parseResume: (id: string, token: string) => request<ResumeDocument>(`/resumes/${encodeURIComponent(id)}/parse`, { method: "POST" }, token),
  retryFailedResume: (id: string, token: string) => request<ResumeDocument>(`/resumes/${encodeURIComponent(id)}/retry-failed`, { method: "POST" }, token),
  activateResume: (id: string, token: string) => request<ResumeDocument>(`/resumes/${encodeURIComponent(id)}/activate`, { method: "PUT" }, token),
  deleteResume: (id: string, token: string) => request<void>(`/resumes/${encodeURIComponent(id)}`, { method: "DELETE" }, token),
  linkedinImports: (token: string) => request<PaginatedResponse<LinkedInImport>>("/linkedin/imports", {}, token),
  uploadLinkedInExport: (file: File, token: string) => { const body = new FormData(); body.append("file", file); return request<LinkedInImport>("/linkedin/imports", { method: "POST", body }, token); },
  parseLinkedInExport: (id: string, token: string) => request<LinkedInImport>(`/linkedin/imports/${encodeURIComponent(id)}/parse`, { method: "POST" }, token),
  activateLinkedInExport: (id: string, token: string) => request<LinkedInImport>(`/linkedin/imports/${encodeURIComponent(id)}/activate`, { method: "PUT" }, token),
  deleteLinkedInExport: (id: string, token: string) => request<void>(`/linkedin/imports/${encodeURIComponent(id)}`, { method: "DELETE" }, token),
  requeueEvidence: (id: string, token: string) => request<EvidenceDetail>(`/evidence/${encodeURIComponent(id)}/requeue`, { method: "POST" }, token),
  verifyEvidence: (id: string, token: string) => request<VerificationResult>(`/evidence/${encodeURIComponent(id)}/verify`, { method: "POST", body: JSON.stringify({ check_type: "github_project" }) }, token),
  searchSkills: (query: string, token: string) => request<Skill[]>(`/skills/search?q=${encodeURIComponent(query)}`, {}, token),
  createInternship: (input: InternshipCreate, token: string) => request<Internship>("/internships", { method: "POST", body: JSON.stringify(input) }, token),
  internship: (id: string, token: string) => request<Internship>(`/internships/${encodeURIComponent(id)}`, {}, token),
  updateInternship: (id: string, input: InternshipUpdate, token: string) => request<Internship>(`/internships/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(input) }, token),
  deleteInternship: (id: string, token: string) => request<void>(`/internships/${encodeURIComponent(id)}`, { method: "DELETE" }, token),
  internshipMatches: (id: string, token: string, page = 1, pageSize = 20) => request<PaginatedResponse<CandidateMatch>>(`/internships/${encodeURIComponent(id)}/matches?page=${page}&page_size=${pageSize}`, {}, token),
  internships: (token: string, page = 1, pageSize = 20) => request<PaginatedResponse<Internship>>(`/internships?page=${page}&page_size=${pageSize}`, {}, token),
  externalJobs: (
    token: string,
    options?: {
      page?: number;
      pageSize?: number;
      provider?: string;
      location?: string;
      remote?: boolean;
      query?: string;
      employmentType?: string;
      experienceLevel?: string;
      postedWithinDays?: number;
    }
  ) => {
    const page = options?.page ?? 1;
    const pageSize = options?.pageSize ?? 20;
    const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (options?.provider && options.provider !== "all") params.append("provider", options.provider);
    if (options?.location) params.append("location", options.location);
    if (options?.remote !== undefined) params.append("remote", String(options.remote));
    if (options?.query) params.append("query", options.query);
    if (options?.employmentType) params.append("employment_type", options.employmentType);
    if (options?.experienceLevel) params.append("experience_level", options.experienceLevel);
    if (options?.postedWithinDays) params.append("posted_within_days", String(options.postedWithinDays));
    return request<PaginatedResponse<ExternalJob>>(`/external-jobs?${params.toString()}`, {}, token);
  },
  providers: (token: string) => request<ProviderStatusItem[]>("/external-jobs/providers", {}, token),
  syncAllExternalJobs: (token: string) => request<ExternalJobSyncAllResponse>("/external-jobs/sync-all", { method: "POST" }, token),
  externalJobMatches: (
    token: string,
    options?: {
      page?: number;
      pageSize?: number;
      provider?: string;
      location?: string;
      remote?: boolean;
      employmentType?: string;
      query?: string;
      sortBy?: "best_match" | "newest" | "recently_added";
    }
  ) => {
    const page = options?.page ?? 1;
    const pageSize = options?.pageSize ?? 20;
    const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (options?.provider && options.provider !== "all") params.append("provider", options.provider);
    if (options?.location) params.append("location", options.location);
    if (options?.remote !== undefined) params.append("remote", String(options.remote));
    if (options?.employmentType) params.append("employment_type", options.employmentType);
    if (options?.query) params.append("query", options.query);
    if (options?.sortBy) params.append("sort_by", options.sortBy);
    return request<PaginatedResponse<ExternalJobMatch>>(`/external-jobs/matches?${params.toString()}`, {}, token);
  },
  recomputeExternalJobMatches: (token: string) => request<ExternalJobMatch[]>("/external-jobs/matches/recompute", { method: "POST" }, token),
  applications: (token: string, page = 1, pageSize = 20) => request<PaginatedResponse<Application>>(`/applications?page=${page}&page_size=${pageSize}`, {}, token),
  createApplication: (externalJobId: string, externalJobMatchId: string, token: string) => request<Application>("/applications", { method: "POST", body: JSON.stringify({ external_job_id: externalJobId, external_job_match_id: externalJobMatchId }) }, token),
  requestApplicationApproval: (id: string, token: string) => request<Application>(`/applications/${encodeURIComponent(id)}/request-approval`, { method: "POST" }, token),
  approveApplication: (id: string, token: string) => request<Application>(`/applications/${encodeURIComponent(id)}/approve`, { method: "POST" }, token),
  revokeApplicationApproval: (id: string, token: string) => request<Application>(`/applications/${encodeURIComponent(id)}/revoke-approval`, { method: "POST" }, token),
  selectManualApplication: (id: string, token: string) => request<Application>(`/applications/${encodeURIComponent(id)}/manual`, { method: "POST" }, token),
  withdrawApplication: (id: string, token: string) => request<Application>(`/applications/${encodeURIComponent(id)}/withdraw`, { method: "POST" }, token),
  prepareApplication: (id: string, token: string) => request<ApplicationForm>(`/applications/${encodeURIComponent(id)}/prepare`, { method: "POST" }, token),
  applicationForm: (id: string, token: string) => request<ApplicationForm>(`/applications/${encodeURIComponent(id)}/form`, {}, token),
  updateApplicationAnswers: (id: string, answers: Record<string, unknown>, token: string) => request<ApplicationForm>(`/applications/${encodeURIComponent(id)}/answers`, { method: "PUT", body: JSON.stringify({ answers }) }, token),
  readyApplication: (id: string, token: string) => request<Application>(`/applications/${encodeURIComponent(id)}/ready`, { method: "POST" }, token),
  submitApplication: (id: string, token: string) => request<Application>(`/applications/${encodeURIComponent(id)}/submit`, { method: "POST" }, token),
  applicationTimeline: (id: string, token: string) => request<ApplicationStatusEvent[]>(`/applications/${encodeURIComponent(id)}/timeline`, {}, token),
  applicationAttempts: (id: string, token: string) => request<ApplicationSubmissionAttempt[]>(`/applications/${encodeURIComponent(id)}/attempts`, {}, token),
  markManualSubmission: (id: string, token: string, input: { submitted_at?: string; provider_reference?: string }) => request<Application>(`/applications/${encodeURIComponent(id)}/mark-manual-submitted`, { method: "POST", body: JSON.stringify(input) }, token),
  reconcileApplication: (id: string, token: string) => request<Application>(`/applications/${encodeURIComponent(id)}/reconcile`, { method: "POST" }, token),
  jobDiscoveries: (token: string) => request<PaginatedResponse<JobDiscovery>>("/job-discoveries", {}, token),
  createJobDiscovery: (input: Omit<JobDiscovery, "id" | "student_id" | "last_run_at" | "next_run_at" | "created_at" | "updated_at">, token: string) => request<JobDiscovery>("/job-discoveries", { method: "POST", body: JSON.stringify(input) }, token),
  updateJobDiscovery: (id: string, input: Partial<JobDiscovery>, token: string) => request<JobDiscovery>(`/job-discoveries/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(input) }, token),
  deleteJobDiscovery: (id: string, token: string) => request<void>(`/job-discoveries/${encodeURIComponent(id)}`, { method: "DELETE" }, token),
  runJobDiscovery: (id: string, token: string) => request<JobDiscoveryRun>(`/job-discoveries/${encodeURIComponent(id)}/run`, { method: "POST" }, token),
  jobDiscoveryRuns: (id: string, token: string) => request<PaginatedResponse<JobDiscoveryRun>>(`/job-discoveries/${encodeURIComponent(id)}/runs`, {}, token),
  automationPolicies: (token: string) => request<PaginatedResponse<AutomationPolicy>>("/automation-policies", {}, token),
  createAutomationPolicy: (input: Omit<AutomationPolicy, "id" | "student_id" | "last_applied_at" | "created_at" | "updated_at">, token: string) => request<AutomationPolicy>("/automation-policies", { method: "POST", body: JSON.stringify(input) }, token),
  updateAutomationPolicy: (id: string, input: Partial<AutomationPolicy>, token: string) => request<AutomationPolicy>(`/automation-policies/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(input) }, token),
  automationReviewQueue: (token: string) => request<PaginatedResponse<AutomationQueueItem>>("/automation-review-queue", {}, token),
  studentMatches: (token: string, page = 1, pageSize = 20) => request<PaginatedResponse<StudentMatch>>(`/students/me/matches?page=${page}&page_size=${pageSize}`, {}, token),
  recomputeStudentMatches: (token: string) => request<StudentMatch[]>("/students/me/matches/recompute", { method: "POST" }, token),
  recomputeInternshipMatches: (id: string, token: string) => request<CandidateMatch[]>(`/internships/${encodeURIComponent(id)}/matches/recompute`, { method: "POST" }, token),
  explanation: (id: string, token: string) => request<MatchExplanation>(`/matches/${encodeURIComponent(id)}/explanation`, {}, token),
  recruiterEvidenceConsent: (token: string) => request<RecruiterEvidenceConsent>("/passport/consent", {}, token),
  setRecruiterEvidenceConsent: (recruiterEvidenceConsent: boolean, token: string) => request<RecruiterEvidenceConsent>("/passport/consent", { method: "PUT", body: JSON.stringify({ recruiter_evidence_consent: recruiterEvidenceConsent }) }, token),
  githubIdentity: (token: string) => request<GitHubIdentity>("/passport/github-identity", {}, token),
  setGithubIdentity: (githubUsername: string, token: string) => request<GitHubIdentity>("/passport/github-identity", { method: "PUT", body: JSON.stringify({ github_username: githubUsername }) }, token),
  suggestTeams: (input: TeamSuggestionRequest, token: string) => request<TeamSuggestion[]>("/teams/suggest", { method: "POST", body: JSON.stringify(input) }, token),

  // Career Goals & Skill Gaps
  getCareerGoals: (token: string) => request<CareerGoals>("/career-goals", {}, token),
  updateCareerGoals: (input: CareerGoals, token: string) => request<CareerGoals>("/career-goals", { method: "PUT", body: JSON.stringify(input) }, token),
  getSkillGapAnalysis: (token: string, targetRole?: string) => request<SkillGapAnalysis>(`/skill-gaps/analyze${targetRole ? `?target_role=${encodeURIComponent(targetRole)}` : ""}`, {}, token),

  // Skill Assessments
  getAssessments: (token?: string) => request<Assessment[]>("/assessments", {}, token),
  getAssessment: (id: string, token?: string) => request<Assessment>(`/assessments/${encodeURIComponent(id)}`, {}, token),
  submitAssessment: (id: string, answers: Record<string, string>, token: string) => request<AssessmentAttempt>(`/assessments/${encodeURIComponent(id)}/submit`, { method: "POST", body: JSON.stringify({ answers }) }, token),

  // Learning Hub
  getCourses: (token: string, category?: string, skill?: string) => {
    const params = new URLSearchParams();
    if (category) params.append("category", category);
    if (skill) params.append("skill", skill);
    return request<LearningCourse[]>(`/learning/courses?${params.toString()}`, {}, token);
  },
  enrollCourse: (courseId: string, token: string) => request<CourseEnrollment>(`/learning/courses/${encodeURIComponent(courseId)}/enroll`, { method: "POST" }, token),
  updateCourseProgress: (courseId: string, progress: number, token: string) => request<CourseEnrollment>(`/learning/courses/${encodeURIComponent(courseId)}/progress`, { method: "PUT", body: JSON.stringify({ progress }) }, token),

  // Campus Placement Drives
  getPlacementDrives: (token: string) => request<PlacementDrive[]>("/placements/drives", {}, token),
  createPlacementDrive: (input: Omit<PlacementDrive, "id" | "is_registered" | "registration_status">, token: string) => request<PlacementDrive>("/placements/drives", { method: "POST", body: JSON.stringify(input) }, token),
  registerPlacement: (placementDriveId: string, token: string, notes?: string) => request<PlacementDrive>("/placements/register", { method: "POST", body: JSON.stringify({ placement_drive_id: placementDriveId, notes }) }, token),
  getPlacementCandidates: (driveId: string, token: string) => request<PlacementCandidateRanking[]>(`/placements/drives/${encodeURIComponent(driveId)}/candidates`, {}, token),
  updatePlacementStage: (registrationId: string, stage: string, token: string, extra?: { interview_date?: string; interview_notes?: string; offer_details?: Record<string, unknown> }) => request<PlacementCandidateRanking>(`/placements/registrations/${encodeURIComponent(registrationId)}/stage`, { method: "PATCH", body: JSON.stringify({ stage, ...extra }) }, token),

  // Internship Engagements & Mentorship Lifecycle
  getMyInternshipEngagements: (token: string) => request<InternshipEngagement[]>("/internship-engagements/me", {}, token),
  getRecruiterInternshipEngagements: (token: string, internshipId?: string) => request<InternshipEngagement[]>(`/internship-engagements/recruiter${internshipId ? `?internship_id=${encodeURIComponent(internshipId)}` : ""}`, {}, token),
  createInternshipEngagement: (input: { internship_id: string; student_id: string; mentor_name?: string; mentor_email?: string; start_date?: string; end_date?: string }, token: string) => request<InternshipEngagement>("/internship-engagements", { method: "POST", body: JSON.stringify(input) }, token),
  updateInternshipEngagementStatus: (id: string, input: { status?: string; progress_percentage?: number; mentor_name?: string; mentor_email?: string; completion_notes?: string; final_rating?: number }, token: string) => request<InternshipEngagement>(`/internship-engagements/${encodeURIComponent(id)}/status`, { method: "PATCH", body: JSON.stringify(input) }, token),
  submitMentorFeedback: (id: string, feedback: MentorFeedbackRequest, token: string) => request<InternshipEngagement>(`/internship-engagements/${encodeURIComponent(id)}/feedback`, { method: "POST", body: JSON.stringify(feedback) }, token),

  // Academician & Faculty Ecosystem (Phase 1 & Phase 2)
  getFacultyPassport: (token: string) => request<FacultyPassport>("/academician/passport/me", {}, token),
  updateFacultyPassport: (input: FacultyPassportUpdate, token: string) => request<FacultyPassport>("/academician/passport/me", { method: "PUT", body: JSON.stringify(input) }, token),
  getFacultyPublicPassport: (facultyId: string, token: string) => request<FacultyPassport>(`/academician/passport/${encodeURIComponent(facultyId)}`, {}, token),
  getFacultyOpportunities: (token: string, opportunityType?: string) => request<FacultyOpportunity[]>(`/academician/opportunities${opportunityType && opportunityType !== "all" ? `?opportunity_type=${encodeURIComponent(opportunityType)}` : ""}`, {}, token),
  getFacultyOpportunityDetail: (id: string, token: string) => request<FacultyOpportunity>(`/academician/opportunities/${encodeURIComponent(id)}`, {}, token),
  getFacultyHubOpportunities: (token: string, filters: FacultyHubFilters = {}) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value !== undefined && value !== "") {
        const normalizedValue =
          key === "deadline_from" && /^\d{4}-\d{2}-\d{2}$/.test(String(value))
            ? `${value}T00:00:00Z`
            : key === "deadline_to" && /^\d{4}-\d{2}-\d{2}$/.test(String(value))
              ? `${value}T23:59:59Z`
              : String(value);
        params.set(key, normalizedValue);
      }
    });
    const query = params.toString();
    return request<FacultyOpportunity[]>(`/academician/hub/opportunities${query ? `?${query}` : ""}`, {}, token);
  },
  getFacultyHubOpportunity: (id: string, token: string) => request<FacultyOpportunity>(`/academician/hub/opportunities/${encodeURIComponent(id)}`, {}, token),
  saveFacultyHubOpportunity: (id: string, token: string) => request<FacultyOpportunity>(`/academician/hub/opportunities/${encodeURIComponent(id)}/saved`, { method: "PUT" }, token),
  unsaveFacultyHubOpportunity: (id: string, token: string) => request<void>(`/academician/hub/opportunities/${encodeURIComponent(id)}/saved`, { method: "DELETE" }, token),
  getFacultyApplications: (token: string, status?: string) => request<FacultyApplication[]>(`/academician/applications/me${status ? `?status=${encodeURIComponent(status)}` : ""}`, {}, token),
  createFacultyApplication: (input: FacultyApplicationCreate, token: string) => request<FacultyApplication>("/academician/applications", { method: "POST", body: JSON.stringify(input) }, token),
  applyFacultyOpportunity: (opportunityId: string, proposalText: string, token: string) => request<FacultyApplication>("/academician/apply", { method: "POST", body: JSON.stringify({ opportunity_id: opportunityId, proposal_text: proposalText }) }, token),
  getFacultyApplicationDetail: (id: string, token: string) => request<FacultyApplication>(`/academician/applications/${encodeURIComponent(id)}`, {}, token),
  updateFacultyApplication: (id: string, input: Partial<FacultyApplicationCreate>, token: string) => request<FacultyApplication>(`/academician/applications/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(input) }, token),
  submitFacultyApplication: (id: string, token: string) => request<FacultyApplication>(`/academician/applications/${encodeURIComponent(id)}/submit`, { method: "POST" }, token),
  withdrawFacultyApplication: (id: string, token: string) => request<FacultyApplication>(`/academician/applications/${encodeURIComponent(id)}/withdraw`, { method: "POST" }, token),

  // Workspaces
  getFacultyWorkspaces: (token: string) => request<CollaborationWorkspace[]>("/academician/workspaces", {}, token),
  getFacultyWorkspace: (id: string, token: string) => request<CollaborationWorkspace>(`/academician/workspaces/${encodeURIComponent(id)}`, {}, token),
  updateWorkspaceMilestones: (workspaceId: string, payload: { milestone_id: string; title?: string; status: string; due_date?: string; notes?: string }, token: string) => request<CollaborationWorkspace>(`/academician/workspaces/${encodeURIComponent(workspaceId)}/milestones`, { method: "PUT", body: JSON.stringify(payload) }, token),
  createWorkspaceTask: (workspaceId: string, payload: { title: string; assigned_to: string; due_date?: string; priority?: string; status?: string }, token: string) => request<CollaborationWorkspace>(`/academician/workspaces/${encodeURIComponent(workspaceId)}/tasks`, { method: "POST", body: JSON.stringify(payload) }, token),
  updateWorkspaceTask: (workspaceId: string, payload: { task_id: string; status: string }, token: string) => request<CollaborationWorkspace>(`/academician/workspaces/${encodeURIComponent(workspaceId)}/tasks`, { method: "PUT", body: JSON.stringify(payload) }, token),
  createWorkspaceDiscussion: (workspaceId: string, payload: { author_name: string; author_role: string; content: string }, token: string) => request<CollaborationWorkspace>(`/academician/workspaces/${encodeURIComponent(workspaceId)}/discussions`, { method: "POST", body: JSON.stringify(payload) }, token),
  submitWorkspaceDeliverable: (workspaceId: string, payload: { title: string; deliverable_type: string; url_or_key: string; notes?: string }, token: string) => request<CollaborationWorkspace>(`/academician/workspaces/${encodeURIComponent(workspaceId)}/deliverables`, { method: "POST", body: JSON.stringify(payload) }, token),
  submitWorkspaceFeedback: (workspaceId: string, payload: { author_name: string; author_role: string; rating: number; comments: string }, token: string) => request<CollaborationWorkspace>(`/academician/workspaces/${encodeURIComponent(workspaceId)}/feedback`, { method: "POST", body: JSON.stringify(payload) }, token),
  completeWorkspace: (workspaceId: string, token: string, outcomeSummary?: string) => request<CollaborationWorkspace>(`/academician/workspaces/${encodeURIComponent(workspaceId)}/complete${outcomeSummary ? `?outcome_summary=${encodeURIComponent(outcomeSummary)}` : ""}`, { method: "POST" }, token),

  // Events, Mentorship & History
  registerFacultyEvent: (input: { event_id: string; event_type: string; event_title: string; host_organization: string; role?: string; scheduled_at?: string }, token: string) => request<FacultyEventRegistration>("/academician/events/register", { method: "POST", body: JSON.stringify(input) }, token),
  getMyFacultyEvents: (token: string) => request<FacultyEventRegistration[]>("/academician/events/me", {}, token),
  getFacultyNotifications: (token: string) => request<FacultyNotification[]>("/academician/notifications", {}, token),
  markFacultyNotificationRead: (id: string, token: string) => request<void>(`/academician/notifications/${encodeURIComponent(id)}/read`, { method: "PUT" }, token),
  getFacultyCollaborationHistory: (token: string) => request<FacultyCollaborationHistoryItem[]>("/academician/history/me", {}, token),

  // Live Project Advising
  getFacultyAdvisedProjects: (token: string) => request<FacultyAdvisedProject[]>("/academician/live-projects/advising", {}, token),
  submitFacultyProjectFeedback: (projectApplicationId: string, feedback: string, grade: string | undefined, token: string) => request<{ status: string; message: string }>("/academician/live-projects/feedback", { method: "POST", body: JSON.stringify({ project_application_id: projectApplicationId, feedback, grade_or_endorsement: grade }) }, token),

  // Recruiter Faculty Application Review
  getRecruiterFacultyApplications: (token: string) => request<FacultyApplication[]>("/academician/recruiter/applications", {}, token),
  updateRecruiterFacultyApplicationStatus: (applicationId: string, payload: { status: string; reviewer_notes?: string; feedback?: string; industry_mentor_name?: string; industry_mentor_email?: string }, token: string) => request<FacultyApplication>(`/academician/recruiter/applications/${encodeURIComponent(applicationId)}/status`, { method: "PUT", body: JSON.stringify(payload) }, token),

  // Institution Decision-Support Portal & Analytics
  getInstitutionAnalytics: (token: string) => request<InstitutionAnalyticsOverview>("/institution/analytics", {}, token),
  getDepartmentDetail: (dept: string, token: string) => request<DepartmentDetailAnalytics>(`/institution/departments/${encodeURIComponent(dept)}`, {}, token),
  getCohorts: (token: string, filters?: { department?: string; graduation_year?: string; readiness_band?: string; internship_status?: string; placement_status?: string }) => {
    const params = new URLSearchParams();
    if (filters?.department) params.append("department", filters.department);
    if (filters?.graduation_year) params.append("graduation_year", filters.graduation_year);
    if (filters?.readiness_band) params.append("readiness_band", filters.readiness_band);
    if (filters?.internship_status) params.append("internship_status", filters.internship_status);
    if (filters?.placement_status) params.append("placement_status", filters.placement_status);
    const qs = params.toString();
    return request<CohortAnalyticsResponse>(`/institution/cohorts${qs ? `?${qs}` : ""}`, {}, token);
  },
  getInterventionRecommendations: (token: string) => request<InterventionRecommendation[]>("/institution/interventions/recommendations", {}, token),
  getInterventionPlans: (token: string) => request<InterventionPlan[]>("/institution/interventions", {}, token),
  createInterventionPlan: (input: InterventionPlanPayload, token: string) => request<InterventionPlan>("/institution/interventions", { method: "POST", body: JSON.stringify(input) }, token),
  updateInterventionPlan: (id: string, input: Partial<InterventionPlanPayload>, token: string) => request<InterventionPlan>(`/institution/interventions/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(input) }, token),
  deleteInterventionPlan: (id: string, token: string) => request<{ ok: boolean }>(`/institution/interventions/${encodeURIComponent(id)}`, { method: "DELETE" }, token),
  getInternshipMonitoring: (token: string) => request<InternshipMonitoringOverview>("/institution/internships/monitoring", {}, token),
  getPlacementMonitoring: (token: string) => request<PlacementMonitoringOverview>("/institution/placements/monitoring", {}, token),
  getFacultyEngagement: (token: string) => request<FacultyEngagementOverview>("/institution/faculty-engagement", {}, token),
  getInstitutionFacultyVideos: (token: string) => request<InstitutionFacultyVideosResponse>("/institution/faculty-videos", {}, token),
  getCurriculumRecommendations: (token: string) => request<CurriculumRecommendationItem[]>("/institution/curriculum-recommendations", {}, token),
  getIndustryPartnerships: (token: string) => request<IndustryPartnershipOverview>("/institution/partnerships", {}, token),
  getIndustryPartnerDetail: (partnerName: string, token: string) => request<IndustryPartnerDetail>(`/institution/partnerships/${encodeURIComponent(partnerName)}`, {}, token),
  getLearningEffectiveness: (token: string) => request<LearningEffectivenessOverview>("/institution/learning-effectiveness", {}, token),
  getAtRiskCohorts: (token: string) => request<AtRiskCohortSummary>("/institution/at-risk-cohorts", {}, token),
  getActionPlans: (token: string) => request<InstitutionActionPlan[]>("/institution/action-plans", {}, token),
  createActionPlan: (input: ActionPlanPayload, token: string) => request<InstitutionActionPlan>("/institution/action-plans", { method: "POST", body: JSON.stringify(input) }, token),
  updateActionPlan: (id: string, input: Partial<ActionPlanPayload>, token: string) => request<InstitutionActionPlan>(`/institution/action-plans/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(input) }, token),
  deleteActionPlan: (id: string, token: string) => request<{ ok: boolean }>(`/institution/action-plans/${encodeURIComponent(id)}`, { method: "DELETE" }, token),
  getInstitutionAlerts: (token: string) => request<InstitutionAlertsResponse>("/institution/alerts", {}, token),
  getCollaborationRelationships: (token: string) => request<CollaborationRelationshipsResponse>("/institution/relationships", {}, token),
  getInstitutionReport: (reportType: string, token: string) => request<InstitutionReportResponse>(`/institution/reports/${encodeURIComponent(reportType)}`, {}, token),

  // Collaborations & Live Industry Projects
  getMentorshipSessions: (token: string) => request<MentorshipSession[]>("/collaborations/mentorship", {}, token),
  getInnovationChallenges: (token: string, challengeType?: string) => request<InnovationChallenge[]>(`/collaborations/challenges${challengeType ? `?challenge_type=${encodeURIComponent(challengeType)}` : ""}`, {}, token),
  applyProjectApplication: (challengeId: string, teamMembers: string[], token: string, submissionNotes?: string) => request<ProjectApplication>("/collaborations/projects/apply", { method: "POST", body: JSON.stringify({ challenge_id: challengeId, team_members: teamMembers, submission_notes: submissionNotes }) }, token),
  getMyProjectApplications: (token: string) => request<ProjectApplication[]>("/collaborations/projects/me", {}, token),

  // Career Guidance Module
  getCareerGuidance: (token: string) => request<CareerGuidanceOverview>("/career-guidance/overview", {}, token),

  // Secure Document Management Vault
  getUserDocuments: (token: string, documentType?: string) => request<UserDocument[]>(`/documents${documentType ? `?document_type=${encodeURIComponent(documentType)}` : ""}`, {}, token),
  uploadUserDocument: (input: UserDocumentCreate, token: string) => request<UserDocument>("/documents", { method: "POST", body: JSON.stringify(input) }, token),
  deleteUserDocument: (id: string, token: string) => request<void>(`/documents/${encodeURIComponent(id)}`, { method: "DELETE" }, token),

  // Student Digital Portfolio Achievements
  getStudentAchievements: (token: string) => request<StudentAchievement[]>("/achievements/me", {}, token),
  addStudentAchievement: (input: StudentAchievementCreate, token: string) => request<StudentAchievement>("/achievements", { method: "POST", body: JSON.stringify(input) }, token),

  // Recruiter / Industry Skill Demand Analytics
  getRecruiterAnalytics: (token: string) => request<RecruiterAnalyticsOverview>("/recruiter-analytics/me", {}, token),

  // Lumina Intel Copilot
  queryCopilot: (query: string, token: string) => request<CopilotResponse>("/copilot/query", { method: "POST", body: JSON.stringify({ query }) }, token),

  // LinkedIn Direct URL Import
  importLinkedInUrl: (profile_url: string, token: string) => request<ProfessionalProfile>("/linkedin/imports/import-url", { method: "POST", body: JSON.stringify({ profile_url }) }, token),
  saveLinkedInProfile: (profile: ProfessionalProfile, token: string) => request<EvidenceSummary>("/linkedin/imports/save-profile", { method: "POST", body: JSON.stringify(profile) }, token),

  // DigiLocker Verifiable Credential Engine
  getDigiLockerAuthUrl: (token: string, redirectUri?: string) => request<DigiLockerAuthParams>(`/digilocker/auth-url${redirectUri ? `?redirect_uri=${encodeURIComponent(redirectUri)}` : ""}`, {}, token),
  submitDigiLockerCallback: (code: string, state: string, token: string, aadhaar_number?: string, apaar_id?: string) => request<DigiLockerStatus>("/digilocker/callback", { method: "POST", body: JSON.stringify({ code, state, aadhaar_number, apaar_id }) }, token),
  generateAadhaarOtp: (aadhaar_number: string, token: string) => request<AadhaarOtpGenerateResponse>("/digilocker/aadhaar/generate-otp", { method: "POST", body: JSON.stringify({ aadhaar_number }) }, token),
  verifyAadhaarOtp: (reference_id: string, otp: string, token: string, aadhaar_number?: string) => request<DigiLockerStatus>("/digilocker/aadhaar/verify-otp", { method: "POST", body: JSON.stringify({ reference_id, otp, aadhaar_number }) }, token),
  getDigiLockerStatus: (token: string) => request<DigiLockerStatus>("/digilocker/status", {}, token),
  getDigiLockerDocuments: (token: string) => request<DigiLockerDocument[]>("/digilocker/documents", {}, token),
  importDigiLockerCredential: (doc_id: string, token: string, custom_title?: string) => request<DigiLockerImportResult>("/digilocker/import", { method: "POST", body: JSON.stringify({ doc_id, custom_title }) }, token),
  unlinkDigiLocker: (token: string) => request<DigiLockerStatus>("/digilocker/unlink", { method: "DELETE" }, token),

  // Faculty Video Lectures & Student Discovery
  getFacultyVideosCatalog: (
    token?: string,
    filters?: { faculty_name?: string; subject?: string; university?: string; institution?: string; search?: string }
  ) => {
    const params = new URLSearchParams();
    if (filters?.faculty_name && filters.faculty_name !== "All") params.append("faculty_name", filters.faculty_name);
    if (filters?.subject && filters.subject !== "All") params.append("subject", filters.subject);
    if (filters?.university && filters.university !== "All") params.append("university", filters.university);
    if (filters?.institution && filters.institution !== "All") params.append("institution", filters.institution);
    if (filters?.search) params.append("search", filters.search);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<FacultyVideoListResponse>(`/learning/faculty-videos${qs}`, {}, token);
  },
  recordFacultyVideoView: (videoId: string, token?: string) => request<{ views_count: number }>(`/learning/faculty-videos/${encodeURIComponent(videoId)}/view`, { method: "POST" }, token),
  getOwnFacultyVideos: (token: string) => request<FacultyVideo[]>("/academician/videos", {}, token),
  createFacultyVideo: (input: FacultyVideoCreateInput, token: string) => request<FacultyVideo>("/academician/videos", { method: "POST", body: JSON.stringify(input) }, token),
  uploadFacultyVideoFile: async (formData: FormData, token: string) => {
    const apiBase = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
    const res = await fetch(`${apiBase}/academician/videos/upload`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Failed to upload video" }));
      throw new Error(err.detail || "Upload failed");
    }
    return res.json() as Promise<FacultyVideo>;
  },
  deleteFacultyVideo: (videoId: string, token: string) => request<void>(`/academician/videos/${encodeURIComponent(videoId)}`, { method: "DELETE" }, token),

  // Faculty Training & Workshop Planner
  getTrainingRecommendations: (token: string) => request<TrainingRecommendation[]>("/academician/training-recommendations", {}, token),
  getFacultyTrainings: async (token: string, status?: string) => {
    const result = await request<{ items: TrainingProgram[] }>(`/academician/trainings${status ? `?status=${encodeURIComponent(status)}` : ""}`, {}, token);
    return result.items;
  },
  createTrainingProgram: (input: TrainingProgramCreateInput, token: string) => request<TrainingProgram>("/academician/trainings", { method: "POST", body: JSON.stringify(input) }, token),
  getTrainingProgramDetail: (id: string, token: string) => request<TrainingProgram>(`/academician/trainings/${encodeURIComponent(id)}`, {}, token),
  updateTrainingProgram: (id: string, input: TrainingProgramUpdateInput, token: string) => request<TrainingProgram>(`/academician/trainings/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(input) }, token),
  recordTrainingOutcomes: (id: string, input: RecordOutcomesInput, token: string) => request<TrainingProgram>(`/academician/trainings/${encodeURIComponent(id)}/record-outcomes`, { method: "POST", body: JSON.stringify(input) }, token),

  // Automated Project Assessments (Recruiter & Student)
  createProjectAssessment: (input: ProjectAssessmentCreatePayload, token: string) =>
    request<ProjectAssessment>("/project-assessments", { method: "POST", body: JSON.stringify(input) }, token),
  getRecruiterProjectAssessments: (token: string, status?: string, search?: string) => {
    const params = new URLSearchParams();
    if (status && status !== "all") params.append("status", status);
    if (search) params.append("search", search);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<ProjectAssessmentList>(`/project-assessments${qs}`, {}, token);
  },
  getCandidateOptions: (token: string) =>
    request<CandidateOption[]>("/project-assessments/candidates", {}, token),
  getProjectAssessmentDetail: (id: string, token: string) =>
    request<ProjectAssessment>(`/project-assessments/${encodeURIComponent(id)}`, {}, token),
  retryProjectAssessment: (id: string, token: string) =>
    request<ProjectAssessment>(`/project-assessments/${encodeURIComponent(id)}/retry`, { method: "POST" }, token),
  toggleShortlistProjectAssessment: (id: string, input: ProjectAssessmentShortlistPayload, token: string) =>
    request<ProjectAssessment>(`/project-assessments/${encodeURIComponent(id)}/shortlist`, { method: "POST", body: JSON.stringify(input) }, token),
  updateProjectAssessmentQuestions: (id: string, questions: ProjectAssessmentQuestion[], token: string) =>
    request<ProjectAssessment>(`/project-assessments/${encodeURIComponent(id)}/questions`, {
      method: "PUT",
      body: JSON.stringify({ questions }),
    }, token),
  getStudentProjectAssessments: async (token: string) => {
    const res = await request<ProjectAssessmentSummary[] | ProjectAssessmentList>("/student/project-assessments", {}, token);
    if (Array.isArray(res)) {
      return { total: res.length, items: res };
    }
    return res;
  },
  getStudentProjectAssessmentDetail: (id: string, token: string) =>
    request<ProjectAssessment>(`/student/project-assessments/${encodeURIComponent(id)}`, {}, token),
  submitStudentProjectAssessment: (id: string, payload: ProjectAssessmentSubmitPayload, token: string) =>
    request<ProjectAssessment>(`/student/project-assessments/${encodeURIComponent(id)}/submit`, {
      method: "POST",
      body: JSON.stringify(payload),
    }, token),

  // Institution Faculty Recruitment & Job Openings
  createFacultyJob: (payload: InstitutionFacultyJobCreatePayload, token: string) =>
    request<InstitutionFacultyJob>("/institution/faculty-jobs", { method: "POST", body: JSON.stringify(payload) }, token),
  getInstitutionFacultyJobs: (token: string) =>
    request<InstitutionFacultyJobListResponse>("/institution/faculty-jobs", {}, token),
  updateFacultyJob: (jobId: string, payload: Partial<InstitutionFacultyJobCreatePayload>, token: string) =>
    request<InstitutionFacultyJob>(`/institution/faculty-jobs/${encodeURIComponent(jobId)}`, { method: "PUT", body: JSON.stringify(payload) }, token),
  deleteFacultyJob: (jobId: string, token: string) =>
    request<{ ok: boolean }>(`/institution/faculty-jobs/${encodeURIComponent(jobId)}`, { method: "DELETE" }, token),
  getFacultyJobApplications: (jobId: string, token: string) =>
    request<FacultyJobApplicationListResponse>(`/institution/faculty-jobs/${encodeURIComponent(jobId)}/applications`, {}, token),
  getAllInstitutionFacultyApplications: (token: string) =>
    request<FacultyJobApplicationListResponse>("/institution/faculty-job-applications", {}, token),
  scheduleFacultyInterview: (applicationId: string, payload: InterviewSchedulePayload, token: string) =>
    request<FacultyJobApplication>(`/institution/faculty-job-applications/${encodeURIComponent(applicationId)}/schedule-interview`, {
      method: "POST",
      body: JSON.stringify(payload),
    }, token),
  recordInterviewDecision: (applicationId: string, payload: InterviewDecisionPayload, token: string) =>
    request<FacultyJobApplication>(`/institution/faculty-job-applications/${encodeURIComponent(applicationId)}/decision`, {
      method: "POST",
      body: JSON.stringify(payload),
    }, token),

  // Academician Faculty Job Openings Discovery & Applications
  getOpenFacultyJobs: (params: { department?: string; designation?: string; institution_name?: string; search?: string }, token: string) => {
    const q = new URLSearchParams();
    if (params.department && params.department !== "all") q.append("department", params.department);
    if (params.designation && params.designation !== "all") q.append("designation", params.designation);
    if (params.institution_name && params.institution_name !== "all") q.append("institution_name", params.institution_name);
    if (params.search) q.append("search", params.search);
    const qs = q.toString() ? `?${q.toString()}` : "";
    return request<InstitutionFacultyJobListResponse>(`/academician/faculty-jobs${qs}`, {}, token);
  },
  applyForFacultyJob: (payload: FacultyJobApplicationCreatePayload, token: string) =>
    request<FacultyJobApplication>("/academician/faculty-jobs/apply", { method: "POST", body: JSON.stringify(payload) }, token),
  getMyFacultyApplications: (token: string) =>
    request<FacultyJobApplicationListResponse>("/academician/faculty-jobs/my-applications", {}, token),

  // Assessment Proctoring & Keystroke Tracking Subsystem
  startProctoringSession: (payload: { assessment_id?: string; project_assessment_id?: string; settings?: Record<string, unknown> }, token: string) =>
    request<ProctoringSession>("/proctoring/session/start", { method: "POST", body: JSON.stringify(payload) }, token),
  recordProctoringEvents: (sessionId: string, events: ProctoringViolationEvent[], token: string) =>
    request<ProctoringSession>("/proctoring/events", { method: "POST", body: JSON.stringify({ session_id: sessionId, events }) }, token),
  recordKeyboardMetrics: (payload: Partial<KeystrokeDynamicsMetrics> & { session_id: string; question_id?: string }, token: string) =>
    request<void>("/proctoring/keyboard", { method: "POST", body: JSON.stringify(payload) }, token),
  uploadProctoringEvidence: (payload: { session_id: string; event_type: string; snapshot_data: string; question_id?: string; metadata?: Record<string, unknown> }, token: string) =>
    request<void>("/proctoring/evidence", { method: "POST", body: JSON.stringify(payload) }, token),
  getProctoringSessionStatus: (sessionId: string, token: string) =>
    request<ProctoringSession>(`/proctoring/session/${encodeURIComponent(sessionId)}`, {}, token),
  endProctoringSession: (sessionId: string, payload: { status?: string; final_notes?: string }, token: string) =>
    request<ProctoringSession>(`/proctoring/session/${encodeURIComponent(sessionId)}/end`, { method: "POST", body: JSON.stringify(payload) }, token),
  getProctoringReport: (assessmentId: string, studentId: string, token: string) =>
    request<ProctoringReport>(`/proctoring/report/${encodeURIComponent(assessmentId)}/${encodeURIComponent(studentId)}`, {}, token),

  // Social Networking Module
  getSocialFeed: (
    params: { filter?: string; tag?: string; search?: string; author_id?: string; cursor?: string; limit?: number },
    token: string,
  ) => {
    const q = new URLSearchParams();
    if (params.filter) q.set("filter", params.filter);
    if (params.tag) q.set("tag", params.tag);
    if (params.search) q.set("search", params.search);
    if (params.author_id) q.set("author_id", params.author_id);
    if (params.cursor) q.set("cursor", params.cursor);
    if (params.limit) q.set("limit", String(params.limit));
    return request<SocialFeedPage>(`/social/feed?${q.toString()}`, {}, token);
  },
  getSocialDiscovery: (token: string) =>
    request<SocialDiscoveryPanel>("/social/discovery", {}, token),
  getSocialEvidenceOptions: (token: string) =>
    request<SocialEvidenceSelectable[]>("/social/evidence-options", {}, token),
  getSocialMilestoneOptions: (token: string) =>
    request<SocialCareerMilestoneSelectable[]>("/social/milestone-options", {}, token),
  previewSocialLink: (url: string, token: string) =>
    request<{ url: string; title: string; description: string; domain: string }>(
      "/social/link-preview",
      { method: "POST", body: JSON.stringify({ url }) },
      token,
    ),
  createSocialPost: (payload: SocialPostCreateInput, token: string) =>
    request<SocialPost>("/social/posts", { method: "POST", body: JSON.stringify(payload) }, token),
  updateSocialPost: (
    postId: string,
    payload: { title?: string | null; content?: string; visibility?: string; is_draft?: boolean; link_url?: string | null; metadata_json?: Record<string, unknown> },
    token: string,
  ) =>
    request<SocialPost>(`/social/posts/${encodeURIComponent(postId)}`, { method: "PATCH", body: JSON.stringify(payload) }, token),
  deleteSocialPost: (postId: string, token: string) =>
    request<void>(`/social/posts/${encodeURIComponent(postId)}`, { method: "DELETE" }, token),
  reactSocialPost: (postId: string, reaction_type: SocialReactionType, token: string) =>
    request<{ post_id: string; my_reaction: string | null; reaction_counts: Record<string, number>; total_reactions: number }>(
      `/social/posts/${encodeURIComponent(postId)}/reactions`,
      { method: "POST", body: JSON.stringify({ reaction_type }) },
      token,
    ),
  voteSocialPoll: (postId: string, option_id: string, token: string) =>
    request<SocialPollOption[]>(
      `/social/posts/${encodeURIComponent(postId)}/vote`,
      { method: "POST", body: JSON.stringify({ option_id }) },
      token,
    ),
  toggleSocialBookmark: (postId: string, token: string) =>
    request<{ bookmarked: boolean }>(`/social/posts/${encodeURIComponent(postId)}/bookmark`, { method: "POST" }, token),
  hideSocialPost: (postId: string, token: string) =>
    request<{ hidden: boolean }>(`/social/posts/${encodeURIComponent(postId)}/hide`, { method: "POST" }, token),
  toggleSocialDiscussionFollow: (postId: string, token: string) =>
    request<{ following: boolean }>(`/social/posts/${encodeURIComponent(postId)}/follow-discussion`, { method: "POST" }, token),
  getSocialComments: (postId: string, token: string) =>
    request<SocialComment[]>(`/social/posts/${encodeURIComponent(postId)}/comments`, {}, token),
  createSocialComment: (postId: string, payload: { content: string; parent_comment_id?: string | null }, token: string) =>
    request<SocialComment>(`/social/posts/${encodeURIComponent(postId)}/comments`, { method: "POST", body: JSON.stringify(payload) }, token),
  updateSocialComment: (commentId: string, content: string, token: string) =>
    request<SocialComment>(`/social/comments/${encodeURIComponent(commentId)}`, { method: "PATCH", body: JSON.stringify({ content }) }, token),
  deleteSocialComment: (commentId: string, token: string) =>
    request<void>(`/social/comments/${encodeURIComponent(commentId)}`, { method: "DELETE" }, token),
  markSocialFeedbackHelpful: (postId: string, commentId: string, token: string) =>
    request<SocialFeedbackRequest>(
      `/social/posts/${encodeURIComponent(postId)}/feedback/helpful/${encodeURIComponent(commentId)}`,
      { method: "POST" },
      token,
    ),
  setSocialFeedbackStatus: (postId: string, newStatus: "open" | "closed", token: string) =>
    request<SocialFeedbackRequest>(
      `/social/posts/${encodeURIComponent(postId)}/feedback/status?new_status=${encodeURIComponent(newStatus)}`,
      { method: "POST" },
      token,
    ),
  applyToSocialCollaboration: (postId: string, payload: { desired_role: string; pitch: string }, token: string) =>
    request<SocialCollaborationDetail>(
      `/social/posts/${encodeURIComponent(postId)}/collaborations/apply`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),
  decideSocialCollaborationApplication: (
    applicationId: string,
    payload: { status: "accepted" | "rejected"; reviewer_note?: string },
    token: string,
  ) =>
    request<SocialCollaborationDetail>(
      `/social/collaborations/applications/${encodeURIComponent(applicationId)}/decide`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),
  setSocialCollaborationStatus: (postId: string, newStatus: "open" | "closed", token: string) =>
    request<SocialCollaborationDetail>(
      `/social/posts/${encodeURIComponent(postId)}/collaborations/status?new_status=${encodeURIComponent(newStatus)}`,
      { method: "POST" },
      token,
    ),
  getCompatibleSkillExchanges: (token: string) =>
    request<SocialSkillExchangeOffer[]>("/social/skill-exchanges/compatible", {}, token),
  requestSocialSkillExchange: (
    offerId: string,
    payload: { offered_skill: string; requested_skill: string; message: string },
    token: string,
  ) =>
    request<SocialSkillExchangeOffer>(
      `/social/skill-exchanges/${encodeURIComponent(offerId)}/request`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),
  decideSocialSkillExchangeRequest: (requestId: string, status: "accepted" | "declined", token: string) =>
    request<{ id: string; status: string; peer_id: string }>(
      `/social/skill-exchanges/requests/${encodeURIComponent(requestId)}/decide`,
      { method: "POST", body: JSON.stringify({ status }) },
      token,
    ),
  uploadSocialMediaWithProgress: (
    file: File,
    token: string,
    onProgress?: (percent: number) => void,
  ): Promise<SocialMediaAttachment> =>
    new Promise((resolve, reject) => {
      if (typeof XMLHttpRequest === "undefined") {
        const body = new FormData();
        body.append("file", file);
        request<SocialMediaAttachment>("/social/media", { method: "POST", body }, token)
          .then(resolve)
          .catch(reject);
        return;
      }
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${apiUrl}/social/media`);
      xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      xhr.upload.onprogress = (evt) => {
        if (evt.lengthComputable && onProgress) {
          onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      };
      xhr.onload = () => {
        try {
          const parsed = JSON.parse(xhr.responseText || "{}");
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(parsed as SocialMediaAttachment);
          } else {
            reject(new Error(parsed.detail || "Media upload failed."));
          }
        } catch {
          reject(new Error("Media upload failed."));
        }
      };
      xhr.onerror = () => reject(new Error("Network error during upload."));
      const body = new FormData();
      body.append("file", file);
      xhr.send(body);
    }),

  // Social Network & Profiles
  getSocialNetwork: (query: string | undefined, token: string) =>
    request<SocialNetworkOverview>(
      query ? `/social/network?q=${encodeURIComponent(query)}` : "/social/network",
      {},
      token,
    ),
  getSocialPublicProfile: (studentId: string, token: string) =>
    request<SocialPublicProfile>(`/social/profile/${encodeURIComponent(studentId)}`, {}, token),
  sendSocialConnectionRequest: (recipient_id: string, message: string | undefined, token: string) =>
    request<SocialConnectionRequestItem>(
      "/social/connections",
      { method: "POST", body: JSON.stringify({ recipient_id, message: message || null }) },
      token,
    ),
  actSocialConnection: (connectionId: string, action: "accept" | "decline" | "cancel" | "remove", token: string) =>
    request<{ status: string }>(
      `/social/connections/${encodeURIComponent(connectionId)}/${action}`,
      { method: "POST" },
      token,
    ),
  removeSocialConnectionByUser: (userId: string, token: string) =>
    request<void>(`/social/connections/user/${encodeURIComponent(userId)}`, { method: "DELETE" }, token),
  toggleSocialFollow: (studentId: string, token: string) =>
    request<{ following: boolean }>(`/social/follow/${encodeURIComponent(studentId)}`, { method: "POST" }, token),

  // Social Privacy, Blocking, Reporting
  getSocialPrivacy: (token: string) =>
    request<SocialPrivacyPreferences>("/social/privacy", {}, token),
  updateSocialPrivacy: (payload: SocialPrivacyPreferencesUpdate, token: string) =>
    request<SocialPrivacyPreferences>("/social/privacy", { method: "PATCH", body: JSON.stringify(payload) }, token),
  getSocialBlockedUsers: (token: string) =>
    request<SocialBlockedUser[]>("/social/blocks", {}, token),
  blockSocialUser: (studentId: string, token: string) =>
    request<{ blocked: boolean }>(`/social/blocks/${encodeURIComponent(studentId)}`, { method: "POST" }, token),
  unblockSocialUser: (studentId: string, token: string) =>
    request<void>(`/social/blocks/${encodeURIComponent(studentId)}`, { method: "DELETE" }, token),
  submitSocialReport: (
    payload: { target_type: "post" | "comment" | "user" | "conversation" | "message"; target_id: string; reason: string; details?: string },
    token: string,
  ) =>
    request<{ report_id: string }>("/social/reports", { method: "POST", body: JSON.stringify(payload) }, token),

  // Social Messaging
  getSocialConversations: (includeArchived: boolean, token: string) =>
    request<SocialConversation[]>(`/social/conversations?include_archived=${includeArchived ? "true" : "false"}`, {}, token),
  openSocialConversation: (recipient_id: string, token: string) =>
    request<SocialConversation>("/social/conversations", { method: "POST", body: JSON.stringify({ recipient_id }) }, token),
  getSocialMessages: (conversationId: string, cursor: string | undefined, token: string) => {
    const qs = cursor ? `?cursor=${encodeURIComponent(cursor)}&limit=40` : "?limit=40";
    return request<SocialMessagesPage>(
      `/social/conversations/${encodeURIComponent(conversationId)}/messages${qs}`,
      {},
      token,
    );
  },
  sendSocialMessage: (
    conversationId: string,
    payload: { body: string; reply_to_message_id?: string | null; attachment_ids?: string[]; client_message_id?: string },
    token: string,
  ) =>
    request<SocialMessage>(
      `/social/conversations/${encodeURIComponent(conversationId)}/messages`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),
  editSocialMessage: (messageId: string, body: string, token: string) =>
    request<SocialMessage>(
      `/social/messages/${encodeURIComponent(messageId)}`,
      { method: "PATCH", body: JSON.stringify({ body }) },
      token,
    ),
  deleteSocialMessage: (messageId: string, scope: "self" | "everyone", token: string) =>
    request<void>(
      `/social/messages/${encodeURIComponent(messageId)}?scope=${scope}`,
      { method: "DELETE" },
      token,
    ),
  reactSocialMessage: (messageId: string, emoji: string, token: string) =>
    request<SocialMessage>(
      `/social/messages/${encodeURIComponent(messageId)}/reactions`,
      { method: "POST", body: JSON.stringify({ emoji }) },
      token,
    ),
  markSocialConversationRead: (conversationId: string, messageId: string | undefined, token: string) =>
    request<{ read: boolean }>(
      `/social/conversations/${encodeURIComponent(conversationId)}/read${messageId ? `?message_id=${encodeURIComponent(messageId)}` : ""}`,
      { method: "POST" },
      token,
    ),
  decideSocialMessageRequest: (conversationId: string, decision: "accept" | "decline", token: string) =>
    request<{ status: string }>(
      `/social/conversations/${encodeURIComponent(conversationId)}/request-decision`,
      { method: "POST", body: JSON.stringify({ decision }) },
      token,
    ),
  updateSocialConversationSettings: (
    conversationId: string,
    payload: { muted?: boolean; archived?: boolean },
    token: string,
  ) =>
    request<{ updated: boolean }>(
      `/social/conversations/${encodeURIComponent(conversationId)}/settings`,
      { method: "PATCH", body: JSON.stringify(payload) },
      token,
    ),

  // Social Notifications
  getSocialNotifications: (token: string) =>
    request<SocialNotificationsList>("/social/notifications", {}, token),
  markSocialNotificationRead: (notificationId: string, token: string) =>
    request<{ read: boolean }>(`/social/notifications/${encodeURIComponent(notificationId)}/read`, { method: "POST" }, token),
  markAllSocialNotificationsRead: (token: string) =>
    request<{ read: boolean }>("/social/notifications/read-all", { method: "POST" }, token),
};

