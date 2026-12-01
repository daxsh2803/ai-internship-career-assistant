"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  TrendingUp,
  Sparkles,
  ShieldAlert,
  BookOpen,
  GraduationCap,
  Briefcase,
} from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { SkillGapAnalysisResponse, StandardJobPosting, SkillGapItem } from "@/lib/m3-types";
import { PresetCandidate } from "@/lib/curated-jobs";
import { m3ApiClient } from "@/lib/m3-api-client";

interface SkillGapViewProps {
  candidate: PresetCandidate | null;
  uploadedResumeFile: File | null;
  targetJob: StandardJobPosting | null;
}

export const SkillGapView: React.FC<SkillGapViewProps> = ({
  candidate,
  uploadedResumeFile,
  targetJob,
}) => {
  const [result, setResult] = useState<SkillGapAnalysisResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [activeCategoryTab, setActiveCategoryTab] = useState<string>("all");

  const hasCandidate = !!(candidate || uploadedResumeFile);
  const hasJob = !!targetJob;
  const isReady = hasCandidate && hasJob;

  const handleAnalyze = async () => {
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

    try {
      let response: SkillGapAnalysisResponse;
      if (uploadedResumeFile) {
        response = await m3ApiClient.analyzeSkillGapFromResume(
          uploadedResumeFile,
          targetJob.id,
          false
        );
      } else if (candidate) {
        response = await m3ApiClient.analyzeSkillGap({
          job_id: targetJob.id,
          resume_data: candidate.profile,
          use_llm: false,
        });
      } else {
        throw new Error("No candidate data available.");
      }
      setResult(response);
    } catch (err: any) {
      setErrorMessage(
        err.message || "Failed to analyze skill gaps. Ensure backend is running."
      );
    } finally {
      setIsLoading(false);
    }
  };

  const getReadinessBadgeVariant = (score: number) => {
    if (score >= 80) return "emerald";
    if (score >= 60) return "indigo";
    if (score >= 40) return "amber";
    return "rose";
  };

  const getSeverityBadgeVariant = (sev: string) => {
    switch (sev.toLowerCase()) {
      case "high":
        return "rose";
      case "medium":
        return "amber";
      case "low":
        return "slate";
      default:
        return "slate";
    }
  };

  const categoryLabels: Record<string, { label: string; icon: React.ReactNode; color: string }> = {
    critical_missing_skills: {
      label: "Critical Missing Skills",
      icon: <ShieldAlert className="w-3.5 h-3.5" />,
      color: "text-rose-600 bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800",
    },
    partially_demonstrated_skills: {
      label: "Partially Demonstrated",
      icon: <AlertTriangle className="w-3.5 h-3.5" />,
      color: "text-amber-600 bg-amber-50 dark:bg-amber-950/40 border-amber-200 dark:border-amber-800",
    },
    preferred_skills: {
      label: "Preferred Skills Gaps",
      icon: <TrendingUp className="w-3.5 h-3.5" />,
      color: "text-indigo-600 bg-indigo-50 dark:bg-indigo-950/40 border-indigo-200 dark:border-indigo-800",
    },
    experience_gaps: {
      label: "Experience / Projects",
      icon: <Briefcase className="w-3.5 h-3.5" />,
      color: "text-sky-600 bg-sky-50 dark:bg-sky-950/40 border-sky-200 dark:border-sky-800",
    },
    qualification_gaps: {
      label: "Qualifications & Degrees",
      icon: <GraduationCap className="w-3.5 h-3.5" />,
      color: "text-violet-600 bg-violet-50 dark:bg-violet-950/40 border-violet-200 dark:border-violet-800",
    },
  };

  const allGapsList: SkillGapItem[] = result
    ? activeCategoryTab === "all"
      ? result.all_gaps
      : result.gaps_by_category[activeCategoryTab] || []
    : [];

  return (
    <div className="space-y-6">
      {/* Action Header Card */}
      <Card className="bg-gradient-to-br from-white to-slate-50 dark:from-slate-900 dark:to-slate-950 border-indigo-100 dark:border-indigo-950">
        <CardContent className="p-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <h3 className="text-lg font-bold text-slate-900 dark:text-white">
            Skill Gap & Readiness Analysis
          </h3>

          <Button
            onClick={handleAnalyze}
            isLoading={isLoading}
            disabled={!isReady || isLoading}
            className="w-full sm:w-auto px-6 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs flex items-center justify-center gap-2 shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Sparkles className="w-4 h-4" />
            <span>{result ? "Re-Analyze Gaps" : "Run Skill Gap Analysis"}</span>
          </Button>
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
          {/* Readiness Score Banner */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Card className="p-5 flex items-center gap-4 bg-white dark:bg-slate-900 md:col-span-1">
              <div className="relative w-20 h-20 flex-shrink-0 flex items-center justify-center">
                <svg className="w-full h-full transform -rotate-90" viewBox="0 0 36 36">
                  <path
                    className="text-slate-100 dark:text-slate-800"
                    strokeWidth="3.5"
                    stroke="currentColor"
                    fill="none"
                    d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                  />
                  <path
                    className={
                      result.overall_readiness_score >= 80
                        ? "text-emerald-500"
                        : result.overall_readiness_score >= 60
                        ? "text-indigo-500"
                        : result.overall_readiness_score >= 40
                        ? "text-amber-500"
                        : "text-rose-500"
                    }
                    strokeDasharray={`${result.overall_readiness_score}, 100`}
                    strokeWidth="3.5"
                    strokeLinecap="round"
                    stroke="currentColor"
                    fill="none"
                    d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                  />
                </svg>
                <div className="absolute flex flex-col items-center">
                  <span className="text-xl font-extrabold text-slate-900 dark:text-white">
                    {Math.round(result.overall_readiness_score)}%
                  </span>
                  <span className="text-[9px] uppercase font-bold text-slate-400">Score</span>
                </div>
              </div>

              <div>
                <span className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                  Readiness Verdict
                </span>
                <div className="mt-1">
                  <Badge
                    variant={getReadinessBadgeVariant(result.overall_readiness_score)}
                    size="md"
                    className="font-bold text-xs"
                  >
                    {result.readiness_level}
                  </Badge>
                </div>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                  {result.all_gaps.length} total gap areas identified across 5 dimensions
                </p>
              </div>
            </Card>

            <Card className="p-5 bg-white dark:bg-slate-900 md:col-span-2">
              <span className="text-[11px] font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1.5 mb-2">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                Verified Candidate Strengths
              </span>
              <div className="flex flex-wrap gap-2">
                {result.strengths_summary.map((str, idx) => (
                  <span
                    key={idx}
                    className="px-2.5 py-1 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-xs text-emerald-800 dark:text-emerald-300 font-medium flex items-center gap-1.5"
                  >
                    <CheckCircle2 className="w-3 h-3 text-emerald-600 dark:text-emerald-400 flex-shrink-0" />
                    <span>{str}</span>
                  </span>
                ))}
              </div>
            </Card>
          </div>

          {/* 5 GapCategory Filter Tabs & List */}
          <Card>
            <CardHeader className="pb-3 border-b border-slate-100 dark:border-slate-800">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <CardTitle className="text-base flex items-center gap-2">
                    <ShieldAlert className="w-4 h-4 text-indigo-500" />
                    Categorized Skill Gaps & Deficiencies
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Detailed analysis with role-importance explanations and severity levels
                  </CardDescription>
                </div>

                <div className="flex items-center gap-1 overflow-x-auto pb-1 text-xs">
                  <button
                    onClick={() => setActiveCategoryTab("all")}
                    className={`px-3 py-1 rounded-lg text-xs font-semibold whitespace-nowrap transition-all ${
                      activeCategoryTab === "all"
                        ? "bg-indigo-600 text-white shadow-sm"
                        : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200"
                    }`}
                  >
                    All Gaps ({result.all_gaps.length})
                  </button>
                  {Object.entries(result.gaps_by_category).map(([catKey, items]) => {
                    const meta = categoryLabels[catKey] || {
                      label: catKey.replace(/_/g, " "),
                    };
                    if (items.length === 0) return null;
                    return (
                      <button
                        key={catKey}
                        onClick={() => setActiveCategoryTab(catKey)}
                        className={`px-2.5 py-1 rounded-lg text-xs font-semibold whitespace-nowrap transition-all flex items-center gap-1 ${
                          activeCategoryTab === catKey
                            ? "bg-indigo-600 text-white shadow-sm"
                            : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200"
                        }`}
                      >
                        <span>{meta.label}</span>
                        <span className="px-1.5 py-0.2 rounded-full bg-black/10 dark:bg-white/10 text-[10px]">
                          {items.length}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            </CardHeader>

            <CardContent className="p-4 space-y-3">
              {allGapsList.length === 0 ? (
                <div className="p-8 text-center text-xs text-slate-500">
                  <CheckCircle2 className="w-8 h-8 text-emerald-500 mx-auto mb-2 opacity-80" />
                  <p className="font-semibold text-slate-700 dark:text-slate-300">
                    No gaps detected in this category!
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Your profile fulfills or exceeds all evaluated criteria for this facet.
                  </p>
                </div>
              ) : (
                allGapsList.map((gap, idx) => {
                  const catMeta = categoryLabels[gap.category] || {
                    label: gap.category,
                    color: "text-slate-700 bg-slate-100 border-slate-200",
                  };
                  return (
                    <div
                      key={idx}
                      className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60 hover:border-slate-300 dark:hover:border-slate-700 transition-all space-y-2"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-bold text-sm text-slate-900 dark:text-white">
                            {gap.item_name}
                          </span>
                          <span
                            className={`px-2 py-0.5 rounded-md text-[10px] font-semibold border flex items-center gap-1 ${catMeta.color}`}
                          >
                            {catMeta.label}
                          </span>
                        </div>
                        <Badge
                          variant={getSeverityBadgeVariant(gap.severity)}
                          size="sm"
                          className="font-bold text-[10px]"
                        >
                          {gap.severity} Severity
                        </Badge>
                      </div>

                      {gap.current_evidence && (
                        <div className="text-xs text-slate-600 dark:text-slate-300 bg-slate-50 dark:bg-slate-800/60 p-2 rounded-lg border border-slate-100 dark:border-slate-800/60">
                          <span className="font-semibold text-slate-700 dark:text-slate-200 mr-1.5">
                            Current Evidence:
                          </span>
                          <span>{gap.current_evidence}</span>
                        </div>
                      )}

                      <div className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                        <span className="font-semibold text-slate-800 dark:text-slate-200">
                          Importance for Role:
                        </span>{" "}
                        {gap.importance_for_role}
                      </div>

                      <div className="text-xs text-indigo-700 dark:text-indigo-300 bg-indigo-50/70 dark:bg-indigo-950/40 p-2.5 rounded-lg border border-indigo-100 dark:border-indigo-900 flex items-start gap-2">
                        <Sparkles className="w-3.5 h-3.5 text-indigo-600 dark:text-indigo-400 flex-shrink-0 mt-0.5" />
                        <div>
                          <span className="font-bold mr-1">Actionable Recommendation:</span>
                          <span>{gap.recommendation}</span>
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </CardContent>
          </Card>

          {/* Action Plan Roadmap */}
          <Card>
            <CardHeader className="pb-3 border-b border-slate-100 dark:border-slate-800">
              <CardTitle className="text-base flex items-center gap-2">
                <BookOpen className="w-4 h-4 text-indigo-500" />
                Personalized Learning & Action Roadmap
              </CardTitle>
              <CardDescription className="text-xs">
                Step-by-step prioritized tasks to bridge gaps and maximize hireability for this role
              </CardDescription>
            </CardHeader>
            <CardContent className="p-4 space-y-2.5">
              {result.personalized_action_plan.map((step, idx) => (
                <div
                  key={idx}
                  className="flex items-start gap-3 p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800"
                >
                  <div className="w-6 h-6 rounded-full bg-indigo-600 text-white font-bold text-xs flex items-center justify-center flex-shrink-0 mt-0.5">
                    {idx + 1}
                  </div>
                  <div className="flex-1 text-xs text-slate-800 dark:text-slate-200 leading-relaxed">
                    {step}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
};
