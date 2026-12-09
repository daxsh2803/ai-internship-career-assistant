"use client";

import React from "react";
import {
  Building2,
  MapPin,
  Calendar,
  Clock,
  FileText,
  Mail,
  Trash2,
  ExternalLink,
  SlidersHorizontal,
} from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import {
  ALL_APPLICATION_STAGES,
  ApplicationRecord,
  ApplicationStage,
  STAGE_STYLE_META,
} from "@/lib/m4-types";

interface ApplicationsListProps {
  applications: ApplicationRecord[];
  isLoading: boolean;
  onStatusChange: (appId: string, newStage: ApplicationStage) => Promise<void>;
  onSelectApplication: (app: ApplicationRecord) => void;
  onDeleteApplication: (appId: string) => Promise<void>;
}

function getDeadlineBadge(deadline?: string | null, status?: ApplicationStage) {
  if (!deadline) return null;
  if (
    status === "Offer received" ||
    status === "Rejected" ||
    status === "Withdrawn"
  ) {
    return (
      <span className="text-[11px] text-slate-500 dark:text-slate-400 font-mono">
        {deadline.slice(0, 10)}
      </span>
    );
  }

  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const dlDate = new Date(deadline.slice(0, 10) + "T00:00:00");
  const diffDays = Math.round(
    (dlDate.getTime() - today.getTime()) / (1000 * 60 * 60 * 24)
  );

  if (diffDays < 0) {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 text-rose-700 border border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800">
        <Clock className="w-3 h-3" />
        Overdue ({deadline.slice(0, 10)})
      </span>
    );
  }
  if (diffDays <= 2) {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800 border border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800">
        <Clock className="w-3 h-3" />
        {diffDays === 0 ? "Due Today" : `${diffDays}d left`} ({deadline.slice(0, 10)})
      </span>
    );
  }
  if (diffDays <= 7) {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200 dark:bg-indigo-950/50 dark:text-indigo-300 dark:border-indigo-800">
        {diffDays}d left ({deadline.slice(0, 10)})
      </span>
    );
  }

  return (
    <span className="text-[11px] text-slate-600 dark:text-slate-300 font-mono">
      {deadline.slice(0, 10)}
    </span>
  );
}

export const ApplicationsList: React.FC<ApplicationsListProps> = ({
  applications,
  isLoading,
  onStatusChange,
  onSelectApplication,
  onDeleteApplication,
}) => {
  if (isLoading && applications.length === 0) {
    return (
      <Card className="p-8 text-center text-xs text-slate-500 border-slate-200 dark:border-slate-800">
        Loading tracked applications...
      </Card>
    );
  }

  if (applications.length === 0) {
    return (
      <Card className="p-10 text-center space-y-2 border-slate-200 dark:border-slate-800">
        <div className="text-sm font-bold text-slate-800 dark:text-slate-200">
          No applications match the current filters
        </div>
        <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">
          Click &ldquo;+ Add Application&rdquo; above or save roles directly from Semantic Search, AI Job Matches, or the Resume Customizer.
        </p>
      </Card>
    );
  }

  return (
    <Card className="border-slate-200 dark:border-slate-800 overflow-hidden shadow-xs">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 dark:divide-slate-800 text-xs">
          <thead className="bg-slate-50 dark:bg-slate-900/70 text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            <tr>
              <th className="px-4 py-3 text-left">Company & Role</th>
              <th className="px-4 py-3 text-left">Stage</th>
              <th className="px-4 py-3 text-left">Applied / Deadline</th>
              <th className="px-4 py-3 text-left">Interview</th>
              <th className="px-4 py-3 text-left">Materials</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>

          <tbody className="divide-y divide-slate-100 dark:divide-slate-800 bg-white dark:bg-slate-950">
            {applications.map((app) => {
              const stageMeta = STAGE_STYLE_META[app.status];
              return (
                <tr
                  key={app.id}
                  className="hover:bg-slate-50/80 dark:hover:bg-slate-900/50 transition-colors"
                >
                  {/* Company & Role */}
                  <td className="px-4 py-3.5 align-top max-w-[260px]">
                    <div className="space-y-1">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <span className="font-bold text-slate-900 dark:text-white text-xs sm:text-sm">
                          {app.role_title}
                        </span>
                        {typeof app.match_score === "number" && (
                          <span className="px-1.5 py-0.2 rounded bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-[10px] font-bold">
                            {app.match_score.toFixed(1)}% Fit
                          </span>
                        )}
                      </div>

                      <div className="flex items-center gap-2 text-[11px] text-slate-600 dark:text-slate-400 flex-wrap">
                        <span className="inline-flex items-center gap-1 font-semibold text-slate-700 dark:text-slate-300">
                          <Building2 className="w-3 h-3 text-slate-400" />
                          {app.company_name}
                        </span>
                        {app.location && (
                          <span className="inline-flex items-center gap-1">
                            <MapPin className="w-3 h-3 text-slate-400" />
                            {app.location}
                          </span>
                        )}
                        {app.application_url && (
                          <a
                            href={app.application_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-0.5 text-indigo-600 dark:text-indigo-400 hover:underline"
                          >
                            Portal
                            <ExternalLink className="w-2.5 h-2.5" />
                          </a>
                        )}
                      </div>
                    </div>
                  </td>

                  {/* Inline Stage Dropdown */}
                  <td className="px-4 py-3.5 align-top">
                    <select
                      aria-label={`Stage for ${app.company_name}`}
                      value={app.status}
                      onChange={(e) =>
                        onStatusChange(app.id, e.target.value as ApplicationStage)
                      }
                      className={`px-2.5 py-1 rounded-lg border text-[11px] font-semibold focus:outline-none focus:ring-2 focus:ring-indigo-500 cursor-pointer ${stageMeta.badgeClass}`}
                    >
                      {ALL_APPLICATION_STAGES.map((stage) => (
                        <option
                          key={stage}
                          value={stage}
                          className="bg-white dark:bg-slate-900 text-slate-900 dark:text-white"
                        >
                          {stage}
                        </option>
                      ))}
                    </select>
                  </td>

                  {/* Applied & Deadline Dates */}
                  <td className="px-4 py-3.5 align-top space-y-1">
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">
                      <span className="font-semibold">Applied:</span>{" "}
                      <span className="font-mono">
                        {app.applied_date ? app.applied_date.slice(0, 10) : "—"}
                      </span>
                    </div>
                    <div className="flex items-center gap-1 flex-wrap">
                      <span className="text-[11px] font-semibold text-slate-500 dark:text-slate-400">
                        Deadline:
                      </span>
                      {getDeadlineBadge(app.deadline_date, app.status) || (
                        <span className="text-[11px] text-slate-400">—</span>
                      )}
                    </div>
                  </td>

                  {/* Interview Info */}
                  <td className="px-4 py-3.5 align-top space-y-1">
                    {app.interview_status !== "Not Scheduled" || app.interview_date ? (
                      <div className="space-y-1">
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-violet-50 dark:bg-violet-950/50 border border-violet-200 dark:border-violet-800 text-violet-700 dark:text-violet-300 text-[10px] font-semibold">
                          <Calendar className="w-3 h-3" />
                          {app.interview_round || app.interview_status}
                        </span>
                        {app.interview_date && (
                          <div className="text-[11px] font-mono text-slate-600 dark:text-slate-300">
                            {app.interview_date.slice(0, 10)}
                          </div>
                        )}
                      </div>
                    ) : (
                      <span className="text-[11px] text-slate-400">Not scheduled</span>
                    )}
                  </td>

                  {/* Attached Materials Indicators */}
                  <td className="px-4 py-3.5 align-top">
                    <div className="flex flex-wrap gap-1">
                      {app.tailored_resume_markdown && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-indigo-50 dark:bg-indigo-950/50 border border-indigo-200 dark:border-indigo-800 text-indigo-700 dark:text-indigo-300 text-[10px] font-semibold">
                          <FileText className="w-3 h-3" />
                          Resume
                        </span>
                      )}
                      {app.cover_letter_markdown && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-[10px] font-semibold">
                          <Mail className="w-3 h-3" />
                          Cover Letter
                        </span>
                      )}
                      {!app.tailored_resume_markdown &&
                        !app.cover_letter_markdown && (
                          <span className="text-[11px] text-slate-400">None</span>
                        )}
                    </div>
                  </td>

                  {/* Actions */}
                  <td className="px-4 py-3.5 align-top text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => onSelectApplication(app)}
                        className="text-xs px-2.5 py-1 h-auto"
                      >
                        <SlidersHorizontal className="w-3 h-3 mr-1" />
                        Manage
                      </Button>
                      <button
                        type="button"
                        aria-label={`Delete ${app.company_name}`}
                        onClick={() => onDeleteApplication(app.id)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition-colors"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Card>
  );
};
