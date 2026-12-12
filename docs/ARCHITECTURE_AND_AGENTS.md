# InternAI Springboard — System Architecture & Multi-Agent Specification

**System:** InternAI Springboard (Milestones 1–4 Unified Release)  
**Backend:** FastAPI (`>=0.110.0`), Pydantic v2 (`>=2.6.0`), SQLAlchemy 2.0 Async, SQLite / PostgreSQL + `pgvector`, ChromaDB, `sentence-transformers`  
**Frontend:** Next.js (`15.5.29` / `next: ^15.1.0`), React `19`, TypeScript `5.7.2`, Tailwind CSS `3.4.16`

---

## 1. Overall System Architecture

InternAI Springboard is designed as a **local-first, modular-monolith AI platform** combining deterministic algorithmic pipelines, Hybrid RAG retrieval, and optional local Ollama LLM enrichment behind clean REST API contracts.

```mermaid
flowchart TB
    subgraph UI["Frontend / Interface (Next.js 15 App Router, TypeScript, Tailwind CSS)"]
        Hub["/ Candidate & Matching Hub\n(Registration, PDF Upload, Semantic Search, AI Matches)"]
        AgentsUI["/career-agents Multi-Agent Workspace\n(SharedContextBar, Skill Gap, Customizer, Mock Interview, Assistant)"]
        TrackerUI["/applications Application Tracker\n(KPI Strip, Reminders, 10-Stage Table, Materials Drawer)"]
    end

    subgraph API["FastAPI REST API Layer (/api/v1)"]
        R_M1["M1 Routes\n/auth/*, /profiles/*, /resume/*, /applications/*"]
        R_M2["M2 Routes\n/jobs/semantic-search, /jobs/match, /jobs/match-resume"]
        R_M3["M3 Routes (13 Endpoints)\n/agents/parse-resume, /skill-gap*, /customize*, /interview-prep*, /assistant/*"]
        R_M4["M4 Routes (9 Endpoints)\n/tracker/applications*, /tracker/dashboard, /tracker/reminders"]
    end

    subgraph Ingestion["Student Profile & Resume Processing Pipeline"]
        PyMuPDF["PDFExtractionService\n(Coordinate & 2-Column Reading Order)"]
        Parser["ResumeParserService\n(Ollama JSON / Heuristic Regex -> CandidateProfile)"]
        PdfCache["SHA-256 PDF LRU Cache\n(_PARSED_RESUME_CACHE, maxsize=128)"]
    end

    subgraph RAG["Knowledge Base, RAG Architecture & Vector Store"]
        Dataset["DatasetLoaderService\n(175 Curated Internships JSON)"]
        Chunker["ChunkingService\n(700 Section Chunks: 512 tok / 64 overlap)"]
        Chroma[("ChromaDB Cosine HNSW\nBAAI/bge-small-en-v1.5 (384-d)")]
        BM25["Precomputed Okapi BM25\n(Inverted Term Postings)"]
        RRF["Weighted RRF (0.55 Dense / 0.45 Sparse, k=60)\n+ CrossEncoder Reranker + LRU Caches"]
    end

    subgraph Agents["Multi-Agent & Prompt Layer (optimized_prompts.py)"]
        A1["1. JobResumeMatchingAgent\n(40/22/20/10/8 Weights + Concurrent Top-K LLM)"]
        A2["2. SkillGapAgent\n(5-Category Gap Classifier)"]
        A3["3. ResumeCoverLetterCustomizationAgent\n(+ Interactive Grounded Refinement)"]
        A4["4. InterviewPreparationAgent\n(+ Stateful Mock Interview)"]
        A5["5. ConversationalCareerAssistant\n(10 Intents, Session Memory, Coreference)"]
        Ollama["Optional Local LLM\n(Ollama /api/generate)"]
    end

    subgraph Storage["Persistence Layer"]
        PgDB[("PostgreSQL / Async SQLAlchemy\n(Users, Profiles, Resumes, M1 Kanban)")]
        TrackerDB[("SQLite Tracker DB\nbackend/data/application_tracker.db")]
    end

    Hub --> R_M1 & R_M2 & R_M4
    AgentsUI --> R_M3 & R_M4
    TrackerUI --> R_M4

    R_M1 --> PyMuPDF --> Parser --> PgDB
    R_M2 --> PdfCache --> PyMuPDF
    R_M2 --> RRF & A1
    R_M3 --> PyMuPDF & A2 & A3 & A4 & A5
    R_M4 --> TrackerDB

    Dataset --> Chunker --> Chroma & BM25
    Chroma & BM25 --> RRF
    RRF --> A1 & A5
    A1 & A2 & A3 & A4 & A5 -.->|Optional / Fallback Safe| Ollama
```

---

## 2. Architectural Layers Breakdown

### 2.1 Frontend / Interface Layer (`frontend/`)
Built with Next.js (`15.5.29` / `next: ^15.1.0`), React `19`, TypeScript `5.7.2`, Tailwind CSS `3.4.16`, and `lucide-react` icons, navigated via [`Navbar.tsx`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/frontend/components/layout/Navbar.tsx):
- **`/` — Candidate & Matching Hub** ([`page.tsx`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/frontend/app/page.tsx)): Student authentication/registration, drag-and-drop PDF ingestion telemetry, M2 Hybrid RAG Semantic Search (`SemanticSearchTab.tsx`), M2 5-Facet Job Matches (`JobMatchesTab.tsx`), and direct 1-click **"Save to Tracker"** hooks.
- **`/career-agents` — Multi-Agent Workspace** ([`career-agents/page.tsx`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/frontend/app/career-agents/page.tsx)): Dynamic prerequisite alert banner, [`SharedContextBar.tsx`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/frontend/components/m3/SharedContextBar.tsx) (registered user switching, instant PDF parsing via `POST /api/v1/agents/parse-resume`, 175-job browser), always-mounted tab panels (`SkillGapView`, `CustomizerView`, `InterviewPrepView`, `AssistantChatView`) keyed by `candidateKey` and `jobKey`, plus direct **"Save to Tracker"** attachment from Customizer.
- **`/applications` — Application Tracker Workspace** ([`applications/page.tsx`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/frontend/app/applications/page.tsx)): [`TrackerStatsHeader.tsx`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/frontend/components/m4/TrackerStatsHeader.tsx), [`RemindersPanel.tsx`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/frontend/components/m4/RemindersPanel.tsx), [`ApplicationsList.tsx`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/frontend/components/m4/ApplicationsList.tsx), [`AddApplicationModal.tsx`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/frontend/components/m4/AddApplicationModal.tsx), and [`ApplicationDetailModal.tsx`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/frontend/components/m4/ApplicationDetailModal.tsx).

### 2.2 Backend Services (`backend/app/`)
FastAPI modular monolith (`lifespan` pre-initializes `UPLOAD_DIR` and `ApplicationTrackerService`) exposing v1 routers under `/api/v1` plus `GET /health`:
- **M1 Routers**: `auth.py` (`/auth/register`, `/auth/login`, `/auth/me`), `profiles.py` (`/profiles`, `/profiles/me`, `/profiles/resume/upload`, `/profiles/resumes`), `resume.py` (`/resume/analyze`, `/resume/parse`), `applications.py` (`/applications/kanban`, `/applications`, `/applications/{id}`, `/applications/{id}/stage`).
- **M2 Routers**: `jobs.py` (`/jobs`, `/jobs/{id}`, `/jobs/semantic-search`, `/jobs/match`, `/jobs/match-resume`).
- **M3 Routers**: `career_agents.py` (13 endpoints under `/api/v1/agents/*`).
- **M4 Routers**: `application_tracker.py` (9 endpoints under `/api/v1/tracker/*`).

### 2.3 Student Profile Management & Resume Processing Pipeline
1. **Coordinate-Aware PDF Extraction (`PDFExtractionService` in `pdf_service.py`)**: Uses `pymupdf` (`fitz`) `page.get_text("blocks")` to detect 2-column layouts (`column_split_x = page_width * 0.45`) and sort spanning headers, left-column blocks, right-column blocks, and footers in natural reading order. Also classifies canonical resume sections (`SUMMARY`, `EDUCATION`, `EXPERIENCE`, `PROJECTS`, `SKILLS`, `CERTIFICATIONS`, `AWARDS`).
2. **Structured Profile Parsing (`ResumeParserService` in `parser_service.py`)**: Extracts `ParsedResumeOutput` -> `CandidateProfile` using Ollama (`llama3.2`) when online or deterministic regex/heuristic extraction offline.
3. **SHA-256 PDF Caching (`jobs.py`)**: `POST /api/v1/jobs/match-resume` hashes uploaded PDF bytes (`hashlib.sha256(content).hexdigest()`) into `_PARSED_RESUME_CACHE` (`OrderedDict`, `maxsize=128`) so repeated filter/Top-K requests skip duplicate PDF extraction and LLM parsing.

### 2.4 Knowledge Base, Hybrid RAG & Vector Store
- **Knowledge Base (`DatasetLoaderService`)**: Loads `175` curated internship postings from `data/jobs/internships_curated.json`.
- **Chunking (`ChunkingService`)**: Splits each job into `4` section chunks (`overview`, `responsibilities`, `required_skills`, `preferred_skills`) = `700` chunks (`DEFAULT_CHUNK_SIZE = 512`, `DEFAULT_CHUNK_OVERLAP = 64`, word-boundary clamping via `_bound_section_text`).
- **Vector Index & Caching (`LocalEmbeddingService`)**: Uses `BAAI/bge-small-en-v1.5` (`384`-d L2-normalized vectors), ChromaDB cosine HNSW (`hnsw:space = cosine`, `construction_ef = 128`, `search_ef = 64`, `M = 16`), cached Chroma collection handles (`_collection_cache`), and LRU embedding cache (`_embedding_cache`, `maxsize=512`).
- **Hybrid Retrieval & Reranking (`HybridRetrievalService`)**: Precomputes inverted BM25 term postings (`k1=1.5, b=0.75`), merges dense (`top_n=45`) + sparse (`top_n=45`) ranks via weighted Reciprocal Rank Fusion (`0.55` dense, `0.45` sparse, `k=60`), reranks a focused candidate pool (`<= 12` for `top_k <= 10`) using `cross-encoder/ms-marco-MiniLM-L-6-v2` with sigmoid calibration, suppresses out-of-domain hits (`ce_prob < 0.05` unblended near `0.0`; in-domain `0.85 * ce_prob + 0.15 * norm_rrf`), and caches responses in `_result_cache` (`maxsize=256`).

### 2.5 AI Agents & LLM Integration (`optimized_prompts.py`)
All 6 AI workflows share centralized, low-token prompt builders in [`optimized_prompts.py`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/backend/app/services/optimized_prompts.py) (`42–53` estimated tokens per prompt), deterministic offline logic (`use_llm=False` / `use_llm_reasoning=False`), and strict zero-hallucination verification.

### 2.6 Application Tracking System (`ApplicationTrackerService`)
Persistent SQLite database at `backend/data/application_tracker.db` (configurable via `APPLICATION_TRACKER_DB_PATH` for isolated tests) indexed on `status`, `deadline_date`, and `updated_at`. Supports all `10` lifecycle stages (`Saved`, `Planning to apply`, `Applied`, `Application under review`, `Shortlisted`, `Interview scheduled`, `Interview completed`, `Offer received`, `Rejected`, `Withdrawn`), JSON `stage_history` audit logs, attached M3 markdown materials, KPI dashboard aggregation, and 4 reminder categories with urgency thresholds (`overdue`, `urgent`, `upcoming`, `normal`).

---

## 3. End-to-End Component Data Flow (M1 → M2 → M3 → M4.1)

```mermaid
sequenceDiagram
    actor Student
    participant UI as Next.js Frontend
    participant M1 as PDF & Parser (M1/parse-resume)
    participant M2 as RAG & Matching Agent (M2)
    participant M3 as Skill Gap / Customizer / Prep / Chat (M3)
    participant M4 as Application Tracker (M4.1 SQLite)

    Student->>UI: Upload Resume PDF + Profile Setup
    UI->>M1: POST /api/v1/agents/parse-resume
    M1-->>UI: Structured CandidateProfile JSON
    Student->>UI: Search & Match Internships
    UI->>M2: POST /api/v1/jobs/semantic-search & /match(-resume)
    M2-->>UI: Ranked JobMatchResult[] + 5-Facet Breakdown + Concurrent LLM Reasoning
    Student->>UI: Analyze Gaps, Tailor Materials & Practice Mock Interview
    UI->>M3: POST /agents/skill-gap, /customize-application, /refine, /interview-prep, /assistant/chat
    M3-->>UI: Readiness Report, Grounded Markdown Resume/CL, Questions & Feedback
    Student->>UI: Save Role & Attach Tailored Package
    UI->>M4: POST /api/v1/tracker/applications + POST /materials + PATCH /status
    M4-->>UI: Persisted Record + Updated Dashboard KPIs & Reminders
```

---

## 4. Detailed Agent Specifications

### Agent 1: Job-Resume Matching Agent (`JobResumeMatchingAgent`)
- **Service**: [`backend/app/services/matching_agent.py`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/backend/app/services/matching_agent.py)
- **API Endpoints**:
  - `POST /api/v1/jobs/match` (`MatchRequest` → `MatchResponse`)
  - `POST /api/v1/jobs/match-resume` (`multipart/form-data`: PDF `file`, `top_k`, `domain`, `is_remote`, `use_llm_reasoning` → `MatchResponse`)
- **Input / Output Schemas (`backend/app/schemas/matching.py`)**:
  - **Input**: `MatchRequest(candidate_profile: CandidateProfile, top_k=10, domain, is_remote, use_llm_reasoning=False)`
  - **Output**: `MatchResponse(candidate_name, candidate_skills, total_evaluated_jobs, results: List[JobMatchResult])`, where each `JobMatchResult` returns `job`, `overall_match_score`, `score_breakdown`, `matched_skills`, `missing_required_skills`, `missing_preferred_skills`, `reasoning`, and `recommendation_tier` (`Strong Match >= 80`, `Good Match >= 65`, `Partial Match >= 50`, `Stretch Role < 50`).
- **Internal Pipeline & Weights**:
  1. Batch-precomputes and L2-normalizes all 175 job embeddings once per singleton (`_ensure_all_job_embeddings`).
  2. Extracts candidate skills from `skills`, `projects`, and `work_experiences` (`_extract_all_candidate_skills`) with bidirectional canonical alias normalization (`SYNONYM_MAP` / `ALIAS_TO_SYNONYMS`).
  3. Pulls RRF candidate pool via `HybridRetrievalService.search(..., use_reranker=False)` (avoiding redundant CrossEncoder cost).
  4. Computes 5 calibrated facet scores using `FACET_WEIGHTS`:
     - **Required Skills (`40%`)**
     - **Semantic Relevance (`22%`)** — vectorized `np.dot` between L2-normalized candidate and job vectors
     - **Projects & Experience (`20%`)** — `_compute_project_score` scanning both `projects` and `work_experiences` plus domain keyword alignment
     - **Education & Qualifications (`10%`)** — `_compute_education_score` checking CS/STEM major, degree level vs `education_requirements`, GPA tiers, and certifications
     - **Preferred Skills (`8%`)**
  5. Generates fast deterministic explanations (`build_concise_match_reasoning`) during pool scoring; **after** slicing `[:top_k]`, optionally enriches only the Top-K results concurrently via `ThreadPoolExecutor(max_workers=min(5, len(uncached)))` (`_enrich_top_k_llm_reasoning`) backed by `_llm_reasoning_cache` (`OrderedDict`, `maxsize=256`, keyed by `(resume_hash, job_id, score)`) with automatic deterministic fallback.

---

### Agent 2: Skill Gap Analysis Agent (`SkillGapAgent`)
- **Service**: [`backend/app/services/skill_gap_agent.py`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/backend/app/services/skill_gap_agent.py)
- **API Endpoints**:
  - `POST /api/v1/agents/skill-gap` (`SkillGapAnalysisRequest` → `SkillGapAnalysisResponse`)
  - `POST /api/v1/agents/skill-gap/from-resume` (`multipart/form-data`: `file`, `job_id`, `use_llm` → `SkillGapAnalysisResponse`)
- **Input / Output Schemas (`backend/app/models/m3_schemas.py`)**:
  - **Input**: `SkillGapAnalysisRequest(job_id, user_id?, resume_data?, resume_text?, use_llm=False)`
  - **Output**: `SkillGapAnalysisResponse(job_id, job_title, company, candidate_name, overall_readiness_score, readiness_level, dimension_comparison: DimensionComparison, gaps_by_category, all_gaps: List[SkillGapItem], strengths_summary, personalized_action_plan)`
- **Internal Pipeline & Classification**:
  - Classifies gaps across 5 `GapCategory` buckets (`critical_missing_skills`, `partially_demonstrated_skills`, `preferred_skills`, `experience_gaps`, `qualification_gaps`) with `Severity` (`High`, `Medium`, `Low`).
  - Uses `ALIAS_TO_SYNONYMS` and `ECOSYSTEM_MAP` to distinguish completely missing skills from partially demonstrated or ecosystem-adjacent skills (e.g., Docker experience adjacent to Kubernetes).
  - Links recommendations directly to the candidate's existing stack without fabricating missing competencies.

---

### Agent 3: Resume & Cover Letter Customization Agent (`ResumeCoverLetterCustomizationAgent`)
- **Service**: [`backend/app/services/customization_agent.py`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/backend/app/services/customization_agent.py)
- **API Endpoints**:
  - `POST /api/v1/agents/customize-application` (`ApplicationCustomizationRequest` → `ApplicationCustomizationResponse`)
  - `POST /api/v1/agents/customize-application/from-resume` (`multipart/form-data`: `file`, `job_id`, `tone`, `custom_instructions`, `use_llm` → `ApplicationCustomizationResponse`)
  - `POST /api/v1/agents/customize-application/refine` (`RefineApplicationMaterialRequest` → `RefineApplicationMaterialResponse`)
- **Input / Output Schemas**:
  - **Customization Output**: `tailored_resume: TailoredResumeOutput` (summary, `highlighted_skills`, `prioritized_sections`, `highlighted_projects`, `bullet_improvements` led by `ACTION_VERB_POOL`, `incorporated_jd_keywords`, `tailored_resume_markdown`, `grounding_audit`) and `cover_letter: CoverLetterOutput` (`subject_line`, `salutation`, `opening_paragraph`, `body_paragraphs`, `closing_paragraph`, `sign_off`, `full_cover_letter`, `tone`).
  - **Refinement Output**: `RefineApplicationMaterialResponse(material_type, refined_content, updated_content, applied_changes, rejected_unsupported_requests, grounding_preserved, suggestions)`.
- **Zero-Hallucination Guardrails**:
  - Only candidate-owned competencies extracted from `skills`, `projects`, `work_experiences`, `certifications`, and `current_content` are permitted in `highlighted_skills` or refined edits (`audit_status = "PASSED_ZERO_HALLUCINATION"`).
  - Unowned technologies, fabricated years of experience, or invented employers requested in interactive feedback are blocked cleanly into `rejected_unsupported_requests` while formatting/closing-line refinements are supported safely.

---

### Agent 4: Interview Preparation Agent (`InterviewPreparationAgent`)
- **Service**: [`backend/app/services/interview_prep_agent.py`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/backend/app/services/interview_prep_agent.py)
- **API Endpoints**:
  - `POST /api/v1/agents/interview-prep` (`InterviewPrepRequest` → `InterviewPrepResponse`)
  - `POST /api/v1/agents/interview-prep/from-resume` (`multipart/form-data`: `file`, `job_id`, `questions_per_category`, `use_llm` → `InterviewPrepResponse`)
  - `POST /api/v1/agents/interview-prep/mock/start` (`MockInterviewStartRequest` → `MockInterviewStartResponse`)
  - `POST /api/v1/agents/interview-prep/mock/evaluate` (`MockInterviewAnswerRequest` → `MockInterviewAnswerResponse`)
- **Internal Pipeline**:
  - **Prep Plan**: Generates role- and resume-anchored questions across `5` `InterviewQuestionCategory` groups (`technical`, `resume_based`, `project_based`, `role_specific`, `hr_general`) with concise `why_asked`, `preparation_guidance`, `key_talking_points`, and `common_pitfalls`, plus a `4`-source `revision_topics` study plan (`Skill Gap`, `Job Requirement`, `Expected Technical Knowledge`, `Candidate Project & Experience`).
  - **Stateful Mock Interview**: Stores session state in `self._sessions[session_id]`, steps through questions sequentially, and evaluates answers using word-count, STAR structure indicators, topic coverage, and missing concept detection (`Needs Improvement`, `Good`, `Strong`), generating `overall_session_summary` upon final answer.

---

### Agent 5: Conversational Career Assistant (`ConversationalCareerAssistant`)
- **Service**: [`backend/app/services/career_assistant.py`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/backend/app/services/career_assistant.py)
- **API Endpoints**:
  - `POST /api/v1/agents/assistant/chat` (`CareerAssistantChatRequest` → `CareerAssistantChatResponse`)
  - `GET /api/v1/agents/assistant/session/{session_id}` (`AssistantSessionHistoryResponse`)
  - `DELETE /api/v1/agents/assistant/session/{session_id}` (`{"status": "deleted", "session_id": ...}`)
- **Internal Pipeline & State**:
  - Maintains `self._sessions[session_id]` containing `candidate_profile`, `history`, `active_job_id`, `last_recommended_job_ids`, `discussed_job_ids`, `match_cache`, and `gap_cache`.
  - Routes across `10` `AssistantIntent` values (`recommend_internships`, `explain_match`, `explain_skill_gaps`, `suggest_employability_improvements`, `customize_application`, `generate_interview_prep`, `answer_job_requirements`, `compare_internships`, `application_decision_support`, `general_career_guidance`).
  - Resolves explicit IDs (`job_001`) and conversational coreference (`"the first one"`, `"second role"`, `"it"`, `"this role"`) while keeping `_get_or_compute_match` aligned to `JobResumeMatchingAgent.FACET_WEIGHTS` and verifying every job reference against the 175-posting corpus.
