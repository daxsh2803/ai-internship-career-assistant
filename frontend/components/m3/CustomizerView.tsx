"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  FileText,
  Mail,
  Sparkles,
  Copy,
  Check,
  Download,
  ShieldCheck,
  ShieldAlert,
  Sliders,
  Send,
  AlertTriangle,
  CheckCircle2,
  ListOrdered,
  TrendingUp,
  BookmarkPlus,
  ExternalLink,
} from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import {
  ApplicationCustomizationResponse,
  RefineApplicationMaterialResponse,
  StandardJobPosting,
} from "@/lib/m3-types";
import { PresetCandidate } from "@/lib/curated-jobs";
import { m3ApiClient } from "@/lib/m3-api-client";
import { m4ApiClient } from "@/lib/m4-api-client";
import { ApplicationRecord } from "@/lib/m4-types";
import { MarkdownViewer } from "./MarkdownViewer";

interface CustomizerViewProps {
  candidate: PresetCandidate | null;
  uploadedResumeFile: File | null;
  targetJob: StandardJobPosting | null;
}

export const CustomizerView: React.FC<CustomizerViewProps> = ({
  candidate,
  uploadedResumeFile,
  targetJob,
}) => {
  const [result, setResult] = useState<ApplicationCustomizationResponse | null>(null);
  const [activeOutputTab, setActiveOutputTab] = useState<"resume" | "cover_letter">("resume");
  const [tone, setTone] = useState<string>("professional");
  const [customInstructions, setCustomInstructions] = useState<string>("");
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [copiedResume, setCopiedResume] = useState(false);
  const [copiedCoverLetter, setCopiedCoverLetter] = useState(false);

  // Refinement Panel state
  const [refineMaterialType, setRefineMaterialType] = useState<"resume" | "cover_letter">("resume");
  const [refineFeedback, setRefineFeedback] = useState<string>("");
  const [isRefining, setIsRefining] = useState(false);
  const [refineResult, setRefineResult] = useState<RefineApplicationMaterialResponse | null>(null);
  const [refineError, setRefineError] = useState<string | null>(null);
  const [isResumeRefined, setIsResumeRefined] = useState(false);
  const [isCoverLetterRefined, setIsCoverLetterRefined] = useState(false);

  // Save to Tracker state
  const [trackedApps, setTrackedApps] = useState<ApplicationRecord[]>([]);
  const [selectedTrackerTarget, setSelectedTrackerTarget] = useState<string>("__new__");
  const [isSavingToTracker, setIsSavingToTracker] = useState(false);
  const [trackerSaveMessage, setTrackerSaveMessage] = useState<string | null>(null);
  const [trackerSaveError, setTrackerSaveError] = useState<string | null>(null);

  useEffect(() => {
    if (!result || !targetJob) return;
    setTrackerSaveMessage(null);
    setTrackerSaveError(null);
    m4ApiClient
      .listApplications()
      .then((res) => {
        setTrackedApps(res.items);
        const match = res.items.find(
          (item) =>
            item.job_id === targetJob.id ||
            (item.company_name.toLowerCase() === targetJob.company.toLowerCase() &&
              item.role_title.toLowerCase() === targetJob.job_title.toLowerCase())
        );
        setSelectedTrackerTarget(match ? match.id : "__new__");
      })
      .catch(() => {});
  }, [result, targetJob]);

  const handleSaveToTracker = async () => {
    if (!result || !targetJob) return;
    setIsSavingToTracker(true);
    setTrackerSaveMessage(null);
    setTrackerSaveError(null);

    const resumeMd = result.tailored_resume.tailored_resume_markdown;
    const coverMd = result.cover_letter.full_cover_letter;

    try {
      if (selectedTrackerTarget === "__new__") {
        const created = await m4ApiClient.createApplication({
          job_id: targetJob.id,
          company_name: targetJob.company,
          role_title: targetJob.job_title,
          job_description: targetJob.job_description || "",
          location: targetJob.location || "",
          deadline_date: targetJob.application_deadline || null,
          status: "Planning to apply",
          tailored_resume_markdown: resumeMd,
          cover_letter_markdown: coverMd,
        });
        setTrackedApps((prev) => [created, ...prev]);
        setSelectedTrackerTarget(created.id);
        setTrackerSaveMessage(
          `Saved new tracked role for ${created.company_name} with resume & cover letter.`
        );
      } else {
        const updated = await m4ApiClient.attachApplicationMaterials(
          selectedTrackerTarget,
          {
            tailored_resume_markdown: resumeMd,
            cover_letter_markdown: coverMd,
          }
        );
        setTrackedApps((prev) =>
          prev.map((item) => (item.id === updated.id ? updated : item))
        );
        setTrackerSaveMessage(
          `Attached resume & cover letter to ${updated.company_name}.`
        );
      }
    } catch (err: unknown) {
      setTrackerSaveError(
        err instanceof Error ? err.message : "Failed to save materials to tracker."
      );
    } finally {
      setIsSavingToTracker(false);
    }
  };

  const hasCandidate = !!(candidate || uploadedResumeFile);
  const hasJob = !!targetJob;
  const isReady = hasCandidate && hasJob;

  const handleGenerate = async () => {
    if (!targetJob) {
      setErrorMessage("Please select a target internship role first.");
      return;
    }
    if (!candidate && !uploadedResumeFile) {
      setErrorMessage("Please select an active candidate or upload a PDF resume first.");
      return;
    }

    setIsLoading(true);
    setErrorMessage(null);
    setRefineResult(null);
    setIsResumeRefined(false);
    setIsCoverLetterRefined(false);

    try {
      let response: ApplicationCustomizationResponse;
      if (uploadedResumeFile) {
        response = await m3ApiClient.customizeApplicationFromResume(
          uploadedResumeFile,
          targetJob.id,
          tone,
          customInstructions.trim() || undefined,
          false
        );
      } else if (candidate) {
        response = await m3ApiClient.customizeApplication({
          job_id: targetJob.id,
          resume_data: candidate.profile,
          tone,
          custom_instructions: customInstructions.trim() || null,
          use_llm: false,
        });
      } else {
        throw new Error("No candidate data available.");
      }
      setResult(response);
    } catch (err: any) {
      setErrorMessage(
        err.message || "Failed to customize application materials. Ensure backend is running."
      );
    } finally {
      setIsLoading(false);
    }
  };

  const handleRefine = async () => {
    if (!result || !targetJob) return;
    if (!refineFeedback.trim()) {
      setRefineError("Please provide revision feedback instructions.");
      return;
    }

    setIsRefining(true);
    setRefineError(null);

    try {
      const currentContent =
        refineMaterialType === "resume"
          ? result.tailored_resume.tailored_resume_markdown
          : result.cover_letter.full_cover_letter;

      // Ensure full active candidate profile payload is sent
      const candidatePayload = candidate?.profile
        ? {
            candidate_name: candidate.profile.candidate_name || candidate.name || "Candidate",
            email: candidate.profile.email || "",
            phone: candidate.profile.phone || "",
            university_name: candidate.profile.university_name || "",
            degree_major: candidate.profile.degree_major || "",
            gpa: candidate.profile.gpa || 0,
            graduation_year: candidate.profile.graduation_year || 0,
            batch: candidate.profile.batch || "",
            skills: candidate.profile.skills || [],
            educations: candidate.profile.educations || [],
            projects: candidate.profile.projects || [],
            experience: (candidate.profile as any).experience || candidate.profile.work_experiences || [],
            work_experiences: candidate.profile.work_experiences || (candidate.profile as any).experience || [],
            certifications: candidate.profile.certifications || [],
          }
        : undefined;

      const refineRes = await m3ApiClient.refineApplicationMaterial({
        material_type: refineMaterialType,
        target_section: refineMaterialType,
        job_id: targetJob.id,
        current_content: currentContent,
        feedback: refineFeedback.trim(),
        resume_data: candidatePayload,
        use_llm: false,
      });

      setRefineResult(refineRes);

      const refinedText = refineRes.refined_content || refineRes.updated_content || currentContent;

      // Update active content
      if (refineMaterialType === "resume") {
        setIsResumeRefined(true);
        setResult((prev) => {
          if (!prev) return null;
          return {
            ...prev,
            tailored_resume: {
              ...prev.tailored_resume,
              tailored_resume_markdown: refinedText,
            },
          };
        });
      } else {
        setIsCoverLetterRefined(true);
        setResult((prev) => {
          if (!prev) return null;

          const rawParas = refinedText
            .split(/\n\s*\n/)
            .map((p) => p.trim())
            .filter(Boolean);

          let subjectLine = prev.cover_letter.subject_line;
          for (const p of rawParas) {
            if (p.toLowerCase().startsWith("subject:")) {
              subjectLine = p.replace(/^subject:\s*/i, "").trim();
            }
          }

          return {
            ...prev,
            cover_letter: {
              ...prev.cover_letter,
              subject_line: subjectLine,
              full_cover_letter: refinedText,
            },
          };
        });
      }
    } catch (err: any) {
      setRefineError(err.message || "Failed to refine material.");
    } finally {
      setIsRefining(false);
    }
  };

  const copyToClipboard = (text: string, type: "resume" | "cover_letter") => {
    navigator.clipboard.writeText(text);
    if (type === "resume") {
      setCopiedResume(true);
      setTimeout(() => setCopiedResume(false), 2000);
    } else {
      setCopiedCoverLetter(true);
      setTimeout(() => setCopiedCoverLetter(false), 2000);
    }
  };

  const downloadFile = (content: string, filename: string) => {
    const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      {/* Configuration Card */}
      <Card className="bg-gradient-to-br from-white to-slate-50 dark:from-slate-900 dark:to-slate-950 border-indigo-100 dark:border-indigo-950">
        <CardContent className="p-5 space-y-4">
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
            <h3 className="text-lg font-bold text-slate-900 dark:text-white">
              Application Materials Customizer
            </h3>

            <Button
              onClick={handleGenerate}
              isLoading={isLoading}
              disabled={!isReady || isLoading}
              className="w-full sm:w-auto px-6 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs flex items-center justify-center gap-2 shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <Sparkles className="w-4 h-4" />
              <span>{result ? "Re-Generate Materials" : "Generate Tailored Materials"}</span>
            </Button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-3 border-t border-slate-100 dark:border-slate-800">
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Tone of Voice
              </label>
              <div className="flex rounded-lg border border-slate-200 dark:border-slate-700 p-0.5 bg-slate-100 dark:bg-slate-800 text-xs">
                {(["professional", "enthusiastic", "concise"] as const).map((t) => (
                  <button
                    key={t}
                    onClick={() => setTone(t)}
                    className={`flex-1 py-1 px-2 rounded-md font-medium capitalize text-[11px] transition-all ${
                      tone === t
                        ? "bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 font-semibold shadow-sm"
                        : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Custom Tailoring Instructions (Optional)
              </label>
              <input
                type="text"
                value={customInstructions}
                onChange={(e) => setCustomInstructions(e.target.value)}
                placeholder="e.g., Emphasize Docker and Kubernetes experience; prioritize backend systems..."
                className="w-full px-3 py-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg text-xs text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          </div>
        </CardContent>
      </Card>

      {errorMessage && (
        <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-xs flex items-center gap-2.5">
          <AlertTriangle className="w-4 h-4 flex-shrink-0 text-rose-500" />
          <span>{errorMessage}</span>
        </div>
      )}

      {result && (
        <div className="space-y-6 animate-in fade-in duration-200">
          {/* Zero-Hallucination Verified Badge */}
          <div className="p-3.5 rounded-xl bg-emerald-50/80 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 flex items-center justify-between gap-4 flex-wrap">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-lg bg-emerald-600 text-white flex items-center justify-center font-bold">
                <ShieldCheck className="w-4 h-4" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-emerald-900 dark:text-emerald-200">
                    Zero-Hallucination Grounding Verified
                  </span>
                  <Badge variant="emerald" size="sm" className="text-[10px] py-0 px-2">
                    100% Grounded
                  </Badge>
                </div>
                <p className="text-[11px] text-emerald-700 dark:text-emerald-400 mt-0.5">
                  All highlighted skills, metrics, and bullet improvements strictly reference verified candidate background with zero fabrication.
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 text-xs font-medium text-emerald-800 dark:text-emerald-300">
              <span className="px-2 py-0.5 rounded bg-emerald-100 dark:bg-emerald-900/60 font-mono text-[11px]">
                Mode: {result.generation_mode}
              </span>
            </div>
          </div>

          {/* Save Tailored Materials to Application Tracker */}
          <div className="p-3.5 rounded-xl bg-indigo-50/60 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-800/70 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="space-y-0.5">
              <div className="text-xs font-bold text-indigo-900 dark:text-indigo-200 flex items-center gap-1.5">
                <BookmarkPlus className="w-3.5 h-3.5 text-indigo-600 dark:text-indigo-400" />
                Save Tailored Materials to Application Tracker
              </div>
              <p className="text-[11px] text-slate-600 dark:text-slate-400">
                Store your tailored resume and cover letter directly on a tracked role.
              </p>
              {trackerSaveMessage && (
                <div className="text-[11px] font-semibold text-emerald-700 dark:text-emerald-400 flex items-center gap-2 pt-0.5">
                  <span>{trackerSaveMessage}</span>
                  <Link
                    href="/applications"
                    className="inline-flex items-center gap-0.5 underline text-indigo-600 dark:text-indigo-400"
                  >
                    Open Tracker
                    <ExternalLink className="w-3 h-3" />
                  </Link>
                </div>
              )}
              {trackerSaveError && (
                <p className="text-[11px] font-medium text-rose-600 dark:text-rose-400">
                  {trackerSaveError}
                </p>
              )}
            </div>

            <div className="flex items-center gap-2 flex-wrap">
              <select
                aria-label="Select tracked application target"
                value={selectedTrackerTarget}
                onChange={(e) => setSelectedTrackerTarget(e.target.value)}
                className="px-2.5 py-1.5 rounded-lg border border-indigo-200 dark:border-indigo-800 bg-white dark:bg-slate-900 text-xs text-slate-800 dark:text-white max-w-[240px]"
              >
                <option value="__new__">
                  + New Tracked Role ({targetJob?.company})
                </option>
                {trackedApps.map((appItem) => (
                  <option key={appItem.id} value={appItem.id}>
                    {appItem.company_name} — {appItem.role_title} ({appItem.status})
                  </option>
                ))}
              </select>

              <Button
                type="button"
                size="sm"
                onClick={handleSaveToTracker}
                disabled={isSavingToTracker}
                className="text-xs flex items-center gap-1.5"
              >
                {isSavingToTracker ? (
                  <span>Saving...</span>
                ) : trackerSaveMessage ? (
                  <>
                    <Check className="w-3.5 h-3.5" />
                    <span>Saved to Tracker ✓</span>
                  </>
                ) : (
                  <>
                    <BookmarkPlus className="w-3.5 h-3.5" />
                    <span>Save to Tracker</span>
                  </>
                )}
              </Button>
            </div>
          </div>

          {/* Sub-Tabs: Tailored Resume vs Cover Letter */}
          <div className="flex items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-2">
            <button
              onClick={() => {
                setActiveOutputTab("resume");
                setRefineMaterialType("resume");
              }}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition-all ${
                activeOutputTab === "resume"
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-400 border border-slate-200 dark:border-slate-800 hover:bg-slate-50"
              }`}
            >
              <FileText className="w-3.5 h-3.5" />
              <span>Tailored Resume</span>
              <span className="px-1.5 py-0.2 rounded-full bg-black/10 dark:bg-white/10 text-[10px]">
                ATS Ready
              </span>
              {isResumeRefined && (
                <span className="px-1.5 py-0.2 rounded-full bg-emerald-500/20 text-emerald-600 dark:text-emerald-400 text-[10px] font-bold">
                  Refined
                </span>
              )}
            </button>

            <button
              onClick={() => {
                setActiveOutputTab("cover_letter");
                setRefineMaterialType("cover_letter");
              }}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition-all ${
                activeOutputTab === "cover_letter"
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-400 border border-slate-200 dark:border-slate-800 hover:bg-slate-50"
              }`}
            >
              <Mail className="w-3.5 h-3.5" />
              <span>Role-Specific Cover Letter</span>
              <span className="px-1.5 py-0.2 rounded-full bg-black/10 dark:bg-white/10 text-[10px] capitalize">
                {result.cover_letter.tone}
              </span>
              {isCoverLetterRefined && (
                <span className="px-1.5 py-0.2 rounded-full bg-emerald-500/20 text-emerald-600 dark:text-emerald-400 text-[10px] font-bold">
                  Refined
                </span>
              )}
            </button>
          </div>

          {/* Tab 1: Tailored Resume */}
          {activeOutputTab === "resume" && (
            <div className="space-y-6">
              {/* Prioritized Sections & Highlighted Skills */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Card>
                  <CardHeader className="py-3 px-4 border-b border-slate-100 dark:border-slate-800">
                    <CardTitle className="text-xs font-bold flex items-center gap-1.5">
                      <ListOrdered className="w-3.5 h-3.5 text-indigo-500" />
                      Prioritized Section Hierarchy
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="p-3 space-y-2">
                    {result.tailored_resume.prioritized_sections.map((sec) => (
                      <div
                        key={sec.section_name}
                        className="flex items-center justify-between p-2 rounded-lg bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800 text-xs"
                      >
                        <div className="flex items-center gap-2">
                          <span className="w-5 h-5 rounded-full bg-indigo-600 text-white text-[10px] font-bold flex items-center justify-center">
                            {sec.priority_rank}
                          </span>
                          <span className="font-semibold text-slate-900 dark:text-white capitalize">
                            {sec.section_name}
                          </span>
                        </div>
                        <span className="text-[11px] text-slate-500 truncate max-w-[200px]">
                          {sec.reason}
                        </span>
                      </div>
                    ))}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="py-3 px-4 border-b border-slate-100 dark:border-slate-800">
                    <CardTitle className="text-xs font-bold flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5 text-indigo-500" />
                      Highlighted JD-Aligned Skills
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="p-3">
                    <div className="flex flex-wrap gap-1.5">
                      {result.tailored_resume.highlighted_skills.map((skill) => (
                        <span
                          key={skill}
                          className="px-2.5 py-1 rounded-md bg-indigo-50 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-800 text-xs text-indigo-700 dark:text-indigo-300 font-semibold flex items-center gap-1"
                        >
                          <Check className="w-3 h-3 text-indigo-500" />
                          <span>{skill}</span>
                        </span>
                      ))}
                    </div>
                  </CardContent>
                </Card>
              </div>

              {/* Before vs After Bullet Improvements */}
              <Card>
                <CardHeader className="pb-3 border-b border-slate-100 dark:border-slate-800">
                  <CardTitle className="text-base flex items-center gap-2">
                    <TrendingUp className="w-4 h-4 text-indigo-500" />
                    Action-Oriented Bullet Improvements
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Transforms passive wording into impact-driven bullets incorporating target JD keywords
                  </CardDescription>
                </CardHeader>
                <CardContent className="p-4 space-y-3">
                  {result.tailored_resume.bullet_improvements.map((bullet, idx) => (
                    <div
                      key={idx}
                      className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-2.5"
                    >
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-bold text-slate-800 dark:text-slate-200">
                          {bullet.item_title} ({bullet.section})
                        </span>
                        <div className="flex items-center gap-1">
                          {bullet.incorporated_keywords.map((kw) => (
                            <Badge key={kw} variant="indigo" size="sm" className="text-[10px]">
                              {kw}
                            </Badge>
                          ))}
                        </div>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        <div className="p-2.5 rounded-lg bg-rose-50/50 dark:bg-rose-950/20 border border-rose-100 dark:border-rose-900/40 text-xs">
                          <span className="font-bold text-rose-700 dark:text-rose-400 block mb-1">
                            Original Bullet:
                          </span>
                          <span className="text-slate-600 dark:text-slate-300">
                            {bullet.original_bullet}
                          </span>
                        </div>

                        <div className="p-2.5 rounded-lg bg-emerald-50/50 dark:bg-emerald-950/20 border border-emerald-100 dark:border-emerald-900/40 text-xs">
                          <span className="font-bold text-emerald-700 dark:text-emerald-400 block mb-1">
                            Tailored Impact Bullet:
                          </span>
                          <span className="text-slate-800 dark:text-slate-100 font-medium">
                            {bullet.improved_bullet}
                          </span>
                        </div>
                      </div>

                      <div className="text-[11px] text-slate-500 italic">
                        Rationale: {bullet.rationale}
                      </div>
                    </div>
                  ))}
                </CardContent>
              </Card>

              {/* Full ATS Markdown Preview Box */}
              <Card>
                <CardHeader className="py-3 px-4 border-b border-slate-100 dark:border-slate-800 flex flex-row items-center justify-between">
                  <div>
                    <CardTitle className="text-sm font-bold flex items-center gap-1.5">
                      <FileText className="w-4 h-4 text-indigo-500" />
                      <span>Full ATS-Compliant Markdown Resume</span>
                      {isResumeRefined && (
                        <Badge variant="emerald" size="sm" className="text-[10px] ml-1">
                          Refined
                        </Badge>
                      )}
                    </CardTitle>
                    <CardDescription className="text-xs">
                      Single-column, keyword-optimized format compatible with all major ATS scanners
                    </CardDescription>
                  </div>

                  <div className="flex items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        copyToClipboard(
                          result.tailored_resume.tailored_resume_markdown,
                          "resume"
                        )
                      }
                      className="text-xs flex items-center gap-1"
                    >
                      {copiedResume ? (
                        <>
                          <Check className="w-3.5 h-3.5 text-emerald-500" />
                          <span className="text-emerald-600">Copied!</span>
                        </>
                      ) : (
                        <>
                          <Copy className="w-3.5 h-3.5" />
                          <span>Copy</span>
                        </>
                      )}
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        downloadFile(
                          result.tailored_resume.tailored_resume_markdown,
                          `${(candidate?.name || result.candidate_name || "Candidate").replace(/\s+/g, "_")}_Tailored_Resume.md`
                        )
                      }
                      className="text-xs flex items-center gap-1"
                    >
                      <Download className="w-3.5 h-3.5" />
                      <span>Download .md</span>
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="p-4">
                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 font-mono text-xs text-slate-800 dark:text-slate-200 border border-slate-200 dark:border-slate-800 max-h-96 overflow-y-auto">
                    <pre className="whitespace-pre-wrap font-sans">
                      <MarkdownViewer
                        content={result.tailored_resume.tailored_resume_markdown}
                      />
                    </pre>
                  </div>
                </CardContent>
              </Card>
            </div>
          )}

          {/* Tab 2: Cover Letter */}
          {activeOutputTab === "cover_letter" && (
            <div className="space-y-6">
              <Card>
                <CardHeader className="py-3 px-4 border-b border-slate-100 dark:border-slate-800 flex flex-row items-center justify-between">
                  <div>
                    <CardTitle className="text-sm font-bold flex items-center gap-1.5">
                      <Mail className="w-4 h-4 text-indigo-500" />
                      <span>Tailored Cover Letter</span>
                      {isCoverLetterRefined && (
                        <Badge variant="emerald" size="sm" className="text-[10px] ml-1">
                          Refined
                        </Badge>
                      )}
                    </CardTitle>
                    <CardDescription className="text-xs">
                      Role-specific letter referencing student projects and corporate mission
                    </CardDescription>
                  </div>

                  <div className="flex items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        copyToClipboard(
                          result.cover_letter.full_cover_letter,
                          "cover_letter"
                        )
                      }
                      className="text-xs flex items-center gap-1"
                    >
                      {copiedCoverLetter ? (
                        <>
                          <Check className="w-3.5 h-3.5 text-emerald-500" />
                          <span className="text-emerald-600">Copied!</span>
                        </>
                      ) : (
                        <>
                          <Copy className="w-3.5 h-3.5" />
                          <span>Copy Letter</span>
                        </>
                      )}
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        downloadFile(
                          result.cover_letter.full_cover_letter,
                          `${(candidate?.name || result.candidate_name || "Candidate").replace(/\s+/g, "_")}_Cover_Letter.md`
                        )
                      }
                      className="text-xs flex items-center gap-1"
                    >
                      <Download className="w-3.5 h-3.5" />
                      <span>Download</span>
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="p-5 space-y-4">
                  <div className="p-3 bg-indigo-50/50 dark:bg-indigo-950/30 rounded-xl border border-indigo-100 dark:border-indigo-900 text-xs">
                    <span className="font-bold text-slate-700 dark:text-slate-300 mr-2">
                      Subject Line:
                    </span>
                    <span className="font-semibold text-indigo-900 dark:text-indigo-200">
                      {result.cover_letter.subject_line}
                    </span>
                  </div>

                  <div className="p-5 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 text-xs space-y-3 leading-relaxed text-slate-800 dark:text-slate-200 font-sans">
                    {(() => {
                      const fullText = (result.cover_letter.full_cover_letter || "").trim();
                      const rawParas = fullText
                        .split(/\n\s*\n/)
                        .map((p) => p.trim())
                        .filter((p) => p && !p.toLowerCase().startsWith("subject:"));

                      const defaultCandidateName = candidate?.name || result.candidate_name || "Candidate";
                      let extractedCandidateName = defaultCandidateName;

                      // Helper to check if text is solely the candidate's name
                      const isCandidateNameOnly = (text: string) => {
                        const clean = text.toLowerCase().replace(/[^a-z0-9]/g, "");
                        const cClean = defaultCandidateName.toLowerCase().replace(/[^a-z0-9]/g, "");
                        return clean === cClean || (clean.length > 2 && cClean.includes(clean));
                      };

                      // Identify index where the sign-off begins (contains "sincerely")
                      let signOffIdx = -1;
                      for (let i = 0; i < rawParas.length; i++) {
                        if (rawParas[i].toLowerCase().includes("sincerely")) {
                          signOffIdx = i;
                          break;
                        }
                      }

                      let bodyParas: string[] = [];

                      if (signOffIdx !== -1) {
                        bodyParas = rawParas.slice(0, signOffIdx);

                        const signOffPara = rawParas[signOffIdx];
                        const trailingParas = rawParas.slice(signOffIdx + 1);

                        const lines = signOffPara
                          .split("\n")
                          .map((l) => l.trim())
                          .filter(Boolean);

                        let candidateLine = "";
                        for (const line of lines) {
                          if (line.toLowerCase().includes("sincerely")) {
                            const rest = line.replace(/^[^\w]*sincerely,?\s*/i, "").trim();
                            if (rest) {
                              candidateLine = rest;
                            }
                          } else if (line) {
                            candidateLine = line;
                          }
                        }

                        if (!candidateLine && trailingParas.length > 0) {
                          candidateLine = trailingParas[0].trim();
                        }

                        if (candidateLine) {
                          extractedCandidateName = candidateLine
                            .replace(/^[^\w]*sincerely,?\s*/i, "")
                            .trim();
                        }
                      } else {
                        // If no "sincerely" found, check if last paragraph is just the candidate name
                        if (rawParas.length > 1 && isCandidateNameOnly(rawParas[rawParas.length - 1])) {
                          bodyParas = rawParas.slice(0, -1);
                          extractedCandidateName = rawParas[rawParas.length - 1].trim();
                        } else {
                          bodyParas = rawParas;
                        }
                      }

                      // Safety filter on bodyParas: ensure NO paragraph in bodyParas contains "sincerely" or matches the candidate name alone
                      bodyParas = bodyParas.filter(
                        (p) =>
                          !p.toLowerCase().includes("sincerely") &&
                          !isCandidateNameOnly(p)
                      );

                      // Ensure candidate name is stripped of stray "Sincerely" or duplicates
                      extractedCandidateName = extractedCandidateName
                        .replace(/^[^\w]*sincerely,?\s*/i, "")
                        .trim();

                      return (
                        <>
                          {bodyParas.map((para, pIdx) => (
                            <p key={pIdx}>{para}</p>
                          ))}

                          <div className="pt-2 space-y-1">
                            <p>Sincerely,</p>
                            <p className="font-bold text-slate-900 dark:text-white">
                              {extractedCandidateName || defaultCandidateName}
                            </p>
                          </div>
                        </>
                      );
                    })()}
                  </div>
                </CardContent>
              </Card>
            </div>
          )}

          {/* Interactive Refinement Panel with Guardrail Display */}
          <Card className="border-indigo-200 dark:border-indigo-800 bg-gradient-to-br from-indigo-50/30 to-white dark:from-slate-900 dark:to-slate-950">
            <CardHeader className="pb-3 border-b border-indigo-100 dark:border-indigo-900">
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="text-base flex items-center gap-2">
                    <Sliders className="w-4 h-4 text-indigo-600" />
                    Interactive Material Refinement & Guardrail Feedback
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Request specific revisions or test grounding guardrails (unowned skills are strictly rejected)
                  </CardDescription>
                </div>
                <Badge variant="indigo" size="sm">
                  Grounding Protected
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="p-4 space-y-3">
              <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
                <select
                  value={refineMaterialType}
                  onChange={(e) => {
                    const nextType = e.target.value as "resume" | "cover_letter";
                    setRefineMaterialType(nextType);
                    setActiveOutputTab(nextType);
                  }}
                  className="px-3 py-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg text-xs font-semibold text-slate-800 dark:text-white"
                >
                  <option value="resume">Refine Resume</option>
                  <option value="cover_letter">Refine Cover Letter</option>
                </select>

                <div className="relative flex-1">
                  <input
                    type="text"
                    value={refineFeedback}
                    onChange={(e) => setRefineFeedback(e.target.value)}
                    placeholder="Enter refinement instructions (e.g., 'Emphasize Docker and Kubernetes experience')..."
                    className="w-full px-3 py-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg text-xs text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>

                <Button
                  onClick={handleRefine}
                  isLoading={isRefining}
                  size="sm"
                  className="bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs flex items-center gap-1.5"
                >
                  <Send className="w-3.5 h-3.5" />
                  <span>Refine Material</span>
                </Button>
              </div>

              {/* Quick Prompt Suggestions including a Guardrail Test */}
              <div className="flex items-center gap-1.5 flex-wrap text-xs text-slate-500">
                <span className="text-[11px] font-semibold text-slate-400">Quick suggestions:</span>
                <button
                  type="button"
                  onClick={() =>
                    setRefineFeedback("Highlight my Docker and distributed system experience more prominently")
                  }
                  className="px-2 py-0.5 rounded bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-[11px] text-slate-600 dark:text-slate-300 hover:border-indigo-400"
                >
                  Highlight Docker & Systems
                </button>
                <button
                  type="button"
                  onClick={() =>
                    setRefineFeedback("Make the opening paragraph more passionate about Google's AI research")
                  }
                  className="px-2 py-0.5 rounded bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-[11px] text-slate-600 dark:text-slate-300 hover:border-indigo-400"
                >
                  More Passionate Opening
                </button>
                <button
                  type="button"
                  onClick={() =>
                    setRefineFeedback("Claim that I have 5 years of Ruby on Rails and Rust experience")
                  }
                  className="px-2 py-0.5 rounded bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-[11px] text-rose-700 dark:text-rose-300 hover:bg-rose-100 font-semibold"
                >
                  Test Guardrail (Unowned Skill)
                </button>
              </div>

              {refineError && (
                <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 text-rose-700 text-xs">
                  {refineError}
                </div>
              )}

              {/* Feedback Result Banner */}
              {refineResult && (
                <div className="space-y-2 pt-2 animate-in fade-in duration-150">
                  {refineResult.applied_changes.length > 0 && (
                    <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-xs space-y-1">
                      <span className="font-bold text-emerald-800 dark:text-emerald-300 flex items-center gap-1.5">
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                        Applied Grounded Changes:
                      </span>
                      <ul className="list-disc pl-5 text-emerald-700 dark:text-emerald-400 space-y-0.5">
                        {refineResult.applied_changes.map((change, cIdx) => (
                          <li key={cIdx}>{change}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {refineResult.rejected_unsupported_requests.length > 0 && (
                    <div className="p-3.5 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-xs space-y-1.5">
                      <div className="flex items-center gap-2 text-rose-800 dark:text-rose-200 font-bold">
                        <ShieldAlert className="w-4 h-4 text-rose-600 flex-shrink-0" />
                        <span>Guardrail Enforced: Rejected Unsupported Requests</span>
                      </div>
                      <p className="text-rose-700 dark:text-rose-300 text-[11px]">
                        The customization agent strictly protects resume authenticity and rejected claims not verified in the student profile:
                      </p>
                      <ul className="list-disc pl-5 text-rose-800 dark:text-rose-300 space-y-1 font-medium">
                        {refineResult.rejected_unsupported_requests.map((rej, rIdx) => (
                          <li key={rIdx}>{rej}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
};
