"use client";

import React, { useState, useRef, useEffect } from "react";
import {
  Bot,
  Send,
  RotateCcw,
  Sparkles,
  AlertTriangle,
  ChevronRight,
} from "lucide-react";
import { Card, CardContent } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import {
  CareerAssistantChatResponse,
  StandardJobPosting,
  ReferencedJob,
} from "@/lib/m3-types";
import { PresetCandidate } from "@/lib/curated-jobs";
import { m3ApiClient } from "@/lib/m3-api-client";
import { MarkdownViewer } from "./MarkdownViewer";

interface AssistantChatViewProps {
  candidate: PresetCandidate | null;
  uploadedResumeFile: File | null;
  targetJob: StandardJobPosting | null;
  onSelectJob: (job: StandardJobPosting) => void;
  onNavigateToTab?: (tabKey: string) => void;
}

interface DisplayMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  detected_intent?: string;
  agents_invoked?: string[];
  referenced_jobs?: ReferencedJob[];
  suggested_follow_ups?: string[];
}

export const AssistantChatView: React.FC<AssistantChatViewProps> = ({
  candidate,
  uploadedResumeFile,
  targetJob,
  onSelectJob,
  onNavigateToTab,
}) => {
  const [messages, setMessages] = useState<DisplayMessage[]>([]);
  const [inputMessage, setInputMessage] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const hasCandidate = !!(candidate || uploadedResumeFile);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // Initial welcome message
  useEffect(() => {
    const candidateDisplayName = candidate?.name || (uploadedResumeFile ? "Candidate" : "there");
    setMessages([
      {
        id: "welcome_msg",
        role: "assistant",
        content: `Hello **${candidateDisplayName}**! I am your AI Career Assistant.\n\nI retain conversational context across turns and coordinate all career agents for you: discovering internships, explaining match scores, diagnosing skill gaps, tailoring resumes, and designing interview plans.\n\nHow can I help advance your career today?`,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        suggested_follow_ups: [
          "Recommend top tech internships aligned with my skillset",
          `What are my skill gaps for ${targetJob?.job_title || "the active role"}?`,
          "Help me customize my resume for this role",
          "Give me an interview prep plan for it",
        ],
      },
    ]);
  }, [candidate?.name, uploadedResumeFile?.name]);

  const handleSendMessage = async (textToSend?: string) => {
    const text = (textToSend || inputMessage).trim();
    if (!text || isLoading) return;

    if (!hasCandidate) {
      setErrorMessage(
        "Please select a candidate profile or upload a PDF resume above before chatting."
      );
      return;
    }

    setInputMessage("");
    setErrorMessage(null);

    const userMsg: DisplayMessage = {
      id: `usr_${Date.now()}`,
      role: "user",
      content: text,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };

    setMessages((prev) => [...prev, userMsg]);
    setIsLoading(true);

    try {
      const response: CareerAssistantChatResponse = await m3ApiClient.chatWithCareerAssistant({
        session_id: sessionId || undefined,
        message: text,
        resume_data: candidate ? candidate.profile : undefined,
        selected_job_id: targetJob?.id || undefined,
        use_llm: false,
      });

      setSessionId(response.session_id);

      const assistantMsg: DisplayMessage = {
        id: `asst_${Date.now()}`,
        role: "assistant",
        content: response.reply,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        detected_intent: response.detected_intent,
        agents_invoked: response.agents_invoked,
        referenced_jobs: response.referenced_jobs,
        suggested_follow_ups: response.suggested_follow_ups,
      };

      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err: any) {
      setErrorMessage(
        err.message || "Failed to reach the conversational assistant. Ensure backend is running."
      );
    } finally {
      setIsLoading(false);
    }
  };

  const handleResetSession = async () => {
    if (sessionId) {
      try {
        await m3ApiClient.deleteAssistantSession(sessionId);
      } catch (_) {}
    }

    setSessionId(null);
    const candidateDisplayName = candidate?.name || (uploadedResumeFile ? "Candidate" : "there");
    setMessages([
      {
        id: `welcome_${Date.now()}`,
        role: "assistant",
        content: `Session memory cleared. Hello **${candidateDisplayName}**! What would you like to explore next?`,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        suggested_follow_ups: [
          "Recommend top tech internships aligned with my skillset",
          `What are my skill gaps for ${targetJob?.job_title || "the active role"}?`,
          "Help me customize my resume for this role",
        ],
      },
    ]);
  };

  const quickPrompts = [
    "Recommend top tech internships aligned with my skillset",
    "Why is the first one a good match for me?",
    "What are my skill gaps for it?",
    "What skills or projects should I build to improve my employability?",
    "Help me customize my resume for this role",
    "Give me an interview prep plan for it",
  ];

  const formatIntentLabel = (intent?: string) => {
    if (!intent) return "";
    return intent
      .replace(/_/g, " ")
      .replace(/\b\w/g, (c) => c.toUpperCase());
  };

  return (
    <div className="space-y-4">
      {/* Assistant Header */}
      <Card className="bg-gradient-to-br from-white to-slate-50 dark:from-slate-900 dark:to-slate-950 border-indigo-100 dark:border-indigo-950">
        <CardContent className="p-4 flex flex-row items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center font-bold shadow-sm">
              <Bot className="w-5 h-5" />
            </div>
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">
              Conversational Career Assistant
            </h3>
          </div>

          <Button
            variant="outline"
            size="sm"
            onClick={handleResetSession}
            className="text-xs flex items-center gap-1.5 text-slate-600 hover:text-rose-600 hover:border-rose-300"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>Reset Session</span>
          </Button>
        </CardContent>
      </Card>

      {/* Main Chat Conversation Container */}
      <Card className="flex flex-col h-[600px] bg-white dark:bg-slate-900 overflow-hidden border-slate-200 dark:border-slate-800 shadow-sm">
        {/* Messages Scroll Area */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
          {messages.map((msg) => {
            const isUser = msg.role === "user";
            return (
              <div
                key={msg.id}
                className={`flex items-start gap-3 ${isUser ? "flex-row-reverse" : "flex-row"}`}
              >
                {/* Avatar */}
                <div
                  className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 text-xs font-bold ${
                    isUser
                      ? "bg-slate-900 text-white dark:bg-slate-700"
                      : "bg-indigo-600 text-white shadow-sm"
                  }`}
                >
                  {isUser ? candidate?.avatar || "ME" : <Bot className="w-4 h-4" />}
                </div>

                {/* Message Bubble */}
                <div className={`max-w-[85%] sm:max-w-[75%] space-y-2`}>
                  <div
                    className={`p-4 rounded-2xl text-xs leading-relaxed ${
                      isUser
                        ? "bg-indigo-600 text-white rounded-tr-none shadow-sm"
                        : "bg-slate-50 dark:bg-slate-800/70 text-slate-900 dark:text-slate-100 rounded-tl-none border border-slate-100 dark:border-slate-800"
                    }`}
                  >
                    {isUser ? (
                      <p className="whitespace-pre-wrap">{msg.content}</p>
                    ) : (
                      <MarkdownViewer content={msg.content} />
                    )}
                  </div>

                  {/* Assistant Metadata (Intent & Agents Invoked) */}
                  {!isUser && (msg.detected_intent || (msg.agents_invoked && msg.agents_invoked.length > 0)) && (
                    <div className="flex items-center gap-1.5 flex-wrap pl-1 text-[10px]">
                      {msg.detected_intent && (
                        <span className="px-2 py-0.5 rounded-full bg-indigo-50 dark:bg-indigo-950/40 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800 font-semibold">
                          Intent: {formatIntentLabel(msg.detected_intent)}
                        </span>
                      )}
                      {msg.agents_invoked?.map((ag) => (
                        <span
                          key={ag}
                          className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 font-mono"
                        >
                          {ag}
                        </span>
                      ))}
                      <span className="text-slate-400 ml-1">{msg.timestamp}</span>
                    </div>
                  )}

                  {/* Referenced Job Cards */}
                  {!isUser && msg.referenced_jobs && msg.referenced_jobs.length > 0 && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
                      {msg.referenced_jobs.map((jobRef) => (
                        <div
                          key={jobRef.job_id}
                          className="p-3 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-xs hover:border-indigo-300 dark:hover:border-indigo-700 transition-all flex items-start justify-between gap-2"
                        >
                          <div className="flex-1 min-w-0 text-xs">
                            <div className="font-bold text-slate-900 dark:text-white truncate">
                              {jobRef.job_title}
                            </div>
                            <div className="text-slate-500 font-semibold text-[11px]">
                              {jobRef.company}
                            </div>
                            {jobRef.match_score !== undefined && (
                              <div className="mt-1 flex items-center gap-1.5">
                                <Badge variant="indigo" size="sm" className="text-[10px] py-0 px-1.5">
                                  {jobRef.match_score}% Match Fit
                                </Badge>
                              </div>
                            )}
                          </div>

                          <button
                            onClick={() => {
                              handleSendMessage(`Tell me more about ${jobRef.job_title} at ${jobRef.company}`);
                            }}
                            className="p-1.5 rounded-lg bg-slate-50 hover:bg-indigo-50 dark:bg-slate-800 dark:hover:bg-indigo-950/50 text-indigo-600 dark:text-indigo-400"
                            title="Discuss role"
                          >
                            <ChevronRight className="w-4 h-4" />
                          </button>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Suggested Follow-ups Chips */}
                  {!isUser && msg.suggested_follow_ups && msg.suggested_follow_ups.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {msg.suggested_follow_ups.map((chip, cIdx) => (
                        <button
                          key={cIdx}
                          onClick={() => handleSendMessage(chip)}
                          className="px-2.5 py-1 rounded-full bg-white dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 text-indigo-600 dark:text-indigo-400 hover:border-indigo-500 hover:bg-indigo-50 dark:hover:bg-indigo-950/40 text-[11px] font-medium transition-all text-left flex items-center gap-1 shadow-2xs"
                        >
                          <Sparkles className="w-3 h-3 flex-shrink-0 text-indigo-500" />
                          <span>{chip}</span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            );
          })}

          {isLoading && (
            <div className="flex items-start gap-3">
              <div className="w-8 h-8 rounded-full bg-indigo-600 text-white flex items-center justify-center flex-shrink-0">
                <Bot className="w-4 h-4 animate-spin" />
              </div>
              <div className="p-3.5 rounded-2xl rounded-tl-none bg-slate-50 dark:bg-slate-800 border border-slate-100 dark:border-slate-800 text-xs text-slate-500 flex items-center gap-2">
                <div className="flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-indigo-600 animate-bounce" />
                  <span
                    className="w-1.5 h-1.5 rounded-full bg-indigo-600 animate-bounce"
                    style={{ animationDelay: "150ms" }}
                  />
                  <span
                    className="w-1.5 h-1.5 rounded-full bg-indigo-600 animate-bounce"
                    style={{ animationDelay: "300ms" }}
                  />
                </div>
                <span>Analyzing request & orchestrating agents...</span>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Quick Prompts Bar */}
        <div className="px-4 py-2 border-t border-slate-100 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-900/40 flex items-center gap-1.5 overflow-x-auto text-xs">
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider flex-shrink-0">
            Quick Prompts:
          </span>
          {quickPrompts.map((qp, qIdx) => (
            <button
              key={qIdx}
              onClick={() => handleSendMessage(qp)}
              className="px-2 py-0.5 rounded-md bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-[11px] text-slate-600 dark:text-slate-300 hover:border-indigo-400 whitespace-nowrap"
            >
              {qp}
            </button>
          ))}
        </div>

        {/* Error Banner if any */}
        {errorMessage && (
          <div className="px-4 py-2 bg-rose-50 text-rose-700 text-xs border-t border-rose-200 flex items-center gap-2">
            <AlertTriangle className="w-3.5 h-3.5 flex-shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Input Bar */}
        <div className="p-3 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSendMessage();
            }}
            className="flex items-center gap-2"
          >
            <input
              type="text"
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              placeholder={
                hasCandidate
                  ? "Ask for recommendations, skill gaps, resume revisions, or interview advice..."
                  : "Select an active candidate or upload a PDF resume in the context bar to start chatting..."
              }
              disabled={!hasCandidate || isLoading}
              className="flex-1 px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed"
            />
            <Button
              type="submit"
              disabled={!hasCandidate || !inputMessage.trim() || isLoading}
              className="px-4 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-semibold flex items-center gap-1.5 shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <Send className="w-3.5 h-3.5" />
              <span>Send</span>
            </Button>
          </form>
        </div>
      </Card>
    </div>
  );
};
