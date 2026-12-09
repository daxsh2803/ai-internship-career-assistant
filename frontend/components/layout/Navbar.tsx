"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Sparkles, Bot, UserCheck, Briefcase } from "lucide-react";

export const Navbar: React.FC = () => {
  const pathname = usePathname();

  const isHubActive = pathname === "/";
  const isM3Active = pathname.startsWith("/career-agents");
  const isM4Active = pathname.startsWith("/applications");

  return (
    <header className="sticky top-0 z-40 w-full bg-white/90 dark:bg-slate-900/90 backdrop-blur-md border-b border-slate-200 dark:border-slate-800">
      <div className="max-w-6xl mx-auto flex h-16 items-center justify-between px-4 sm:px-6">
        <div className="flex items-center gap-6">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white shadow-sm">
              <Sparkles className="w-4 h-4" />
            </div>
            <div className="flex items-baseline gap-2">
              <span className="font-bold text-slate-900 dark:text-white text-base tracking-tight">
                InternAI
              </span>
              <span className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                Springboard
              </span>
            </div>
          </Link>

          <nav className="flex items-center gap-2 ml-4">
            <Link
              href="/"
              className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                isHubActive
                  ? "bg-slate-100 dark:bg-slate-800 text-indigo-600 dark:text-indigo-400 border border-slate-200 dark:border-slate-700 shadow-2xs"
                  : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-50 dark:hover:bg-slate-800/50"
              }`}
            >
              <UserCheck className="w-3.5 h-3.5" />
              <span>Candidate & Matching Hub</span>
            </Link>

            <Link
              href="/career-agents"
              className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                isM3Active
                  ? "bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800 shadow-sm"
                  : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-50 dark:hover:bg-slate-800/50"
              }`}
            >
              <Bot className="w-3.5 h-3.5 text-indigo-500" />
              <span>Career Agents</span>
            </Link>

            <Link
              href="/applications"
              className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                isM4Active
                  ? "bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800 shadow-sm"
                  : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-50 dark:hover:bg-slate-800/50"
              }`}
            >
              <Briefcase className="w-3.5 h-3.5 text-indigo-500" />
              <span>Applications</span>
            </Link>
          </nav>
        </div>
      </div>
    </header>
  );
};
