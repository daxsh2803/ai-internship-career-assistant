# InternAI Springboard — AI-Powered Internship Application & Career Intelligence Platform

**Milestones 1, 2 & 3 — Foundation, Hybrid RAG Retrieval, Job-Resume Matching & Multi-Agent Career Intelligence Workspace (Completed & Verified)**

A local-first, zero-API-cost AI career platform designed to empower students through layout-aware resume ingestion, hybrid semantic internship discovery, 5-facet job matching, deterministic skill gap diagnostics, strictly grounded resume & cover letter customization, interactive mock interview coaching, and stateful multi-turn career guidance.

---

## 1. Platform Overview & Tech Stack

**InternAI Springboard** unifies candidate understanding, Hybrid RAG internship retrieval, and a 4-agent career intelligence workspace into a modular monolith backend paired with a unified Next.js 15 App Router web application.

### Core Capabilities Across Milestones
- **Milestone 1 (Candidate & Profile / Resume Ingestion):** PyMuPDF (`fitz`) layout-aware coordinate extraction with multi-column reading order reconstruction, zero-hallucination Pydantic v2 `CandidateProfile` parsing, and candidate profile management.
- **Milestone 2 (Hybrid RAG Semantic Search & 5-Facet Job-Resume Matching):** Curated **175-posting** internship dataset across 7 engineering domains (`700` section-aware chunks in ChromaDB), dual-channel Hybrid RAG (`all-MiniLM-L6-v2` dense embeddings + symbol-preserving Okapi BM25 merged via Reciprocal Rank Fusion $k=60$ + `ms-marco-MiniLM-L-6-v2` cross-encoder re-ranking), and a calibrated 5-facet Job-Resume Matching Agent (`35%` Required Skills, `25%` Semantic Relevance, `20%` Projects & Experience, `10%` Preferred Skills, `10%` Education & GPA).
- **Milestone 3 (Multi-Agent Career Intelligence Workspace):** Four specialized AI career agents exposed over **13 FastAPI endpoints** under `/api/v1/agents/*` and integrated into the unified Next.js 15.5.29 workspace (`/career-agents`), featuring immediate PDF resume parsing sync, preserved per-tab state, strict zero-hallucination guardrails, stateful mock interviews, and a multi-turn conversational career assistant (`99.5%` overall evaluation benchmark score).

### Technology Stack
| Layer | Technologies & Models | Purpose |
| :--- | :--- | :--- |
| **Frontend** | Next.js `15.5.29` (App Router), React 19, TypeScript `5.7`, Tailwind CSS, Lucide Icons | Unified SPA with **Candidate & Matching Hub** (`/`) and **Career Agents Workspace** (`/career-agents`) |
| **Backend API** | FastAPI, Pydantic v2, Uvicorn, SQLAlchemy 2.0 Async, Python 3.11+ | Modular monolith REST API exposing M1 ingestion, M2 search/matching, and 13 M3 agent endpoints |
| **PDF Extraction** | PyMuPDF (`fitz`), PDFMiner.six | Coordinate-aware topological sorting and section segmentation on single/multi-column PDF resumes |
| **Dense Vector Search** | `sentence-transformers/all-MiniLM-L6-v2` (384-dim, normalized) | Local CPU embedding generation for queries, candidate profiles, and job chunks |
| **Vector Database** | ChromaDB (`chromadb.PersistentClient`) | Persistent local vector store at `data/vectorstore` (`700` chunks, HNSW cosine space) |
| **Sparse Lexical Search** | In-Memory Okapi BM25 ($k_1=1.5, b=0.75$) | Symbol-preserving exact technical keyword retrieval (`C++`, `C++20`, `Next.js`, `.NET`) |
| **Rank Fusion & Re-Ranking** | Reciprocal Rank Fusion ($k=60$) + `cross-encoder/ms-marco-MiniLM-L-6-v2` | Cross-channel rank merging and Sigmoid-calibrated cross-attention relevance scoring |
| **Career AI Agents** | Deterministic + Grounded Multi-Agent Services (Optional Ollama LLM) | Skill Gap, Resume/Cover Letter Customizer, Interview Prep & Mock Evaluator, Conversational Assistant |
| **Data Storage** | PostgreSQL 16 + `pgvector` (production schema), JSON/CSV curated stores | Relational models and validated 175-internship knowledge base (`data/jobs/internships_curated.json`) |

---

## 2. Unified Frontend Architecture (`frontend/`)

The unified **Next.js 15.5.29 + TypeScript** application lives under [`frontend/`](frontend/) with top-level navigation in [`Navbar.tsx`](frontend/components/layout/Navbar.tsx):

1. **`/` — Candidate & Matching Hub** ([`frontend/app/page.tsx`](frontend/app/page.tsx)):
   - **Sign In / Profile Registration** & **Registered Users**: Student onboarding stored seamlessly for workspace selection.
   - **Resume Ingestion** & **My Skills**: Drag-and-drop PDF upload with layout-aware parsing, detected section telemetry, and extracted skill/project breakdown.
   - **Semantic Search** ([`SemanticSearchTab.tsx`](frontend/components/milestone2/SemanticSearchTab.tsx)): Natural-language Hybrid RAG search across the 175 curated internships with domain/remote filters and matched chunk snippets.
   - **AI Job Matches** ([`JobMatchesTab.tsx`](frontend/components/milestone2/JobMatchesTab.tsx)): Reuses the uploaded resume or accepts a fresh PDF to render ranked 5-facet match cards with matched/missing skill pills and grounded project citations.

2. **`/career-agents` — Career Agents Workspace** ([`frontend/app/career-agents/page.tsx`](frontend/app/career-agents/page.tsx)):
   - **Centralized Prerequisite Alert Banner:** Dynamically prompts the user directly above the context bar when an active candidate/PDF or target internship role is needed for the selected agent tab.
   - **Shared Candidate & Target Internship Context Bar** ([`SharedContextBar.tsx`](frontend/components/m3/SharedContextBar.tsx)):
     - Select any real registered user profile or upload a PDF resume (immediately parsed into active `CandidateProfile` state via `POST /api/v1/agents/parse-resume` so all 4 agents stay synchronized).
     - Browse and filter all **175 curated internship postings** across 7 engineering domains.
   - **Preserved Multi-Agent Tab State:** All 4 agent views remain mounted (visibility-toggled via CSS and keyed by `candidateKey` / `jobKey`), preserving analysis reports, customized drafts, mock interview progress, and chat sessions across tab switches while resetting cleanly when the active candidate or job changes.

---

## 3. Specialized Career Intelligence Agents (Milestone 3)

### Agent 1: Skill Gap Analysis Agent ([`skill_gap_agent.py`](backend/app/services/skill_gap_agent.py) | [`SkillGapView.tsx`](frontend/components/m3/SkillGapView.tsx))
- Performs deterministic 5-category gap classification (`GapCategory`):
  1. `critical_missing_skills` — Required role skills absent from candidate profile/projects.
  2. `partially_demonstrated_skills` — Ecosystem-adjacent or lightly evidenced competencies.
  3. `preferred_skills` — Bonus tools and frameworks requested in preferred qualifications.
  4. `experience_gaps` — Domain-specific production project depth gaps.
  5. `qualification_gaps` — Academic discipline and GPA threshold checks.
- Computes bounded `[0–100]` overall readiness scores, readiness tiers (`Ready to Apply`, `Minor Gaps`, `Moderate Upskilling Needed`, `Significant Preparation Needed`), side-by-side `DimensionComparison`, verified strengths summaries, and a prioritized action plan.

### Agent 2: Resume & Cover Letter Customizer with Zero-Hallucination Guardrails ([`customization_agent.py`](backend/app/services/customization_agent.py) | [`CustomizerView.tsx`](frontend/components/m3/CustomizerView.tsx))
- Generates an ATS-ready tailored Markdown resume (prioritized sections, strong action-verb bullet rewrites, incorporated JD keywords, grounding audit) and a structured role-specific cover letter supporting `professional`, `enthusiastic`, and `concise` tones plus custom tailoring instructions.
- **Interactive Refinement & Zero-Hallucination Guardrail (`POST /api/v1/agents/customize-application/refine`):**
  - Extracts verified candidate competencies comprehensively across `skills`, `projects` (`technologies`, `technologies_used`, `tech_stack`, `description`), `work_experiences`, `certifications`, and `current_content`, with singular/plural and canonical synonym normalization (`REVERSE_SYNONYM_MAP`).
  - Applies grounded skill emphasis, tone shifts, and closing-line additions while **strictly rejecting** unowned technologies, fabricated years of experience, or false company employment claims in `rejected_unsupported_requests`.

### Agent 3: Interview Preparation & Stateful Mock Interview Sandbox ([`interview_prep_agent.py`](backend/app/services/interview_prep_agent.py) | [`InterviewPrepView.tsx`](frontend/components/m3/InterviewPrepView.tsx))
- **Interview Prep Blueprint Mode:** Generates questions across **5 categories** (`technical`, `resume_based`, `project_based`, `role_specific`, `hr_general`) with difficulty levels, `why_asked`, preparation guidance, key talking points, and common pitfalls, paired with a **4-source revision planner** prioritized by estimated study hours.
- **Stateful Mock Interview Sandbox:** Conducts multi-question interactive mock interviews (`/mock/start` $\rightarrow$ `/mock/evaluate`), evaluating each response with rubric-backed scores (`0–100`), verdicts, strengths, missing key concepts, a model better answer, and a comprehensive end-of-session performance summary.

### Agent 4: Conversational Career Assistant ([`career_assistant.py`](backend/app/services/career_assistant.py) | [`AssistantChatView.tsx`](frontend/components/m3/AssistantChatView.tsx))
- Maintains stateful multi-turn session memory (`_sessions`) tracking `active_job_id`, `last_recommended_job_ids`, `discussed_job_ids`, and cached match/gap evaluations.
- Performs coreference & pronoun resolution (e.g., `"the first one"`, `"it"`, `"this role"`, explicit `job_XXX` IDs) and routes across **10 intents** (`recommend_internships`, `explain_match`, `explain_skill_gaps`, `suggest_employability_improvements`, `customize_application`, `generate_interview_prep`, `answer_job_requirements`, `compare_internships`, `application_decision_support`, `general_career_guidance`), orchestrating M2 retrieval/matching and M3 specialized agents with zero-hallucination job grounding.
- Benchmarked across 3 diverse engineering profiles (18 dialogue turns) in [`tests/evaluate_m3_assistant.py`](tests/evaluate_m3_assistant.py), achieving **99.5% overall score** (`100.0%` Response Relevance, Accuracy, Consistency, Quality of Recommendations, Context Retention, Helpfulness; `96.7%` Personalization).

---

## 4. Milestone 3 API Reference (13 Endpoints — `/api/v1/agents`)

Defined in [`backend/app/api/v1/endpoints/career_agents.py`](backend/app/api/v1/endpoints/career_agents.py) and mounted under `/api/v1` via [`backend/app/api/v1/router.py`](backend/app/api/v1/router.py):

| # | Method | Route | Request / Format | Response Schema | Purpose |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | `POST` | `/api/v1/agents/parse-resume` | `multipart/form-data` (`file`: `.pdf`) | `CandidateProfile` | Immediate PDF-to-`CandidateProfile` parsing via `PdfService` & `ResumeParserService` |
| 2 | `POST` | `/api/v1/agents/skill-gap` | JSON (`SkillGapAnalysisRequest`) | `SkillGapAnalysisResponse` | 5-category skill gap & readiness analysis from `resume_data`, `resume_text`, or `user_id` |
| 3 | `POST` | `/api/v1/agents/skill-gap/from-resume` | `multipart/form-data` (`file`, `job_id`, `use_llm`) | `SkillGapAnalysisResponse` | Direct PDF upload skill gap & readiness analysis against a target job |
| 4 | `POST` | `/api/v1/agents/customize-application` | JSON (`ApplicationCustomizationRequest`) | `ApplicationCustomizationResponse` | Generates ATS tailored resume Markdown + role-specific cover letter (`tone`, `custom_instructions`) |
| 5 | `POST` | `/api/v1/agents/customize-application/from-resume` | `multipart/form-data` (`file`, `job_id`, `tone`, `custom_instructions`, `use_llm`) | `ApplicationCustomizationResponse` | Direct PDF upload resume & cover letter customization |
| 6 | `POST` | `/api/v1/agents/customize-application/refine` | JSON (`RefineApplicationMaterialRequest`) | `RefineApplicationMaterialResponse` | Interactive resume/cover letter refinement (`material_type`/`target_section`) with grounding guardrails |
| 7 | `POST` | `/api/v1/agents/interview-prep` | JSON (`InterviewPrepRequest`) | `InterviewPrepResponse` | Generates 5-category interview prep questions & 4-source revision plan |
| 8 | `POST` | `/api/v1/agents/interview-prep/from-resume` | `multipart/form-data` (`file`, `job_id`, `questions_per_category`, `use_llm`) | `InterviewPrepResponse` | Direct PDF upload interview prep blueprint generation |
| 9 | `POST` | `/api/v1/agents/interview-prep/mock/start` | JSON (`MockInterviewStartRequest`) | `MockInterviewStartResponse` | Initializes a stateful mock interview session and returns the first question |
| 10 | `POST` | `/api/v1/agents/interview-prep/mock/evaluate` | JSON (`MockInterviewAnswerRequest`) | `MockInterviewAnswerResponse` | Evaluates an answer, advances questions, and returns `overall_session_summary` on completion |
| 11 | `POST` | `/api/v1/agents/assistant/chat` | JSON (`CareerAssistantChatRequest`) | `CareerAssistantChatResponse` | Multi-turn conversational career assistant turn with intent routing & agent orchestration |
| 12 | `GET` | `/api/v1/agents/assistant/session/{session_id}` | Path param (`session_id`) | `AssistantSessionHistoryResponse` | Retrieves stored conversation history, `active_job_id`, and `discussed_job_ids` |
| 13 | `DELETE` | `/api/v1/agents/assistant/session/{session_id}` | Path param (`session_id`) | `{"status": "deleted", "session_id": ...}` | Deletes and clears an active conversational assistant session |

> **Milestone 1 & 2 Endpoints:** Also exposed under `/api/v1`: `/resume/analyze`, `/resume/parse`, `/jobs/semantic-search`, `/jobs/match`, `/jobs/match-resume`, `/jobs`, `/profiles/*`, `/auth/*`, `/applications/*`, plus `/health`.

---

## 5. Complete Repository Structure

```
.
├── backend/                                      # FastAPI Modular Monolith Backend
│   └── app/
│       ├── api/v1/
│       │   ├── endpoints/
│       │   │   ├── applications.py               # Kanban application tracking endpoints
│       │   │   ├── auth.py                       # Authentication & user endpoints
│       │   │   ├── career_agents.py              # M3: 13 Career Intelligence Agent endpoints
│       │   │   ├── jobs.py                       # M2: Semantic Search & Job Matching endpoints
│       │   │   ├── profiles.py                   # Candidate profile & resume upload endpoints
│       │   │   └── resume.py                     # M1: Resume analysis & parsing endpoints
│       │   └── router.py                         # Aggregated API v1 router
│       ├── core/                                 # Config, async database, security
│       ├── models/                               # SQLAlchemy ORM & M3 Pydantic v2 schemas (m3_schemas.py)
│       ├── repositories/                         # Clean-architecture data access layer
│       ├── schemas/                              # Job, matching, resume, and M3 schema definitions
│       ├── services/
│       │   ├── career_assistant.py               # M3.4 Conversational Career Assistant
│       │   ├── chunking_service.py               # M2.1 4-facet section-aware job chunker (700 chunks)
│       │   ├── customization_agent.py            # M3.2 ATS Resume & Cover Letter Customizer + Guardrails
│       │   ├── dataset_loader.py                 # Curated 175-job dataset loader singleton
│       │   ├── embedding_service.py              # LocalEmbeddingService (ChromaDB + all-MiniLM-L6-v2)
│       │   ├── interview_prep_agent.py           # M3.3 Interview Prep & Mock Interview Sandbox
│       │   ├── matching_agent.py                 # M2.3 5-facet JobResumeMatchingAgent
│       │   ├── parser_service.py                 # M1 layout-aware structured resume parser
│       │   ├── pdf_service.py                    # PyMuPDF bounding-box coordinate extraction
│       │   ├── retrieval_service.py              # M2.2 Hybrid RAG (Dense + BM25 + RRF k=60 + Cross-Encoder)
│       │   └── skill_gap_agent.py                # M3.1 5-category Skill Gap & Readiness Agent
│       └── main.py                               # FastAPI entrypoint & CORS middleware
├── frontend/                                     # Unified Next.js 15.5.29 + TypeScript Frontend
│   ├── app/
│   │   ├── page.tsx                              # `/` Candidate & Matching Hub (M1 + M2 tabs)
│   │   ├── career-agents/page.tsx                # `/career-agents` Workspace (4 M3 agent tabs)
│   │   └── layout.tsx                            # Global shell & Navbar
│   ├── components/
│   │   ├── layout/Navbar.tsx                     # Top navigation between Hub & Career Agents
│   │   ├── m3/                                   # M3 Workspace UI (SharedContextBar & 4 Agent Views)
│   │   ├── milestone2/                           # SemanticSearchTab & JobMatchesTab
│   │   └── ui/                                   # Shared UI primitives (Badge, Button, Card, Input, Modal)
│   ├── lib/
│   │   ├── api-client.ts                         # M1/M2 API client
│   │   ├── curated-jobs.ts                       # Dataset loader & Candidate profile interface
│   │   ├── m3-api-client.ts                      # M3 typed API client for all 13 /agents/* routes
│   │   └── m3-types.ts                           # TypeScript contracts matching M3 Pydantic schemas
│   └── package.json                              # Next.js 15, React 19, Tailwind CSS
├── data/
│   ├── evaluation/                               # M2 & M3 evaluation fixtures & reports (m3_assistant_eval_report.json)
│   ├── jobs/                                     # 175 curated internship postings (JSON & CSV)
│   └── vectorstore/                              # Persistent ChromaDB HNSW vector index (700 chunks)
├── docs/                                         # Research, architecture specifications, study guides & reports
├── Internship_artifacts/                         # Project governance spreadsheets (Agile, Test Plan, Defect Log)
│   ├── Agile_Template_v0.1.xls                   # Sprint 1–3 product/sprint backlogs, standups & retrospection
│   ├── Defect_Tracker_v0.1_M2_Logged.xlsx        # Sprint 2 & Sprint 3 defect log (DEF-M2-01..DEF-M3-09, all Closed)
│   └── Unit_Test_Plan_v0.1.xlsx                  # Unit & integration test plan (TC-M1-01..TC-M3-07, all Passed)
├── tests/
│   ├── poc/                                      # M1.3 PoC validation scripts
│   ├── test_m2_rag_retrieval.py                  # M2.2 Hybrid RAG test suite
│   ├── test_m2_matching_agent.py                 # M2.3 Matching agent test suite
│   ├── evaluate_m2_pipeline.py                   # M2.4 5-persona evaluation benchmark
│   ├── test_m3_skill_gap_agent.py                # M3.1 Skill Gap tests (3/3 passed)
│   ├── test_m3_customization_agent.py            # M3.2 Customization & guardrail tests (5/5 passed)
│   ├── test_m3_interview_prep_agent.py           # M3.3 Interview Prep & Mock tests (4/4 passed)
│   ├── test_m3_career_assistant.py               # M3.4 Career Assistant tests (4/4 passed)
│   └── evaluate_m3_assistant.py                  # M3.4 7-metric multi-turn evaluation harness (99.5% score)
├── docker-compose.yml                            # Local PostgreSQL 16 + pgvector & backend setup
├── PROJECT_STATUS.md                             # Cross-milestone delivery status tracker
└── requirements.txt                              # Python dependencies specification
```

---

## 6. Local Setup, Run & Verification Commands

### 1. Start the FastAPI Backend
```powershell
# Using project virtual environment from repository root
& "M2\backend\venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir backend --reload --port 8000
```
*(Or if using an activated virtual environment with dependencies installed: `uvicorn app.main:app --app-dir backend --reload --port 8000`)*
- Interactive Swagger Docs: `http://localhost:8000/docs`
- ReDoc API Docs: `http://localhost:8000/redoc`

### 2. Start the Unified Next.js 15 Frontend
```powershell
cd frontend
npm install   # first-time setup
npm run dev
```
- **Candidate & Matching Hub (M1–M2):** `http://localhost:3000/`
- **Career Agents Workspace (M3):** `http://localhost:3000/career-agents`

### 3. Verified Test & Build Commands
```powershell
# Milestone 3 Automated Test Suite — 16/16 passing
pytest tests/test_m3_*.py -v
# On PowerShell / using M2 backend venv explicitly:
& "M2\backend\venv\Scripts\python.exe" -m pytest tests/test_m3_skill_gap_agent.py tests/test_m3_customization_agent.py tests/test_m3_interview_prep_agent.py tests/test_m3_career_assistant.py -v

# Milestone 3 Conversational Assistant 7-Metric Evaluation (99.5% overall)
& "M2\backend\venv\Scripts\python.exe" tests/evaluate_m3_assistant.py

# Frontend Production Build & TypeScript Verification — passing
cd frontend
npm run build
```

---

## 7. Deliverables & Governance Summary (Closed `2026-11-30`)

| Milestone | Scope | Verification Status |
| :--- | :--- | :---: |
| **Milestone 1** | Workflow/RAG/Multi-Agent research, 8-layer architecture, PostgreSQL + `pgvector` schema, PyMuPDF PoC & `/resume/*` parser | **Completed & Verified** |
| **Milestone 2** | 175 curated internships, 700 ChromaDB chunks, Hybrid RAG (`100%` P@5), 5-Facet Matching Agent (`92%` P@5), Hub UI tabs | **Completed & Verified** |
| **Milestone 3** | 4 Career AI Agents, 13 `/api/v1/agents/*` endpoints, `/career-agents` Next.js 15.5.29 SPA, `16/16` unit/endpoint tests, `99.5%` assistant eval, live E2E bug fixes | **Completed & Signed Off (`2026-11-30`)** |

### Governance & Tracking Artifacts ([`Internship_artifacts/`](Internship_artifacts/))
- [`Agile_Template_v0.1.xls`](Internship_artifacts/Agile_Template_v0.1.xls): Sprint 1–3 Product Backlog (`US-M1.1` through `US-M3.5`), Sprint Backlog tasks, daily standups, and Sprint 3 closure retrospection (`2026-11-27` – `2026-11-30`).
- [`Unit_Test_Plan_v0.1.xlsx`](Internship_artifacts/Unit_Test_Plan_v0.1.xlsx): Test cases `TC-M1-01` through `TC-M3-07` covering M1, M2, M3 backend agents, unified UI/PDF sync, and full M3 regression (`16/16` passed + clean frontend build).
- [`Defect_Tracker_v0.1_M2_Logged.xlsx`](Internship_artifacts/Defect_Tracker_v0.1_M2_Logged.xlsx): Sprint 2 & Sprint 3 defect log (`DEF-M2-01`–`DEF-M2-06`, `DEF-M3-01`–`DEF-M3-09`) with root causes, verified fixes, and all items marked **Closed**.
