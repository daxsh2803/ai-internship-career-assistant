from enum import Enum
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class ApplicationStage(str, Enum):
    SAVED = "Saved"
    PLANNING_TO_APPLY = "Planning to apply"
    APPLIED = "Applied"
    APPLICATION_UNDER_REVIEW = "Application under review"
    SHORTLISTED = "Shortlisted"
    INTERVIEW_SCHEDULED = "Interview scheduled"
    INTERVIEW_COMPLETED = "Interview completed"
    OFFER_RECEIVED = "Offer received"
    REJECTED = "Rejected"
    WITHDRAWN = "Withdrawn"


COMPLETED_STAGES = {
    ApplicationStage.OFFER_RECEIVED,
    ApplicationStage.REJECTED,
    ApplicationStage.WITHDRAWN,
}


class InterviewStatus(str, Enum):
    NOT_SCHEDULED = "Not Scheduled"
    SCHEDULED = "Scheduled"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"


class InterviewOutcome(str, Enum):
    PENDING = "Pending"
    PASSED = "Passed"
    FAILED = "Failed"
    NO_RESPONSE = "No Response"


class ReminderUrgency(str, Enum):
    OVERDUE = "overdue"
    URGENT = "urgent"
    UPCOMING = "upcoming"
    NORMAL = "normal"


class StageHistoryEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    previous_stage: Optional[str] = None
    new_stage: ApplicationStage
    changed_at: str
    note: Optional[str] = None


class TrackedApplicationCreate(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: Optional[str] = None
    company_name: str = Field(..., min_length=1, max_length=255)
    role_title: str = Field(..., min_length=1, max_length=255)
    job_description: Optional[str] = ""
    location: Optional[str] = ""
    application_url: Optional[str] = ""
    applied_date: Optional[str] = None
    deadline_date: Optional[str] = None
    status: ApplicationStage = ApplicationStage.SAVED
    status_note: Optional[str] = None
    interview_date: Optional[str] = None
    interview_round: Optional[str] = None
    interview_status: InterviewStatus = InterviewStatus.NOT_SCHEDULED
    interview_outcome: InterviewOutcome = InterviewOutcome.PENDING
    notes: Optional[str] = ""
    follow_up_date: Optional[str] = None
    follow_up_action: Optional[str] = ""
    tailored_resume_markdown: Optional[str] = None
    cover_letter_markdown: Optional[str] = None
    match_score: Optional[float] = Field(default=None, ge=0.0, le=100.0)


class TrackedApplicationUpdate(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: Optional[str] = None
    company_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    role_title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    job_description: Optional[str] = None
    location: Optional[str] = None
    application_url: Optional[str] = None
    applied_date: Optional[str] = None
    deadline_date: Optional[str] = None
    status: Optional[ApplicationStage] = None
    status_note: Optional[str] = None
    interview_date: Optional[str] = None
    interview_round: Optional[str] = None
    interview_status: Optional[InterviewStatus] = None
    interview_outcome: Optional[InterviewOutcome] = None
    notes: Optional[str] = None
    follow_up_date: Optional[str] = None
    follow_up_action: Optional[str] = None
    tailored_resume_markdown: Optional[str] = None
    cover_letter_markdown: Optional[str] = None
    match_score: Optional[float] = Field(default=None, ge=0.0, le=100.0)


class TrackedApplicationStatusUpdate(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    new_stage: ApplicationStage
    note: Optional[str] = None


class TrackedApplicationMaterialsRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tailored_resume_markdown: Optional[str] = None
    cover_letter_markdown: Optional[str] = None


class TrackedApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: Optional[str] = None
    company_name: str
    role_title: str
    job_description: Optional[str] = ""
    location: Optional[str] = ""
    application_url: Optional[str] = ""
    applied_date: Optional[str] = None
    deadline_date: Optional[str] = None
    status: ApplicationStage
    stage_history: List[StageHistoryEntry] = Field(default_factory=list)
    interview_date: Optional[str] = None
    interview_round: Optional[str] = None
    interview_status: InterviewStatus
    interview_outcome: InterviewOutcome
    notes: Optional[str] = ""
    follow_up_date: Optional[str] = None
    follow_up_action: Optional[str] = ""
    tailored_resume_markdown: Optional[str] = None
    cover_letter_markdown: Optional[str] = None
    match_score: Optional[float] = None
    created_at: str
    updated_at: str


class TrackedApplicationListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total: int
    items: List[TrackedApplicationResponse] = Field(default_factory=list)


class TrackerDashboardResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_applications: int
    active_applications: int
    completed_applications: int
    upcoming_deadlines_count: int
    overdue_deadlines_count: int
    interviews_scheduled_count: int
    interviews_completed_count: int
    offers_received_count: int
    rejected_count: int
    withdrawn_count: int
    stage_breakdown: Dict[str, int] = Field(default_factory=dict)
    recent_activity: List[TrackedApplicationResponse] = Field(default_factory=list)


class ReminderItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    application_id: str
    company_name: str
    role_title: str
    category: Literal[
        "upcoming_deadline",
        "scheduled_interview",
        "follow_up_action",
        "pending_application",
    ]
    due_date: Optional[str] = None
    days_remaining: Optional[int] = None
    urgency: ReminderUrgency
    message: str


class TrackerRemindersResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    window_days: int
    total_reminders: int
    upcoming_deadlines: List[ReminderItem] = Field(default_factory=list)
    scheduled_interviews: List[ReminderItem] = Field(default_factory=list)
    follow_up_actions: List[ReminderItem] = Field(default_factory=list)
    pending_applications: List[ReminderItem] = Field(default_factory=list)
