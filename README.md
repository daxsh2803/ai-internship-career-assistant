# InternAI Springboard — AI-Powered Internship Discovery, Career Intelligence & Application Tracking Platform

**Milestones 1, 2, 3 & 4 — Complete End-to-End Platform (Verified & Optimized)**

A local-first AI career platform combining layout-aware PDF resume ingestion, calibrated Hybrid RAG internship search (`175` curated postings), a 5-facet Job-Resume Matching engine with concurrent Top-K LLM reasoning, 4 specialized Career Intelligence Agents with zero-hallucination guardrails, a persistent 10-stage Application Tracker, and reproducible cross-milestone benchmarks (`40/40` tests passing).

---

## 1. Platform Overview & Tech Stack

**InternAI Springboard** unifies candidate profiling, Hybrid RAG search, multi-agent career coaching, and application lifecycle tracking inside a FastAPI modular monolith paired with a 3-workspace Next.js 15 App Router web frontend.

### Milestones 1–4 Summary
- **Milestone 1 — Candidate & Profile / Resume Ingestion:** PyMuPDF (`fitz`) geometric 2-column reading-order extraction, Pydantic v2 `CandidateProfile` parsing, authentication, candidate profiles, and async SQLAlchemy ORM lifecycle tracking.
- **Milestone 2 — Hybrid RAG Discovery & 5-Facet Job Matching:** `175` curated internships across `7` engineering domains (`700` section-aware chunks in ChromaDB), dual-channel Hybrid RAG (`BAAI/bge-small-en-v1.5` dense vectors + precomputed Okapi BM25 merged via `0.55/0.45` RRF $k=60$ + `ms-marco-MiniLM-L-6-v2` cross-encoder re-ranking with out-of-domain suppression), and a calibrated 5-facet Matching Agent (`40%` Required Skills, `22%` Semantic Relevance, `20%` Projects & Experience, `10%` Education & Qualifications, `8%` Preferred Skills).
- **Milestone 3 — Multi-Agent Career Intelligence Workspace:** Four specialized agents exposed over **13 endpoints** (`/api/v1/agents/*`) integrated into `/career-agents` with instant PDF sync (`POST /parse-resume`), preserved per-tab state, strict zero-hallucination refinement guardrails, stateful mock interviews, and a 10-intent conversational career assistant.
- **Milestone 4 — Application Tracker, E2E Validation, Optimization & Final Documentation:**
  - **M4.1 (Application Tracking & Management):** Persistent SQLite store (`backend/data/application_tracker.db`), **9 endpoints** under `/api/v1/tracker/*`, 10 lifecycle stages with immutable `stage_history`, attached M3 Markdown materials, KPI dashboard, urgency-classified reminders, `/applications` UI, and direct **"Save to Tracker"** integrations from M2 & M3.
  - **M4.2 (End-to-End Validation & Baseline Benchmarking):** Fixed M1 `stage_history` ORM session cache refresh, created 9-step E2E pipeline & cross-agent consistency suite (`test_m4_e2e_pipeline.py`), RAG & multi-turn validation suite (`test_m4_rag_and_conversational_validation.py`), and frozen baseline metrics (`docs/m4_baseline_metrics.json`).
  - **M4.3 (System Optimization & Live LLM Speedup):** Centralized low-token prompts (`optimized_prompts.py`), precomputed job embeddings, bounded LRU caches across embeddings/retrieval/Top-K LLM reasoning/PDF SHA-256 parsing, cutting RAG latency `-34.19%` cold / `-99.99%` warm, deterministic Matching latency `-90.47%` cold / `-98.98%` warm, Top-5 live Ollama reasoning to `3,002.34 ms` cold / `5.34 ms` warm (`-99.82%`), and multi-agent pipeline tokens by `-28.79%`.
  - **M4.4 (Final Documentation & Demo Suite):** System Architecture, Dataset/KB Spec, 15-Section Final Project Report, and Final Demo Script in [`docs/`](docs/).

### Technology Stack
| Layer | Technologies & Models | Purpose |
| :--- | :--- | :--- |
| **Frontend** | Next.js (`15.5.29` / `next: ^15.1.0`), React `19`, TypeScript `5.7.2`, Tailwind CSS `3.4.16`, `lucide-react` | Unified 3-workspace SPA: `/`, `/career-agents`, `/applications` |
| **Backend API** | FastAPI, Pydantic v2, Uvicorn, SQLAlchemy 2.0 Async, Python `3.11+` (`3.13.5` verified) | Modular monolith REST API across M1–M4 routers |
| **PDF & Parsing** | PyMuPDF (`fitz`), `ResumeParserService`, `_PARSED_RESUME_CACHE` (SHA-256 LRU) | Multi-column text reconstruction + structured profile extraction |
| **Embeddings & Vector DB** | `BAAI/bge-small-en-v1.5` (`384`-d normalized), ChromaDB (`hnsw:space=cosine`) | Persistent vector index (`700` chunks) + `512`-entry query LRU cache |
| **Hybrid Search & Rerank** | Inverted Okapi BM25 + Weighted RRF (`0.55/0.45`, $k=60$) + `ms-marco-MiniLM-L-6-v2` | Precision retrieval (`Hit@5=1.0`, OOD `0.0`) + `256`-entry retrieval cache |
| **AI Agents & LLMs** | `optimized_prompts.py` + Concurrent `ThreadPoolExecutor` Ollama (`llama3.2`) + Guardrails | Deterministic-first agents with Top-K LLM enrichment & zero-hallucination checks |
| **Persistence** | SQLite (`backend/data/application_tracker.db`) + PostgreSQL 16 / `pgvector` schema | ACID M4.1 application tracking + M1 relational/vector schema |

---

## 2. Unified Frontend Workspaces (`frontend/`)

Navigated via [`Navbar.tsx`](frontend/components/layout/Navbar.tsx):
1. **`/` — Candidate & Matching Hub** ([`frontend/app/page.tsx`](frontend/app/page.tsx)): Onboarding/profile registration, PDF resume ingestion & skill breakdown, M2 Hybrid RAG Semantic Search ([`SemanticSearchTab.tsx`](frontend/components/milestone2/SemanticSearchTab.tsx)), 5-Facet Job Matches ([`JobMatchesTab.tsx`](frontend/components/milestone2/JobMatchesTab.tsx)), and 1-click **"Save to Tracker"** actions.
2. **`/career-agents` — Career Agents Workspace** ([`frontend/app/career-agents/page.tsx`](frontend/app/career-agents/page.tsx)): Dynamic prerequisite alerts, [`SharedContextBar.tsx`](frontend/components/m3/SharedContextBar.tsx) with instant `/parse-resume` PDF sync and 175-job browser, and always-mounted views for Skill Gap, Customizer (+ Save to Tracker), Interview Prep/Mock Sandbox, and Career Assistant.
3. **`/applications` — Application Tracker** ([`frontend/app/applications/page.tsx`](frontend/app/applications/page.tsx)): KPI strip & 10-stage distribution bar ([`TrackerStatsHeader.tsx`](frontend/components/m4/TrackerStatsHeader.tsx)), urgency reminders ([`RemindersPanel.tsx`](frontend/components/m4/RemindersPanel.tsx)), filterable table with inline status updates ([`ApplicationsList.tsx`](frontend/components/m4/ApplicationsList.tsx)), curated quick-add modal ([`AddApplicationModal.tsx`](frontend/components/m4/AddApplicationModal.tsx)), and slide-over detail drawer with rendered Markdown materials & audit timeline ([`ApplicationDetailModal.tsx`](frontend/components/m4/ApplicationDetailModal.tsx)).

---

## 3. Performance & Optimization Highlights (M4.2 vs. M4.3)

| Benchmark Metric | M4.2 Baseline | M4.3 Optimized (Cold) | M4.3 Optimized (Warm Cache) |
| :--- | ---: | ---: | ---: |
| **RAG Mean Query Latency** | `692.27 ms` | **`455.60 ms`** (`-34.19%`) | **`0.06 ms`** (`-99.99%`) |
| **Matching Agent (`match_jobs`)** | `1,057.42 ms` | **`100.79 ms`** (`-90.47%`) | **`10.75 ms`** (`-98.98%`) |
| **Top-5 Live LLM (`use_llm_reasoning=True`)** | Sequential (`35–80` calls) | **`3,002.34 ms`** (Top-5 parallel) | **`5.34 ms`** (`-99.82%`) |
| **RAG `Hit@1` / `Hit@5` / `MRR`** | `1.0 / 1.0 / 1.0` | **`1.0 / 1.0 / 1.0`** | **`1.0 / 1.0 / 1.0`** |
| **In-Domain vs. Out-of-Domain Score** | `0.7239 vs 0.0` | **`0.7612 vs 0.0`** | — |
| **Total 5-Agent Pipeline Payload** | `64,702 chars` (`16,178 tok`) | **`46,077 chars`** (`11,521 tok`, **`-28.79%`**) | — |

---

## 4. Documentation Index

- **[`docs/FINAL_PROJECT_REPORT.md`](docs/FINAL_PROJECT_REPORT.md)** — Complete 15-section academic & technical project report.
- **[`docs/ARCHITECTURE_AND_AGENTS.md`](docs/ARCHITECTURE_AND_AGENTS.md)** — Full system architecture diagrams, M1→M4 data flow, and detailed specs for all 5 AI agents.
- **[`docs/DATASET_AND_KNOWLEDGE_BASE.md`](docs/DATASET_AND_KNOWLEDGE_BASE.md)** — Exact 175-internship dataset statistics, canonical skill normalization, section-aware chunking, embedding model, and Hybrid RAG indexing pipeline.
- **[`docs/M4_3_OPTIMIZATION_REPORT.md`](docs/M4_3_OPTIMIZATION_REPORT.md)** — Reproducible M4.2 vs. M4.3 benchmark comparison and optimization deltas (`m4_baseline_metrics.json` vs `m4_optimized_metrics.json`).
- **[`docs/FINAL_DEMO_SCRIPT.md`](docs/FINAL_DEMO_SCRIPT.md)** — Timed 9-step live demonstration walkthrough, spoken narration, and 1-minute technical recap.
- **Additional Mentor Briefings (`mentor_notes/`):** [`M4_1_mentor_briefing.md`](mentor_notes/M4_1_mentor_briefing.md), [`M4_2_mentor_briefing.md`](mentor_notes/M4_2_mentor_briefing.md), [`M4_3_mentor_briefing.md`](mentor_notes/M4_3_mentor_briefing.md).

---

## 5. Local Setup, Run & Verification Commands

### 1. Start the FastAPI Backend
```powershell
& "M2\backend\venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir backend --reload --port 8000
```
- Swagger UI: `http://localhost:8000/docs` | ReDoc: `http://localhost:8000/redoc` | Health: `http://localhost:8000/health`

### 2. Start the Unified Next.js 15 Frontend
```powershell
cd frontend
npm install   # first-time setup
npm run dev
```
- Hub (`/`): `http://localhost:3000/`
- Career Agents (`/career-agents`): `http://localhost:3000/career-agents`
- Application Tracker (`/applications`): `http://localhost:3000/applications`

### 3. Verified Test, Benchmark & Type-Check Commands
```powershell
# Full Cross-Milestone Automated Suite (M1 + M2 + M3 + M4) — 40/40 passing
& "M2\backend\venv\Scripts\python.exe" -m pytest backend/tests tests/test_m2_rag_retrieval.py tests/test_m2_matching_agent.py tests/test_m3_skill_gap_agent.py tests/test_m3_customization_agent.py tests/test_m3_interview_prep_agent.py tests/test_m3_career_assistant.py tests/test_m4_application_tracker.py tests/test_m4_e2e_pipeline.py tests/test_m4_rag_and_conversational_validation.py tests/test_m4_optimization.py -v

# Reproducible M4.2 Baseline & M4.3 Optimization Benchmarks
& "M2\backend\venv\Scripts\python.exe" scripts/run_m4_baseline_benchmark.py
& "M2\backend\venv\Scripts\python.exe" scripts/run_m4_optimization_benchmark.py

# Frontend TypeScript Check & Production Build
node frontend/node_modules/typescript/bin/tsc --project frontend/tsconfig.json --noEmit
cd frontend; npm run build
```
