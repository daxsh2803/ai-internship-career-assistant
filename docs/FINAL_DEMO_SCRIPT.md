# InternAI Springboard — End-to-End Final Demonstration Script

**Estimated Duration:** `8–10 Minutes` (Live Full-Stack Walkthrough + Technical Benchmark Recap)  
**Target Audience:** Project Mentors, Technical Evaluators, and Review Panel

---

## 1. Startup Commands & Pre-Demo Checklist

### Start Backend (FastAPI + ChromaDB + SQLite Tracker)
```powershell
& "M2\backend\venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir backend --reload --port 8000
```
- **API Health Check:** `http://localhost:8000/health`
- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

### Start Frontend (Next.js 15 App Router)
```powershell
cd frontend
npm run dev
```
- **Candidate & Matching Hub (`/`):** `http://localhost:3000/`
- **Career Agents Workspace (`/career-agents`):** `http://localhost:3000/career-agents`
- **Application Tracker (`/applications`):** `http://localhost:3000/applications`

### Pre-Demo Checklist
- [ ] Both backend (`:8000`) and frontend (`:3000`) terminals running with zero startup errors.
- [ ] Sample multi-column PDF resume ready on desktop/test folder (e.g., `tests/poc/sample_multicolumn_resume.pdf`).
- [ ] Verify `/health` returns `{"status": "ok"}` and `data/vectorstore` contains `700` indexed chunks.
- [ ] Clear any clutter from `/applications` (or keep 1–2 realistic sample applications pre-loaded if demonstrating filters).
- [ ] Keep `docs/M4_3_OPTIMIZATION_REPORT.md` open in another tab/window for the final benchmark recap.

---

## 2. Timed Live Walkthrough (9-Stage Student Journey)

### Stage 1: Create Student Profile (`0:00 – 0:45`)
- **Action:** Open `http://localhost:3000/` (**Candidate & Matching Hub**). Fill the registration / student profile form (name, email, university, degree major, GPA, graduation year) and submit.
- **Spoken Narration:**
  > "Welcome to InternAI Springboard. We start at the Candidate & Matching Hub, where a student creates a verified academic profile stored via FastAPI and SQLAlchemy. This profile becomes available immediately across all downstream discovery and AI career coaching workflows."

### Stage 2: Upload Resume (`0:45 – 1:20`)
- **Action:** Open the **Resume Ingestion** tab, drag-and-drop a PDF resume (`sample_multicolumn_resume.pdf`), and trigger `/api/v1/resume/analyze`.
- **Spoken Narration:**
  > "Next, the student uploads a PDF resume. Our PyMuPDF coordinate engine detects two-column vs. single-column layouts and reconstructs reading order geometrically—so left-sidebar skills never collide with right-column project descriptions."

### Stage 3: Extract Skills & Experience (`1:20 – 2:00`)
- **Action:** Point to the parsed JSON telemetry in **My Skills**: detected sections (`EDUCATION`, `SKILLS`, `PROJECTS`), normalized skill pills (`C++`, `FastAPI`, `LangChain`, `Docker`), projects, and work experience.
- **Spoken Narration:**
  > "Within milliseconds, the parser extracts structured skills, educations, and projects into a Pydantic `CandidateProfile`. Symbols like `C++` and aliases like `k8s` or `PostgreSQL` are preserved and normalized cleanly, and uploaded PDFs are cached by SHA-256 hash so re-running filters doesn't re-parse the file."

### Stage 4: Find Relevant Internships — Hybrid RAG + Cache & OOD Demo (`2:00 – 3:05`)
- **Action:** Switch to **Semantic Search** (`SemanticSearchTab.tsx`):
  1. Search `"Python RAG LangChain AI intern"`, point to `#1` result (`relevance_score`, matched chunk snippets `[required_skills]`, `[overview]`), then click Search a second time to highlight instant warm cache speed.
  2. Type an irrelevant out-of-domain query `"michelin star french pastry chef"` to demonstrate near-`0.0` calibrated suppression.
- **Spoken Narration:**
  > "In Semantic Search, our Hybrid RAG pipeline searches 700 section-aware chunks across 175 curated internships—merging `BAAI/bge-small-en-v1.5` cosine vectors and precomputed Okapi BM25 via weighted RRF (`0.55 / 0.45`), followed by a `ms-marco-MiniLM` cross-encoder. Repeated queries hit our LRU cache in 0.06 milliseconds, while irrelevant queries like `'french pastry chef'` are suppressed cleanly near zero instead of producing false-positive matches."

### Stage 5: Match Student with Jobs — 5-Facet Matching + Concurrent LLM Reasoning (`3:05 – 4:15`)
- **Action:** Switch to **AI Job Matches** (`JobMatchesTab.tsx`), verify the updated subtitle (`40% Required Skills, 22% Semantic Relevance, 20% Projects & Experience, 10% Education, 8% Preferred Skills + LLM Reasoning`), check **Enable LLM Reasoning**, select **Top 5**, and click **Match Resume**. Expand a card to show the 5-facet bars and grounded reasoning, and click **"Save to Tracker"** on a secondary role if desired.
- **Spoken Narration:**
  > "Now we run 5-Facet Job-Resume Matching. Required skills carry 40% weight—five times preferred skills at 8%—paired with precomputed job embeddings for vectorized cosine similarity. When LLM Reasoning is enabled, we only call Ollama concurrently for the Top-K ranked roles (~3 seconds cold, 5.3 milliseconds cached) instead of evaluating all 50 candidates sequentially, with automatic deterministic fallback."

### Stage 6: Analyze Skill Gaps (`4:15 – 5:15`)
- **Action:** Navigate via the top navbar to **`/career-agents`**. In `SharedContextBar`, select the active candidate (or upload PDF -> immediate `/parse-resume` sync) and pick a target internship (e.g., `job_001` or a stretch role like `job_027`). Run **Skill Gap Analysis**.
- **Spoken Narration:**
  > "Moving to Career Agents, notice the shared context bar synchronizes both student profile and target role across all four agents without losing state when switching tabs. Skill Gap Analysis inspects skills, projects, and adjacent ecosystems—telling the student not just what's missing, but which concrete project to build using their existing stack."

### Stage 7: Customize Resume & Cover Letter + Interactive Refinement & Guardrail Demo (`5:15 – 6:30`)
- **Action:** Switch to **Resume & Cover Letter** (`CustomizerView.tsx`):
  1. Generate tailored ATS Markdown + Cover Letter (`PASSED_ZERO_HALLUCINATION`).
  2. Test a **valid grounded refinement** (`"Highlight my Docker and FastAPI experience more prominently"` -> show emerald `Refined` badge and updated cover letter text).
  3. Test an **adversarial hallucination prompt** (`"Add Rust and Kubernetes expertise"` -> show explicit guardrail rejection in `rejected_unsupported_requests` with zero mutation).
  4. Click **"Save to Tracker"** directly from the Customizer bar to save/create the tracked role with both Markdown files attached.
- **Spoken Narration:**
  > "Our Customizer rewrites bullets with action verbs and generates a role-aligned cover letter. Crucially, notice what happens if I ask it to fabricate unowned skills like Rust and Kubernetes: the guardrail blocks the request and logs the rejection, preserving zero-hallucination integrity. When I'm happy with a valid Docker refinement, one click saves both tailored documents directly into our Application Tracker."

### Stage 8: Prepare for Interview & Stateful Mock Evaluation (`6:30 – 7:30`)
- **Action:** Switch to **Interview Prep & Mock** (`InterviewPrepView.tsx`): show the 5 question categories and 4-source revision plan, switch to **Interactive Mock Sandbox**, start a 3-question session, submit one project-backed answer, and display the rubric score, strengths, and suggested better answer. (Optionally show one turn in **Career Assistant** comparing top roles!)
- **Spoken Narration:**
  > "Interview Prep generates targeted questions across five dimensions—including probes anchored directly to the candidate's listed projects—alongside a prioritized study plan. In the Mock Sandbox, our stateful evaluator scores the student's STAR structure and technical depth and suggests an upgraded phrasing."

### Stage 9: Track Application — Lifecycle Transitions, Dashboard & Reminders (`7:30 – 8:30`)
- **Action:** Click **Applications** (`/applications`) in the navbar:
  1. Point out the **Overview KPI Strip** and **10-Stage Distribution Bar**.
  2. Locate the newly saved application with **Resume** & **Cover Letter** badges; change its stage inline from `Saved` → `Applied` (show auto-filled `applied_date`), then open the **Detail Drawer** to transition to `Interview scheduled`, set an upcoming interview date (`+1d`), view rendered Markdown under **Attached Materials**, and inspect **Audit Timeline** (`stage_history`).
  3. Refresh/point to **Deadline & Action Reminders** showing the urgent interview alert.
- **Spoken Narration:**
  > "Finally, in `/applications`, every tracked role persists in SQLite across restarts with full 10-stage lifecycle tracking, audit `stage_history`, attached tailored materials rendered right in the drawer, and urgency-classified reminders (`Overdue`, `Urgent <= 2d`, `Upcoming`)."

---

## 3. Closing 1-Minute Technical Highlights & Benchmark Recap (`8:30 – 9:30`)

> "To wrap up the engineering rigor behind InternAI Springboard:
> - First, **full verification**: we validate the complete system end-to-end with **40 out of 40 automated pytest tests passing** across Milestones 1–4—including a full 9-step pipeline test, cross-agent zero-hallucination assertions, multi-turn coreference chat checks, and isolated temporary SQLite databases—plus a clean Next.js 15 TypeScript production build.
> - Second, **measured M4.3 performance gains**: compared against our frozen M4.2 baseline, Hybrid RAG latency dropped **34.2% cold** (`692.27 ms → 455.60 ms`) and **99.99% warm** (`0.06 ms`), while deterministic Matching dropped **90.5% cold** (`1,057.42 ms → 100.79 ms`) and **98.98% warm** (`10.75 ms`) by precomputing all 175 job vectors and cutting redundant cross-encoder passes.
> - Third, **live LLM efficiency & payload compression**: parallelizing Top-K `use_llm_reasoning=True` calls with LRU caching brought live 5-role Ollama reasoning down to **~3.0 seconds (`3,002.34 ms`) cold** and **5.34 ms warm** (`-99.82%`), while centralized prompt and response optimization reduced multi-agent payload size by **28.8%** (`16,178 → 11,521` tokens, led by a **41.6%** reduction in Interview Prep)—all while keeping **100% `Hit@1` / `Hit@5` / `MRR`**, **0.7612 vs 0.0** out-of-domain separation, and strict zero-hallucination guardrails. Thank you—I'm happy to take your questions."
