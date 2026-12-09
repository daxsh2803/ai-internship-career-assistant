"use client";

import React, { useEffect, useState } from "react";
import {
  X,
  Save,
  Loader2,
  Copy,
  Check,
  History,
  FileText,
  Mail,
  Calendar,
  Edit3,
  Eye,
} from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { MarkdownViewer } from "@/components/m3/MarkdownViewer";
import {
  ALL_APPLICATION_STAGES,
  ALL_INTERVIEW_OUTCOMES,
  ALL_INTERVIEW_STATUSES,
  ApplicationRecord,
  ApplicationStage,
  InterviewOutcome,
  InterviewStatus,
  STAGE_STYLE_META,
  TrackedApplicationUpdate,
} from "@/lib/m4-types";

interface ApplicationDetailModalProps {
  application: ApplicationRecord | null;
  onClose: () => void;
  onSave: (appId: string, payload: TrackedApplicationUpdate) => Promise<void>;
}

export const ApplicationDetailModal: React.FC<ApplicationDetailModalProps> = ({
  application,
  onClose,
  onSave,
}) => {
  const [activeTab, setActiveTab] = useState<"details" | "materials" | "timeline">(
    "details"
  );

  const [companyName, setCompanyName] = useState("");
  const [roleTitle, setRoleTitle] = useState("");
  const [location, setLocation] = useState("");
  const [applicationUrl, setApplicationUrl] = useState("");
  const [jobDescription, setJobDescription] = useState("");
  const [status, setStatus] = useState<ApplicationStage>("Saved");
  const [statusNote, setStatusNote] = useState("");
  const [appliedDate, setAppliedDate] = useState("");
  const [deadlineDate, setDeadlineDate] = useState("");
  const [interviewDate, setInterviewDate] = useState("");
  const [interviewRound, setInterviewRound] = useState("");
  const [interviewStatus, setInterviewStatus] =
    useState<InterviewStatus>("Not Scheduled");
  const [interviewOutcome, setInterviewOutcome] =
    useState<InterviewOutcome>("Pending");
  const [followUpDate, setFollowUpDate] = useState("");
  const [followUpAction, setFollowUpAction] = useState("");
  const [notes, setNotes] = useState("");
  const [resumeMd, setResumeMd] = useState("");
  const [coverLetterMd, setCoverLetterMd] = useState("");

  const [editResumeMode, setEditResumeMode] = useState(false);
  const [editCoverMode, setEditCoverMode] = useState(false);
  const [copiedKey, setCopiedKey] = useState<"resume" | "cover" | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!application) return;
    setCompanyName(application.company_name);
    setRoleTitle(application.role_title);
    setLocation(application.location || "");
    setApplicationUrl(application.application_url || "");
    setJobDescription(application.job_description || "");
    setStatus(application.status);
    setStatusNote("");
    setAppliedDate(application.applied_date ? application.applied_date.slice(0, 10) : "");
    setDeadlineDate(
      application.deadline_date ? application.deadline_date.slice(0, 10) : ""
    );
    setInterviewDate(
      application.interview_date ? application.interview_date.slice(0, 10) : ""
    );
    setInterviewRound(application.interview_round || "");
    setInterviewStatus(application.interview_status);
    setInterviewOutcome(application.interview_outcome);
    setFollowUpDate(
      application.follow_up_date ? application.follow_up_date.slice(0, 10) : ""
    );
    setFollowUpAction(application.follow_up_action || "");
    setNotes(application.notes || "");
    setResumeMd(application.tailored_resume_markdown || "");
    setCoverLetterMd(application.cover_letter_markdown || "");
    setEditResumeMode(false);
    setEditCoverMode(false);
    setSaveMessage(null);
    setErrorMessage(null);
  }, [application]);

  if (!application) return null;

  const handleCopy = (text: string, key: "resume" | "cover") => {
    navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 1800);
  };

  const handleSave = async () => {
    if (!companyName.trim() || !roleTitle.trim()) {
      setErrorMessage("Company name and role title cannot be empty.");
      return;
    }

    setIsSaving(true);
    setErrorMessage(null);
    setSaveMessage(null);

    try {
      await onSave(application.id, {
        company_name: companyName.trim(),
        role_title: roleTitle.trim(),
        location: location.trim(),
        application_url: applicationUrl.trim(),
        job_description: jobDescription.trim(),
        status,
        status_note: statusNote.trim() || null,
        applied_date: appliedDate || null,
        deadline_date: deadlineDate || null,
        interview_date: interviewDate || null,
        interview_round: interviewRound.trim() || null,
        interview_status: interviewStatus,
        interview_outcome: interviewOutcome,
        follow_up_date: followUpDate || null,
        follow_up_action: followUpAction.trim(),
        notes: notes.trim(),
        tailored_resume_markdown: resumeMd.trim() || null,
        cover_letter_markdown: coverLetterMd.trim() || null,
      });
      setStatusNote("");
      setSaveMessage("Changes saved.");
    } catch (err: unknown) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to save changes."
      );
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/60 backdrop-blur-sm animate-fade-in">
      <div className="relative w-full max-w-2xl h-full bg-white dark:bg-slate-950 border-l border-slate-200 dark:border-slate-800 shadow-2xl flex flex-col">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-200 dark:border-slate-800 flex items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 flex-wrap">
              <h2 className="text-base sm:text-lg font-bold text-slate-900 dark:text-white">
                {application.role_title}
              </h2>
              <span
                className={`px-2 py-0.5 rounded-full border text-[11px] font-semibold ${STAGE_STYLE_META[status].badgeClass}`}
              >
                {status}
              </span>
            </div>
            <div className="text-xs text-slate-500 dark:text-slate-400">
              {application.company_name}
              {application.job_id ? ` · Job ID: ${application.job_id}` : ""}
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Sub-Tabs */}
        <div className="px-6 pt-3 border-b border-slate-200 dark:border-slate-800 flex items-center gap-2">
          <button
            type="button"
            onClick={() => setActiveTab("details")}
            className={`px-3 py-2 text-xs font-semibold border-b-2 transition-colors ${
              activeTab === "details"
                ? "border-indigo-600 text-indigo-600 dark:text-indigo-400"
                : "border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            }`}
          >
            Details & Interview
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("materials")}
            className={`px-3 py-2 text-xs font-semibold border-b-2 transition-colors flex items-center gap-1.5 ${
              activeTab === "materials"
                ? "border-indigo-600 text-indigo-600 dark:text-indigo-400"
                : "border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            }`}
          >
            <FileText className="w-3.5 h-3.5" />
            Attached Materials
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("timeline")}
            className={`px-3 py-2 text-xs font-semibold border-b-2 transition-colors flex items-center gap-1.5 ${
              activeTab === "timeline"
                ? "border-indigo-600 text-indigo-600 dark:text-indigo-400"
                : "border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            }`}
          >
            <History className="w-3.5 h-3.5" />
            Audit Timeline ({application.stage_history.length})
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5 text-xs">
          {activeTab === "details" && (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Input
                  label="Company Name"
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                />
                <Input
                  label="Role Title"
                  value={roleTitle}
                  onChange={(e) => setRoleTitle(e.target.value)}
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Input
                  label="Location"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                />
                <Input
                  label="Application URL"
                  value={applicationUrl}
                  onChange={(e) => setApplicationUrl(e.target.value)}
                />
              </div>

              {/* Status & Transition Note */}
              <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/50 space-y-3">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="space-y-1.5">
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                      Lifecycle Stage
                    </label>
                    <select
                      value={status}
                      onChange={(e) => setStatus(e.target.value as ApplicationStage)}
                      className="block w-full px-3 py-2 text-xs bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white"
                    >
                      {ALL_APPLICATION_STAGES.map((st) => (
                        <option key={st} value={st}>
                          {st}
                        </option>
                      ))}
                    </select>
                  </div>

                  <Input
                    label="Stage Transition Note"
                    value={statusNote}
                    onChange={(e) => setStatusNote(e.target.value)}
                    placeholder="Reason for stage update..."
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <Input
                    label="Applied Date"
                    type="date"
                    value={appliedDate}
                    onChange={(e) => setAppliedDate(e.target.value)}
                  />
                  <Input
                    label="Deadline Date"
                    type="date"
                    value={deadlineDate}
                    onChange={(e) => setDeadlineDate(e.target.value)}
                  />
                </div>
              </div>

              {/* Interview Schedule */}
              <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/50 space-y-3">
                <div className="flex items-center gap-1.5 font-bold text-slate-800 dark:text-slate-200">
                  <Calendar className="w-3.5 h-3.5 text-violet-500" />
                  Interview Tracking
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <Input
                    label="Interview Date"
                    type="date"
                    value={interviewDate}
                    onChange={(e) => setInterviewDate(e.target.value)}
                  />
                  <Input
                    label="Interview Round"
                    value={interviewRound}
                    onChange={(e) => setInterviewRound(e.target.value)}
                    placeholder="e.g., OA, Technical, HR"
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="space-y-1.5">
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                      Interview Status
                    </label>
                    <select
                      value={interviewStatus}
                      onChange={(e) =>
                        setInterviewStatus(e.target.value as InterviewStatus)
                      }
                      className="block w-full px-3 py-2 text-xs bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white"
                    >
                      {ALL_INTERVIEW_STATUSES.map((st) => (
                        <option key={st} value={st}>
                          {st}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="space-y-1.5">
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                      Interview Outcome
                    </label>
                    <select
                      value={interviewOutcome}
                      onChange={(e) =>
                        setInterviewOutcome(e.target.value as InterviewOutcome)
                      }
                      className="block w-full px-3 py-2 text-xs bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white"
                    >
                      {ALL_INTERVIEW_OUTCOMES.map((out) => (
                        <option key={out} value={out}>
                          {out}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              </div>

              {/* Follow-up & Notes */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Input
                  label="Follow-Up Date"
                  type="date"
                  value={followUpDate}
                  onChange={(e) => setFollowUpDate(e.target.value)}
                />
                <Input
                  label="Follow-Up Action"
                  value={followUpAction}
                  onChange={(e) => setFollowUpAction(e.target.value)}
                  placeholder="e.g., Email recruiter for update"
                />
              </div>

              <div className="space-y-1.5">
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                  Job Description
                </label>
                <textarea
                  rows={3}
                  value={jobDescription}
                  onChange={(e) => setJobDescription(e.target.value)}
                  className="w-full px-3.5 py-2 text-xs bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white"
                />
              </div>

              <div className="space-y-1.5">
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                  Personal Notes
                </label>
                <textarea
                  rows={3}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Interview prep points, recruiter contacts, salary notes..."
                  className="w-full px-3.5 py-2 text-xs bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white"
                />
              </div>
            </>
          )}

          {activeTab === "materials" && (
            <div className="space-y-5">
              {/* Tailored Resume */}
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden">
                <div className="px-4 py-2.5 bg-slate-50 dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
                  <span className="font-bold text-slate-800 dark:text-slate-200 flex items-center gap-1.5">
                    <FileText className="w-3.5 h-3.5 text-indigo-500" />
                    Tailored Resume (Markdown)
                  </span>
                  <div className="flex items-center gap-1.5">
                    {resumeMd && (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => handleCopy(resumeMd, "resume")}
                        className="text-[11px] px-2 py-1 h-auto"
                      >
                        {copiedKey === "resume" ? (
                          <>
                            <Check className="w-3 h-3 text-emerald-500 mr-1" />
                            Copied
                          </>
                        ) : (
                          <>
                            <Copy className="w-3 h-3 mr-1" />
                            Copy
                          </>
                        )}
                      </Button>
                    )}
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => setEditResumeMode(!editResumeMode)}
                      className="text-[11px] px-2 py-1 h-auto"
                    >
                      {editResumeMode ? (
                        <>
                          <Eye className="w-3 h-3 mr-1" />
                          Preview
                        </>
                      ) : (
                        <>
                          <Edit3 className="w-3 h-3 mr-1" />
                          Edit Markdown
                        </>
                      )}
                    </Button>
                  </div>
                </div>

                <div className="p-4 bg-white dark:bg-slate-950">
                  {editResumeMode ? (
                    <textarea
                      rows={10}
                      value={resumeMd}
                      onChange={(e) => setResumeMd(e.target.value)}
                      placeholder="Paste or edit tailored resume Markdown..."
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono text-xs text-slate-900 dark:text-white"
                    />
                  ) : resumeMd ? (
                    <MarkdownViewer content={resumeMd} />
                  ) : (
                    <p className="text-slate-400 italic">
                      No tailored resume attached yet. Generate one in Career Agents &rarr; Resume & Cover Letter Customizer and click &ldquo;Save to Tracker&rdquo;, or switch to Edit Markdown.
                    </p>
                  )}
                </div>
              </div>

              {/* Cover Letter */}
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden">
                <div className="px-4 py-2.5 bg-slate-50 dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
                  <span className="font-bold text-slate-800 dark:text-slate-200 flex items-center gap-1.5">
                    <Mail className="w-3.5 h-3.5 text-emerald-500" />
                    Cover Letter (Markdown)
                  </span>
                  <div className="flex items-center gap-1.5">
                    {coverLetterMd && (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => handleCopy(coverLetterMd, "cover")}
                        className="text-[11px] px-2 py-1 h-auto"
                      >
                        {copiedKey === "cover" ? (
                          <>
                            <Check className="w-3 h-3 text-emerald-500 mr-1" />
                            Copied
                          </>
                        ) : (
                          <>
                            <Copy className="w-3 h-3 mr-1" />
                            Copy
                          </>
                        )}
                      </Button>
                    )}
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => setEditCoverMode(!editCoverMode)}
                      className="text-[11px] px-2 py-1 h-auto"
                    >
                      {editCoverMode ? (
                        <>
                          <Eye className="w-3 h-3 mr-1" />
                          Preview
                        </>
                      ) : (
                        <>
                          <Edit3 className="w-3 h-3 mr-1" />
                          Edit Markdown
                        </>
                      )}
                    </Button>
                  </div>
                </div>

                <div className="p-4 bg-white dark:bg-slate-950">
                  {editCoverMode ? (
                    <textarea
                      rows={10}
                      value={coverLetterMd}
                      onChange={(e) => setCoverLetterMd(e.target.value)}
                      placeholder="Paste or edit tailored cover letter Markdown..."
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono text-xs text-slate-900 dark:text-white"
                    />
                  ) : coverLetterMd ? (
                    <MarkdownViewer content={coverLetterMd} />
                  ) : (
                    <p className="text-slate-400 italic">
                      No cover letter attached yet.
                    </p>
                  )}
                </div>
              </div>
            </div>
          )}

          {activeTab === "timeline" && (
            <div className="space-y-3">
              {application.stage_history.length === 0 ? (
                <p className="text-slate-400 italic">No stage transitions logged yet.</p>
              ) : (
                <div className="relative pl-4 border-l-2 border-indigo-200 dark:border-indigo-900 space-y-4">
                  {application.stage_history.map((entry, idx) => (
                    <div key={idx} className="relative">
                      <div className="w-2.5 h-2.5 rounded-full bg-indigo-600 absolute -left-[21px] top-1 ring-4 ring-white dark:ring-slate-950" />
                      <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-900/50 space-y-1">
                        <div className="flex items-center justify-between gap-2 flex-wrap">
                          <div className="font-bold text-slate-900 dark:text-white">
                            {entry.previous_stage
                              ? `${entry.previous_stage} → ${entry.new_stage}`
                              : `Created (${entry.new_stage})`}
                          </div>
                          <span className="text-[10px] font-mono text-slate-500">
                            {new Date(entry.changed_at).toLocaleString()}
                          </span>
                        </div>
                        {entry.note && (
                          <p className="text-[11px] text-slate-600 dark:text-slate-300">
                            {entry.note}
                          </p>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-3.5 border-t border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/60 flex items-center justify-between gap-3 flex-wrap">
          <div className="text-xs">
            {errorMessage && (
              <span className="text-rose-600 dark:text-rose-400 font-medium">
                {errorMessage}
              </span>
            )}
            {saveMessage && (
              <span className="text-emerald-600 dark:text-emerald-400 font-medium">
                {saveMessage}
              </span>
            )}
          </div>

          <div className="flex items-center gap-2">
            <Button type="button" variant="outline" size="sm" onClick={onClose}>
              Close
            </Button>
            <Button type="button" size="sm" onClick={handleSave} disabled={isSaving}>
              {isSaving ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 animate-spin mr-1.5" />
                  Saving...
                </>
              ) : (
                <>
                  <Save className="w-3.5 h-3.5 mr-1.5" />
                  Save Changes
                </>
              )}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};
