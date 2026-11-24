# AI-Powered Internship Application and Career Assistance Platform

**Milestones 1 & 2 — Foundation, Hybrid RAG Retrieval & Job-Resume Matching Agent (Completed & Verified)**

A local-first, zero-cost AI platform designed to empower students through automated internship discovery, ATS-resilient resume tailoring, skill gap diagnostics, and interactive mock interview preparation.

---

## 1. Platform Overview & Tech Stack

The platform is designed as a privacy-preserving, zero-cost local modular monolith bridging candidate-side understanding with intelligent career opportunity matching.

### Core Capabilities Across Milestones
- **Milestone 1 (Candidate Understanding):** PyMuPDF layout-aware coordinate extraction, zero-hallucination Pydantic v2 profile parsing, multi-column reading order reconstruction, and compiled LangGraph multi-agent orchestration.
- **Milestone 2 (Hybrid RAG & Matching Agent):** Curated 175-posting internship repository, section-aware structural chunking (700 chunks), dual-channel Hybrid RAG retrieval (Dense Vector + Sparse BM25 via Reciprocal Rank Fusion $k=60$), Cross-Encoder re-ranking, 5-facet objective matching agent, and full Next.js 15 UI integration.

### Technology Stack
| Layer | Technologies & Models | Purpose |
| :--- | :--- | :--- |
| **Frontend** | Next.js 15 (App Router), React 19, TypeScript, TailwindCSS, Lucide Icons | Responsive SPA with M1 Resume Ingestion and M2 Semantic Search & AI Job Matches tabs |
| **Backend API** | FastAPI, Pydantic v2, Uvicorn, Python 3.11+ | Modular monolith REST API exposing ingestion, search, and matching endpoints |
| **PDF Extraction** | PyMuPDF (`fitz`), PDFMiner.six | Coordinate-aware topological sorting and text extraction on multi-column resumes |
| **Dense Vector Search** | `sentence-transformers/all-MiniLM-L6-v2` (384-dim, normalized) | Local CPU embedding generation for queries and job chunks |
| **Vector Database** | ChromaDB (`chromadb.PersistentClient`) | Persistent vector storage at `data/vectorstore` using HNSW cosine space (`hnsw:space: "cosine"`) |
| **Sparse Lexical Search** | In-Memory Okapi BM25 ($k_1=1.5, b=0.75$) with symbol tokenizer | Exact technical keyword retrieval preserving programming symbols (`C++`, `Next.js`, `.js`) |
| **Rank Fusion** | Reciprocal Rank Fusion (RRF, $k=60$) | Disparate score list merging without empirical scale calibration |
| **Cross-Encoder Re-Ranking**| `cross-encoder/ms-marco-MiniLM-L-6-v2` | Deep cross-attention relevance scoring across top candidate pairs |
| **Multi-Agent Engine** | LangGraph, LangChain Core, Local Ollama integration | Stateful workflow graphs, grounded reasoning generation, and project citations |
| **Data Storage** | PostgreSQL 16 + `pgvector` (production design), JSON/CSV local stores | Relational entities, HNSW vector indexes, and curated internship dataset |

---

## 2. Milestone 1 — Foundation & Candidate Understanding

Milestone 1 establishes the research foundations, complete system architecture, data models, and empirical proof-of-concept (PoC) validation for the platform:

- **M1.1 Research & Technical Understanding:** Comprehensive analysis of the 8-stage internship application lifecycle, ATS friction points (addressing Harvard Business School's finding that 88% of surveyed employers acknowledge automated screening filters out qualified high-skills candidates), RAG retrieval patterns, multi-agent coordination topologies, and a zero-cost local technology stack evaluation across 11 technical domains.
- **M1.2 System Architecture Design:** Production specifications for an 8-layer local topology, granular input/output contracts for 6 specialized AI agents, unified PostgreSQL 16 + `pgvector` relational and vector schema with HNSW cosine indexes, and an end-to-end data flow from PDF upload to dense semantic embedding.
- **M1.3 Proof of Concept (PoC) Implementation:** Four deterministic validation scripts verifying PyMuPDF layout-aware coordinate extraction, Pydantic v2 candidate profile parsing, two-stage hybrid retrieval (BM25 + dense embeddings via RRF $k=60$), and compiled LangGraph multi-agent state graph transitions.

---

## 3. Milestone 2 — Hybrid RAG & Job-Resume Matching Agent

Milestone 2 transitions the platform from static resume parsing into an active, bi-directional career discovery and matching ecosystem:

### M2.1 Curated Dataset & Section-Aware Chunking
- **Curated Internship Dataset:** 175 realistic, highly diverse tech internship postings across 7 engineering domains (*AI / Machine Learning & GenAI*, *Backend & Distributed Systems*, *Full-Stack Web & Applications*, *Cloud, DevOps, Platform & SRE*, *Data Engineering & Analytics*, *Mobile & Systems Software*, *Cybersecurity, Tooling & Quality Engineering*). Exported and maintained with full parity in [`data/jobs/internships_curated.json`](data/jobs/internships_curated.json) and [`data/jobs/internships_curated.csv`](data/jobs/internships_curated.csv).
- **Standard Job-Posting Schema:** Pydantic v2 `StandardJobPosting` model enforcing clean type validation, salary normalization, and bullet-point formatting.
- **Section-Aware Structural Chunking:** Instead of naive fixed-window token slicing, `ChunkingService` decomposes each job into 4 coherent semantic chunks preserving domain context and metadata:
  1. `#overview`: Title, company, domain, location, work mode, compensation, and overview summary.
  2. `#responsibilities`: Bulleted operational duties and architectural responsibilities.
  3. `#required_skills`: Mandatory technical competencies, minimum qualifications, and experience level.
  4. `#preferred_skills`: Preferred tools, bonus frameworks, and education prerequisites.
  $$\text{Total Chunks} = 175 \text{ postings} \times 4 \text{ chunks/posting} = 700 \text{ structured chunks in ChromaDB}$$

### M2.2 Hybrid RAG Retrieval Engine
The dual-channel retrieval engine ([`retrieval_service.py`](backend/app/services/retrieval_service.py)) combines semantic intuition with exact lexical precision:
1. **Dense Vector Search:** Encodes natural-language queries into 384-dimensional normalized vectors via `sentence-transformers/all-MiniLM-L6-v2` and queries ChromaDB with HNSW cosine distance to retrieve top 60 candidates.
2. **Sparse Lexical Search:** Tokenizes queries with symbol-preserving regex (`r"[^\w\+\#\.]+"`) and scores the 700-chunk corpus via Okapi BM25 ($k_1=1.5, b=0.75$) to retrieve top 60 candidates.
3. **Reciprocal Rank Fusion (RRF):** Merges both ranked lists using constant $k=60$ without requiring manual score weighting:
   $$\text{RRF Score}(d) = \sum_{m \in \{\text{Dense}, \text{Sparse}\}} \frac{1}{60 + \text{rank}_m(d)}$$
4. **Metadata Filtering & Chunk Aggregation:** Filters by `domain` and `is_remote`, aggregates chunk scores to parent job IDs, and selects the top 25 candidate jobs.
5. **Cross-Encoder Re-Ranking:** Evaluates full cross-attention for `[Query, Job Text]` pairs using `cross-encoder/ms-marco-MiniLM-L-6-v2` with Sigmoid normalization to produce final relevance ranks and top-3 evidence snippets.

### M2.3 Job-Resume Matching Agent
The multi-dimensional matching agent ([`matching_agent.py`](backend/app/services/matching_agent.py)) scores a student's parsed `CandidateProfile` against retrieved opportunities using a calibrated 5-facet formula:
$$\text{Overall Score} = 0.35 \times S_{\text{req}} + 0.25 \times S_{\text{sem}} + 0.20 \times S_{\text{proj}} + 0.10 \times S_{\text{pref}} + 0.10 \times S_{\text{edu}}$$

- **Required Skills ($S_{\text{req}}$ — 35%):** Exact match percentage of mandatory skills with synonym mapping expansion (`SYNONYM_MAP` for `k8s` $\rightarrow$ `kubernetes`, `py` $\rightarrow$ `python`, etc.).
- **Semantic Relevance ($S_{\text{sem}}$ — 25%):** Calibrated cosine similarity between the candidate profile embedding and structured job posting embedding, scaled cleanly to $0 - 100\%$.
- **Projects & Experience ($S_{\text{proj}}$ — 20%):** Practical project overlap verifying that candidate project technologies match job requirements.
- **Preferred Skills ($S_{\text{pref}}$ — 10%):** Match ratio against bonus qualifications.
- **Education & GPA ($S_{\text{edu}}$ — 10%):** Degree relevance, graduation year, and GPA tier scoring.
- **Recommendation Tiers:** Categorized into `Strong Match` ($\ge 80\%$), `Good Match` ($65\% - 79.9\%$), `Partial Match` ($50\% - 64.9\%$), and `Stretch Role` ($< 50\%$).
- **Grounded Reasoning:** Synthesizes non-hallucinated explanations citing verified candidate projects directly from the resume (e.g., *"Practical project evidence demonstrated in 'Distributed Search Engine' (C++, Kafka, Docker)"*) and highlights missing required skills for targeted upskilling.

### M2.4 Evaluation, Benchmark Results & Frontend Integration
- **Benchmark Evaluation:** Executed an automated evaluation harness across 5 distinct student personas ([`tests/evaluate_m2_pipeline.py`](tests/evaluate_m2_pipeline.py)), achieving:
  - **Mean RAG Retrieval Precision@5:** `100.0%`
  - **Mean Matching Agent Precision@5:** `92.0%`
  - **Skill Matching Accuracy:** `100.0%` (0% hallucination)
  - **Score Determinism & Monotonicity:** `100.0%`
  - **Grounded Reasoning Compliance:** `100.0%`
- **Next.js 15 Frontend Integration:** Seamlessly integrated two responsive tabs into `M1/frontend`:
  - `Semantic Search`: Interactive search bar with suggested prompts, domain filters, remote toggles, relevance badges, and snippet preview drawers.
  - `AI Job Matches`: One-click reuse of the uploaded resume from M1 Ingestion (or new PDF drag-and-drop), ranked match cards, 5-facet animated progress bars, matched vs. missing skill pills, and grounded project citation callouts.

---

## 4. End-to-End System Architecture

```
+----------------------------------------------------------------------------------------------------+
|                                    NEXT.JS 15 FRONTEND (M1/frontend)                               |
|                                                                                                    |
|  [M1: Sign In]  [M1: Registered]  [M1: Resume Ingestion]  [M1: Skills]  [M2: Search]  [M2: Matches] |
+--------------------------------------------+-----------------------------------+-------------------+
                                             |                                   |
                Ingests PDF Resume           | (Reuses Ingested PDF / Form Data) | Natural Query /
                via FormData                 |                                   | Filter JSON
                                             v                                   v
+----------------------------------------------------------------------------------------------------+
|                                     FASTAPI BACKEND (backend/app)                                  |
|                                                                                                    |
|  [POST /api/v1/resume/analyze]       [POST /api/v1/jobs/match-resume]    [POST /api/v1/jobs/       |
|                 |                                   |                     semantic-search]         |
|                 v                                   v                                  |           |
|      +---------------------+             +---------------------+                       |           |
|      | ResumeParserService |             | JobResumeMatching-  |                       |           |
|      | (PyMuPDF Layout-    |             | Agent               |                       |           |
|      |  Aware Extraction)  |             +----------+----------+                       |           |
|      +----------+----------+                        |                                  |           |
|                 | CandidateProfile                  | Search Query & Filters           |           |
|                 +---------------------------------> |                                  |           |
|                                                     v                                  v           |
|                                          +--------------------------------------------------+      |
|                                          |       HybridRetrievalService (retrieval_service) |      |
|                                          +-------------------------+------------------------+      |
+--------------------------------------------------------------------|-------------------------------+
                                                                     |
                                      +------------------------------+------------------------------+
                                      |                                                             |
                                      v                                                             v
                   +------------------------------------+                        +------------------------------------+
                   |        DENSE VECTOR RETRIEVAL      |                        |       SPARSE BM25 RETRIEVAL        |
                   |                                    |                        |                                    |
                   |  - LocalEmbeddingService           |                        |  - BM25Retriever                   |
                   |  - Model: all-MiniLM-L6-v2 (384d)  |                        |  - Tokenizer with symbol support   |
                   |  - Vector Store: ChromaDB HNSW     |                        |  - Term Frequencies + IDF Weights  |
                   |  - Storage: data/vectorstore       |                        |  - Corpus: 700 Chunk Texts         |
                   |  - Top 60 Ranked Chunks            |                        |  - Top 60 Ranked Chunks            |
                   +------------------+-----------------+                        +------------------+-----------------+
                                      |                                                             |
                                      +------------------------------+------------------------------+
                                                                     |
                                                                     v
                                                   +------------------------------------+
                                                   |     RECIPROCAL RANK FUSION (RRF)   |
                                                   |     Score = Sum( 1 / (60 + rank) ) |
                                                   +-----------------+------------------+
                                                                     |
                                                                     v
                                                   +------------------------------------+
                                                   |   METADATA FILTER & CHUNK MERGE    |
                                                   |   - Domain & Remote Filtering      |
                                                   |   - Aggregates Chunks to Job ID    |
                                                   |   - Selects Top 25 Candidate Jobs  |
                                                   +-----------------+------------------+
                                                                     |
                                                                     v
                                                   +------------------------------------+
                                                   |     CROSS-ENCODER RE-RANKER        |
                                                   |  - ms-marco-MiniLM-L-6-v2          |
                                                   |  - Full Cross-Attention Pairs      |
                                                   |  - Sigmoid Score Normalization     |
                                                   +-----------------+------------------+
                                                                     |
                                  +----------------------------------+----------------------------------+
                                  | (For Semantic Search)                                               | (For Resume Match)
                                  v                                                                     v
                   +-----------------------------+                                       +-----------------------------+
                   |  SemanticSearchResultItem   |                                       |   5-Facet Matching Agent    |
                   |  - Normalized Score [0..1]  |                                       |   - 35% Required Skills     |
                   |  - Top-3 Matched Snippets   |                                       |   - 25% Semantic Relevance  |
                   |  - Full Job Specifications  |                                       |   - 20% Projects / Exper.   |
                   +-----------------------------+                                       |   - 10% Preferred Skills    |
                                                                                         |   - 10% Education / GPA     |
                                                                                         +--------------+--------------+
                                                                                                        |
                                                                                                        v
                                                                                         +-----------------------------+
                                                                                         |   Grounded Reasoning &      |
                                                                                         |   Recommendation Tier       |
                                                                                         |   - Strong / Good / Partial |
                                                                                         |   - Cites Verified Projects |
                                                                                         +-----------------------------+
```

---

## 5. Complete Repository Structure

```
.
├── backend/                                  # FastAPI Modular Monolith Backend
│   └── app/
│       ├── api/v1/
│       │   ├── endpoints/
│       │   │   ├── jobs.py                   # Semantic Search & Job Matching endpoints
│       │   │   └── resume.py                 # M1 Resume upload & parsing endpoint
│       │   └── router.py                     # API router aggregation
│       ├── core/
│       │   └── config.py                     # Application settings & environment variables
│       ├── schemas/
│       │   ├── job.py                        # Pydantic v2 StandardJobPosting & Search models
│       │   ├── matching.py                   # MatchRequest, ScoreBreakdown, JobMatchResult
│       │   └── resume.py                     # CandidateProfile, Education, Project schemas
│       ├── services/
│       │   ├── chunking_service.py           # 4-facet section-aware job chunker
│       │   ├── dataset_loader.py             # Curated dataset ingestion & filtering singleton
│       │   ├── embedding_service.py          # LocalEmbeddingService (ChromaDB + all-MiniLM-L6-v2)
│       │   ├── matching_agent.py             # 5-facet JobResumeMatchingAgent with project grounding
│       │   ├── parser_service.py             # M1 resume parser service
│       │   ├── pdf_service.py                # PyMuPDF coordinate-aware text extraction
│       │   └── retrieval_service.py          # Hybrid RAG engine (Dense + BM25 + RRF + CrossEncoder)
│       └── main.py                           # FastAPI application entrypoint & middleware
├── data/
│   ├── evaluation/                           # M2.4 Evaluation Fixtures & Results
│   │   ├── sample_student_profiles.json      # 5 diverse student profile ground-truth fixtures
│   │   └── m2_eval_results.json              # Automated evaluation benchmark output
│   ├── jobs/                                 # Curated Internship Knowledge Base
│   │   ├── internships_curated.json          # 175 validated job postings (JSON format)
│   │   └── internships_curated.csv           # 175 validated job postings (CSV format)
│   └── vectorstore/                          # ChromaDB Persistent Vector Index (700 chunks)
├── docs/
│   ├── research/                             # M1.1 Research Deliverables
│   │   ├── internship-workflow.md            # 8-stage application lifecycle & ATS analysis
│   │   ├── rag-architecture.md               # Chunking, MTEB benchmarks, hybrid search & RAG Triad
│   │   ├── multi-agent-patterns.md           # Hub-and-spoke supervisor & 6 agent specifications
│   │   ├── technology-evaluation.md          # Zero-cost local-first stack evaluation (11 domains)
│   │   └── M1.1-summary.md                   # Synthesis of research findings & risk mitigations
│   ├── architecture/                         # M1.2 & M1.3 Architecture Deliverables
│   │   ├── system-architecture.md            # 8-layer local system topology & Docker model
│   │   ├── agent-specifications.md           # Pydantic contracts, tools, & state graph flows
│   │   ├── data-schema.md                    # PostgreSQL 16 + pgvector DDL, ER diagram, indexes
│   │   ├── data-flow.md                      # Step-by-step PDF ingestion & embedding pipeline
│   │   ├── M1.2-summary.md                   # System architecture executive synthesis
│   │   └── M1.3-poc-results.md               # Empirical PoC execution metrics & validation report
│   ├── M2_STUDY_GUIDE.md                     # Comprehensive Milestone 2 study guide & walkthrough
│   └── M2_EVALUATION_REPORT.md               # Milestone 2 systematic benchmark & evaluation report
├── Internship_artifacts/                     # Project Management & Quality Tracking
│   ├── Agile_Template_v0.1.xls               # Sprint tracking, product backlog, standups, retrospection
│   ├── Defect_Tracker Template_v0.1.xlsx     # Defect log template with DEF-M2-01 to DEF-M2-06
│   ├── Defect_Tracker_v0.1_M2_Logged.xlsx    # Fully logged M2 defects with root causes and resolutions
│   └── Unit_Test_Plan_v0.1.xlsx              # Unit test plan with M1 & M2 test cases (TC-M1-01 to TC-M2-23)
├── M1/
│   └── frontend/                             # Next.js 15 Single-Page Web Application
│       ├── components/
│       │   ├── layout/                       # Navbar, Header, Footer components
│       │   └── milestone2/                   # Milestone 2 Feature Tabs
│       │       ├── SemanticSearchTab.tsx     # Natural-language hybrid search interface
│       │       └── JobMatchesTab.tsx         # AI Job Matching interface with 5-facet score breakdown
│       ├── lib/
│       │   ├── api-client.ts                 # Backend API client with graceful offline fallbacks
│       │   └── types.ts                      # TypeScript interfaces matching backend Pydantic models
│       ├── app/page.tsx                      # Main single-page application router & state sync
│       └── package.json                      # Next.js 15 & Tailwind dependencies
├── tests/
│   ├── poc/                                  # M1.3 Proof of Concept Validation Scripts
│   │   ├── sample_multicolumn_resume.pdf     # Realistic two-column synthetic student CV
│   │   ├── test_pdf_extraction.py            # PoC 1: PyMuPDF bounding-box column sorting
│   │   ├── test_profile_parsing.py           # PoC 2: Structured Pydantic v2 candidate models
│   │   ├── test_hybrid_matching.py           # PoC 3: Dense vector + BM25 + RRF (k=60) retrieval
│   │   └── test_agent_graph.py               # PoC 4: Compiled LangGraph StateGraph pipeline
│   ├── test_m2_rag_retrieval.py              # M2.2 Hybrid RAG retrieval validation suite
│   ├── test_m2_matching_agent.py             # M2.3 Matching agent ranking & calibration test suite
│   └── evaluate_m2_pipeline.py               # M2.4 Automated 5-persona benchmark & evaluation harness
├── docker-compose.yml                        # Local multi-container development configuration
├── requirements.txt                          # Python dependencies specification
└── PROJECT_STATUS.md                         # Milestone tracking and delivery roadmap
```

---

## 6. Deliverables & Validation Index

### M1 Deliverables (Foundation & Candidate Understanding)
| Deliverable | Description | Validation / Status |
| :--- | :--- | :---: |
| [internship-workflow.md](docs/research/internship-workflow.md) | 8-stage lifecycle analysis, ATS exclusion analysis, KPI targets. | **Completed** |
| [rag-architecture.md](docs/research/rag-architecture.md) | Section-aware chunking, verified MTEB benchmarks, hybrid search. | **Completed** |
| [multi-agent-patterns.md](docs/research/multi-agent-patterns.md) | Hub-and-spoke supervisor, 6 agent role specifications, HITL breakpoints. | **Completed** |
| [technology-evaluation.md](docs/research/technology-evaluation.md) | Evaluation across 11 technical domains justifying zero-cost stack. | **Completed** |
| [system-architecture.md](docs/architecture/system-architecture.md) | 8-layer local topology, single `docker-compose.yml` model. | **Completed** |
| [agent-specifications.md](docs/architecture/agent-specifications.md) | Strict Pydantic input/output contracts, tools, and workflows. | **Completed** |
| [data-schema.md](docs/architecture/data-schema.md) | Unified PostgreSQL 16 DDL with `pgvector`, HNSW cosine indexes. | **Completed** |
| [test_pdf_extraction.py](tests/poc/test_pdf_extraction.py) | PyMuPDF topological coordinate sorting preventing text scrambling. | **PASSED** (Exit Code 0) |
| [test_profile_parsing.py](tests/poc/test_profile_parsing.py) | Pydantic v2 candidate profile schemas and field validations. | **PASSED** (Exit Code 0) |
| [test_hybrid_matching.py](tests/poc/test_hybrid_matching.py) | BM25 + dense vector (`bge-small-en-v1.5`) + RRF ($k=60$). | **PASSED** (Exit Code 0) |
| [test_agent_graph.py](tests/poc/test_agent_graph.py) | Compiled LangGraph StateGraph sequential pipeline execution. | **PASSED** (Exit Code 0) |

### M2 Deliverables (Hybrid RAG Retrieval & Job-Resume Matching)
| Deliverable | Description | Validation / Status |
| :--- | :--- | :---: |
| [internships_curated.json](data/jobs/internships_curated.json) | 175 validated tech internship postings across 7 engineering domains. | **Completed (175 Jobs)** |
| [chunking_service.py](backend/app/services/chunking_service.py) | 4-facet structural chunker producing 700 semantic chunks with metadata. | **Completed (700 Chunks)** |
| [retrieval_service.py](backend/app/services/retrieval_service.py) | Hybrid RAG engine (Dense + BM25 + RRF $k=60$ + Cross-Encoder re-ranking). | **Completed (Verified)** |
| [matching_agent.py](backend/app/services/matching_agent.py) | 5-facet matching agent (35/25/20/10/10) with verified project citations. | **Completed (Verified)** |
| [test_m2_rag_retrieval.py](tests/test_m2_rag_retrieval.py) | Full verification suite for dataset chunking, indexing, and hybrid queries. | **PASSED (100% Assertions)** |
| [test_m2_matching_agent.py](tests/test_m2_matching_agent.py) | Test suite for score calibration, strict descending sort, and domain filtering. | **PASSED (100% Success)** |
| [evaluate_m2_pipeline.py](tests/evaluate_m2_pipeline.py) | Automated 5-persona evaluation benchmark harness generating reports. | **PASSED (100% P@5, 92% Match)** |
| [M2_STUDY_GUIDE.md](docs/M2_STUDY_GUIDE.md) | In-depth technical study guide, architecture walkthrough, and review Q&A. | **Completed** |
| [M2_EVALUATION_REPORT.md](docs/M2_EVALUATION_REPORT.md) | Formal evaluation benchmark report with quantitative metrics. | **Completed** |
| [SemanticSearchTab.tsx](M1/frontend/components/milestone2/SemanticSearchTab.tsx) | Next.js 15 UI for natural-language search with snippet evidence drawers. | **Completed (Verified)** |
| [JobMatchesTab.tsx](M1/frontend/components/milestone2/JobMatchesTab.tsx) | Next.js 15 UI for resume matching, 5-facet progress bars, and project citations. | **Completed (Verified)** |
| [Agile_Template_v0.1.xls](Internship_artifacts/Agile_Template_v0.1.xls) | Agile sprint tracker with Sprint 1 & 2 tasks, standups, and retrospectives. | **Completed** |
| [Defect_Tracker_v0.1_M2_Logged.xlsx](Internship_artifacts/Defect_Tracker_v0.1_M2_Logged.xlsx) | Logged M2 defects (DEF-M2-01 to DEF-M2-06) with resolutions and status. | **Completed (All Closed)** |
| [Unit_Test_Plan_v0.1.xlsx](Internship_artifacts/Unit_Test_Plan_v0.1.xlsx) | Unit test plan covering M1 & M2 test cases (TC-M1-01 through TC-M2-23). | **Completed (All Passed)** |

---

## 7. Milestone 2 API Reference

### 1. `POST /api/v1/jobs/semantic-search`
Executes natural-language hybrid search (Dense + BM25 + RRF + Cross-Encoder) across the 175-job knowledge base.
- **Endpoint:** `http://localhost:8000/api/v1/jobs/semantic-search`
- **Method:** `POST`
- **Content-Type:** `application/json`
- **Request Body:**
  ```json
  {
    "query": "Python backend developer with FastAPI, Kafka, and Docker experience",
    "domain": "Backend & Distributed Systems",
    "is_remote": true,
    "top_k": 3,
    "use_reranker": true
  }
  ```
- **Response (`200 OK`):**
  ```json
  {
    "total_matches": 3,
    "query": "Python backend developer with FastAPI, Kafka, and Docker experience",
    "results": [
      {
        "job": {
          "id": "job-curated-002",
          "job_title": "Distributed Systems & Backend Platform Intern",
          "company": "Cloudflare",
          "location": "Austin, TX / Remote",
          "work_mode": "Remote",
          "is_remote": true,
          "required_skills": ["C++", "Kafka", "Docker", "Linux", "PostgreSQL"],
          "preferred_skills": ["gRPC", "Kubernetes", "Redis"],
          "stipend": "$42 - $50 / hour",
          "domain": "Backend & Distributed Systems"
        },
        "relevance_score": 0.8652,
        "matched_chunks": [
          {
            "chunk_type": "overview",
            "content_snippet": "Title: Distributed Systems & Backend Platform Intern | Company: Cloudflare",
            "score": 0.0321
          }
        ]
      }
    ]
  }
  ```

### 2. `POST /api/v1/jobs/match`
Evaluates an already parsed `CandidateProfile` payload against the 175-job knowledge base.
- **Endpoint:** `http://localhost:8000/api/v1/jobs/match`
- **Method:** `POST`
- **Content-Type:** `application/json`
- **Request Body:**
  ```json
  {
    "candidate_profile": {
      "candidate_name": "Daksh Singh",
      "degree_major": "Computer Science and Engineering",
      "university_name": "Indian Institute of Technology",
      "gpa": 3.85,
      "skills": ["Python", "FastAPI", "Docker", "PostgreSQL", "Kafka", "LangChain"],
      "projects": [
        {
          "title": "AI Lawyer Chatbot & RAG Engine",
          "technologies": ["Python", "FastAPI", "LangChain", "PostgreSQL"]
        }
      ],
      "work_experiences": [],
      "certifications": []
    },
    "top_k": 5,
    "domain": "Backend & Distributed Systems",
    "is_remote": null,
    "use_llm_reasoning": false
  }
  ```

### 3. `POST /api/v1/jobs/match-resume`
Extracts text from an uploaded resume PDF, parses the `CandidateProfile`, and executes the 5-facet matching agent in a single end-to-end call.
- **Endpoint:** `http://localhost:8000/api/v1/jobs/match-resume`
- **Method:** `POST`
- **Content-Type:** `multipart/form-data`
- **Form Parameters:**
  - `file`: Resume document (`.pdf` binary).
  - `top_k`: `5` (optional integer, default `10`).
  - `domain`: `"Backend & Distributed Systems"` (optional string).
  - `is_remote`: `true` (optional boolean).
  - `use_llm_reasoning`: `false` (optional boolean).
- **Response (`200 OK`):**
  ```json
  {
    "candidate_name": "Daksh Singh",
    "candidate_skills": ["Python", "FastAPI", "Docker", "PostgreSQL", "Kafka", "LangChain"],
    "total_evaluated_jobs": 40,
    "results": [
      {
        "job": {
          "id": "job-curated-008",
          "job_title": "API Platform & Integration Intern",
          "company": "Redis",
          "domain": "Backend & Distributed Systems",
          "location": "Tel Aviv, Israel",
          "required_skills": ["Python", "FastAPI", "SQL", "Git", "Docker", "PostgreSQL", "Redis", "Linux"]
        },
        "overall_match_score": 92.25,
        "recommendation_tier": "Strong Match",
        "score_breakdown": {
          "required_skills_score": 100.0,
          "semantic_relevance_score": 69.0,
          "projects_experience_score": 100.0,
          "preferred_skills_score": 100.0,
          "education_qualifications_score": 100.0
        },
        "matched_skills": ["Python", "FastAPI", "SQL", "Git", "Docker", "PostgreSQL", "Redis", "Linux"],
        "missing_required_skills": [],
        "missing_preferred_skills": [],
        "reasoning": "Candidate satisfies core technical requirements: Python, FastAPI, SQL, Git. Practical project evidence demonstrated in 'AI Lawyer Chatbot & RAG Engine' (Python, FastAPI, PostgreSQL). Complete skill coverage across all listed job qualifications."
      }
    ]
  }
  ```

---

## 8. How to Run & Test (PowerShell)

### 1. Start the FastAPI Backend
```powershell
# From project root
& "M2\backend\venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000 --reload
```
- Interactive Swagger API Documentation: `http://localhost:8000/docs`
- ReDoc API Documentation: `http://localhost:8000/redoc`

### 2. Start the Next.js Frontend
```powershell
# From project root
npm --prefix "M1/frontend" run dev
```
- Web Application: `http://localhost:3000`
- Available Tabs: `Sign In`, `Registered Users`, `Resume Ingestion`, `My Skills`, `Semantic Search`, and `AI Job Matches`.

### 3. Run Milestone 2 Test Suite & Evaluation Benchmark
```powershell
# 1. Run M2.2 Hybrid RAG retrieval test suite
& "M2\backend\venv\Scripts\python.exe" tests/test_m2_rag_retrieval.py

# 2. Run M2.3 Job-Resume Matching Agent test suite
& "M2\backend\venv\Scripts\python.exe" tests/test_m2_matching_agent.py

# 3. Run M2.4 full evaluation benchmark harness across 5 student personas
& "M2\backend\venv\Scripts\python.exe" tests/evaluate_m2_pipeline.py
```

### 4. Run Milestone 1 Proof of Concept (PoC) Tests
```powershell
# Run all deterministic M1 PoC tests
python tests/poc/test_pdf_extraction.py
python tests/poc/test_profile_parsing.py
python tests/poc/test_hybrid_matching.py
python tests/poc/test_agent_graph.py
```

---

## 9. Architectural Principles & Guarantees

1. **Zero-Cost Operation ($0.00):** Developed and operable entirely using open-source local technologies (PostgreSQL 16 + pgvector, Sentence-Transformers on CPU, ChromaDB local persistent vector store, FastAPI, and Next.js 15). Zero cloud API fees, subscriptions, or credit card dependencies.
2. **Local Privacy Boundary:** Candidate biographical, academic, and resume information remains strictly on the local developer workstation when running the local embedding, parser, and matching pipeline.
3. **Deterministic Retrieval & Grounding:** Eliminates hallucination in career advice by enforcing section-aware chunking and verified two-stage hybrid search before context injection into matching and reasoning engines.
4. **Transparent 5-Facet Scoring:** Bypasses opaque single-number match ratings with granular sub-scores across Required Skills (35%), Semantic Relevance (25%), Projects (20%), Preferred Skills (10%), and Education (10%).
5. **Verified Project Citations:** Every match explanation cites specific projects from the candidate's actual resume that demonstrate the required technologies, guaranteeing 0% hallucinated claims.
