"use client";

import React, { useState } from "react";
import {
  Award,
  Clock,
  Sparkles,
  CheckCircle2,
  AlertTriangle,
  Send,
  HelpCircle,
  Lightbulb,
  ChevronRight,
  ChevronDown,
  RotateCcw,
  Zap,
} from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import {
  InterviewPrepResponse,
  MockInterviewStartResponse,
  MockInterviewAnswerResponse,
  StandardJobPosting,
  InterviewQuestionItem,
  RevisionTopicItem,
  OverallSessionSummary,
} from "@/lib/m3-types";
import { PresetCandidate } from "@/lib/curated-jobs";
import { m3ApiClient } from "@/lib/m3-api-client";

interface InterviewPrepViewProps {
  candidate: PresetCandidate | null;
  uploadedResumeFile: File | null;
  targetJob: StandardJobPosting | null;
}

export const InterviewPrepView: React.FC<InterviewPrepViewProps> = ({
  candidate,
  uploadedResumeFile,
  targetJob,
}) => {
  const [activeMode, setActiveMode] = useState<"plan" | "mock">("plan");

  // Plan Mode state
  const [prepPlan, setPrepPlan] = useState<InterviewPrepResponse | null>(null);
  const [isGeneratingPlan, setIsGeneratingPlan] = useState(false);
  const [planError, setPlanError] = useState<string | null>(null);
  const [activeCategoryFilter, setActiveCategoryFilter] = useState<string>("all");
  const [expandedQuestionId, setExpandedQuestionId] = useState<string | null>(null);

  // Mock Interview Mode state
  const [mockSession, setMockSession] = useState<MockInterviewStartResponse | null>(null);
  const [isStartingMock, setIsStartingMock] = useState(false);
  const [mockError, setMockError] = useState<string | null>(null);
  const [currentAnswer, setCurrentAnswer] = useState("");
  const [isSubmittingAnswer, setIsSubmittingAnswer] = useState(false);
  const [currentEvaluation, setCurrentEvaluation] = useState<MockInterviewAnswerResponse | null>(null);
  const [sessionCompleted, setSessionCompleted] = useState(false);
  const [sessionSummary, setSessionSummary] = useState<OverallSessionSummary | null>(null);
  const [showModelAnswer, setShowModelAnswer] = useState(false);

  const hasCandidate = !!(candidate || uploadedResumeFile);
  const hasJob = !!targetJob;
  const isReady = hasCandidate && hasJob;

  const handleGeneratePlan = async () => {
    if (!targetJob) {
      setPlanError("Please select a target internship role first.");
      return;
    }
    if (!candidate && !uploadedResumeFile) {
      setPlanError("Please select an active candidate or upload a PDF resume first.");
      return;
    }

    setIsGeneratingPlan(true);
    setPlanError(null);

    try {
      let res: InterviewPrepResponse;
      if (uploadedResumeFile) {
        res = await m3ApiClient.generateInterviewPrepFromResume(
          uploadedResumeFile,
          targetJob.id,
          2,
          false
        );
      } else if (candidate) {
        res = await m3ApiClient.generateInterviewPrep({
          job_id: targetJob.id,
          resume_data: candidate.profile,
          questions_per_category: 2,
          use_llm: false,
        });
      } else {
        throw new Error("No candidate data available.");
      }
      setPrepPlan(res);
    } catch (err: any) {
      setPlanError(err.message || "Failed to generate interview prep plan.");
    } finally {
      setIsGeneratingPlan(false);
    }
  };

  const handleStartMock = async () => {
    if (!targetJob) {
      setMockError("Please select a target internship role first.");
      return;
    }
    if (!candidate && !uploadedResumeFile) {
      setMockError("Please select an active candidate or upload a PDF resume first.");
      return;
    }

    setIsStartingMock(true);
    setMockError(null);
    setCurrentEvaluation(null);
    setSessionCompleted(false);
    setSessionSummary(null);
    setCurrentAnswer("");

    try {
      const res = await m3ApiClient.startMockInterview({
        job_id: targetJob.id,
        resume_data: candidate ? candidate.profile : undefined,
        num_questions: 5,
        use_llm: false,
      });
      setMockSession(res);
    } catch (err: any) {
      setMockError(err.message || "Failed to start mock interview session.");
    } finally {
      setIsStartingMock(false);
    }
  };

  const handleSubmitAnswer = async () => {
    if (!mockSession || !currentAnswer.trim()) {
      setMockError("Please type an answer to submit.");
      return;
    }

    setIsSubmittingAnswer(true);
    setMockError(null);
    setShowModelAnswer(false);

    try {
      const evalRes = await m3ApiClient.evaluateMockInterviewAnswer({
        session_id: mockSession.session_id,
        answer: currentAnswer.trim(),
        use_llm: false,
      });

      setCurrentEvaluation(evalRes);

      if (evalRes.is_completed) {
        setSessionCompleted(true);
        if (evalRes.overall_session_summary) {
          setSessionSummary(evalRes.overall_session_summary as OverallSessionSummary);
        }
      }
    } catch (err: any) {
      setMockError(err.message || "Failed to evaluate answer.");
    } finally {
      setIsSubmittingAnswer(false);
    }
  };

  const handleNextQuestion = () => {
    if (currentEvaluation?.next_question && mockSession) {
      setMockSession({
        ...mockSession,
        current_question_index: mockSession.current_question_index + 1,
        current_question: currentEvaluation.next_question,
      });
      setCurrentAnswer("");
      setCurrentEvaluation(null);
      setShowModelAnswer(false);
    }
  };

  const categoryTitles: Record<string, string> = {
    technical: "Technical Questions",
    resume_based: "Resume-Based Questions",
    project_based: "Project-Based Questions",
    role_specific: "Role-Specific Questions",
    hr_general: "HR & Behavioral Questions",
  };

  const getScoreBadgeVariant = (score: number) => {
    if (score >= 8.5) return "emerald";
    if (score >= 7.0) return "indigo";
    if (score >= 5.0) return "amber";
    return "rose";
  };

  const filteredQuestions: InterviewQuestionItem[] = prepPlan
    ? activeCategoryFilter === "all"
      ? prepPlan.all_questions
      : prepPlan.questions_by_category[activeCategoryFilter] || []
    : [];

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <Card className="bg-gradient-to-br from-white to-slate-50 dark:from-slate-900 dark:to-slate-950 border-indigo-100 dark:border-indigo-950">
        <CardContent className="p-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <h3 className="text-lg font-bold text-slate-900 dark:text-white">
            Interview Preparation & Mock Interview Sandbox
          </h3>

          {/* Mode Switcher */}
          <div className="flex items-center p-1 bg-slate-100 dark:bg-slate-800 rounded-xl text-xs self-stretch sm:self-auto">
            <button
              onClick={() => setActiveMode("plan")}
              className={`flex-1 sm:flex-initial px-4 py-1.5 rounded-lg font-bold transition-all ${
                activeMode === "plan"
                  ? "bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-sm"
                  : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
              }`}
            >
              Preparation Plan
            </button>
            <button
              onClick={() => setActiveMode("mock")}
              className={`flex-1 sm:flex-initial px-4 py-1.5 rounded-lg font-bold transition-all ${
                activeMode === "mock"
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
              }`}
            >
              Interactive Mock Sandbox
            </button>
          </div>
        </CardContent>
      </Card>

      {/* Mode A: Preparation Plan Mode */}
      {activeMode === "plan" && (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h4 className="text-sm font-bold text-slate-900 dark:text-white">
                5-Category Tailored Question Bank & Revision Topics
              </h4>
              <p className="text-xs text-slate-500">
                Covers Technical, Resume, Projects, Role Specifics, and Behavioral questions
              </p>
            </div>

            <Button
              onClick={handleGeneratePlan}
              isLoading={isGeneratingPlan}
              disabled={!isReady || isGeneratingPlan}
              className="px-5 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold flex items-center gap-1.5 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>{prepPlan ? "Refresh Plan" : "Generate Prep Plan"}</span>
            </Button>
          </div>

          {planError && (
            <div className="p-3 rounded-xl bg-rose-50 text-rose-700 text-xs border border-rose-200">
              {planError}
            </div>
          )}

          {prepPlan && (
            <div className="space-y-6 animate-in fade-in duration-200">
              {/* Question Category Filter Tabs */}
              <Card>
                <CardHeader className="py-3 px-4 border-b border-slate-100 dark:border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="text-xs font-bold text-slate-700 dark:text-slate-200 uppercase tracking-wider">
                    Question Categories ({prepPlan.all_questions.length} total)
                  </div>

                  <div className="flex items-center gap-1 overflow-x-auto text-xs pb-1">
                    <button
                      onClick={() => setActiveCategoryFilter("all")}
                      className={`px-3 py-1 rounded-lg text-xs font-semibold whitespace-nowrap transition-all ${
                        activeCategoryFilter === "all"
                          ? "bg-indigo-600 text-white shadow-sm"
                          : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200"
                      }`}
                    >
                      All ({prepPlan.all_questions.length})
                    </button>
                    {Object.entries(prepPlan.questions_by_category).map(([catKey, qList]) => (
                      <button
                        key={catKey}
                        onClick={() => setActiveCategoryFilter(catKey)}
                        className={`px-2.5 py-1 rounded-lg text-xs font-semibold whitespace-nowrap transition-all flex items-center gap-1 ${
                          activeCategoryFilter === catKey
                            ? "bg-indigo-600 text-white shadow-sm"
                            : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200"
                        }`}
                      >
                        <span>{categoryTitles[catKey] || catKey}</span>
                        <span className="px-1.5 py-0.2 rounded-full bg-black/10 dark:bg-white/10 text-[10px]">
                          {qList.length}
                        </span>
                      </button>
                    ))}
                  </div>
                </CardHeader>

                <CardContent className="p-4 space-y-3">
                  {filteredQuestions.map((q) => {
                    const isExpanded = expandedQuestionId === q.question_id;
                    return (
                      <div
                        key={q.question_id}
                        className="border border-slate-200 dark:border-slate-800 rounded-xl bg-white dark:bg-slate-900/60 overflow-hidden transition-all"
                      >
                        <div
                          onClick={() =>
                            setExpandedQuestionId(isExpanded ? null : q.question_id)
                          }
                          className="p-3.5 flex items-start justify-between gap-3 cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/50"
                        >
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2 flex-wrap mb-1">
                              <Badge variant="indigo" size="sm" className="text-[10px]">
                                {categoryTitles[q.category] || q.category}
                              </Badge>
                              <Badge variant="slate" size="sm" className="text-[10px]">
                                {q.difficulty}
                              </Badge>
                              <span className="text-[11px] font-semibold text-slate-500">
                                Target: {q.target_skill_or_topic}
                              </span>
                            </div>
                            <h5 className="font-bold text-sm text-slate-900 dark:text-white leading-snug">
                              {q.question}
                            </h5>
                          </div>

                          <button className="text-slate-400 hover:text-slate-600 mt-1">
                            {isExpanded ? (
                              <ChevronDown className="w-4 h-4" />
                            ) : (
                              <ChevronRight className="w-4 h-4" />
                            )}
                          </button>
                        </div>

                        {isExpanded && (
                          <div className="p-4 pt-1 border-t border-slate-100 dark:border-slate-800 space-y-3 bg-slate-50/50 dark:bg-slate-900 text-xs">
                            <div className="text-slate-600 dark:text-slate-400">
                              <span className="font-bold text-slate-800 dark:text-slate-200 mr-1.5">
                                Why Interviewers Ask This:
                              </span>
                              <span>{q.why_asked}</span>
                            </div>

                            {q.key_talking_points.length > 0 && (
                              <div className="space-y-1">
                                <span className="font-bold text-emerald-700 dark:text-emerald-400 block">
                                  Key Talking Points to Include:
                                </span>
                                <ul className="list-disc pl-5 text-slate-700 dark:text-slate-300 space-y-0.5">
                                  {q.key_talking_points.map((pt, pIdx) => (
                                    <li key={pIdx}>{pt}</li>
                                  ))}
                                </ul>
                              </div>
                            )}

                            {q.preparation_guidance.length > 0 && (
                              <div className="space-y-1">
                                <span className="font-bold text-indigo-700 dark:text-indigo-400 block">
                                  Preparation Guidance:
                                </span>
                                <ul className="list-disc pl-5 text-slate-700 dark:text-slate-300 space-y-0.5">
                                  {q.preparation_guidance.map((g, gIdx) => (
                                    <li key={gIdx}>{g}</li>
                                  ))}
                                </ul>
                              </div>
                            )}

                            {q.common_pitfalls.length > 0 && (
                              <div className="p-2.5 rounded-lg bg-rose-50/60 dark:bg-rose-950/20 border border-rose-200 dark:border-rose-900 text-rose-800 dark:text-rose-300 space-y-1">
                                <span className="font-bold block">Pitfalls to Avoid:</span>
                                <ul className="list-disc pl-5 space-y-0.5">
                                  {q.common_pitfalls.map((pit, pitIdx) => (
                                    <li key={pitIdx}>{pit}</li>
                                  ))}
                                </ul>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </CardContent>
              </Card>

              {/* 4-Source Revision Planner Table */}
              <Card>
                <CardHeader className="pb-3 border-b border-slate-100 dark:border-slate-800">
                  <CardTitle className="text-base flex items-center gap-2">
                    <Clock className="w-4 h-4 text-indigo-500" />
                    4-Source Priority Revision Planner
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Curated learning topics derived from Required Skills, Project Gaps, Weak Areas, and Job Responsibilities
                  </CardDescription>
                </CardHeader>
                <CardContent className="p-4">
                  <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-slate-200 dark:divide-slate-800 text-xs">
                      <thead className="bg-slate-50 dark:bg-slate-800/60 font-semibold text-slate-700 dark:text-slate-300">
                        <tr>
                          <th className="px-3 py-2 text-left">Topic</th>
                          <th className="px-3 py-2 text-left">Priority</th>
                          <th className="px-3 py-2 text-left">Source Basis</th>
                          <th className="px-3 py-2 text-left">Focus Areas</th>
                          <th className="px-3 py-2 text-right">Est. Hours</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {prepPlan.revision_topics.map((rev, rIdx) => (
                          <tr key={rIdx} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/40">
                            <td className="px-3 py-2.5 font-bold text-slate-900 dark:text-white">
                              {rev.topic}
                              <div className="text-[11px] font-normal text-slate-500 mt-0.5">
                                {rev.rationale}
                              </div>
                            </td>
                            <td className="px-3 py-2.5">
                              <Badge
                                variant={
                                  rev.priority === "High"
                                    ? "rose"
                                    : rev.priority === "Medium"
                                    ? "amber"
                                    : "slate"
                                }
                                size="sm"
                              >
                                {rev.priority}
                              </Badge>
                            </td>
                            <td className="px-3 py-2.5">
                              <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 font-mono text-[10px] text-slate-600 dark:text-slate-300">
                                {rev.source_basis}
                              </span>
                            </td>
                            <td className="px-3 py-2.5">
                              <div className="flex flex-wrap gap-1 max-w-xs">
                                {rev.recommended_focus_areas.map((fa, fIdx) => (
                                  <span
                                    key={fIdx}
                                    className="px-1.5 py-0.2 rounded bg-indigo-50 dark:bg-indigo-950/40 text-indigo-700 dark:text-indigo-300 text-[10px]"
                                  >
                                    {fa}
                                  </span>
                                ))}
                              </div>
                            </td>
                            <td className="px-3 py-2.5 text-right font-mono font-bold text-slate-700 dark:text-slate-300">
                              {rev.estimated_hours}h
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      )}

      {/* Mode B: Interactive Mock Sandbox Mode */}
      {activeMode === "mock" && (
        <div className="space-y-6">
          {!mockSession && (
            <Card className="text-center p-8 bg-white dark:bg-slate-900">
              <Zap className="w-10 h-10 text-indigo-600 mx-auto mb-3" />
              <h4 className="text-base font-bold text-slate-900 dark:text-white">
                Start a Stateful Interactive Mock Interview
              </h4>
              <p className="text-xs text-slate-500 max-w-md mx-auto mt-1 leading-relaxed">
                Experience simulated multi-turn interview questions tailored specifically to{" "}
                <span className="font-semibold text-slate-800 dark:text-slate-200">
                  {targetJob ? targetJob.job_title : "target role"}
                </span>{" "}
                at{" "}
                <span className="font-semibold text-slate-800 dark:text-slate-200">
                  {targetJob ? targetJob.company : "target company"}
                </span>
                . Receive immediate 0-10 scoring, strengths, and model answers on every turn.
              </p>

              <div className="mt-5">
                <Button
                  onClick={handleStartMock}
                  isLoading={isStartingMock}
                  disabled={!isReady || isStartingMock}
                  className="px-6 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs inline-flex items-center gap-2 shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <Sparkles className="w-4 h-4" />
                  <span>Launch 5-Question Mock Interview</span>
                </Button>
              </div>
            </Card>
          )}

          {mockError && (
            <div className="p-3 rounded-xl bg-rose-50 text-rose-700 text-xs border border-rose-200">
              {mockError}
            </div>
          )}

          {mockSession && !sessionCompleted && (
            <div className="space-y-4 animate-in fade-in duration-150">
              {/* Question Progress Header */}
              <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                <div className="flex items-center gap-2">
                  <span className="w-6 h-6 rounded-full bg-indigo-600 text-white flex items-center justify-center text-xs font-bold">
                    {mockSession.current_question_index}
                  </span>
                  <span className="text-slate-900 dark:text-white font-bold">
                    Question {mockSession.current_question_index} of {mockSession.total_questions}
                  </span>
                </div>
                <Badge variant="indigo" size="sm">
                  {categoryTitles[mockSession.current_question.category] ||
                    mockSession.current_question.category}
                </Badge>
              </div>

              {/* Active Question Prompt Card */}
              <Card className="border-indigo-200 dark:border-indigo-900 p-5 bg-white dark:bg-slate-900">
                <div className="flex items-start justify-between gap-4 mb-2">
                  <div className="flex items-center gap-2">
                    <Badge variant="slate" size="sm">
                      {mockSession.current_question.difficulty}
                    </Badge>
                    <span className="text-xs font-semibold text-slate-500">
                      Target Concept: {mockSession.current_question.target_skill_or_topic}
                    </span>
                  </div>
                </div>

                <h4 className="text-base font-bold text-slate-900 dark:text-white leading-relaxed">
                  "{mockSession.current_question.question}"
                </h4>

                <div className="mt-3 text-xs text-slate-500 flex items-center gap-1.5 bg-slate-50 dark:bg-slate-800/60 p-2.5 rounded-lg border border-slate-100 dark:border-slate-800">
                  <HelpCircle className="w-3.5 h-3.5 text-indigo-500 flex-shrink-0" />
                  <span>{mockSession.current_question.why_asked}</span>
                </div>
              </Card>

              {/* Answer Input Card */}
              {!currentEvaluation ? (
                <Card className="p-4 space-y-3 bg-white dark:bg-slate-900">
                  <div className="flex items-center justify-between">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Your Response
                    </label>
                    <span className="text-[11px] text-slate-400 font-mono">
                      {currentAnswer.trim().split(/\s+/).filter(Boolean).length} words
                    </span>
                  </div>

                  <textarea
                    rows={6}
                    value={currentAnswer}
                    onChange={(e) => setCurrentAnswer(e.target.value)}
                    placeholder="Type your response using the STAR method (Situation, Task, Action, Result) or detailing technical trade-offs..."
                    className="w-full p-3 bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-xl text-xs text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 font-sans leading-relaxed"
                  />

                  <div className="flex items-center justify-end">
                    <Button
                      onClick={handleSubmitAnswer}
                      isLoading={isSubmittingAnswer}
                      disabled={!currentAnswer.trim()}
                      className="px-6 py-2 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs flex items-center gap-1.5"
                    >
                      <Send className="w-3.5 h-3.5" />
                      <span>Submit Answer for Evaluation</span>
                    </Button>
                  </div>
                </Card>
              ) : (
                /* Instant Feedback Evaluation Card */
                <Card className="border-indigo-300 dark:border-indigo-800 bg-white dark:bg-slate-900 p-5 space-y-4 animate-in fade-in duration-200">
                  <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
                    <div className="flex items-center gap-3">
                      <div className="w-12 h-12 rounded-xl bg-indigo-50 dark:bg-indigo-950/50 border border-indigo-200 dark:border-indigo-800 flex items-center justify-center font-bold text-lg text-indigo-600 dark:text-indigo-400">
                        {currentEvaluation.evaluation.score.toFixed(1)}
                        <span className="text-xs text-slate-400">/10</span>
                      </div>
                      <div>
                        <span className="text-[10px] font-bold text-slate-400 uppercase">
                          Turn Verdict
                        </span>
                        <div className="mt-0.5">
                          <Badge
                            variant={getScoreBadgeVariant(currentEvaluation.evaluation.score)}
                            size="md"
                            className="font-bold text-xs"
                          >
                            {currentEvaluation.evaluation.verdict}
                          </Badge>
                        </div>
                      </div>
                    </div>

                    {!currentEvaluation.is_completed ? (
                      <Button
                        onClick={handleNextQuestion}
                        className="px-5 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold flex items-center gap-1.5"
                      >
                        <span>Proceed to Question {mockSession.current_question_index + 1}</span>
                        <ChevronRight className="w-4 h-4" />
                      </Button>
                    ) : (
                      <Badge variant="emerald" size="md">
                        Interview Completed!
                      </Badge>
                    )}
                  </div>

                  {/* Candidate Strengths & Areas to Improve */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    <div className="p-3 rounded-xl bg-emerald-50/60 dark:bg-emerald-950/30 border border-emerald-100 dark:border-emerald-900/50 space-y-1">
                      <span className="font-bold text-emerald-800 dark:text-emerald-300 flex items-center gap-1">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        Demonstrated Strengths
                      </span>
                      <ul className="list-disc pl-5 text-emerald-700 dark:text-emerald-400 space-y-0.5">
                        {currentEvaluation.evaluation.strengths.map((str, sIdx) => (
                          <li key={sIdx}>{str}</li>
                        ))}
                      </ul>
                    </div>

                    <div className="p-3 rounded-xl bg-amber-50/60 dark:bg-amber-950/30 border border-amber-100 dark:border-amber-900/50 space-y-1">
                      <span className="font-bold text-amber-800 dark:text-amber-300 flex items-center gap-1">
                        <AlertTriangle className="w-3.5 h-3.5" />
                        Improvement Areas
                      </span>
                      <ul className="list-disc pl-5 text-amber-700 dark:text-amber-400 space-y-0.5">
                        {currentEvaluation.evaluation.improvements.map((imp, iIdx) => (
                          <li key={iIdx}>{imp}</li>
                        ))}
                      </ul>
                    </div>
                  </div>

                  {/* Missing Key Concepts */}
                  {currentEvaluation.evaluation.missing_key_concepts.length > 0 && (
                    <div className="text-xs text-slate-600 dark:text-slate-300 bg-slate-50 dark:bg-slate-800/60 p-3 rounded-xl border border-slate-100 dark:border-slate-800">
                      <span className="font-semibold text-slate-800 dark:text-slate-200 mr-1.5">
                        Missing Concepts Expected:
                      </span>
                      {currentEvaluation.evaluation.missing_key_concepts.join(", ")}
                    </div>
                  )}

                  {/* Follow-up Tip */}
                  <div className="p-3 rounded-xl bg-indigo-50/60 dark:bg-indigo-950/30 border border-indigo-100 dark:border-indigo-900 text-xs text-indigo-900 dark:text-indigo-200 flex items-start gap-2">
                    <Lightbulb className="w-4 h-4 text-indigo-600 flex-shrink-0 mt-0.5" />
                    <div>
                      <span className="font-bold mr-1">Coach Follow-Up Tip:</span>
                      <span>{currentEvaluation.evaluation.follow_up_tip}</span>
                    </div>
                  </div>

                  {/* Expandable Model Answer */}
                  <div className="border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
                    <button
                      onClick={() => setShowModelAnswer(!showModelAnswer)}
                      className="w-full text-left p-3 text-xs font-semibold text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 flex items-center justify-between"
                    >
                      <span className="flex items-center gap-1.5">
                        <Award className="w-4 h-4 text-indigo-500" />
                        View Exemplary Model Response
                      </span>
                      <ChevronDown
                        className={`w-3.5 h-3.5 transition-transform ${
                          showModelAnswer ? "rotate-180" : ""
                        }`}
                      />
                    </button>
                    {showModelAnswer && (
                      <div className="p-4 pt-1 text-xs text-slate-700 dark:text-slate-300 bg-slate-50/50 dark:bg-slate-950 leading-relaxed border-t border-slate-100 dark:border-slate-800 font-sans">
                        {currentEvaluation.evaluation.suggested_better_answer}
                      </div>
                    )}
                  </div>
                </Card>
              )}
            </div>
          )}

          {/* Final Session Summary Screen */}
          {sessionCompleted && sessionSummary && (
            <Card className="border-emerald-200 dark:border-emerald-800 bg-gradient-to-br from-emerald-50/30 to-white dark:from-slate-900 dark:to-slate-950 p-6 space-y-5 animate-in zoom-in-95 duration-200">
              <div className="text-center space-y-2">
                <div className="w-12 h-12 rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-600 flex items-center justify-center mx-auto">
                  <Award className="w-6 h-6" />
                </div>
                <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                  Mock Interview Session Completed!
                </h3>
                <p className="text-xs text-slate-500">
                  {targetJob?.job_title} at {targetJob?.company}
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-center">
                <div className="p-3 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] font-bold text-slate-400 uppercase">
                    Questions Evaluated
                  </span>
                  <div className="text-xl font-bold text-slate-900 dark:text-white mt-1">
                    {sessionSummary.total_questions_answered}
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] font-bold text-slate-400 uppercase">
                    Average Score
                  </span>
                  <div className="text-xl font-bold text-indigo-600 dark:text-indigo-400 mt-1">
                    {sessionSummary.average_score.toFixed(1)} / 10
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] font-bold text-slate-400 uppercase">
                    Overall Readiness
                  </span>
                  <div className="mt-1">
                    <Badge variant="emerald" size="md" className="font-bold text-xs">
                      {sessionSummary.readiness_verdict}
                    </Badge>
                  </div>
                </div>
              </div>

              <div className="flex items-center justify-center pt-3">
                <Button
                  onClick={handleStartMock}
                  className="px-6 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs flex items-center gap-2"
                >
                  <RotateCcw className="w-4 h-4" />
                  <span>Start New Mock Interview Session</span>
                </Button>
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
};
