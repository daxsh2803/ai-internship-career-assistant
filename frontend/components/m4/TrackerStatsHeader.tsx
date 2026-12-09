"use client";

import React from "react";
import {
  Briefcase,
  Activity,
  Clock,
  Calendar,
  Award,
  XCircle,
  AlertTriangle,
} from "lucide-react";
import { Card, CardContent } from "@/components/ui/Card";
import {
  ALL_APPLICATION_STAGES,
  ApplicationStage,
  STAGE_STYLE_META,
  TrackerDashboardResponse,
} from "@/lib/m4-types";

interface TrackerStatsHeaderProps {
  dashboard: TrackerDashboardResponse | null;
  onSelectStageFilter?: (stage: ApplicationStage | "") => void;
}

export const TrackerStatsHeader: React.FC<TrackerStatsHeaderProps> = ({
  dashboard,
  onSelectStageFilter,
}) => {
  const total = dashboard?.total_applications ?? 0;
  const active = dashboard?.active_applications ?? 0;
  const upcomingDeadlines = dashboard?.upcoming_deadlines_count ?? 0;
  const overdueDeadlines = dashboard?.overdue_deadlines_count ?? 0;
  const interviewsScheduled = dashboard?.interviews_scheduled_count ?? 0;
  const offersReceived = dashboard?.offers_received_count ?? 0;
  const rejected = dashboard?.rejected_count ?? 0;

  const kpis = [
    {
      label: "Total Applications",
      value: total,
      icon: <Briefcase className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />,
      bg: "bg-indigo-50 dark:bg-indigo-950/50 border-indigo-200/60 dark:border-indigo-800/60",
    },
    {
      label: "Active Pipeline",
      value: active,
      icon: <Activity className="w-4 h-4 text-sky-600 dark:text-sky-400" />,
      bg: "bg-sky-50 dark:bg-sky-950/50 border-sky-200/60 dark:border-sky-800/60",
    },
    {
      label: "Upcoming Deadlines",
      value: upcomingDeadlines,
      extraBadge:
        overdueDeadlines > 0 ? (
          <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300 border border-rose-200 dark:border-rose-800">
            <AlertTriangle className="w-2.5 h-2.5" />
            {overdueDeadlines} Overdue
          </span>
        ) : null,
      icon: <Clock className="w-4 h-4 text-amber-600 dark:text-amber-400" />,
      bg: "bg-amber-50 dark:bg-amber-950/50 border-amber-200/60 dark:border-amber-800/60",
    },
    {
      label: "Interviews Scheduled",
      value: interviewsScheduled,
      icon: <Calendar className="w-4 h-4 text-violet-600 dark:text-violet-400" />,
      bg: "bg-violet-50 dark:bg-violet-950/50 border-violet-200/60 dark:border-violet-800/60",
    },
    {
      label: "Offers Received",
      value: offersReceived,
      icon: <Award className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />,
      bg: "bg-emerald-50 dark:bg-emerald-950/50 border-emerald-200/60 dark:border-emerald-800/60",
    },
    {
      label: "Rejected",
      value: rejected,
      icon: <XCircle className="w-4 h-4 text-rose-600 dark:text-rose-400" />,
      bg: "bg-rose-50 dark:bg-rose-950/50 border-rose-200/60 dark:border-rose-800/60",
    },
  ];

  const breakdown = dashboard?.stage_breakdown ?? {};

  return (
    <div className="space-y-4">
      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        {kpis.map((kpi) => (
          <Card
            key={kpi.label}
            className="border-slate-200 dark:border-slate-800 shadow-xs"
          >
            <CardContent className="p-3.5 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div
                  className={`w-7 h-7 rounded-lg border flex items-center justify-center ${kpi.bg}`}
                >
                  {kpi.icon}
                </div>
                {kpi.extraBadge}
              </div>
              <div>
                <div className="text-2xl font-extrabold text-slate-900 dark:text-white leading-tight">
                  {kpi.value}
                </div>
                <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400 mt-0.5">
                  {kpi.label}
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Stage Distribution Bar Across All 10 Stages */}
      <Card className="border-slate-200 dark:border-slate-800 shadow-xs">
        <CardContent className="p-4 space-y-3">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <span className="text-xs font-bold text-slate-800 dark:text-slate-200">
              Pipeline Stage Distribution (10 Stages)
            </span>
            <span className="text-[11px] text-slate-500 dark:text-slate-400">
              {total === 0
                ? "No tracked applications yet"
                : `${total} total · ${active} active · ${dashboard?.completed_applications ?? 0} completed`}
            </span>
          </div>

          {/* Segmented Horizontal Bar */}
          <div className="w-full h-2.5 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden flex">
            {total > 0 &&
              ALL_APPLICATION_STAGES.map((stage) => {
                const count = breakdown[stage] ?? 0;
                if (count === 0) return null;
                const widthPct = (count / total) * 100;
                return (
                  <div
                    key={stage}
                    title={`${stage}: ${count}`}
                    className={`${STAGE_STYLE_META[stage].barColor} h-full transition-all duration-300`}
                    style={{ width: `${widthPct}%` }}
                  />
                );
              })}
          </div>

          {/* Clickable 10-Stage Pills */}
          <div className="flex flex-wrap gap-1.5">
            {ALL_APPLICATION_STAGES.map((stage) => {
              const count = breakdown[stage] ?? 0;
              const meta = STAGE_STYLE_META[stage];
              return (
                <button
                  key={stage}
                  type="button"
                  onClick={() => onSelectStageFilter?.(stage)}
                  className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-medium border transition-opacity hover:opacity-85 ${
                    count > 0
                      ? meta.badgeClass
                      : "bg-slate-50/70 dark:bg-slate-900/50 text-slate-400 dark:text-slate-500 border-slate-200/70 dark:border-slate-800"
                  }`}
                >
                  <span
                    className={`w-1.5 h-1.5 rounded-full ${meta.barColor}`}
                  />
                  <span>{stage}</span>
                  <span className="font-bold">{count}</span>
                </button>
              );
            })}
          </div>
        </CardContent>
      </Card>
    </div>
  );
};
