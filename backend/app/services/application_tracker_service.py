from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Literal, Optional, Union
import uuid

from app.models.m4_schemas import (
    ApplicationStage,
    COMPLETED_STAGES,
    InterviewOutcome,
    InterviewStatus,
    ReminderItem,
    ReminderUrgency,
    StageHistoryEntry,
    TrackedApplicationCreate,
    TrackedApplicationListResponse,
    TrackedApplicationMaterialsRequest,
    TrackedApplicationResponse,
    TrackedApplicationStatusUpdate,
    TrackedApplicationUpdate,
    TrackerDashboardResponse,
    TrackerRemindersResponse,
)

DEFAULT_TRACKER_DB_PATH = (
    Path(__file__).resolve().parent.parent.parent / "data" / "application_tracker.db"
)

URGENCY_SORT_ORDER = {
    ReminderUrgency.OVERDUE: 0,
    ReminderUrgency.URGENT: 1,
    ReminderUrgency.UPCOMING: 2,
    ReminderUrgency.NORMAL: 3,
}


class ApplicationTrackerService:
    """Persistent SQLite storage and analytics service for M4 Application Tracking."""

    _instances: Dict[str, "ApplicationTrackerService"] = {}

    def __init__(self, db_path: Optional[Union[str, Path]] = None):
        env_path = os.environ.get("APPLICATION_TRACKER_DB_PATH")
        resolved = Path(db_path or env_path or DEFAULT_TRACKER_DB_PATH).resolve()
        self.db_path = resolved
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @classmethod
    def get_instance(
        cls, db_path: Optional[Union[str, Path]] = None
    ) -> "ApplicationTrackerService":
        env_path = os.environ.get("APPLICATION_TRACKER_DB_PATH")
        resolved = str(Path(db_path or env_path or DEFAULT_TRACKER_DB_PATH).resolve())
        if resolved not in cls._instances:
            cls._instances[resolved] = cls(resolved)
        return cls._instances[resolved]

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tracked_applications (
                    id TEXT PRIMARY KEY,
                    job_id TEXT,
                    company_name TEXT NOT NULL,
                    role_title TEXT NOT NULL,
                    job_description TEXT DEFAULT '',
                    location TEXT DEFAULT '',
                    application_url TEXT DEFAULT '',
                    applied_date TEXT,
                    deadline_date TEXT,
                    status TEXT NOT NULL,
                    stage_history TEXT NOT NULL,
                    interview_date TEXT,
                    interview_round TEXT,
                    interview_status TEXT NOT NULL DEFAULT 'Not Scheduled',
                    interview_outcome TEXT NOT NULL DEFAULT 'Pending',
                    notes TEXT DEFAULT '',
                    follow_up_date TEXT,
                    follow_up_action TEXT DEFAULT '',
                    tailored_resume_markdown TEXT,
                    cover_letter_markdown TEXT,
                    match_score REAL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_tracker_status ON tracked_applications (status)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_tracker_deadline ON tracked_applications (deadline_date)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_tracker_updated ON tracked_applications (updated_at)"
            )
            conn.commit()

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _today_iso() -> str:
        return date.today().isoformat()

    @staticmethod
    def _parse_date(value: Optional[str]) -> Optional[date]:
        if not value:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        try:
            return date.fromisoformat(cleaned[:10])
        except ValueError:
            try:
                return datetime.fromisoformat(cleaned.replace("Z", "+00:00")).date()
            except ValueError:
                return None

    @staticmethod
    def _classify_urgency(days_remaining: Optional[int], window_days: int) -> ReminderUrgency:
        if days_remaining is None:
            return ReminderUrgency.NORMAL
        if days_remaining < 0:
            return ReminderUrgency.OVERDUE
        if days_remaining <= 2:
            return ReminderUrgency.URGENT
        if days_remaining <= window_days:
            return ReminderUrgency.UPCOMING
        return ReminderUrgency.NORMAL

    @staticmethod
    def _row_to_model(row: sqlite3.Row) -> TrackedApplicationResponse:
        raw_history = json.loads(row["stage_history"] or "[]")
        history_entries = [StageHistoryEntry.model_validate(item) for item in raw_history]
        return TrackedApplicationResponse(
            id=row["id"],
            job_id=row["job_id"],
            company_name=row["company_name"],
            role_title=row["role_title"],
            job_description=row["job_description"] or "",
            location=row["location"] or "",
            application_url=row["application_url"] or "",
            applied_date=row["applied_date"],
            deadline_date=row["deadline_date"],
            status=ApplicationStage(row["status"]),
            stage_history=history_entries,
            interview_date=row["interview_date"],
            interview_round=row["interview_round"],
            interview_status=InterviewStatus(row["interview_status"] or InterviewStatus.NOT_SCHEDULED.value),
            interview_outcome=InterviewOutcome(row["interview_outcome"] or InterviewOutcome.PENDING.value),
            notes=row["notes"] or "",
            follow_up_date=row["follow_up_date"],
            follow_up_action=row["follow_up_action"] or "",
            tailored_resume_markdown=row["tailored_resume_markdown"],
            cover_letter_markdown=row["cover_letter_markdown"],
            match_score=row["match_score"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create_application(
        self, payload: TrackedApplicationCreate
    ) -> TrackedApplicationResponse:
        app_id = str(uuid.uuid4())
        now_iso = self._now_iso()
        applied_date = payload.applied_date
        if payload.status == ApplicationStage.APPLIED and not applied_date:
            applied_date = self._today_iso()

        initial_note = payload.status_note or f"Application added with stage '{payload.status.value}'."
        initial_history = [
            StageHistoryEntry(
                previous_stage=None,
                new_stage=payload.status,
                changed_at=now_iso,
                note=initial_note,
            ).model_dump()
        ]

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO tracked_applications (
                    id, job_id, company_name, role_title, job_description, location,
                    application_url, applied_date, deadline_date, status, stage_history,
                    interview_date, interview_round, interview_status, interview_outcome,
                    notes, follow_up_date, follow_up_action,
                    tailored_resume_markdown, cover_letter_markdown, match_score,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    app_id,
                    payload.job_id,
                    payload.company_name.strip(),
                    payload.role_title.strip(),
                    payload.job_description or "",
                    payload.location or "",
                    payload.application_url or "",
                    applied_date,
                    payload.deadline_date,
                    payload.status.value,
                    json.dumps(initial_history),
                    payload.interview_date,
                    payload.interview_round,
                    payload.interview_status.value,
                    payload.interview_outcome.value,
                    payload.notes or "",
                    payload.follow_up_date,
                    payload.follow_up_action or "",
                    payload.tailored_resume_markdown,
                    payload.cover_letter_markdown,
                    payload.match_score,
                    now_iso,
                    now_iso,
                ),
            )
            conn.commit()

        created = self.get_application(app_id)
        if not created:
            raise RuntimeError("Failed to retrieve newly created application.")
        return created

    def get_application(self, app_id: str) -> Optional[TrackedApplicationResponse]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM tracked_applications WHERE id = ?",
                (app_id,),
            ).fetchone()
        return self._row_to_model(row) if row else None

    def list_applications(
        self,
        search: Optional[str] = None,
        status: Optional[ApplicationStage] = None,
        lifecycle: Literal["all", "active", "completed"] = "all",
        deadline_before: Optional[str] = None,
        deadline_after: Optional[str] = None,
        applied_after: Optional[str] = None,
        applied_before: Optional[str] = None,
        sort_by: Literal["updated_at", "deadline_date", "applied_date", "company_name"] = "updated_at",
        sort_order: Literal["asc", "desc"] = "desc",
    ) -> TrackedApplicationListResponse:
        clauses: List[str] = []
        params: List[Any] = []

        if search and search.strip():
            pattern = f"%{search.strip().lower()}%"
            clauses.append(
                "(LOWER(company_name) LIKE ? OR LOWER(role_title) LIKE ? OR LOWER(COALESCE(notes, '')) LIKE ?)"
            )
            params.extend([pattern, pattern, pattern])

        if status is not None:
            clauses.append("status = ?")
            params.append(status.value)

        completed_values = tuple(s.value for s in COMPLETED_STAGES)
        if lifecycle == "active":
            placeholders = ", ".join(["?"] * len(completed_values))
            clauses.append(f"status NOT IN ({placeholders})")
            params.extend(completed_values)
        elif lifecycle == "completed":
            placeholders = ", ".join(["?"] * len(completed_values))
            clauses.append(f"status IN ({placeholders})")
            params.extend(completed_values)

        if deadline_after:
            clauses.append("deadline_date IS NOT NULL AND substr(deadline_date, 1, 10) >= ?")
            params.append(deadline_after[:10])

        if deadline_before:
            clauses.append("deadline_date IS NOT NULL AND substr(deadline_date, 1, 10) <= ?")
            params.append(deadline_before[:10])

        if applied_after:
            clauses.append("applied_date IS NOT NULL AND substr(applied_date, 1, 10) >= ?")
            params.append(applied_after[:10])

        if applied_before:
            clauses.append("applied_date IS NOT NULL AND substr(applied_date, 1, 10) <= ?")
            params.append(applied_before[:10])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        direction = "ASC" if sort_order == "asc" else "DESC"

        if sort_by in ("deadline_date", "applied_date"):
            order_sql = (
                f"ORDER BY CASE WHEN {sort_by} IS NULL OR {sort_by} = '' THEN 1 ELSE 0 END, "
                f"{sort_by} {direction}, updated_at DESC"
            )
        elif sort_by == "company_name":
            order_sql = f"ORDER BY LOWER(company_name) {direction}, updated_at DESC"
        else:
            order_sql = f"ORDER BY updated_at {direction}"

        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM tracked_applications {where_sql} {order_sql}",
                params,
            ).fetchall()

        items = [self._row_to_model(r) for r in rows]
        return TrackedApplicationListResponse(total=len(items), items=items)

    def update_application(
        self, app_id: str, payload: TrackedApplicationUpdate
    ) -> Optional[TrackedApplicationResponse]:
        existing = self.get_application(app_id)
        if not existing:
            return None

        updates = payload.model_dump(exclude_unset=True)
        now_iso = self._now_iso()

        status_note = updates.pop("status_note", None)
        new_status = updates.get("status")
        history = [entry.model_dump() for entry in existing.stage_history]

        if new_status is not None and new_status != existing.status:
            history.append(
                StageHistoryEntry(
                    previous_stage=existing.status.value,
                    new_stage=new_status,
                    changed_at=now_iso,
                    note=status_note,
                ).model_dump()
            )
            if new_status == ApplicationStage.APPLIED and not updates.get("applied_date") and not existing.applied_date:
                updates["applied_date"] = self._today_iso()

        column_values: Dict[str, Any] = {}
        allowed_fields = {
            "job_id",
            "company_name",
            "role_title",
            "job_description",
            "location",
            "application_url",
            "applied_date",
            "deadline_date",
            "status",
            "interview_date",
            "interview_round",
            "interview_status",
            "interview_outcome",
            "notes",
            "follow_up_date",
            "follow_up_action",
            "tailored_resume_markdown",
            "cover_letter_markdown",
            "match_score",
        }
        for key, value in updates.items():
            if key not in allowed_fields:
                continue
            if isinstance(value, (ApplicationStage, InterviewStatus, InterviewOutcome)):
                column_values[key] = value.value
            elif key in ("company_name", "role_title") and isinstance(value, str):
                column_values[key] = value.strip()
            else:
                column_values[key] = value

        column_values["stage_history"] = json.dumps(history)
        column_values["updated_at"] = now_iso

        assignments = ", ".join(f"{col} = ?" for col in column_values.keys())
        params = list(column_values.values()) + [app_id]

        with self._connect() as conn:
            conn.execute(
                f"UPDATE tracked_applications SET {assignments} WHERE id = ?",
                params,
            )
            conn.commit()

        return self.get_application(app_id)

    def transition_status(
        self, app_id: str, payload: TrackedApplicationStatusUpdate
    ) -> Optional[TrackedApplicationResponse]:
        existing = self.get_application(app_id)
        if not existing:
            return None

        now_iso = self._now_iso()
        history = [entry.model_dump() for entry in existing.stage_history]
        history.append(
            StageHistoryEntry(
                previous_stage=existing.status.value,
                new_stage=payload.new_stage,
                changed_at=now_iso,
                note=payload.note,
            ).model_dump()
        )

        applied_date = existing.applied_date
        if payload.new_stage == ApplicationStage.APPLIED and not applied_date:
            applied_date = self._today_iso()

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE tracked_applications
                SET status = ?, applied_date = ?, stage_history = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    payload.new_stage.value,
                    applied_date,
                    json.dumps(history),
                    now_iso,
                    app_id,
                ),
            )
            conn.commit()

        return self.get_application(app_id)

    def attach_materials(
        self, app_id: str, payload: TrackedApplicationMaterialsRequest
    ) -> Optional[TrackedApplicationResponse]:
        existing = self.get_application(app_id)
        if not existing:
            return None

        now_iso = self._now_iso()
        resume_md = (
            payload.tailored_resume_markdown
            if payload.tailored_resume_markdown is not None
            else existing.tailored_resume_markdown
        )
        cover_md = (
            payload.cover_letter_markdown
            if payload.cover_letter_markdown is not None
            else existing.cover_letter_markdown
        )

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE tracked_applications
                SET tailored_resume_markdown = ?, cover_letter_markdown = ?, updated_at = ?
                WHERE id = ?
                """,
                (resume_md, cover_md, now_iso, app_id),
            )
            conn.commit()

        return self.get_application(app_id)

    def delete_application(self, app_id: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM tracked_applications WHERE id = ?",
                (app_id,),
            )
            conn.commit()
            return cursor.rowcount > 0

    def get_dashboard(
        self, reference_date: Optional[date] = None
    ) -> TrackerDashboardResponse:
        today = reference_date or date.today()
        all_apps = self.list_applications(sort_by="updated_at", sort_order="desc").items

        stage_breakdown: Dict[str, int] = {stage.value: 0 for stage in ApplicationStage}
        active_count = 0
        completed_count = 0
        upcoming_deadlines_count = 0
        overdue_deadlines_count = 0
        interviews_scheduled_count = 0
        interviews_completed_count = 0
        offers_count = 0
        rejected_count = 0
        withdrawn_count = 0

        for app in all_apps:
            stage_breakdown[app.status.value] = stage_breakdown.get(app.status.value, 0) + 1
            is_completed = app.status in COMPLETED_STAGES

            if is_completed:
                completed_count += 1
            else:
                active_count += 1
                parsed_deadline = self._parse_date(app.deadline_date)
                if parsed_deadline is not None:
                    days_rem = (parsed_deadline - today).days
                    if days_rem < 0:
                        overdue_deadlines_count += 1
                    elif days_rem <= 7:
                        upcoming_deadlines_count += 1

            if (not is_completed) and (
                app.status == ApplicationStage.INTERVIEW_SCHEDULED
                or app.interview_status == InterviewStatus.SCHEDULED
            ):
                interviews_scheduled_count += 1

            if (
                app.status == ApplicationStage.INTERVIEW_COMPLETED
                or app.interview_status == InterviewStatus.COMPLETED
            ):
                interviews_completed_count += 1

            if app.status == ApplicationStage.OFFER_RECEIVED:
                offers_count += 1
            elif app.status == ApplicationStage.REJECTED:
                rejected_count += 1
            elif app.status == ApplicationStage.WITHDRAWN:
                withdrawn_count += 1

        return TrackerDashboardResponse(
            total_applications=len(all_apps),
            active_applications=active_count,
            completed_applications=completed_count,
            upcoming_deadlines_count=upcoming_deadlines_count,
            overdue_deadlines_count=overdue_deadlines_count,
            interviews_scheduled_count=interviews_scheduled_count,
            interviews_completed_count=interviews_completed_count,
            offers_received_count=offers_count,
            rejected_count=rejected_count,
            withdrawn_count=withdrawn_count,
            stage_breakdown=stage_breakdown,
            recent_activity=all_apps[:5],
        )

    def get_reminders(
        self, window_days: int = 7, reference_date: Optional[date] = None
    ) -> TrackerRemindersResponse:
        today = reference_date or date.today()
        all_apps = self.list_applications(sort_by="updated_at", sort_order="desc").items

        upcoming_deadlines: List[ReminderItem] = []
        scheduled_interviews: List[ReminderItem] = []
        follow_up_actions: List[ReminderItem] = []
        pending_applications: List[ReminderItem] = []

        non_submitted_stages = {
            ApplicationStage.SAVED,
            ApplicationStage.PLANNING_TO_APPLY,
        }

        for app in all_apps:
            is_completed = app.status in COMPLETED_STAGES
            if is_completed:
                continue

            # 1. Upcoming / overdue application deadlines for non-submitted apps
            if app.status in non_submitted_stages:
                deadline = self._parse_date(app.deadline_date)
                if deadline is not None:
                    days_rem = (deadline - today).days
                    if days_rem <= window_days:
                        urgency = self._classify_urgency(days_rem, window_days)
                        if days_rem < 0:
                            msg = (
                                f"Deadline passed {abs(days_rem)} day(s) ago ({app.deadline_date}). "
                                "Submit or archive this role."
                            )
                        elif days_rem == 0:
                            msg = f"Application deadline is today ({app.deadline_date})."
                        else:
                            msg = (
                                f"Application deadline in {days_rem} day(s) ({app.deadline_date})."
                            )
                        upcoming_deadlines.append(
                            ReminderItem(
                                application_id=app.id,
                                company_name=app.company_name,
                                role_title=app.role_title,
                                category="upcoming_deadline",
                                due_date=app.deadline_date,
                                days_remaining=days_rem,
                                urgency=urgency,
                                message=msg,
                            )
                        )

            # 2. Scheduled interviews within window (or overdue/unscheduled date if marked Scheduled)
            if app.interview_status == InterviewStatus.SCHEDULED:
                iv_date = self._parse_date(app.interview_date)
                days_rem = (iv_date - today).days if iv_date is not None else None
                if days_rem is None or days_rem <= window_days:
                    urgency = self._classify_urgency(days_rem, window_days)
                    round_label = f" ({app.interview_round})" if app.interview_round else ""
                    if days_rem is None:
                        msg = f"Interview{round_label} marked Scheduled — add an interview date."
                    elif days_rem < 0:
                        msg = (
                            f"Scheduled interview{round_label} was {abs(days_rem)} day(s) ago "
                            f"({app.interview_date}) — update interview status/outcome."
                        )
                    elif days_rem == 0:
                        msg = f"Interview{round_label} scheduled for today ({app.interview_date})."
                    else:
                        msg = f"Interview{round_label} in {days_rem} day(s) ({app.interview_date})."
                    scheduled_interviews.append(
                        ReminderItem(
                            application_id=app.id,
                            company_name=app.company_name,
                            role_title=app.role_title,
                            category="scheduled_interview",
                            due_date=app.interview_date,
                            days_remaining=days_rem,
                            urgency=urgency,
                            message=msg,
                        )
                    )

            # 3. Follow-up actions due or within window
            fu_date = self._parse_date(app.follow_up_date)
            if fu_date is not None:
                days_rem = (fu_date - today).days
                if days_rem <= window_days:
                    urgency = self._classify_urgency(days_rem, window_days)
                    action_text = (app.follow_up_action or "").strip() or "Send follow-up message"
                    if days_rem < 0:
                        msg = f"Overdue follow-up ({abs(days_rem)} day(s)): {action_text}."
                    elif days_rem == 0:
                        msg = f"Follow-up due today: {action_text}."
                    else:
                        msg = f"Follow-up in {days_rem} day(s): {action_text}."
                    follow_up_actions.append(
                        ReminderItem(
                            application_id=app.id,
                            company_name=app.company_name,
                            role_title=app.role_title,
                            category="follow_up_action",
                            due_date=app.follow_up_date,
                            days_remaining=days_rem,
                            urgency=urgency,
                            message=msg,
                        )
                    )

            # 4. Pending applications (Saved or Planning to apply) needing submission action
            if app.status in non_submitted_stages:
                deadline = self._parse_date(app.deadline_date)
                days_rem = (deadline - today).days if deadline is not None else None
                urgency = self._classify_urgency(days_rem, window_days)
                if app.deadline_date:
                    msg = f"Status '{app.status.value}' — target deadline {app.deadline_date}."
                else:
                    msg = f"Status '{app.status.value}' — prepare materials and submit application."
                pending_applications.append(
                    ReminderItem(
                        application_id=app.id,
                        company_name=app.company_name,
                        role_title=app.role_title,
                        category="pending_application",
                        due_date=app.deadline_date,
                        days_remaining=days_rem,
                        urgency=urgency,
                        message=msg,
                    )
                )

        def sort_key(item: ReminderItem):
            return (
                URGENCY_SORT_ORDER[item.urgency],
                item.days_remaining if item.days_remaining is not None else 999999,
                item.company_name.lower(),
            )

        upcoming_deadlines.sort(key=sort_key)
        scheduled_interviews.sort(key=sort_key)
        follow_up_actions.sort(key=sort_key)
        pending_applications.sort(key=sort_key)

        total = (
            len(upcoming_deadlines)
            + len(scheduled_interviews)
            + len(follow_up_actions)
            + len(pending_applications)
        )

        return TrackerRemindersResponse(
            window_days=window_days,
            total_reminders=total,
            upcoming_deadlines=upcoming_deadlines,
            scheduled_interviews=scheduled_interviews,
            follow_up_actions=follow_up_actions,
            pending_applications=pending_applications,
        )
