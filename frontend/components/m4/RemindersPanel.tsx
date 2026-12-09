"use client";

import React from "react";
import {
  Bell,
  Clock,
  Calendar,
  MessageSquare,
  Bookmark,
  ChevronRight,
  CheckCircle2,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import {
  ReminderItem,
  ReminderUrgency,
  TrackerRemindersResponse,
} from "@/lib/m4-types";

interface RemindersPanelProps {
  reminders: TrackerRemindersResponse | null;
  onSelectApplication: (applicationId: string) => void;
}

const URGENCY_STYLES: Record<
  ReminderUrgency,
  { label: string; badgeClass: string }
> = {
  overdue: {
    label: "Overdue",
    badgeClass:
      "bg-rose-100 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800",
  },
  urgent: {
    label: "Urgent <= 2d",
    badgeClass:
      "bg-amber-100 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800",
  },
  upcoming: {
    label: "Upcoming",
    badgeClass:
      "bg-indigo-100 text-indigo-700 border-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-300 dark:border-indigo-800",
  },
  normal: {
    label: "Normal",
    badgeClass:
      "bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
  },
};

export const RemindersPanel: React.FC<RemindersPanelProps> = ({
  reminders,
  onSelectApplication,
}) => {
  const sections: Array<{
    key: string;
    title: string;
    icon: React.ReactNode;
    items: ReminderItem[];
  }> = [
    {
      key: "upcoming_deadlines",
      title: "Upcoming Deadlines",
      icon: <Clock className="w-3.5 h-3.5 text-amber-500" />,
      items: reminders?.upcoming_deadlines ?? [],
    },
    {
      key: "scheduled_interviews",
      title: "Scheduled Interviews",
      icon: <Calendar className="w-3.5 h-3.5 text-violet-500" />,
      items: reminders?.scheduled_interviews ?? [],
    },
    {
      key: "follow_up_actions",
      title: "Follow-Up Actions",
      icon: <MessageSquare className="w-3.5 h-3.5 text-sky-500" />,
      items: reminders?.follow_up_actions ?? [],
    },
    {
      key: "pending_applications",
      title: "Pending Applications",
      icon: <Bookmark className="w-3.5 h-3.5 text-indigo-500" />,
      items: reminders?.pending_applications ?? [],
    },
  ];

  const totalReminders = reminders?.total_reminders ?? 0;

  return (
    <Card className="border-slate-200 dark:border-slate-800 shadow-xs">
      <CardHeader className="py-3 px-4 border-b border-slate-100 dark:border-slate-800 flex flex-row items-center justify-between">
        <div className="flex items-center gap-2">
          <Bell className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
          <CardTitle className="text-sm font-bold">
            Deadlines & Action Reminders
          </CardTitle>
          <span className="text-[11px] px-2 py-0.5 rounded-full bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800 font-semibold">
            {totalReminders}
          </span>
        </div>
        <span className="text-[11px] text-slate-500 dark:text-slate-400">
          Next {reminders?.window_days ?? 7} days
        </span>
      </CardHeader>

      <CardContent className="p-4">
        {totalReminders === 0 ? (
          <div className="flex items-center gap-2.5 text-xs text-slate-500 dark:text-slate-400 py-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-500 flex-shrink-0" />
            <span>
              No urgent deadlines, scheduled interviews, or pending follow-ups in the next 7 days.
            </span>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
            {sections.map((sec) => (
              <div
                key={sec.key}
                className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-900/50 p-3 space-y-2"
              >
                <div className="flex items-center justify-between text-xs font-bold text-slate-800 dark:text-slate-200">
                  <span className="flex items-center gap-1.5">
                    {sec.icon}
                    {sec.title}
                  </span>
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-700">
                    {sec.items.length}
                  </span>
                </div>

                {sec.items.length === 0 ? (
                  <p className="text-[11px] text-slate-400 italic py-1">
                    None pending
                  </p>
                ) : (
                  <div className="space-y-2 max-h-44 overflow-y-auto pr-0.5">
                    {sec.items.map((item, idx) => {
                      const urg = URGENCY_STYLES[item.urgency] ?? URGENCY_STYLES.normal;
                      return (
                        <button
                          key={`${item.application_id}-${item.category}-${idx}`}
                          type="button"
                          onClick={() => onSelectApplication(item.application_id)}
                          className="w-full text-left p-2 rounded-lg bg-white dark:bg-slate-950 border border-slate-200/80 dark:border-slate-800 hover:border-indigo-400 dark:hover:border-indigo-600 transition-colors group space-y-1"
                        >
                          <div className="flex items-center justify-between gap-1.5">
                            <span className="text-xs font-bold text-slate-900 dark:text-white truncate">
                              {item.company_name}
                            </span>
                            <span
                              className={`text-[10px] px-1.5 py-0.2 rounded-full border font-semibold shrink-0 ${urg.badgeClass}`}
                            >
                              {urg.label}
                            </span>
                          </div>
                          <div className="text-[11px] font-medium text-indigo-600 dark:text-indigo-400 truncate">
                            {item.role_title}
                          </div>
                          <div className="flex items-center justify-between gap-1 text-[10px] text-slate-500 dark:text-slate-400">
                            <span className="line-clamp-2">{item.message}</span>
                            <ChevronRight className="w-3.5 h-3.5 text-slate-400 group-hover:text-indigo-500 shrink-0" />
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
};
