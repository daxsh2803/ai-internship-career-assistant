# InternAI Springboard — Final Project Report

**Project Title:** InternAI Springboard: AI-Powered Internship Discovery, Multi-Agent Career Preparation & Application Tracking Platform  
**Architecture:** Local-First Modular Monolith (FastAPI + Next.js 15 + Hybrid RAG + Persistent SQLite / PostgreSQL)  
**Validation Status:** `40/40` Automated Cross-Milestone Pytest Tests Passing | Next.js Production Build Verified

---

## 1. Introduction

Securing technical internships requires students to navigate a fragmented, high-friction workflow: extracting skills accurately from complex multi-column resumes, searching across hundreds of role listings with incompatible skill terminology, diagnosing missing technical qualifications, tailoring application materials truthfully, preparing for technical interviews, and tracking deadlines across multiple companies.

**InternAI Springboard** unifies this entire lifecycle inside one cohesive web application and multi-agent backend. Designed across four structured engineering milestones (M1–M4), the platform pairs coordinate-aware PDF resume ingestion, a **Hybrid Retrieval-Augmented Generation (RAG)** engine over `175` curated technical internships, **5 calibrated AI agents** (Matching, Skill Gap, Resume/Cover Letter Customizer with Interactive Refinement, Interview Prep & Mock Sandbox, and Conversational Career Assistant), and a **10-stage Application Tracking & Reminder system**. Crucially, the system operates local-first with zero mandatory paid LLM API keys by combining `BAAI/bge-small-en-v1.5` embeddings, Okapi BM25 lexical retrieval, `ms-marco-MiniLM-L-6-v2` cross-encoder re-ranking, deterministic zero-hallucination guardrails, and optional local Ollama LLM enrichment.

---

## 2. Problem Statement

Students applying for software engineering, AI/ML, data, and cloud internships typically encounter five structural bottlenecks:
1. **Brittle Keyword & PDF Parsing**: Standard ATS parsers scramble two-column resumes and strip technical symbols (`C++`, `Next.js`, `CI/CD`) or fail to normalize aliases (`k8s` vs `Kubernetes`, `postgres` vs `PostgreSQL`).
2. **Opaque & Uncalibrated Search**: Pure keyword job boards miss semantic equivalents (e.g., `"GenAI"` vs `"LLMs"`), while naive vector search returns false-positive matches for irrelevant queries without calibrated relevance thresholds.
3. **LLM Hallucination Risk in Application Materials**: Unconstrained generative models routinely invent unowned skills (`TypeScript`, `Rust`, `Kubernetes`) or fabricated metrics when tailoring resumes and cover letters.
4. **Disconnected Career Tools**: Resume parsers, job search tools, skill gap checkers, interview prep platforms, and spreadsheets exist in silos, forcing repeated manual copy-pasting and dropping context between tools.
5. **High Latency & Token Bloat in Multi-Agent Systems**: Naive sequential LLM calls across every candidate job and verbose repeated JSON payloads inflate UI wait times and token budgets.

---

## 3. Objectives

1. **Accurate Resume Ingestion (M1)**: Build layout-aware PDF extraction (`pymupdf`) reconstructing multi-column reading order alongside structured `CandidateProfile` parsing and SHA-256 caching.
2. **Precision Hybrid RAG Discovery (M2)**: Index `175` curated internships into section-aware chunks combining dense semantic search, sparse BM25 keyword matching, weighted Reciprocal Rank Fusion, and calibrated cross-encoder re-ranking with out-of-domain noise suppression.
3. **Explainable 5-Facet Job Matching (M2 + M4.3)**: Rank internships across Required Skills (`40%`), Semantic Relevance (`22%`), Projects & Experience (`20%`), Education & Qualifications (`10%`), and Preferred Skills (`8%`) with fast concurrent Top-K LLM reasoning.
4. **Zero-Hallucination Multi-Agent Preparation (M3)**: Deliver deterministic-first, guardrail-verified Skill Gap Analysis, Resume & Cover Letter Customization/Refinement, 5-Category Interview Prep & Stateful Mock Evaluation, and Multi-Turn Career Assistance.
5. **Persistent Lifecycle Tracking (M4.1)**: Provide a 10-stage SQLite-backed application tracker with audit `stage_history`, deadline/interview reminders, KPI analytics, and 1-click links from M2 search and M3 customization.
6. **Rigorous Validation & Optimization (M4.2–M4.3)**: Establish frozen baseline benchmarks, full 9-step end-to-end automated tests, RAG accuracy/OOD separation suites, and empirical latency/token optimizations without accuracy regressions.

---

## 4. System Requirements

### 4.1 Functional Requirements
- **FR-1 (Profile & Resume Management)**: Register/authenticate candidates, upload PDF resumes, extract coordinate-ordered sections, normalize technical skills, and store structured profiles.
- **FR-2 (Hybrid Semantic Search)**: Accept natural-language career queries with domain and remote filters, returning ranked internships with matched chunk snippets and calibrated scores.
- **FR-3 (5-Facet Job Matching)**: Score a candidate profile (JSON or PDF upload) against curated roles across 5 weighted dimensions, supporting optional concurrent Top-K LLM explanations.
- **FR-4 (Skill Gap Diagnostics)**: Classify gaps into critical missing skills, partially demonstrated/adjacent skills, preferred skills, experience gaps, and qualification gaps with an actionable roadmap.
- **FR-5 (Grounded Application Tailoring & Refinement)**: Generate ATS Markdown resumes and 3-body cover letters supporting tone changes and interactive feedback while rejecting unowned skill/claim requests.
- **FR-6 (Interview Prep & Mock Interview)**: Generate 5-category questions and 4-source revision topics; execute stateful multi-question mock sessions with rubric evaluation.
- **FR-7 (Conversational Career Assistant)**: Maintain `session_id` context across turns, resolve coreference (`"the first one"`, `"it"`), route across 10 intents, and verify job facts against the corpus.
- **FR-8 (Application Tracker)**: Support full CRUD, 10 lifecycle stages, `stage_history` tracking, Markdown material attachment, multi-filter search, dashboard KPIs, and prioritized reminders.

### 4.2 Non-Functional Requirements
- **Deterministic Offline Reliability**: Core retrieval, matching, skill gap, customization, interview prep, and tracker workflows execute reliably with `use_llm=False` (`< 10 ms` for deterministic M3 agents).
- **Strict Grounding & Auditability**: Zero-hallucination guardrails prevent fabricated candidate claims; every application stage change appends an immutable `stage_history` timestamp entry.
- **Sub-Second Retrieval & Responsive UI**: Warm cached RAG queries resolve in `< 1 ms`; cold Top-5 concurrent LLM matching completes in `~3.0 s` (`5.34 ms` cached).
- **Test Isolation**: All automated suites run against isolated `tmp_path` SQLite databases (`APPLICATION_TRACKER_DB_PATH`) and in-memory PDFs.

### 4.3 Hardware & Software Stack
| Category | Component / Version |
| :--- | :--- |
| **Runtime & Hardware Target** | Python `3.11+` (`3.13.5` verified), Node.js `>=18`, CPU execution (`>= 8 GB` RAM recommended for local PyTorch embeddings) |
| **Frontend Framework** | Next.js `15.5.29` (`next: ^15.1.0`), React `19`, TypeScript `5.7.2`, Tailwind CSS `3.4.16`, `lucide-react` |
| **Backend Framework** | FastAPI (`>=0.110.0`), Uvicorn, Pydantic v2 (`>=2.6.0`), SQLAlchemy Async (`>=2.0.28`) |
| **PDF & NLP Stack** | `pymupdf` (`>=1.24.0`), `sentence-transformers` (`BAAI/bge-small-en-v1.5`, `cross-encoder/ms-marco-MiniLM-L-6-v2`), `numpy` |
| **Databases** | ChromaDB (local HNSW cosine store at `data/vectorstore`), SQLite (`backend/data/application_tracker.db`), PostgreSQL + `pgvector` (M1 ORM schema) |
| **Optional Local LLM** | Ollama (`llama3.2` at `OLLAMA_BASE_URL`) via `httpx` with bounded connect/read timeouts |

---

## 5. System Architecture

The platform adopts a **Modular Monolith** backend served by FastAPI (`backend/app/main.py`) paired with a 3-route **Next.js App Router** frontend (`/` Candidate & Matching Hub, `/career-agents` Career Agents Workspace, `/applications` Application Tracker):

```mermaid
flowchart TB
    Frontend["Next.js 15 Frontend\n/ (Hub) | /career-agents | /applications"]
    API["FastAPI Router (/api/v1)\nM1 Auth/Profile/Resume | M2 Jobs/RAG | M3 13 Agents | M4 9 Tracker"]
    Parse["PDF Pipeline\nPyMuPDF Layout Sort -> Parser -> SHA-256 Cache"]
    RAG["Hybrid RAG Engine\n175 Jobs -> 700 Section Chunks\nBGE-Small HNSW + Precomputed BM25\n0.55/0.45 RRF + MiniLM CrossEncoder + LRU Caches"]
    Agents["5 Career Agents + optimized_prompts.py\nMatching (Concurrent Top-K LLM) | Skill Gap | Customizer | Interview Prep | Assistant"]
    Store["Persistence\nPostgreSQL/Async ORM (M1) + SQLite Tracker DB (M4.1)"]

    Frontend --> API
    API --> Parse & RAG & Agents & Store
    Parse --> Agents
    RAG --> Agents
    Agents --> Store
```

Detailed schemas, endpoints, and internal pipelines for every layer are documented in [`docs/ARCHITECTURE_AND_AGENTS.md`](ARCHITECTURE_AND_AGENTS.md).

---

## 6. Dataset and Knowledge Base

The curated corpus in `data/jobs/internships_curated.json` contains **`175` validated internship postings** spanning **`7` engineering domains**:
- `AI / Machine Learning & GenAI`: `40` (`22.86%`)
- `Backend & Distributed Systems`: `40` (`22.86%`)
- `Full-Stack Web & Applications`: `32` (`18.29%`)
- `Data Engineering & Analytics`: `21` (`12.00%`)
- `Cloud, DevOps, Platform & SRE`: `18` (`10.29%`)
- `Mobile & Systems Software`: `12` (`6.86%`)
- `Cybersecurity, Tooling & Quality Engineering`: `12` (`6.86%`)

Work modes comprise `108` Hybrid (`61.71%`), `35` Remote (`20.00%`), and `32` On-site (`18.29%`) roles across global engineering hubs (led by `Bengaluru, India` with `58`, `San Francisco, CA` with `19`, `Hyderabad, India` with `16`, `Remote (Global)` with `12`, and `Remote (US)` with `12`), averaging `4.0` required skills, `4.0` preferred skills, and `246.69` description characters per posting. Full breakdown and schema specifications appear in [`docs/DATASET_AND_KNOWLEDGE_BASE.md`](DATASET_AND_KNOWLEDGE_BASE.md).

---

## 7. RAG Pipeline

1. **Section-Aware Chunking (`ChunkingService`)**: Each posting splits cleanly into `4` chunks (`#overview`, `#responsibilities`, `#required_skills`, `#preferred_skills`) = `700` total chunks (`DEFAULT_CHUNK_SIZE = 512` tokens, `DEFAULT_CHUNK_OVERLAP = 64`, word-boundary clamping via `_bound_section_text`).
2. **Dense Vector Search (`LocalEmbeddingService`)**: Generates `384`-d L2-normalized vectors using `BAAI/bge-small-en-v1.5`, stored in ChromaDB (`"internship_chunks"`, `hnsw:space = "cosine"`, `construction_ef = 128`, `search_ef = 64`, `M = 16`) with a bounded `512`-entry query LRU cache and cached Chroma collection handle.
3. **Sparse Keyword Search (`BM25Retriever`)**: Symbol-preserving tokenization (`C++`, `Next.js`, `CI/CD`) paired with precomputed inverted postings (`self.postings`) for rapid term lookup.
4. **Weighted RRF & Calibrated Re-Ranking (`HybridRetrievalService`)**: Fuses dense (`top_n = 45`) and sparse (`top_n = 45`) ranks via weighted RRF (`0.55` dense, `0.45` sparse, `k = 60`), passes top `rerank_pool = min(12, max(top_k + 4, 8))` concise snippets to `cross-encoder/ms-marco-MiniLM-L-6-v2`, keeps out-of-domain hits suppressed at `ce_prob < 0.05` (`0.0` mean OOD score), blends `0.85 * ce_prob + 0.15 * norm_rrf` above threshold, and caches results in a bounded `256`-entry LRU cache.

---

## 8. Multi-Agent Architecture

InternAI Springboard decouples specialized reasoning into five modular agent singletons coordinated cleanly by `ConversationalCareerAssistant` and backed by centralized low-token templates in `optimized_prompts.py`:
- **Agent 1 (`JobResumeMatchingAgent`)**: Precomputed `175`-job normalized matrix + 5-facet scorer + concurrent Top-K LLM reasoning cache.
- **Agent 2 (`SkillGapAgent`)**: Deterministic 5-category gap classifier (`GapCategory`) with synonym (`ALIAS_TO_SYNONYMS`) and ecosystem proximity (`ECOSYSTEM_MAP`).
- **Agent 3 (`ResumeCoverLetterCustomizationAgent`)**: Tailored ATS Markdown builder + cover letter composer + interactive refinement guardrail.
- **Agent 4 (`InterviewPreparationAgent`)**: 5-category question generator + 4-source revision plan + stateful mock interview engine.
- **Agent 5 (`ConversationalCareerAssistant`)**: Stateful multi-turn orchestrator managing `session_id` memory, 10 intents, and coreference resolution (`"the first one"`, `"it"`).

---

## 9. Agent Design and Implementation

Key M3–M4.3 design highlights across the 5 agents include:
- **Centralized Prompts (`optimized_prompts.py`)**: Six compact prompt builders (`42–53` estimated tokens per prompt across Matching, Skill Gap, Resume Customization, Cover Letter Generation, Interview Question Generation, and Career Assistance) plus `build_concise_match_reasoning()` that reduced pipeline payload sizes by **`-28.79%`** (`64,702 -> 46,077` chars) without sacrificing personalization or grounding.
- **Zero-Hallucination Guardrails**: Every tailored skill and project bullet in `customization_agent.py` is audited against extracted candidate artifacts (`audit_status = "PASSED_ZERO_HALLUCINATION"`). Interactive refinement (`customize-application/refine`) rejects unowned technologies (`Rust`, `Kubernetes`, `Solidity`) and invented employment claims while allowing grounded emphasis or closing-line refinements.
- **Concurrent Top-K LLM Enrichment & Double Caching**: `match_jobs()` executes fast deterministic ranking across candidates (`100.79 ms` cold, `10.75 ms` warm), slices `[:top_k]`, and only then invokes Ollama concurrently (`ThreadPoolExecutor(max_workers=min(5, len(uncached)))`) with `(resume_hash, job_id, score)` LRU caching (`5.34 ms` warm repeat), paired with SHA-256 PDF parse caching (`_PARSED_RESUME_CACHE`) in `/api/v1/jobs/match-resume`.
- **Cross-Agent Score Parity**: `career_assistant.py` `_get_or_compute_match` reads `matching_agent.FACET_WEIGHTS` directly (`0.40 / 0.22 / 0.20 / 0.10 / 0.08`) so conversational explanations always match `/jobs/match` scores identically.

---

## 10. Application Tracking Module (M4.1)

Implemented in `ApplicationTrackerService` (`backend/app/services/application_tracker_service.py`), `m4_schemas.py`, `application_tracker.py` (9 endpoints under `/api/v1/tracker/*`), and `frontend/app/applications/page.tsx`:
- **Persistent SQLite Store**: Auto-initialized in FastAPI lifespan at `backend/data/application_tracker.db` (injectable via `APPLICATION_TRACKER_DB_PATH` for isolated tests) with indexes on `status`, `deadline_date`, and `updated_at`.
- **10 Lifecycle Stages**: `Saved`, `Planning to apply`, `Applied`, `Application under review`, `Shortlisted`, `Interview scheduled`, `Interview completed`, `Offer received`, `Rejected`, `Withdrawn` (final 3 classified as `completed`; remaining 7 as `active`).
- **Audit History & Automation**: Every stage change appends a JSON `{previous_stage, new_stage, changed_at, note}` entry to `stage_history` and auto-fills `applied_date` when transitioning to `Applied`.
- **Material Attachment & Analytics**: `POST /api/v1/tracker/applications/{app_id}/materials` attaches tailored M3 Markdown resumes/cover letters directly for rendering in `ApplicationDetailModal` via `MarkdownViewer`; `GET /dashboard` aggregates active/completed counts, upcoming/overdue deadlines, interviews, and all-10-stage counts; `GET /reminders?window_days=7` classifies reminders into `overdue` (`< 0d`), `urgent` (`<= 2d`), `upcoming` (`<= window_days`), and `normal` across `upcoming_deadlines`, `scheduled_interviews`, `follow_up_actions`, and `pending_applications`.

---

## 11. Testing and Evaluation

### 11.1 Automated Regression & Validation Coverage (`40/40` Collected Tests Passing)
| Suite File | Tests | Scope Verified |
| :--- | :---: | :--- |
| `backend/tests/` | `4` | Auth register/login, candidate profiles, health check, M1 application lifecycle (`stage_history` ORM fix) |
| `tests/test_m2_rag_retrieval.py` | `3` | 700 section chunks, Chroma persistence, 5-track hybrid retrieval |
| `tests/test_m2_matching_agent.py` | `3` | 5-facet matching pipeline, domain filter, `/jobs/match` endpoint |
| `tests/test_m3_skill_gap_agent.py` | `3` | Strong vs. stretch gap classification & `/skill-gap` endpoint |
| `tests/test_m3_customization_agent.py` | `5` | ATS resume, cover letter tones, stretch zero-hallucination, `/refine` blocking, endpoints |
| `tests/test_m3_interview_prep_agent.py` | `4` | 5 question categories, 4 revision bases, stateful mock interview lifecycle, endpoints |
| `tests/test_m3_career_assistant.py` | `4` | 5-turn coreference retention, comparison/decision verdicts, job_001 grounding, endpoints |
| `tests/test_m4_application_tracker.py` | `5` | SQLite restart persistence, all 10 stage transitions & `stage_history`, materials, filters, dashboard/reminders |
| `tests/test_m4_e2e_pipeline.py` | `2` | **Full 9-step E2E workflow** (`pymupdf` PDF → Tracker reminders) + **Cross-Agent Consistency & Zero-Hallucination** |
| `tests/test_m4_rag_and_conversational_validation.py` | `2` | 5-track RAG `Hit@5` & out-of-domain separation + 5-turn stateful chat & verbatim `job_001` grounding |
| `tests/test_m4_optimization.py` | `5` | Alias normalization, Required vs Preferred weighting, experience/education calibration, RAG LRU speedup, payload compression, concurrent Top-K LLM + SHA-256 PDF cache |

### 11.2 Key Regression Fix (`backend/app/repositories/application_repository.py`)
In M1 `PATCH /api/v1/applications/{app_id}/stage`, SQLAlchemy's async session identity map previously cached the initial 1-item `stage_history` collection after `flush()`, causing `test_job_creation_and_application_lifecycle` to fail (`len == 1` instead of `2`). Adding `self.db.expire(application, ["stage_history"])` in `update_stage` and `.execution_options(populate_existing=True)` in `get_with_details` restored a `100%` passing M1–M4 regression baseline.

---

## 12. Results and Analysis

### 12.1 M4.2 Baseline vs. M4.3 Optimization Metrics
Measured reproducibly via `scripts/run_m4_baseline_benchmark.py` ([`docs/m4_baseline_metrics.json`](m4_baseline_metrics.json)) and `scripts/run_m4_optimization_benchmark.py` ([`docs/m4_optimized_metrics.json`](m4_optimized_metrics.json)):

| Metric | M4.2 Baseline | M4.3 Optimized (Cold) | Cold Delta | M4.3 Optimized (Warm) | Warm Delta |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **RAG Mean Query Latency** | `692.27 ms` | **`455.60 ms`** | **`-34.19%`** | **`0.06 ms`** | **`-99.99%`** |
| **Matching Agent (`match_jobs`)** | `1,057.42 ms` | **`100.79 ms`** | **`-90.47%`** | **`10.75 ms`** | **`-98.98%`** |
| **RAG `Hit@1` / `Hit@5` / `MRR`** | `1.0 / 1.0 / 1.0` | **`1.0 / 1.0 / 1.0`** | Preserved | `1.0 / 1.0 / 1.0` | Preserved |
| **In-Domain vs. Out-of-Domain Score** | `0.7239 vs 0.0` | **`0.7612 vs 0.0`** | `+0.0373` sep | — | — |
| **Labeled Matching Pair Accuracy** | `4/4 (100%)` | **`4/4 (100%)`** | Preserved | — | — |
| **Total 5-Agent Pipeline Chars (Tokens)** | `64,702 (16,178)` | **`46,077 (11,521)`** | **`-28.79%`** | — | — |

### 12.2 Payload Reduction Breakdown & Live Top-5 LLM Reasoning Speedup
- **Per-Agent Payload Reduction**:
  - `interview_prep_agent`: `25,438 -> 14,851` chars (`6,360 -> 3,713` tokens, **`-41.62%`**)
  - `career_assistant`: `4,449 -> 2,718` chars (`1,113 -> 680` tokens, **`-38.91%`**)
  - `customization_agent`: `8,599 -> 6,231` chars (`2,150 -> 1,558` tokens, **`-27.54%`**)
  - `skill_gap_agent`: `13,031 -> 9,689` chars (`3,258 -> 2,423` tokens, **`-25.65%`**)
  - `matching_agent`: `13,185 -> 12,588` chars (`3,297 -> 3,147` tokens, **`-4.53%`**)
- **Live Top-5 `use_llm_reasoning=True` Optimization**: Eliminating `35–80` pre-slice sequential Ollama calls and parallelizing only Top-K explanations via `ThreadPoolExecutor` + LRU cache yielded **`3,002.34 ms`** (~`3.0 s`) on cold live Ollama execution and **`5.34 ms`** on warm repeat hits (**`-99.82%`**), while `_PARSED_RESUME_CACHE` eliminated redundant PDF re-parsing on filter/Top-K updates.

---

## 13. Limitations

1. **Static Curated Corpus (`175` Postings)**: Live production deployment would require periodic ingestion from external job boards or employer portals.
2. **In-Memory Caches & Session Stores**: `_result_cache`, `_embedding_cache`, `_llm_reasoning_cache`, `_PARSED_RESUME_CACHE`, `InterviewPreparationAgent._sessions`, and `ConversationalCareerAssistant._sessions` reside in process memory; multi-worker horizontal scaling would require externalizing caches/sessions to Redis.
3. **Single-User Local SQLite Tracker Scope**: M4.1 prioritizes zero-friction local workspace persistence in `application_tracker.db` rather than multi-tenant per-user row partitioning.
4. **Heuristic Scoring Ceiling Under `use_llm=False`**: Deterministic mock interview evaluation relies on STAR keywords, topic overlap, and word count when offline without an LLM grader.

---

## 14. Future Scope

1. **Multi-Tenant Authentication on `/api/v1/tracker/*` & PostgreSQL Migration**: Scope tracked applications and sessions by authenticated `user_id` inside PostgreSQL + `pgvector` alongside Redis caching.
2. **Feedback Loop from Tracker Outcomes**: Feed M4.1 interview outcomes (`Passed`, `Failed`, `Offer received`) back into M2 matching calibration and M3 Interview Prep prioritization.
3. **Automated Job Feed Ingestion & Scheduler**: Periodically ingest, deduplicate, chunk, and upsert new internships into ChromaDB without restarting the backend.
4. **Calendar & Email Integrations**: Sync `deadline_date`, `interview_date`, and `follow_up_date` reminders with external calendar/notification providers.

---

## 15. Conclusion

**InternAI Springboard** delivers a complete, verified end-to-end AI career platform spanning resume parsing, Hybrid RAG discovery, 5-facet job matching, deterministic and zero-hallucination multi-agent coaching, interactive mock interviews, and persistent 10-stage application tracking. Empirical benchmarking and cross-milestone testing (`40` collected pytest cases passing, `-90.47%` cold / `-98.98%` warm matching latency, `-34.19%` cold / `-99.99%` warm RAG latency, `~3.0 s` cold / `5.34 ms` warm live Top-5 LLM reasoning, and `-28.79%` token compression) confirm both functional reliability and strong runtime efficiency.
