export type ApplicationStage =
  | "Saved"
  | "Planning to apply"
  | "Applied"
  | "Application under review"
  | "Shortlisted"
  | "Interview scheduled"
  | "Interview completed"
  | "Offer received"
  | "Rejected"
  | "Withdrawn";

export const ALL_APPLICATION_STAGES: ApplicationStage[] = [
  "Saved",
  "Planning to apply",
  "Applied",
  "Application under review",
  "Shortlisted",
  "Interview scheduled",
  "Interview completed",
  "Offer received",
  "Rejected",
  "Withdrawn",
];

export const COMPLETED_APPLICATION_STAGES: ApplicationStage[] = [
  "Offer received",
  "Rejected",
  "Withdrawn",
];

export type InterviewStatus =
  | "Not Scheduled"
  | "Scheduled"
  | "Completed"
  | "Cancelled";

export const ALL_INTERVIEW_STATUSES: InterviewStatus[] = [
  "Not Scheduled",
  "Scheduled",
  "Completed",
  "Cancelled",
];

export type InterviewOutcome =
  | "Pending"
  | "Passed"
  | "Failed"
  | "No Response";

export const ALL_INTERVIEW_OUTCOMES: InterviewOutcome[] = [
  "Pending",
  "Passed",
  "Failed",
  "No Response",
];

export type ReminderUrgency = "overdue" | "urgent" | "upcoming" | "normal";

export type ReminderCategory =
  | "upcoming_deadline"
  | "scheduled_interview"
  | "follow_up_action"
  | "pending_application";

export interface StageHistoryEntry {
  previous_stage: string | null;
  new_stage: ApplicationStage;
  changed_at: string;
  note?: string | null;
}

export interface ApplicationRecord {
  id: string;
  job_id?: string | null;
  company_name: string;
  role_title: string;
  job_description?: string;
  location?: string;
  application_url?: string;
  applied_date?: string | null;
  deadline_date?: string | null;
  status: ApplicationStage;
  stage_history: StageHistoryEntry[];
  interview_date?: string | null;
  interview_round?: string | null;
  interview_status: InterviewStatus;
  interview_outcome: InterviewOutcome;
  notes?: string;
  follow_up_date?: string | null;
  follow_up_action?: string;
  tailored_resume_markdown?: string | null;
  cover_letter_markdown?: string | null;
  match_score?: number | null;
  created_at: string;
  updated_at: string;
}

export interface TrackedApplicationCreate {
  job_id?: string | null;
  company_name: string;
  role_title: string;
  job_description?: string;
  location?: string;
  application_url?: string;
  applied_date?: string | null;
  deadline_date?: string | null;
  status?: ApplicationStage;
  status_note?: string | null;
  interview_date?: string | null;
  interview_round?: string | null;
  interview_status?: InterviewStatus;
  interview_outcome?: InterviewOutcome;
  notes?: string;
  follow_up_date?: string | null;
  follow_up_action?: string;
  tailored_resume_markdown?: string | null;
  cover_letter_markdown?: string | null;
  match_score?: number | null;
}

export interface TrackedApplicationUpdate {
  job_id?: string | null;
  company_name?: string;
  role_title?: string;
  job_description?: string;
  location?: string;
  application_url?: string;
  applied_date?: string | null;
  deadline_date?: string | null;
  status?: ApplicationStage;
  status_note?: string | null;
  interview_date?: string | null;
  interview_round?: string | null;
  interview_status?: InterviewStatus;
  interview_outcome?: InterviewOutcome;
  notes?: string;
  follow_up_date?: string | null;
  follow_up_action?: string;
  tailored_resume_markdown?: string | null;
  cover_letter_markdown?: string | null;
  match_score?: number | null;
}

export interface TrackedApplicationStatusUpdate {
  new_stage: ApplicationStage;
  note?: string | null;
}

export interface TrackedApplicationMaterialsRequest {
  tailored_resume_markdown?: string | null;
  cover_letter_markdown?: string | null;
}

export interface TrackedApplicationListResponse {
  total: number;
  items: ApplicationRecord[];
}

export interface TrackerDashboardResponse {
  total_applications: number;
  active_applications: number;
  completed_applications: number;
  upcoming_deadlines_count: number;
  overdue_deadlines_count: number;
  interviews_scheduled_count: number;
  interviews_completed_count: number;
  offers_received_count: number;
  rejected_count: number;
  withdrawn_count: number;
  stage_breakdown: Record<string, number>;
  recent_activity: ApplicationRecord[];
}

export interface ReminderItem {
  application_id: string;
  company_name: string;
  role_title: string;
  category: ReminderCategory;
  due_date?: string | null;
  days_remaining?: number | null;
  urgency: ReminderUrgency;
  message: string;
}

export interface TrackerRemindersResponse {
  window_days: number;
  total_reminders: number;
  upcoming_deadlines: ReminderItem[];
  scheduled_interviews: ReminderItem[];
  follow_up_actions: ReminderItem[];
  pending_applications: ReminderItem[];
}

export interface ApplicationListQueryParams {
  search?: string;
  status?: ApplicationStage | "";
  lifecycle?: "all" | "active" | "completed";
  deadline_before?: string;
  deadline_after?: string;
  applied_after?: string;
  applied_before?: string;
  sort_by?: "updated_at" | "deadline_date" | "applied_date" | "company_name";
  sort_order?: "asc" | "desc";
}

export const STAGE_STYLE_META: Record<
  ApplicationStage,
  { badgeClass: string; barColor: string }
> = {
  Saved: {
    badgeClass:
      "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
    barColor: "bg-slate-400",
  },
  "Planning to apply": {
    badgeClass:
      "bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/50 dark:text-sky-300 dark:border-sky-800",
    barColor: "bg-sky-400",
  },
  Applied: {
    badgeClass:
      "bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/50 dark:text-indigo-300 dark:border-indigo-800",
    barColor: "bg-indigo-500",
  },
  "Application under review": {
    badgeClass:
      "bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/50 dark:text-blue-300 dark:border-blue-800",
    barColor: "bg-blue-500",
  },
  Shortlisted: {
    badgeClass:
      "bg-violet-50 text-violet-700 border-violet-200 dark:bg-violet-950/50 dark:text-violet-300 dark:border-violet-800",
    barColor: "bg-violet-500",
  },
  "Interview scheduled": {
    badgeClass:
      "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800",
    barColor: "bg-amber-500",
  },
  "Interview completed": {
    badgeClass:
      "bg-orange-50 text-orange-700 border-orange-200 dark:bg-orange-950/50 dark:text-orange-300 dark:border-orange-800",
    barColor: "bg-orange-500",
  },
  "Offer received": {
    badgeClass:
      "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800",
    barColor: "bg-emerald-500",
  },
  Rejected: {
    badgeClass:
      "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800",
    barColor: "bg-rose-500",
  },
  Withdrawn: {
    badgeClass:
      "bg-zinc-100 text-zinc-600 border-zinc-200 dark:bg-zinc-800 dark:text-zinc-400 dark:border-zinc-700",
    barColor: "bg-zinc-400",
  },
};
