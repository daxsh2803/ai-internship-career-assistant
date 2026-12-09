"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Search,
  Plus,
  RefreshCw,
  AlertTriangle,
  RotateCcw,
} from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { m4ApiClient } from "@/lib/m4-api-client";
import {
  ALL_APPLICATION_STAGES,
  ApplicationListQueryParams,
  ApplicationRecord,
  ApplicationStage,
  TrackedApplicationCreate,
  TrackedApplicationUpdate,
  TrackerDashboardResponse,
  TrackerRemindersResponse,
} from "@/lib/m4-types";
import { TrackerStatsHeader } from "@/components/m4/TrackerStatsHeader";
import { RemindersPanel } from "@/components/m4/RemindersPanel";
import { ApplicationsList } from "@/components/m4/ApplicationsList";
import { AddApplicationModal } from "@/components/m4/AddApplicationModal";
import { ApplicationDetailModal } from "@/components/m4/ApplicationDetailModal";

export default function ApplicationsPage() {
  const [applications, setApplications] = useState<ApplicationRecord[]>([]);
  const [dashboard, setDashboard] = useState<TrackerDashboardResponse | null>(null);
  const [reminders, setReminders] = useState<TrackerRemindersResponse | null>(null);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<ApplicationStage | "">("");
  const [lifecycle, setLifecycle] = useState<"all" | "active" | "completed">("all");
  const [deadlineAfter, setDeadlineAfter] = useState("");
  const [deadlineBefore, setDeadlineBefore] = useState("");
  const [appliedAfter, setAppliedAfter] = useState("");
  const [appliedBefore, setAppliedBefore] = useState("");
  const [sortBy, setSortBy] = useState<
    "updated_at" | "deadline_date" | "applied_date" | "company_name"
  >("updated_at");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");

  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [selectedApp, setSelectedApp] = useState<ApplicationRecord | null>(null);

  const fetchTrackerData = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);

    const queryParams: ApplicationListQueryParams = {
      search,
      status: statusFilter,
      lifecycle,
      deadline_after: deadlineAfter || undefined,
      deadline_before: deadlineBefore || undefined,
      applied_after: appliedAfter || undefined,
      applied_before: appliedBefore || undefined,
      sort_by: sortBy,
      sort_order: sortOrder,
    };

    try {
      const [listRes, dashRes, remRes] = await Promise.all([
        m4ApiClient.listApplications(queryParams),
        m4ApiClient.getTrackerDashboard(),
        m4ApiClient.getTrackerReminders(7),
      ]);
      setApplications(listRes.items);
      setDashboard(dashRes);
      setReminders(remRes);
    } catch (err: unknown) {
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "Unable to load Application Tracker from backend (http://localhost:8000)."
      );
    } finally {
      setIsLoading(false);
    }
  }, [
    search,
    statusFilter,
    lifecycle,
    deadlineAfter,
    deadlineBefore,
    appliedAfter,
    appliedBefore,
    sortBy,
    sortOrder,
  ]);

  useEffect(() => {
    fetchTrackerData();
  }, [fetchTrackerData]);

  const handleCreate = async (payload: TrackedApplicationCreate) => {
    await m4ApiClient.createApplication(payload);
    await fetchTrackerData();
  };

  const handleStatusChange = async (appId: string, newStage: ApplicationStage) => {
    try {
      await m4ApiClient.updateApplicationStatus(appId, { new_stage: newStage });
      await fetchTrackerData();
    } catch (err: unknown) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to update application stage."
      );
    }
  };

  const handleSaveDetail = async (
    appId: string,
    payload: TrackedApplicationUpdate
  ) => {
    const updated = await m4ApiClient.updateApplication(appId, payload);
    setSelectedApp(updated);
    await fetchTrackerData();
  };

  const handleDelete = async (appId: string) => {
    try {
      await m4ApiClient.deleteApplication(appId);
      if (selectedApp?.id === appId) {
        setSelectedApp(null);
      }
      await fetchTrackerData();
    } catch (err: unknown) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to delete application."
      );
    }
  };

  const handleSelectById = async (appId: string) => {
    const found = applications.find((a) => a.id === appId);
    if (found) {
      setSelectedApp(found);
      return;
    }
    try {
      const fetched = await m4ApiClient.getApplication(appId);
      setSelectedApp(fetched);
    } catch (err: unknown) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to load application details."
      );
    }
  };

  const resetFilters = () => {
    setSearch("");
    setStatusFilter("");
    setLifecycle("all");
    setDeadlineAfter("");
    setDeadlineBefore("");
    setAppliedAfter("");
    setAppliedBefore("");
    setSortBy("updated_at");
    setSortOrder("desc");
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900 dark:text-white tracking-tight">
            Internship Application Tracker
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-0.5">
            Track lifecycle stages, deadlines, interviews, follow-ups, and tailored application materials.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={fetchTrackerData}
            disabled={isLoading}
          >
            <RefreshCw
              className={`w-3.5 h-3.5 mr-1.5 ${isLoading ? "animate-spin" : ""}`}
            />
            Refresh
          </Button>
          <Button
            type="button"
            size="sm"
            onClick={() => setIsAddModalOpen(true)}
          >
            <Plus className="w-3.5 h-3.5 mr-1.5" />
            Add Application
          </Button>
        </div>
      </div>

      {errorMessage && (
        <div className="p-3.5 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-xs flex items-center gap-2.5">
          <AlertTriangle className="w-4 h-4 text-rose-500 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Overview KPIs + 10-Stage Bar */}
      <TrackerStatsHeader
        dashboard={dashboard}
        onSelectStageFilter={(st) =>
          setStatusFilter((prev) => (prev === st ? "" : st))
        }
      />

      {/* Categorized Reminders Panel */}
      <RemindersPanel
        reminders={reminders}
        onSelectApplication={handleSelectById}
      />

      {/* Search, Filter & Sort Toolbar */}
      <Card className="border-slate-200 dark:border-slate-800 shadow-xs">
        <CardContent className="p-4 space-y-3">
          <div className="flex flex-col lg:flex-row items-stretch lg:items-center gap-3">
            {/* Search */}
            <div className="relative flex-1">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search company, role, or notes..."
                className="w-full pl-8 pr-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            {/* Stage Dropdown */}
            <select
              aria-label="Filter by stage"
              value={statusFilter}
              onChange={(e) =>
                setStatusFilter(e.target.value as ApplicationStage | "")
              }
              className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-medium text-slate-800 dark:text-white"
            >
              <option value="">All Stages (10)</option>
              {ALL_APPLICATION_STAGES.map((stage) => (
                <option key={stage} value={stage}>
                  {stage}
                </option>
              ))}
            </select>

            {/* Lifecycle Toggle */}
            <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-700 p-0.5 bg-slate-100 dark:bg-slate-800">
              {(["all", "active", "completed"] as const).map((lc) => (
                <button
                  key={lc}
                  type="button"
                  onClick={() => setLifecycle(lc)}
                  className={`px-3 py-1.5 rounded-md text-xs font-semibold capitalize transition-colors ${
                    lifecycle === lc
                      ? "bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-2xs"
                      : "text-slate-600 dark:text-slate-400"
                  }`}
                >
                  {lc}
                </button>
              ))}
            </div>

            {/* Sort Selector */}
            <div className="flex items-center gap-1.5">
              <select
                aria-label="Sort by"
                value={sortBy}
                onChange={(e) =>
                  setSortBy(
                    e.target.value as
                      | "updated_at"
                      | "deadline_date"
                      | "applied_date"
                      | "company_name"
                  )
                }
                className="px-2.5 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-medium text-slate-800 dark:text-white"
              >
                <option value="updated_at">Sort: Last Updated</option>
                <option value="deadline_date">Sort: Deadline Date</option>
                <option value="applied_date">Sort: Applied Date</option>
                <option value="company_name">Sort: Company Name</option>
              </select>

              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() =>
                  setSortOrder((prev) => (prev === "asc" ? "desc" : "asc"))
                }
                className="text-xs px-2.5 py-2 h-auto"
              >
                {sortOrder.toUpperCase()}
              </Button>
            </div>
          </div>

          {/* Date Range Filters */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 pt-2 border-t border-slate-100 dark:border-slate-800 items-end">
            <div>
              <label className="block text-[10px] font-semibold text-slate-500 mb-1">
                Deadline From
              </label>
              <input
                type="date"
                value={deadlineAfter}
                onChange={(e) => setDeadlineAfter(e.target.value)}
                className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-900 dark:text-white"
              />
            </div>
            <div>
              <label className="block text-[10px] font-semibold text-slate-500 mb-1">
                Deadline To
              </label>
              <input
                type="date"
                value={deadlineBefore}
                onChange={(e) => setDeadlineBefore(e.target.value)}
                className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-900 dark:text-white"
              />
            </div>
            <div>
              <label className="block text-[10px] font-semibold text-slate-500 mb-1">
                Applied From
              </label>
              <input
                type="date"
                value={appliedAfter}
                onChange={(e) => setAppliedAfter(e.target.value)}
                className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-900 dark:text-white"
              />
            </div>
            <div>
              <label className="block text-[10px] font-semibold text-slate-500 mb-1">
                Applied To
              </label>
              <input
                type="date"
                value={appliedBefore}
                onChange={(e) => setAppliedBefore(e.target.value)}
                className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-900 dark:text-white"
              />
            </div>
            <div className="flex justify-end">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={resetFilters}
                className="w-full sm:w-auto text-xs"
              >
                <RotateCcw className="w-3 h-3 mr-1" />
                Reset
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Applications Table */}
      <ApplicationsList
        applications={applications}
        isLoading={isLoading}
        onStatusChange={handleStatusChange}
        onSelectApplication={setSelectedApp}
        onDeleteApplication={handleDelete}
      />

      {/* Add Application Modal */}
      <AddApplicationModal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        onCreate={handleCreate}
      />

      {/* Detail & Edit Slide-Over */}
      <ApplicationDetailModal
        application={selectedApp}
        onClose={() => setSelectedApp(null)}
        onSave={handleSaveDetail}
      />
    </div>
  );
}
