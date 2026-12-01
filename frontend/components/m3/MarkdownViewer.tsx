"use client";

import React from "react";

interface MarkdownViewerProps {
  content: string;
  className?: string;
}

export const MarkdownViewer: React.FC<MarkdownViewerProps> = ({
  content,
  className = "",
}) => {
  if (!content) return null;

  const lines = content.split("\n");
  const renderedElements: React.ReactNode[] = [];
  let inCodeBlock = false;
  let codeBlockLines: string[] = [];
  let codeBlockLang = "";
  let inTable = false;
  let tableHeader: string[] = [];
  let tableRows: string[][] = [];

  const flushTable = () => {
    if (inTable && tableHeader.length > 0) {
      renderedElements.push(
        <div key={`table-${renderedElements.length}`} className="overflow-x-auto my-3">
          <table className="min-w-full divide-y divide-slate-200 dark:divide-slate-700 text-xs border border-slate-200 dark:border-slate-800 rounded-lg">
            <thead className="bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-semibold">
              <tr>
                {tableHeader.map((h, i) => (
                  <th key={i} className="px-3 py-2 text-left">
                    {formatInline(h.trim())}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800 bg-white dark:bg-slate-900">
              {tableRows.map((row, rIdx) => (
                <tr key={rIdx} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">
                  {row.map((cell, cIdx) => (
                    <td key={cIdx} className="px-3 py-2 text-slate-600 dark:text-slate-300">
                      {formatInline(cell.trim())}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      inTable = false;
      tableHeader = [];
      tableRows = [];
    }
  };

  const flushCodeBlock = () => {
    if (inCodeBlock) {
      renderedElements.push(
        <pre
          key={`code-${renderedElements.length}`}
          className="p-3 my-2 rounded-lg bg-slate-900 text-slate-100 text-xs font-mono overflow-x-auto border border-slate-800"
        >
          <code>{codeBlockLines.join("\n")}</code>
        </pre>
      );
      inCodeBlock = false;
      codeBlockLines = [];
      codeBlockLang = "";
    }
  };

  const formatInline = (text: string): React.ReactNode => {
    const parts: React.ReactNode[] = [];
    let remaining = text;
    let keyIdx = 0;

    const regex = /(\*\*.*?\*\*|\*.*?\*|`.*?`)/g;
    let match: RegExpExecArray | null;
    let lastIndex = 0;

    while ((match = regex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        parts.push(text.substring(lastIndex, match.index));
      }

      const matchText = match[0];
      if (matchText.startsWith("**") && matchText.endsWith("**")) {
        parts.push(
          <strong key={keyIdx++} className="font-semibold text-slate-900 dark:text-white">
            {matchText.slice(2, -2)}
          </strong>
        );
      } else if (matchText.startsWith("*") && matchText.endsWith("*")) {
        parts.push(
          <em key={keyIdx++} className="italic">
            {matchText.slice(1, -1)}
          </em>
        );
      } else if (matchText.startsWith("`") && matchText.endsWith("`")) {
        parts.push(
          <code
            key={keyIdx++}
            className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-indigo-600 dark:text-indigo-400 font-mono text-[11px]"
          >
            {matchText.slice(1, -1)}
          </code>
        );
      }

      lastIndex = match.index + matchText.length;
    }

    if (lastIndex < text.length) {
      parts.push(text.substring(lastIndex));
    }

    return parts.length > 0 ? parts : text;
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];

    if (line.trim().startsWith("```")) {
      if (inCodeBlock) {
        flushCodeBlock();
      } else {
        flushTable();
        inCodeBlock = true;
        codeBlockLang = line.trim().slice(3).trim();
        codeBlockLines = [];
      }
      continue;
    }

    if (inCodeBlock) {
      codeBlockLines.push(line);
      continue;
    }

    if (line.trim().startsWith("|") && line.trim().endsWith("|")) {
      const cells = line
        .trim()
        .slice(1, -1)
        .split("|");

      if (line.includes("---")) {
        continue;
      }

      if (!inTable) {
        inTable = true;
        tableHeader = cells;
        tableRows = [];
      } else {
        tableRows.push(cells);
      }
      continue;
    } else {
      flushTable();
    }

    if (line.startsWith("# ")) {
      renderedElements.push(
        <h1 key={i} className="text-xl font-bold text-slate-900 dark:text-white mt-4 mb-2">
          {formatInline(line.slice(2))}
        </h1>
      );
    } else if (line.startsWith("## ")) {
      renderedElements.push(
        <h2 key={i} className="text-lg font-bold text-slate-900 dark:text-white mt-3 mb-1.5">
          {formatInline(line.slice(3))}
        </h2>
      );
    } else if (line.startsWith("### ")) {
      renderedElements.push(
        <h3 key={i} className="text-sm font-bold text-slate-800 dark:text-slate-100 mt-2.5 mb-1">
          {formatInline(line.slice(4))}
        </h3>
      );
    } else if (line.startsWith("#### ")) {
      renderedElements.push(
        <h4 key={i} className="text-xs font-bold text-slate-700 dark:text-slate-200 mt-2 mb-1 uppercase tracking-wide">
          {formatInline(line.slice(5))}
        </h4>
      );
    } else if (line.trim().startsWith("- ") || line.trim().startsWith("* ")) {
      const bulletText = line.trim().slice(2);
      renderedElements.push(
        <div key={i} className="flex items-start gap-2 my-1 pl-2 text-xs text-slate-700 dark:text-slate-300">
          <span className="text-indigo-500 font-bold select-none">•</span>
          <span>{formatInline(bulletText)}</span>
        </div>
      );
    } else if (/^\d+\.\s/.test(line.trim())) {
      const match = line.trim().match(/^(\d+)\.\s(.*)$/);
      if (match) {
        renderedElements.push(
          <div key={i} className="flex items-start gap-2 my-1 pl-2 text-xs text-slate-700 dark:text-slate-300">
            <span className="text-indigo-600 dark:text-indigo-400 font-semibold select-none min-w-[16px]">
              {match[1]}.
            </span>
            <span>{formatInline(match[2])}</span>
          </div>
        );
      }
    } else if (line.trim() === "---") {
      renderedElements.push(
        <hr key={i} className="my-3 border-slate-200 dark:border-slate-800" />
      );
    } else if (line.trim().length > 0) {
      renderedElements.push(
        <p key={i} className="my-1.5 text-xs text-slate-700 dark:text-slate-300 leading-relaxed">
          {formatInline(line)}
        </p>
      );
    }
  }

  flushTable();
  flushCodeBlock();

  return <div className={`space-y-1 ${className}`}>{renderedElements}</div>;
};
