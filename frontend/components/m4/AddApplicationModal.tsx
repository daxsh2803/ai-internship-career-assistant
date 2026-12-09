"use client";

import React, { useEffect, useMemo, useState } from "react";
import { Search, Plus, Loader2 } from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { loadCuratedJobs } from "@/lib/curated-jobs";
import { StandardJobPosting } from "@/lib/m3-types";
import {
  ALL_APPLICATION_STAGES,
  ApplicationStage,
  TrackedApplicationCreate,
} from "@/lib/m4-types";

interface AddApplicationModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreate: (payload: TrackedApplicationCreate) => Promise<void>;
}

export const AddApplicationModal: React.FC<AddApplicationModalProps> = ({
  isOpen,
  onClose,
  onCreate,
}) => {
  const [entryMode, setEntryMode] = useState<"curated" | "manual">("curated");
  const [curatedJobs, setCuratedJobs] = useState<StandardJobPosting[]>([]);
  const [jobSearch, setJobSearch] = useState("");
  const [selectedJobId, setSelectedJobId] = useState<string>("");

  const [companyName, setCompanyName] = useState("");
  const [roleTitle, setRoleTitle] = useState("");
  const [location, setLocation] = useState("");
  const [applicationUrl, setApplicationUrl] = useState("");
  const [jobDescription, setJobDescription] = useState("");
  const [status, setStatus] = useState<ApplicationStage>("Saved");
  const [deadlineDate, setDeadlineDate] = useState("");
  const [appliedDate, setAppliedDate] = useState("");
  const [notes, setNotes] = useState("");

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    loadCuratedJobs().then((jobs) => setCuratedJobs(jobs));
  }, [isOpen]);

  const filteredJobs = useMemo(() => {
    const q = jobSearch.trim().toLowerCase();
    if (!q) return curatedJobs.slice(0, 30);
    return curatedJobs
      .filter(
        (j) =>
          j.company.toLowerCase().includes(q) ||
          j.job_title.toLowerCase().includes(q) ||
          j.domain.toLowerCase().includes(q) ||
          j.id.toLowerCase().includes(q)
      )
      .slice(0, 30);
  }, [curatedJobs, jobSearch]);

  const handlePickCuratedJob = (job: StandardJobPosting) => {
    setSelectedJobId(job.id);
    setCompanyName(job.company);
    setRoleTitle(job.job_title);
    setLocation(job.location || "");
    setJobDescription(job.job_description || "");
    setDeadlineDate(job.application_deadline || "");
  };

  const resetForm = () => {
    setSelectedJobId("");
    setJobSearch("");
    setCompanyName("");
    setRoleTitle("");
    setLocation("");
    setApplicationUrl("");
    setJobDescription("");
    setStatus("Saved");
    setDeadlineDate("");
    setAppliedDate("");
    setNotes("");
    setErrorMessage(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!companyName.trim() || !roleTitle.trim()) {
      setErrorMessage("Company name and role title are required.");
      return;
    }

    setIsSubmitting(true);
    setErrorMessage(null);

    try {
      await onCreate({
        job_id: selectedJobId || null,
        company_name: companyName.trim(),
        role_title: roleTitle.trim(),
        location: location.trim(),
        application_url: applicationUrl.trim(),
        job_description: jobDescription.trim(),
        status,
        deadline_date: deadlineDate || null,
        applied_date: appliedDate || null,
        notes: notes.trim(),
      });
      resetForm();
      onClose();
    } catch (err: unknown) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to save application."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Track New Internship Application">
      <form onSubmit={handleSubmit} className="space-y-4 text-xs">
        {/* Mode Switcher */}
        <div className="flex items-center gap-2 p-1 rounded-xl bg-slate-100 dark:bg-slate-800">
          <button
            type="button"
            onClick={() => setEntryMode("curated")}
            className={`flex-1 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
              entryMode === "curated"
                ? "bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-xs"
                : "text-slate-600 dark:text-slate-400"
            }`}
          >
            Pick from 175 Curated Jobs
          </button>
          <button
            type="button"
            onClick={() => {
              setEntryMode("manual");
              setSelectedJobId("");
            }}
            className={`flex-1 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
              entryMode === "manual"
                ? "bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-xs"
                : "text-slate-600 dark:text-slate-400"
            }`}
          >
            Manual Entry
          </button>
        </div>

        {entryMode === "curated" && (
          <div className="space-y-2 p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-900/50">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={jobSearch}
                onChange={(e) => setJobSearch(e.target.value)}
                placeholder="Search company, role, domain, or job ID..."
                className="w-full pl-8 pr-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            <div className="max-h-36 overflow-y-auto space-y-1.5 pr-1">
              {filteredJobs.map((job) => {
                const isSelected = selectedJobId === job.id;
                return (
                  <button
                    key={job.id}
                    type="button"
                    onClick={() => handlePickCuratedJob(job)}
                    className={`w-full text-left px-2.5 py-2 rounded-lg border text-xs transition-colors ${
                      isSelected
                        ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-950/40"
                        : "border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 hover:border-indigo-300"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-slate-900 dark:text-white truncate">
                        {job.job_title}
                      </span>
                      <span className="text-[10px] font-mono text-slate-400 shrink-0">
                        {job.id}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
                      {job.company} · {job.location}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Input
            label="Company Name *"
            value={companyName}
            onChange={(e) => setCompanyName(e.target.value)}
            placeholder="e.g., Google"
            required
          />
          <Input
            label="Role Title *"
            value={roleTitle}
            onChange={(e) => setRoleTitle(e.target.value)}
            placeholder="e.g., Backend Engineering Intern"
            required
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Input
            label="Location"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            placeholder="e.g., Bengaluru / Remote"
          />
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
              Initial Stage
            </label>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value as ApplicationStage)}
              className="block w-full px-3.5 py-2.5 text-sm bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              {ALL_APPLICATION_STAGES.map((stage) => (
                <option key={stage} value={stage}>
                  {stage}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Input
            label="Deadline Date"
            type="date"
            value={deadlineDate}
            onChange={(e) => setDeadlineDate(e.target.value)}
          />
          <Input
            label="Applied Date"
            type="date"
            value={appliedDate}
            onChange={(e) => setAppliedDate(e.target.value)}
          />
        </div>

        <Input
          label="Application URL"
          value={applicationUrl}
          onChange={(e) => setApplicationUrl(e.target.value)}
          placeholder="https://..."
        />

        <div className="space-y-1.5">
          <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
            Job Description (optional)
          </label>
          <textarea
            rows={2}
            value={jobDescription}
            onChange={(e) => setJobDescription(e.target.value)}
            placeholder="Role summary or key requirements..."
            className="w-full px-3.5 py-2 text-xs bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        <div className="space-y-1.5">
          <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
            Notes
          </label>
          <textarea
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Referral details, prep priorities, or portal credentials notes..."
            className="w-full px-3.5 py-2 text-xs bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        {errorMessage && (
          <div className="p-2.5 rounded-lg bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-xs">
            {errorMessage}
          </div>
        )}

        <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
          <Button type="button" variant="outline" size="sm" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" size="sm" disabled={isSubmitting}>
            {isSubmitting ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin mr-1.5" />
                Saving...
              </>
            ) : (
              <>
                <Plus className="w-3.5 h-3.5 mr-1.5" />
                Add to Tracker
              </>
            )}
          </Button>
        </div>
      </form>
    </Modal>
  );
};
