"use client";

import React, { useState } from "react";
import {
  ShieldAlert,
  FileText,
  Zap,
  Bot,
  AlertTriangle,
} from "lucide-react";
import { PresetCandidate } from "@/lib/curated-jobs";
import { StandardJobPosting } from "@/lib/m3-types";
import { SharedContextBar } from "@/components/m3/SharedContextBar";
import { SkillGapView } from "@/components/m3/SkillGapView";
import { CustomizerView } from "@/components/m3/CustomizerView";
import { InterviewPrepView } from "@/components/m3/InterviewPrepView";
import { AssistantChatView } from "@/components/m3/AssistantChatView";

type CareerAgentTabKey = "skill_gap" | "customizer" | "interview_prep" | "assistant";

export default function CareerAgentsPage() {
  const [activeTab, setActiveTab] = useState<CareerAgentTabKey>("skill_gap");
  const [selectedCandidate, setSelectedCandidate] = useState<PresetCandidate | null>(null);
  const [uploadedResumeFile, setUploadedResumeFile] = useState<File | null>(null);
  const [selectedJob, setSelectedJob] = useState<StandardJobPosting | null>(null);

  const tabs: Array<{
    key: CareerAgentTabKey;
    label: string;
    subLabel: string;
    icon: React.ReactNode;
  }> = [
    {
      key: "skill_gap",
      label: "Skill Gap Analysis",
      subLabel: "5-Facet Readiness Diagnostic",
      icon: <ShieldAlert className="w-4 h-4" />,
    },
    {
      key: "customizer",
      label: "Resume & Cover Letter",
      subLabel: "ATS Tailoring & Guardrail",
      icon: <FileText className="w-4 h-4" />,
    },
    {
      key: "interview_prep",
      label: "Interview Prep & Mock",
      subLabel: "5 Categories & Mock Sandbox",
      icon: <Zap className="w-4 h-4" />,
    },
    {
      key: "assistant",
      label: "Career Assistant",
      subLabel: "Multi-Turn Dialogue & Routing",
      icon: <Bot className="w-4 h-4" />,
    },
  ];

  const hasCandidate = !!(selectedCandidate || uploadedResumeFile);
  const hasJob = !!selectedJob;

  const candidateKey =
    [
      selectedCandidate?.id,
      uploadedResumeFile
        ? `${uploadedResumeFile.name}-${uploadedResumeFile.size}-${uploadedResumeFile.lastModified}`
        : null,
    ]
      .filter(Boolean)
      .join("::") || "none";

  const jobKey = selectedJob?.id || (selectedJob as any)?.job_id || "none";

  const getPrerequisiteAlert = () => {
    if (activeTab === "assistant") {
      if (!hasCandidate) {
        return "Please select an active candidate (or upload a PDF resume) in the shared context bar below to chat with the Career Assistant.";
      }
      return null;
    }

    if (!hasCandidate && !hasJob) {
      if (activeTab === "skill_gap") {
        return "Please select an active candidate (or upload a PDF resume) and select a target internship role in the shared context bar below to run the 5-facet skill gap analysis.";
      }
      if (activeTab === "customizer") {
        return "Please select an active candidate (or upload a PDF resume) and select a target internship role in the shared context bar below to tailor your resume and cover letter.";
      }
      if (activeTab === "interview_prep") {
        return "Please select an active candidate (or upload a PDF resume) and select a target internship role in the shared context bar below to generate your interview prep plan and start a mock interview.";
      }
    } else if (!hasCandidate) {
      if (activeTab === "skill_gap") {
        return "Please select an active candidate (or upload a PDF resume) in the shared context bar below to run the 5-facet skill gap analysis.";
      }
      if (activeTab === "customizer") {
        return "Please select an active candidate (or upload a PDF resume) in the shared context bar below to tailor your resume and cover letter.";
      }
      if (activeTab === "interview_prep") {
        return "Please select an active candidate (or upload a PDF resume) in the shared context bar below to generate your interview prep plan and start a mock interview.";
      }
    } else if (!hasJob) {
      if (activeTab === "skill_gap") {
        return "Please select a target internship role in the shared context bar below to run the 5-facet skill gap analysis.";
      }
      if (activeTab === "customizer") {
        return "Please select a target internship role in the shared context bar below to tailor your resume and cover letter.";
      }
      if (activeTab === "interview_prep") {
        return "Please select a target internship role in the shared context bar below to generate your interview prep plan and start a mock interview.";
      }
    }

    return null;
  };

  const prerequisiteAlert = getPrerequisiteAlert();

  return (
    <div className="space-y-6">
      {/* Centralized Prerequisite Action Required Banner */}
      {prerequisiteAlert && (
        <div className="p-3.5 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800/50 flex items-start gap-2.5 text-xs text-amber-800 dark:text-amber-300 animate-in fade-in duration-150">
          <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400 flex-shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold">Action required:</span> {prerequisiteAlert}
          </div>
        </div>
      )}

      {/* Shared Candidate & Target Internship Context Bar */}
      <SharedContextBar
        selectedCandidate={selectedCandidate}
        uploadedResumeFile={uploadedResumeFile}
        selectedJob={selectedJob}
        onSelectCandidate={setSelectedCandidate}
        onUploadResume={setUploadedResumeFile}
        onSelectJob={setSelectedJob}
      />

      {/* 4 Agent Navigation Tabs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-2.5">
        {tabs.map((tab) => {
          const isActive = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`p-3.5 rounded-2xl border text-left transition-all relative overflow-hidden ${
                isActive
                  ? "bg-white dark:bg-slate-900 border-indigo-500 dark:border-indigo-500 shadow-md ring-2 ring-indigo-500/10"
                  : "bg-white/60 dark:bg-slate-900/60 border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700"
              }`}
            >
              <div className="flex items-center justify-between mb-1.5">
                <div
                  className={`w-7 h-7 rounded-lg flex items-center justify-center ${
                    isActive
                      ? "bg-indigo-600 text-white shadow-xs"
                      : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400"
                  }`}
                >
                  {tab.icon}
                </div>
              </div>

              <div className="font-bold text-xs sm:text-sm text-slate-900 dark:text-white">
                {tab.label}
              </div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate mt-0.5">
                {tab.subLabel}
              </div>

              {isActive && (
                <div className="absolute bottom-0 left-0 right-0 h-1 bg-gradient-to-r from-indigo-500 to-violet-600" />
              )}
            </button>
          );
        })}
      </div>

      {/* Active Tab View - Always mounted to preserve state across tab switches */}
      <div className="pt-2">
        <div className={activeTab === "skill_gap" ? "block" : "hidden"}>
          <SkillGapView
            key={`${candidateKey}-${jobKey}`}
            candidate={selectedCandidate}
            uploadedResumeFile={uploadedResumeFile}
            targetJob={selectedJob}
          />
        </div>

        <div className={activeTab === "customizer" ? "block" : "hidden"}>
          <CustomizerView
            key={`${candidateKey}-${jobKey}`}
            candidate={selectedCandidate}
            uploadedResumeFile={uploadedResumeFile}
            targetJob={selectedJob}
          />
        </div>

        <div className={activeTab === "interview_prep" ? "block" : "hidden"}>
          <InterviewPrepView
            key={`${candidateKey}-${jobKey}`}
            candidate={selectedCandidate}
            uploadedResumeFile={uploadedResumeFile}
            targetJob={selectedJob}
          />
        </div>

        <div className={activeTab === "assistant" ? "block" : "hidden"}>
          <AssistantChatView
            key={candidateKey}
            candidate={selectedCandidate}
            uploadedResumeFile={uploadedResumeFile}
            targetJob={selectedJob}
            onSelectJob={setSelectedJob}
            onNavigateToTab={(tabKey) => setActiveTab(tabKey as CareerAgentTabKey)}
          />
        </div>
      </div>
    </div>
  );
}
