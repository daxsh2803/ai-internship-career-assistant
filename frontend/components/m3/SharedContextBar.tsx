"use client";

import React, { useState, useEffect, useRef } from "react";
import Link from "next/link";
import {
  User,
  Briefcase,
  Search,
  Upload,
  Check,
  ChevronDown,
  ChevronRight,
  MapPin,
  DollarSign,
  Building,
  GraduationCap,
  X,
  FileText,
  Sliders,
  UserCheck,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { StandardJobPosting } from "@/lib/m3-types";
import { PresetCandidate, loadCuratedJobs } from "@/lib/curated-jobs";
import { m3ApiClient } from "@/lib/m3-api-client";

export interface SharedContextBarProps {
  selectedCandidate: PresetCandidate | null;
  uploadedResumeFile: File | null;
  selectedJob: StandardJobPosting | null;
  onSelectCandidate: (candidate: PresetCandidate | null) => void;
  onUploadResume: (file: File | null) => void;
  onSelectJob: (job: StandardJobPosting | null) => void;
}

export const SharedContextBar: React.FC<SharedContextBarProps> = ({
  selectedCandidate,
  uploadedResumeFile,
  selectedJob,
  onSelectCandidate,
  onUploadResume,
  onSelectJob,
}) => {
  const [jobs, setJobs] = useState<StandardJobPosting[]>([]);
  const [isJobModalOpen, setIsJobModalOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedDomain, setSelectedDomain] = useState<string>("All");
  const [isCandidateDropdownOpen, setIsCandidateDropdownOpen] = useState(false);
  const [registeredCandidates, setRegisteredCandidates] = useState<PresetCandidate[]>([]);
  const [isParsingResume, setIsParsingResume] = useState(false);
  const [parseError, setParseError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // 1. Load curated jobs without auto-selecting default
    loadCuratedJobs().then((loaded) => {
      setJobs(loaded);
    });

    // 2. Discover registered candidates from local session storage
    if (typeof window !== "undefined") {
      try {
        const storedUsers = localStorage.getItem("registered_users");
        if (storedUsers) {
          const parsed = JSON.parse(storedUsers);
          if (Array.isArray(parsed) && parsed.length > 0) {
            const mapped: PresetCandidate[] = parsed.map((u: any) => ({
              id: u.id || `usr_${Math.random().toString(36).substring(2, 8)}`,
              name: u.fullName || u.name || "Registered Candidate",
              title: "Registered Candidate",
              avatar: (u.fullName || "RC")
                .split(" ")
                .map((n: string) => n[0])
                .join("")
                .slice(0, 2)
                .toUpperCase(),
              profile: {
                candidate_name: u.fullName || "Registered Candidate",
                email: u.email || "candidate@example.edu",
                phone: "+91 98765 43210",
                university_name: "Indian Institute of Information Technology Kottayam",
                degree_major: "Computer Science and Engineering undergraduate",
                gpa: 9.41,
                graduation_year: 2028,
                batch: "2024–2028",
                skills: [
                  "Java",
                  "Python",
                  "C++",
                  "AWS Cloud",
                  "Machine Learning",
                  "LLMs",
                  "Retrieval-Augmented Generation / RAG",
                ],
                educations: [
                  {
                    institution_name:
                      "Indian Institute of Information Technology Kottayam (IIIT Kottayam)",
                    degree: "B.Tech",
                    major: "Computer Science and Engineering",
                    graduation_year: 2028,
                    gpa: 9.41,
                  },
                ],
                projects: [
                  {
                    title: "AI Career Intelligence Platform",
                    technologies: ["FastAPI", "Next.js", "Python", "Pydantic v2"],
                    highlights: [
                      "Engineered deterministic skill gap analyzer and ATS tailoring workflows.",
                    ],
                  },
                ],
                work_experiences: [],
                certifications: ["AWS Certified Cloud Practitioner"],
              },
            }));
            setRegisteredCandidates(mapped);
          }
        }
      } catch (_) {}
    }

    const handleClickOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setIsCandidateDropdownOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const domains = [
    "All",
    "AI / Machine Learning & GenAI",
    "Backend & Distributed Systems",
    "Full-Stack Web & Applications",
    "Cloud, DevOps, Platform & SRE",
    "Data Engineering & Analytics",
    "Mobile & Systems Software",
    "Cybersecurity, Tooling & Quality Engineering",
  ];

  const filteredJobs = jobs.filter((job) => {
    const matchesDomain =
      selectedDomain === "All" || job.domain === selectedDomain;
    const matchesQuery =
      searchQuery.trim() === "" ||
      job.job_title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      job.company.toLowerCase().includes(searchQuery.toLowerCase()) ||
      job.required_skills.some((s) =>
        s.toLowerCase().includes(searchQuery.toLowerCase())
      ) ||
      job.location.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesDomain && matchesQuery;
  });

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !file.name.toLowerCase().endsWith(".pdf")) return;

    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }

    setIsParsingResume(true);
    setParseError(null);

    try {
      const parsed = await m3ApiClient.parseResume(file);

      const candidateName = parsed.candidate_name?.trim() || file.name.replace(/\.[^/.]+$/, "");
      const initials =
        candidateName
          .split(" ")
          .map((n) => n[0])
          .filter(Boolean)
          .join("")
          .slice(0, 2)
          .toUpperCase() || "CV";

      const mappedCandidate: PresetCandidate = {
        id: `pdf_${Date.now()}`,
        name: candidateName,
        title: parsed.degree_major || "Uploaded Candidate Resume",
        avatar: initials,
        profile: {
          candidate_name: candidateName,
          email: parsed.email || "",
          phone: parsed.phone || "",
          university_name: parsed.university_name || "Extracted from Resume",
          degree_major: parsed.degree_major || "Candidate",
          gpa: typeof parsed.gpa === "number" ? parsed.gpa : 0,
          graduation_year: parsed.graduation_year || new Date().getFullYear(),
          batch: parsed.batch || (parsed.graduation_year ? `Class of ${parsed.graduation_year}` : ""),
          skills: (parsed.skills || [])
            .map((s: any) => (typeof s === "string" ? s : s?.name || ""))
            .filter(Boolean),
          educations: (parsed.educations || []).map((e: any) => ({
            institution_name: e.institution_name || parsed.university_name || "",
            degree: e.degree || "",
            major: e.major || parsed.degree_major || "",
            graduation_year: e.graduation_year || parsed.graduation_year || 0,
            gpa: typeof e.gpa === "number" ? e.gpa : typeof parsed.gpa === "number" ? parsed.gpa : 0,
          })),
          projects: (parsed.projects || []).map((p: any) => ({
            title: p.title || "Project",
            technologies:
              Array.isArray(p.technologies) && p.technologies.length > 0
                ? p.technologies
                : Array.isArray(p.technologies_used)
                ? p.technologies_used
                : [],
            highlights:
              Array.isArray(p.highlights) && p.highlights.length > 0
                ? p.highlights
                : Array.isArray(p.bullets)
                ? p.bullets
                : [],
          })),
          work_experiences: (parsed.work_experiences || []).map((w: any) => ({
            company_name: w.company_name || "",
            role_title: w.role_title || "",
            location: w.location || "",
            bullets: Array.isArray(w.bullets) ? w.bullets : [],
            technologies_used: Array.isArray(w.technologies_used) ? w.technologies_used : [],
          })),
          certifications: Array.isArray(parsed.certifications) ? parsed.certifications : [],
        },
      };

      onUploadResume(file);
      onSelectCandidate(mappedCandidate);
    } catch (err: any) {
      console.error("Failed to parse resume PDF:", err);
      setParseError(err.message || "Failed to parse PDF resume.");
      onUploadResume(file);
    } finally {
      setIsParsingResume(false);
    }
  };

  const handleRemoveResume = () => {
    onUploadResume(null);
    if (selectedCandidate?.id.startsWith("pdf_")) {
      onSelectCandidate(null);
    }
  };

  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 sm:p-5 shadow-sm space-y-4">
      {/* Header bar without internal version labels */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-3 border-b border-slate-100 dark:border-slate-800">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 border border-indigo-200/60 dark:border-indigo-800/60 text-indigo-600 dark:text-indigo-400 flex items-center justify-center shadow-2xs">
            <Sliders className="w-4 h-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-900 dark:text-white tracking-tight">
              Shared Candidate & Target Internship Context
            </h2>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Active profile and target role used across all 4 Career Intelligence Agents
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 self-stretch sm:self-auto flex-wrap">
          <input
            type="file"
            ref={fileInputRef}
            onChange={handleFileChange}
            accept=".pdf"
            className="hidden"
          />
          {parseError && (
            <span className="text-[11px] text-rose-500 font-medium">
              {parseError}
            </span>
          )}
          {uploadedResumeFile ? (
            <div className="flex items-center gap-2 px-3 py-1 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 rounded-lg text-xs text-emerald-700 dark:text-emerald-300">
              <FileText className="w-3.5 h-3.5" />
              <span className="font-semibold truncate max-w-[150px]">
                {uploadedResumeFile.name}
              </span>
              <button
                type="button"
                onClick={handleRemoveResume}
                className="hover:text-rose-500 ml-1 text-slate-400"
                title="Remove uploaded resume"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          ) : (
            <Button
              variant="outline"
              size="sm"
              disabled={isParsingResume}
              onClick={() => fileInputRef.current?.click()}
              className="text-xs flex items-center gap-1.5"
            >
              {isParsingResume ? (
                <>
                  <span className="w-3.5 h-3.5 border-2 border-indigo-600 border-t-transparent rounded-full animate-spin" />
                  <span>Parsing Resume...</span>
                </>
              ) : (
                <>
                  <Upload className="w-3.5 h-3.5" />
                  <span>Upload PDF Resume</span>
                </>
              )}
            </Button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Active Candidate Profile Card */}
        <div className="relative border border-slate-200 dark:border-slate-800 rounded-xl p-3 bg-slate-50/50 dark:bg-slate-800/40 min-h-[140px] flex flex-col justify-between">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[11px] font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
              <User className="w-3.5 h-3.5 text-indigo-500" />
              Active Candidate Profile
            </span>
            <div className="relative" ref={dropdownRef}>
              <button
                type="button"
                onClick={() => setIsCandidateDropdownOpen(!isCandidateDropdownOpen)}
                className="flex items-center gap-1 text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline"
              >
                <span>{selectedCandidate ? "Switch Profile" : "Select Profile"}</span>
                <ChevronDown className="w-3 h-3" />
              </button>

              {isCandidateDropdownOpen && (
                <div className="absolute right-0 mt-1 w-72 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-xl z-30 py-1 overflow-hidden max-h-80 overflow-y-auto">
                  {selectedCandidate && (
                    <button
                      type="button"
                      onClick={() => {
                        onSelectCandidate(null);
                        onUploadResume(null);
                        setIsCandidateDropdownOpen(false);
                      }}
                      className="w-full text-left px-3 py-2 flex items-center gap-2 hover:bg-rose-50 dark:hover:bg-rose-950/30 text-rose-600 dark:text-rose-400 text-xs font-medium border-b border-slate-100 dark:border-slate-800"
                    >
                      <X className="w-3.5 h-3.5" />
                      <span>Clear Candidate Selection</span>
                    </button>
                  )}

                  {registeredCandidates.length > 0 ? (
                    <>
                      <div className="px-3 py-1.5 text-[10px] font-bold text-indigo-600 dark:text-indigo-400 uppercase tracking-wider bg-indigo-50/50 dark:bg-indigo-950/30 flex items-center gap-1">
                        <UserCheck className="w-3 h-3" />
                        <span>Registered Users</span>
                      </div>
                      {registeredCandidates.map((cand) => (
                        <button
                          key={cand.id}
                          type="button"
                          onClick={() => {
                            onSelectCandidate(cand);
                            onUploadResume(null);
                            setIsCandidateDropdownOpen(false);
                          }}
                          className={`w-full text-left px-3 py-2 flex items-start gap-2.5 hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors ${
                            selectedCandidate?.id === cand.id
                              ? "bg-indigo-50/70 dark:bg-indigo-950/40 font-semibold"
                              : ""
                          }`}
                        >
                          <div className="w-6 h-6 rounded-full bg-emerald-600 text-white font-bold text-[10px] flex items-center justify-center flex-shrink-0 mt-0.5">
                            {cand.avatar}
                          </div>
                          <div className="flex-1 min-w-0">
                            <div className="text-xs text-slate-900 dark:text-white truncate">
                              {cand.name}
                            </div>
                            <div className="text-[10px] text-slate-500 dark:text-slate-400 truncate">
                              {cand.profile.email}
                            </div>
                          </div>
                          {selectedCandidate?.id === cand.id && (
                            <Check className="w-3.5 h-3.5 text-indigo-600 dark:text-indigo-400 mt-1" />
                          )}
                        </button>
                      ))}
                    </>
                  ) : (
                    <div className="p-4 text-center">
                      <p className="text-xs text-slate-500 dark:text-slate-400 mb-2">
                        No registered users found.
                      </p>
                      <Link
                        href="/"
                        onClick={() => setIsCandidateDropdownOpen(false)}
                        className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline inline-flex items-center gap-1"
                      >
                        <span>Register a candidate in Hub</span>
                        <ChevronRight className="w-3 h-3" />
                      </Link>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>

          {isParsingResume ? (
            <div className="flex items-center gap-3 py-3 animate-pulse">
              <div className="w-10 h-10 rounded-xl bg-indigo-100 dark:bg-indigo-950/60 flex items-center justify-center">
                <span className="w-5 h-5 border-2 border-indigo-600 border-t-transparent rounded-full animate-spin" />
              </div>
              <div className="flex-1 space-y-2">
                <div className="h-4 bg-slate-200 dark:bg-slate-700 rounded w-1/3" />
                <div className="h-3 bg-slate-200 dark:bg-slate-700 rounded w-1/2" />
                <div className="h-2.5 bg-slate-100 dark:bg-slate-800 rounded w-1/4" />
              </div>
            </div>
          ) : selectedCandidate ? (
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white font-bold text-sm flex items-center justify-center shadow-sm flex-shrink-0">
                {selectedCandidate.avatar}
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-bold text-slate-900 dark:text-white text-sm">
                    {selectedCandidate.name}
                  </span>
                  {selectedCandidate.profile.gpa > 0 && (
                    <Badge variant="indigo" size="sm">
                      GPA {selectedCandidate.profile.gpa.toFixed(2)}
                    </Badge>
                  )}
                  {selectedCandidate.profile.graduation_year > 0 && (
                    <span className="text-xs text-slate-500 dark:text-slate-400">
                      Class of {selectedCandidate.profile.graduation_year}
                    </span>
                  )}
                  {uploadedResumeFile && (
                    <Badge variant="emerald" size="sm">
                      Parsed from Resume
                    </Badge>
                  )}
                </div>
                {(selectedCandidate.profile.degree_major || selectedCandidate.profile.university_name) && (
                  <div className="text-xs text-slate-600 dark:text-slate-300 truncate mt-0.5 flex items-center gap-1.5">
                    <GraduationCap className="w-3.5 h-3.5 text-slate-400" />
                    <span>
                      {[selectedCandidate.profile.degree_major, selectedCandidate.profile.university_name]
                        .filter(Boolean)
                        .join(" • ")}
                    </span>
                  </div>
                )}
                {selectedCandidate.profile.skills && selectedCandidate.profile.skills.length > 0 && (
                  <div className="flex items-center gap-1 mt-2 flex-wrap">
                    {selectedCandidate.profile.skills.slice(0, 6).map((skill) => (
                      <span
                        key={skill}
                        className="px-2 py-0.5 rounded-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-[10px] text-slate-700 dark:text-slate-300 font-medium"
                      >
                        {skill}
                      </span>
                    ))}
                    {selectedCandidate.profile.skills.length > 6 && (
                      <span className="text-[10px] text-slate-400 font-medium">
                        +{selectedCandidate.profile.skills.length - 6} more
                      </span>
                    )}
                  </div>
                )}
              </div>
            </div>
          ) : uploadedResumeFile ? (
            <div className="flex items-start gap-3 py-1">
              <div className="w-10 h-10 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400 flex items-center justify-center font-bold text-sm shadow-2xs flex-shrink-0 border border-emerald-200 dark:border-emerald-800">
                <FileText className="w-5 h-5" />
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-bold text-slate-900 dark:text-white text-sm">
                    Uploaded Resume Active
                  </span>
                  <Badge variant="emerald" size="sm">PDF Document</Badge>
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-400 truncate mt-0.5">
                  {uploadedResumeFile.name} ({(uploadedResumeFile.size / 1024).toFixed(1)} KB)
                </p>
                <p className="text-[11px] text-emerald-600 dark:text-emerald-400 mt-1">
                  Ready for direct agent extraction and analysis.
                </p>
              </div>
            </div>
          ) : (
            <div className="py-3 px-2 text-center flex flex-col items-center justify-center my-auto">
              <div className="w-8 h-8 rounded-full bg-slate-100 dark:bg-slate-800 flex items-center justify-center text-slate-400 mb-1.5">
                <User className="w-4 h-4" />
              </div>
              <div className="text-xs font-semibold text-slate-800 dark:text-slate-200">
                No candidate selected
              </div>
              <div className="text-[11px] text-slate-500 max-w-xs mt-0.5">
                Choose a registered profile or upload a PDF resume.
              </div>
              <div className="flex items-center gap-2 mt-2">
                <button
                  type="button"
                  onClick={() => setIsCandidateDropdownOpen(true)}
                  className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline"
                >
                  Select Candidate
                </button>
                <span className="text-slate-300 dark:text-slate-700">•</span>
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline"
                >
                  Upload PDF Resume
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Target Internship Role Card */}
        <div className="border border-slate-200 dark:border-slate-800 rounded-xl p-3 bg-slate-50/50 dark:bg-slate-800/40 min-h-[140px] flex flex-col justify-between">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[11px] font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
              <Briefcase className="w-3.5 h-3.5 text-indigo-500" />
              Target Internship Role
            </span>
            <div className="flex items-center gap-2">
              {selectedJob && (
                <button
                  type="button"
                  onClick={() => onSelectJob(null)}
                  className="text-xs text-slate-400 hover:text-rose-500 transition-colors"
                  title="Clear selected role"
                >
                  Clear
                </button>
              )}
              <button
                type="button"
                onClick={() => setIsJobModalOpen(true)}
                className="flex items-center gap-1 text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline"
              >
                <span>{selectedJob ? "Switch Role" : "Browse 175 Jobs"}</span>
                <Search className="w-3 h-3" />
              </button>
            </div>
          </div>

          {selectedJob ? (
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-slate-900 dark:bg-slate-800 text-white font-bold text-xs flex items-center justify-center flex-shrink-0 border border-slate-700">
                <Building className="w-5 h-5 text-indigo-400" />
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-bold text-slate-900 dark:text-white text-sm truncate max-w-[280px]">
                    {selectedJob.job_title}
                  </span>
                  <Badge variant="slate" size="sm" className="font-mono text-[10px]">
                    {selectedJob.id}
                  </Badge>
                </div>
                <div className="text-xs text-slate-600 dark:text-slate-300 font-medium mt-0.5 flex items-center gap-2 flex-wrap">
                  <span className="text-indigo-600 dark:text-indigo-400 font-semibold">
                    {selectedJob.company}
                  </span>
                  <span>•</span>
                  <span className="flex items-center gap-1 text-slate-500">
                    <MapPin className="w-3 h-3" />
                    {selectedJob.location}
                  </span>
                  {selectedJob.stipend && (
                    <>
                      <span>•</span>
                      <span className="flex items-center gap-0.5 text-emerald-600 dark:text-emerald-400 font-semibold">
                        <DollarSign className="w-3 h-3" />
                        {selectedJob.stipend}
                      </span>
                    </>
                  )}
                </div>
                <div className="flex items-center gap-1 mt-2 flex-wrap">
                  <Badge variant="indigo" size="sm" className="text-[10px]">
                    {selectedJob.domain}
                  </Badge>
                  {selectedJob.required_skills.slice(0, 4).map((sk) => (
                    <span
                      key={sk}
                      className="px-2 py-0.5 rounded-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-[10px] text-slate-700 dark:text-slate-300 font-medium"
                    >
                      {sk}
                    </span>
                  ))}
                  {selectedJob.required_skills.length > 4 && (
                    <span className="text-[10px] text-slate-400 font-medium">
                      +{selectedJob.required_skills.length - 4} more
                    </span>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="py-3 px-2 text-center flex flex-col items-center justify-center my-auto">
              <div className="w-8 h-8 rounded-full bg-slate-100 dark:bg-slate-800 flex items-center justify-center text-slate-400 mb-1.5">
                <Briefcase className="w-4 h-4" />
              </div>
              <div className="text-xs font-semibold text-slate-800 dark:text-slate-200">
                No target role selected
              </div>
              <div className="text-[11px] text-slate-500 max-w-xs mt-0.5">
                Select a target role to diagnose skill gaps, tailor your resume, and practice interviews.
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setIsJobModalOpen(true)}
                className="text-xs font-semibold mt-2 flex items-center gap-1.5 text-indigo-600 border-indigo-200 hover:bg-indigo-50 dark:border-indigo-900 dark:hover:bg-indigo-950"
              >
                <Search className="w-3.5 h-3.5" />
                <span>Browse 175 Jobs</span>
              </Button>
            </div>
          )}
        </div>
      </div>

      {/* 175-Job Browser Modal */}
      {isJobModalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl max-w-3xl w-full max-h-[85vh] flex flex-col shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
            <div className="p-4 border-b border-slate-100 dark:border-slate-800 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                  <Briefcase className="w-4 h-4 text-indigo-500" />
                  Select Target Internship from 175 Curated Roles
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Search across verified industry opportunities with complete requirements
                </p>
              </div>
              <button
                type="button"
                onClick={() => setIsJobModalOpen(false)}
                className="w-8 h-8 rounded-lg flex items-center justify-center text-slate-400 hover:text-slate-600 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-4 border-b border-slate-100 dark:border-slate-800 space-y-3 bg-slate-50/50 dark:bg-slate-900/50">
              <div className="relative">
                <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                <input
                  type="text"
                  placeholder="Search by job title, company, skill (e.g. Python, PyTorch, React), or location..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full pl-9 pr-3 py-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg text-xs text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>

              <div className="flex items-center gap-1.5 overflow-x-auto pb-1 text-xs">
                {domains.map((dom) => (
                  <button
                    key={dom}
                    type="button"
                    onClick={() => setSelectedDomain(dom)}
                    className={`px-2.5 py-1 rounded-full whitespace-nowrap text-[11px] font-semibold transition-all ${
                      selectedDomain === dom
                        ? "bg-indigo-600 text-white shadow-sm"
                        : "bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-700 hover:bg-slate-100"
                    }`}
                  >
                    {dom}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-2.5 divide-y divide-slate-100 dark:divide-slate-800">
              {filteredJobs.length === 0 ? (
                <div className="text-center py-10 text-xs text-slate-500">
                  No internship roles matched your search criteria.
                </div>
              ) : (
                filteredJobs.map((job) => {
                  const isSelected = selectedJob?.id === job.id;
                  return (
                    <div
                      key={job.id}
                      onClick={() => {
                        onSelectJob(job);
                        setIsJobModalOpen(false);
                      }}
                      className={`pt-2.5 first:pt-0 p-3 rounded-xl cursor-pointer transition-all ${
                        isSelected
                          ? "bg-indigo-50/70 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-800"
                          : "hover:bg-slate-50 dark:hover:bg-slate-800/60"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="font-bold text-sm text-slate-900 dark:text-white">
                              {job.job_title}
                            </span>
                            <Badge variant="indigo" size="sm" className="text-[10px]">
                              {job.domain}
                            </Badge>
                            <span className="text-[10px] font-mono text-slate-400">
                              {job.id}
                            </span>
                          </div>
                          <div className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-400 mt-1 flex-wrap">
                            <span className="font-semibold text-slate-900 dark:text-white">
                              {job.company}
                            </span>
                            <span>•</span>
                            <span>{job.location}</span>
                            <span>•</span>
                            <span className="capitalize">{job.work_mode}</span>
                            {job.stipend && (
                              <>
                                <span>•</span>
                                <span className="text-emerald-600 dark:text-emerald-400 font-semibold">
                                  {job.stipend}
                                </span>
                              </>
                            )}
                          </div>
                          <p className="text-xs text-slate-500 dark:text-slate-400 line-clamp-2 mt-1.5 leading-relaxed">
                            {job.job_description}
                          </p>
                          <div className="flex items-center gap-1.5 mt-2 flex-wrap">
                            <span className="text-[10px] font-semibold text-slate-400 uppercase">
                              Required:
                            </span>
                            {job.required_skills.map((s) => (
                              <span
                                key={s}
                                className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[10px] text-slate-700 dark:text-slate-300 font-medium"
                              >
                                {s}
                              </span>
                            ))}
                          </div>
                        </div>

                        {isSelected && (
                          <div className="w-6 h-6 rounded-full bg-indigo-600 text-white flex items-center justify-center flex-shrink-0 mt-1">
                            <Check className="w-3.5 h-3.5" />
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
