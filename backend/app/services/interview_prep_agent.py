from datetime import datetime, timezone
import json
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple, Union
import uuid
import httpx

from app.core.config import settings
from app.models.m3_schemas import (
    AnswerEvaluation,
    GapCategory,
    InterviewPrepResponse,
    InterviewQuestionCategory,
    InterviewQuestionItem,
    MockInterviewAnswerResponse,
    MockInterviewStartResponse,
    RevisionTopicItem,
    Severity,
    SkillGapItem,
)
from app.schemas.job import StandardJobPosting
from app.schemas.matching import CandidateProfile
from app.services.dataset_loader import DatasetLoaderService
from app.services.matching_agent import SYNONYM_MAP
from app.services.skill_gap_agent import SkillGapAgent

REVERSE_SYNONYM_MAP: Dict[str, str] = {}
for _canon, _syns in SYNONYM_MAP.items():
    _norm_canon = re.sub(r"[^\w\+\#\.]+", " ", _canon.lower()).strip()
    REVERSE_SYNONYM_MAP[_canon.lower()] = _canon.lower()
    REVERSE_SYNONYM_MAP[_norm_canon] = _canon.lower()
    REVERSE_SYNONYM_MAP[_canon.lower().replace("-", "")] = _canon.lower()
    for _s in _syns:
        _norm_s = re.sub(r"[^\w\+\#\.]+", " ", _s.lower()).strip()
        REVERSE_SYNONYM_MAP[_s.lower()] = _canon.lower()
        REVERSE_SYNONYM_MAP[_norm_s] = _canon.lower()
        REVERSE_SYNONYM_MAP[_s.lower().replace("-", "")] = _canon.lower()

TECHNICAL_QUESTION_BANK: Dict[str, Dict[str, Any]] = {
    "python": {
        "question": "How does Python handle memory management and GIL (Global Interpreter Lock), and how would you design a CPU-bound vs IO-bound concurrent service in Python?",
        "difficulty": "Medium",
        "why_asked": "Assesses deep understanding of Python internals, concurrency trade-offs, and memory life-cycle management.",
        "preparation_guidance": [
            "Distinguish between reference counting and generational garbage collection",
            "Contrast multithreading (for IO-bound tasks) with multiprocessing or AsyncIO",
            "Explain when to offload heavy computation to C extensions or distributed task workers"
        ],
        "key_talking_points": [
            "GIL prevents simultaneous execution of multiple native threads per process",
            "AsyncIO event loop utilizes non-blocking IO for scalable network requests",
            "Multiprocessing bypasses GIL by creating separate memory spaces"
        ],
        "common_pitfalls": [
            "Claiming multithreading speeds up CPU-intensive numerical processing in standard CPython",
            "Confusing asyncio concurrency with parallel execution across multi-core CPUs"
        ]
    },
    "fastapi": {
        "question": "Walk us through how FastAPI uses Pydantic and Starlette to perform request validation, dependency injection, and asynchronous request handling.",
        "difficulty": "Medium",
        "why_asked": "Evaluates architectural comprehension of modern high-performance Python web APIs.",
        "preparation_guidance": [
            "Explain the difference between async def and def route handlers",
            "Discuss the lifecycle of Depends() for database session pooling",
            "Highlight how Pydantic v2 leverages Rust for serialized JSON validation"
        ],
        "key_talking_points": [
            "Starlette provides ASGI routing, WebSocket support, and middleware pipeline",
            "Depends() facilitates hierarchical dependency injection and mockable testing",
            "Def endpoints run in an external threadpool while async def runs on the main event loop"
        ],
        "common_pitfalls": [
            "Using synchronous blocking IO inside an async def endpoint",
            "Failing to close database connections within dependency yield scopes"
        ]
    },
    "docker": {
        "question": "What strategies do you employ to build minimal, secure, and production-ready Docker containers with optimal layer caching?",
        "difficulty": "Medium",
        "why_asked": "Tests containerization best practices, security posture, and CI/CD efficiency.",
        "preparation_guidance": [
            "Detail multi-stage builds to discard build toolchains from final runtime images",
            "Explain ordering instructions from least frequently changed to most frequently changed",
            "Discuss running containers as non-root users with read-only root filesystems"
        ],
        "key_talking_points": [
            "Multi-stage builds reduce attack surface and shrink image sizes",
            "Copying dependency files before source code leverages Docker layer caching",
            "Distroless or Alpine base images minimize unneeded binaries and CVEs"
        ],
        "common_pitfalls": [
            "Running containers as root inside production environments",
            "Invalidating Docker cache prematurely by copying all source files on initial layers"
        ]
    },
    "postgresql": {
        "question": "How do you analyze slow queries in PostgreSQL, and when would you choose B-tree vs GIN/GiST indexes or partitioning?",
        "difficulty": "Hard",
        "why_asked": "Evaluates relational database design, query optimization skills, and indexing strategies.",
        "preparation_guidance": [
            "Explain how to interpret EXPLAIN ANALYZE execution plans",
            "Contrast B-tree (scalar equality/range) with GIN (inverted index for arrays, JSONB, full-text)",
            "Describe declarative table partitioning for high-volume time-series data"
        ],
        "key_talking_points": [
            "Seq Scan vs Index Scan vs Bitmap Heap Scan distinctions",
            "GIN index provides efficient lookup for composite JSONB keys and array containment",
            "Vacuuming and autovacuum tuning to prevent table bloat"
        ],
        "common_pitfalls": [
            "Over-indexing tables which severely degrades write throughput",
            "Ignoring connection pool exhaustion in high-concurrency environments"
        ]
    },
    "kafka": {
        "question": "Explain Apache Kafka's log-structured storage architecture, partition scaling, and how consumer groups achieve fault tolerance and exactly-once semantics.",
        "difficulty": "Hard",
        "why_asked": "Tests distributed systems foundations, messaging topologies, and event-driven architectures.",
        "preparation_guidance": [
            "Explain partition-to-consumer assignment within consumer groups",
            "Discuss offset management, idempotence, and two-phase commit for transactional producers",
            "Describe zero-copy data transfer from page cache to network socket"
        ],
        "key_talking_points": [
            "Partitions are the atomic unit of parallelism and ordered sequential storage",
            "Consumer rebalancing triggers and mitigation strategies",
            "Idempotent producers prevent duplicate records caused by network retries"
        ],
        "common_pitfalls": [
            "Believing Kafka guarantees global ordering across all partitions rather than per partition",
            "Underestimating consumer lag during spikes and ignoring dead-letter queues"
        ]
    },
    "c++": {
        "question": "How do modern C++ RAII, smart pointers, and move semantics prevent memory leaks and unnecessary copies in low-latency systems?",
        "difficulty": "Hard",
        "why_asked": "Assesses systems-level programming expertise, memory safety, and performance engineering.",
        "preparation_guidance": [
            "Contrast std::unique_ptr, std::shared_ptr, and std::weak_ptr",
            "Explain rvalue references (&&) and std::move eliminating deep copies",
            "Discuss cache locality and contiguous memory storage vs pointer chasing"
        ],
        "key_talking_points": [
            "RAII ties resource lifecycle to object scope lifetime",
            "Move semantics transfer ownership of heap buffers without reallocating",
            "Virtual method table overhead and cache invalidation considerations"
        ],
        "common_pitfalls": [
            "Accessing objects after std::move without re-initializing",
            "Creating circular shared_ptr references without weak_ptr breaks"
        ]
    },
    "machine learning": {
        "question": "How do you detect and mitigate data leakage and overfitting when training deep neural networks or gradient boosted decision trees?",
        "difficulty": "Medium",
        "why_asked": "Validates data science rigor, validation discipline, and statistical modeling integrity.",
        "preparation_guidance": [
            "Explain target leakage through feature pre-processing before cross-validation splits",
            "Discuss regularization techniques: L1/L2, dropout, early stopping, and data augmentation",
            "Contrast cross-entropy loss calibration with precision-recall trade-offs"
        ],
        "key_talking_points": [
            "Fit scalers and imputers strictly on training folds to prevent distribution leakage",
            "Early stopping with patience monitors holdout validation loss",
            "Feature importance analysis using SHAP values or permutation importance"
        ],
        "common_pitfalls": [
            "Evaluating models solely on accuracy under severe class imbalance",
            "Preprocessing the entire dataset before temporal or train-validation splitting"
        ]
    },
    "rest apis": {
        "question": "How do you design a idempotent, backwards-compatible RESTful API supporting pagination, rate limiting, and graceful versioning?",
        "difficulty": "Medium",
        "why_asked": "Assesses web architecture standards, system reliability, and API developer experience.",
        "preparation_guidance": [
            "Explain Idempotency-Key headers with distributed caching for POST requests",
            "Compare offset-based vs cursor-based pagination for high-velocity datasets",
            "Describe token bucket or leaky bucket algorithms for rate limiting"
        ],
        "key_talking_points": [
            "Cursor pagination prevents duplicate or skipped items when records are inserted",
            "HTTP 429 Too Many Requests paired with Retry-After headers",
            "Strict status code semantics (200, 201, 204, 400, 401, 403, 404, 409, 500)"
        ],
        "common_pitfalls": [
            "Using naive offset pagination on millions of rows causing heavy database query latencies",
            "Breaking existing clients with non-additive API contract modifications"
        ]
    }
}

class InterviewPreparationAgent:
    _instance: Optional["InterviewPreparationAgent"] = None

    def __init__(self, data_file: Optional[str] = None):
        self.dataset_loader = DatasetLoaderService.get_instance(data_file)
        self.all_jobs: Dict[str, StandardJobPosting] = {
            j.id: j for j in self.dataset_loader.get_all_postings()
        }
        self.skill_gap_agent = SkillGapAgent.get_instance(data_file)
        self._sessions: Dict[str, Dict[str, Any]] = {}

    @classmethod
    def get_instance(cls, data_file: Optional[str] = None) -> "InterviewPreparationAgent":
        if cls._instance is None:
            cls._instance = cls(data_file)
        return cls._instance

    @staticmethod
    def _normalize_token(text: str) -> str:
        return re.sub(r"[^\w\+\#\.]+", " ", text.lower()).strip()

    def _canonical_skill(self, text: str) -> str:
        norm = self._normalize_token(str(text))
        if norm in REVERSE_SYNONYM_MAP:
            return REVERSE_SYNONYM_MAP[norm]
        norm_no_dash = norm.replace("-", "")
        if norm_no_dash in REVERSE_SYNONYM_MAP:
            return REVERSE_SYNONYM_MAP[norm_no_dash]
        for canon, syns in SYNONYM_MAP.items():
            if norm == canon.lower() or norm in {s.lower() for s in syns}:
                return canon.lower()
        return norm

    def _extract_candidate_verified_skills(self, candidate: CandidateProfile) -> List[str]:
        skill_set: List[str] = []
        seen: Set[str] = set()

        for s in candidate.skills:
            name = ""
            if isinstance(s, str):
                name = s.strip()
            elif isinstance(s, dict):
                name = s.get("name") or s.get("skill") or ""
            elif hasattr(s, "name"):
                name = getattr(s, "name", "")

            if name and name.lower() not in seen:
                seen.add(name.lower())
                skill_set.append(name)

        if not skill_set:
            for proj in candidate.projects:
                techs = []
                if isinstance(proj, dict):
                    techs = proj.get("technologies") or proj.get("technologies_used") or []
                elif hasattr(proj, "technologies"):
                    techs = getattr(proj, "technologies", [])
                elif hasattr(proj, "technologies_used"):
                    techs = getattr(proj, "technologies_used", [])

                for t in techs:
                    if str(t).lower() not in seen:
                        seen.add(str(t).lower())
                        skill_set.append(str(t))

        return skill_set

    def _generate_technical_questions(
        self, job: StandardJobPosting, candidate: CandidateProfile, count: int
    ) -> List[InterviewQuestionItem]:
        questions: List[InterviewQuestionItem] = []
        target_skills = job.required_skills + job.preferred_skills + self._extract_candidate_verified_skills(candidate)
        seen_topics: Set[str] = set()

        for s in target_skills:
            canon = self._canonical_skill(s)
            if canon in seen_topics:
                continue

            bank_entry = TECHNICAL_QUESTION_BANK.get(canon)
            if not bank_entry:
                for k, v in TECHNICAL_QUESTION_BANK.items():
                    if k in canon or canon in k:
                        bank_entry = v
                        break

            if bank_entry:
                seen_topics.add(canon)
                qid = f"Q-TECH-{len(questions) + 1:02d}"
                questions.append(
                    InterviewQuestionItem(
                        question_id=qid,
                        category=InterviewQuestionCategory.TECHNICAL,
                        difficulty=bank_entry["difficulty"],
                        question=bank_entry["question"],
                        target_skill_or_topic=s,
                        why_asked=bank_entry["why_asked"],
                        preparation_guidance=bank_entry["preparation_guidance"],
                        key_talking_points=bank_entry["key_talking_points"],
                        common_pitfalls=bank_entry["common_pitfalls"],
                    )
                )

            if len(questions) >= count:
                break

        fallback_idx = 0
        while len(questions) < count:
            skill_choice = target_skills[fallback_idx % len(target_skills)] if target_skills else "Software Engineering"
            fallback_idx += 1
            qid = f"Q-TECH-{len(questions) + 1:02d}"
            questions.append(
                InterviewQuestionItem(
                    question_id=qid,
                    category=InterviewQuestionCategory.TECHNICAL,
                    difficulty="Medium",
                    question=f"Can you explain the architectural principles, common bottlenecks, and debugging methodologies you rely on when working with {skill_choice} in production?",
                    target_skill_or_topic=skill_choice,
                    why_asked=f"Evaluates technical depth, practical debugging experience, and best practices in {skill_choice}.",
                    preparation_guidance=[
                        f"Review the internal runtime and memory model of {skill_choice}",
                        "Prepare a specific real-world debugging scenario with quantifiable outcomes",
                        f"Identify key performance optimization flags and profiling tools for {skill_choice}"
                    ],
                    key_talking_points=[
                        f"Core design trade-offs when architecting with {skill_choice}",
                        "Observability, profiling, and benchmark strategies",
                        "Graceful error handling and fault tolerance patterns"
                    ],
                    common_pitfalls=[
                        "Providing textbook definitions without concrete production context",
                        "Failing to articulate trade-offs against competing tools"
                    ],
                )
            )

        return questions[:count]

    def _generate_resume_based_questions(
        self, job: StandardJobPosting, candidate: CandidateProfile, count: int
    ) -> List[InterviewQuestionItem]:
        questions: List[InterviewQuestionItem] = []
        cand_skills = self._extract_candidate_verified_skills(candidate)
        degree = candidate.degree_major or "Computer Science"
        uni = candidate.university_name or "your university"

        if cand_skills:
            top_skill = cand_skills[0]
            questions.append(
                InterviewQuestionItem(
                    question_id=f"Q-RESUME-{len(questions) + 1:02d}",
                    category=InterviewQuestionCategory.RESUME_BASED,
                    difficulty="Medium",
                    question=f"Your resume prominently lists {top_skill}. Could you describe a technically demanding challenge where you pushed the boundaries of {top_skill} to solve a complex issue?",
                    target_skill_or_topic=top_skill,
                    why_asked=f"Verifies the authenticity and practical depth of skills claimed on the resume regarding {top_skill}.",
                    preparation_guidance=[
                        "Structure your response around a real project implementation",
                        "Explain what made the problem non-trivial and why standard approaches failed",
                        "Highlight specific profiling, refactoring, or algorithmic adjustments made"
                    ],
                    key_talking_points=[
                        "Initial bottleneck or requirements constraint",
                        "Technical rationale for the chosen solution",
                        "Quantified improvement in latency, resource utilization, or reliability"
                    ],
                    common_pitfalls=[
                        "Speaking in vague generalities without specific code or architecture details",
                        "Taking credit for work done primarily by senior team members"
                    ],
                )
            )

        questions.append(
            InterviewQuestionItem(
                question_id=f"Q-RESUME-{len(questions) + 1:02d}",
                category=InterviewQuestionCategory.RESUME_BASED,
                difficulty="Medium",
                question=f"Given your coursework and academic background in {degree} at {uni}, how have your foundational studies in systems, algorithms, and software design influenced your engineering decisions?",
                target_skill_or_topic=degree,
                why_asked="Evaluates academic grounding, theoretical comprehension, and the ability to apply computer science principles in practice.",
                preparation_guidance=[
                    "Connect theoretical coursework (e.g. data structures, operating systems) to practical code",
                    "Demonstrate curiosity by sharing independent technical investigations",
                    "Explain how algorithmic complexity analysis guides your optimization choices"
                ],
                key_talking_points=[
                    "Application of Big-O complexity analysis during code reviews",
                    "Systems-level understanding of memory, caching, and CPU cycles",
                    "Transitioning from academic proofs to production maintainability"
                ],
                common_pitfalls=[
                    "Dismissing academic theory as irrelevant to modern industry frameworks",
                    "Over-complicating solutions with unnecessary theoretical abstractions"
                ],
            )
        )

        if len(cand_skills) > 1 and len(questions) < count:
            second_skill = cand_skills[1]
            questions.append(
                InterviewQuestionItem(
                    question_id=f"Q-RESUME-{len(questions) + 1:02d}",
                    category=InterviewQuestionCategory.RESUME_BASED,
                    difficulty="Medium",
                    question=f"You mentioned experience with {second_skill}. How do you ensure high test coverage, code quality, and automated CI/CD validation when developing with this stack?",
                    target_skill_or_topic=second_skill,
                    why_asked="Checks software engineering discipline, testing culture, and automation habits.",
                    preparation_guidance=[
                        "Mention unit testing, integration testing, and mock fixtures",
                        "Explain automated linting, formatting, and pre-commit hooks",
                        "Describe how CI/CD pipelines prevent regression deployment"
                    ],
                    key_talking_points=[
                        "Pytest or equivalent framework assertions and mocking",
                        "Integration testing against containerized test dependencies",
                        "Automated code review metrics and test coverage thresholds"
                    ],
                    common_pitfalls=[
                        "Admitting to testing solely through manual GUI verification",
                        "Treating testing as an afterthought rather than a core development pillar"
                    ],
                )
            )

        while len(questions) < count:
            fallback_skill = cand_skills[len(questions) % len(cand_skills)] if cand_skills else "Software Engineering"
            questions.append(
                InterviewQuestionItem(
                    question_id=f"Q-RESUME-{len(questions) + 1:02d}",
                    category=InterviewQuestionCategory.RESUME_BASED,
                    difficulty="Medium",
                    question=f"Reflecting on your resume experience with {fallback_skill}, what is an architectural decision you initially made that you would refactor differently today?",
                    target_skill_or_topic=fallback_skill,
                    why_asked="Measures self-awareness, technical maturity, and capacity for retrospective learning.",
                    preparation_guidance=[
                        "Choose a realistic design trade-off rather than a minor trivial bug",
                        "Explain what new knowledge or scale requirements changed your perspective",
                        "Articulate the superior architecture you would deploy now"
                    ],
                    key_talking_points=[
                        "Original trade-off rationale under time or scope constraints",
                        "Lessons learned regarding modularity and decoupling",
                        "Modern architectural approach and migration strategy"
                    ],
                    common_pitfalls=[
                        "Claiming that every previous decision was flawless",
                        "Blaming former peers or managers for architectural shortcomings"
                    ],
                )
            )

        return questions[:count]

    def _generate_project_based_questions(
        self, job: StandardJobPosting, candidate: CandidateProfile, count: int
    ) -> List[InterviewQuestionItem]:
        questions: List[InterviewQuestionItem] = []

        if candidate.projects:
            for idx, proj in enumerate(candidate.projects):
                title = proj.get("title") if isinstance(proj, dict) else getattr(proj, "title", f"Project {idx+1}")
                techs = proj.get("technologies") or proj.get("technologies_used") if isinstance(proj, dict) else (getattr(proj, "technologies", []) or getattr(proj, "technologies_used", []))
                tech_str = ", ".join(techs[:3]) if techs else "the underlying software stack"

                questions.append(
                    InterviewQuestionItem(
                        question_id=f"Q-PROJ-{len(questions) + 1:02d}",
                        category=InterviewQuestionCategory.PROJECT_BASED,
                        difficulty="Hard",
                        question=f"In your project '{title}', what architectural considerations drove your decision to use {tech_str}, and what trade-offs did that introduce?",
                        target_skill_or_topic=title,
                        why_asked=f"Evaluates architectural decision-making, framework selection rationale, and technical trade-off evaluation in '{title}'.",
                        preparation_guidance=[
                            "Outline the problem statement and non-functional requirements",
                            "Explain what alternatives were evaluated and why they were rejected",
                            "Discuss operational overhead or limitations introduced by this choice"
                        ],
                        key_talking_points=[
                            "Clear alignment between system requirements and technology strengths",
                            "Conscious acceptance of specific trade-offs (e.g. latency vs consistency)",
                            "Measurable delivery speed or performance gain achieved"
                        ],
                        common_pitfalls=[
                            "Stating you chose a technology simply because it was popular or familiar",
                            "Ignoring significant operational downsides or hardware requirements"
                        ],
                    )
                )

                if len(questions) >= count:
                    break

                questions.append(
                    InterviewQuestionItem(
                        question_id=f"Q-PROJ-{len(questions) + 1:02d}",
                        category=InterviewQuestionCategory.PROJECT_BASED,
                        difficulty="Hard",
                        question=f"If you were tasked with scaling '{title}' to handle 100x its current data volume and concurrent users, which component would bottleneck first and how would you redesign it?",
                        target_skill_or_topic=title,
                        why_asked=f"Tests system design scalability instincts, failure analysis, and proactive architectural vision using '{title}' as a baseline.",
                        preparation_guidance=[
                            "Identify the single point of failure or hot resource in the current design",
                            "Propose horizontal scaling, read-replicas, caching, or asynchronous message queuing",
                            "Discuss data partitioning, caching invalidation, and telemetry"
                        ],
                        key_talking_points=[
                            "Database query latency and connection exhaustion at scale",
                            "Introduction of Redis caching and Kafka event streams",
                            "Stateless service horizontal autoscaling behind load balancers"
                        ],
                        common_pitfalls=[
                            "Assuming a simple vertical hardware upgrade solves fundamental architectural bottlenecks",
                            "Ignoring data consistency and race conditions in distributed setups"
                        ],
                    )
                )

                if len(questions) >= count:
                    break

        while len(questions) < count:
            proj_name = candidate.projects[0].get("title", "Technical Project") if candidate.projects else "Engineering Capstone"
            questions.append(
                InterviewQuestionItem(
                    question_id=f"Q-PROJ-{len(questions) + 1:02d}",
                    category=InterviewQuestionCategory.PROJECT_BASED,
                    difficulty="Hard",
                    question=f"Walk us through a critical bug, race condition, or memory leak encountered during the lifecycle of '{proj_name}'. What diagnostic tools did you use to trace and resolve it?",
                    target_skill_or_topic=proj_name,
                    why_asked="Assesses hands-on troubleshooting capability, root-cause analysis, and debugging under pressure.",
                    preparation_guidance=[
                        "Walk through the symptoms observed by users or automated alerts",
                        "Detail the methodical elimination of hypotheses using logs, debuggers, or profilers",
                        "Explain the definitive patch and regression test created"
                    ],
                    key_talking_points=[
                        "Systematic reproduction in a local or staging environment",
                        "Log aggregation and performance profiling telemetry",
                        "Long-term structural fix preventing recurring regressions"
                    ],
                    common_pitfalls=[
                        "Attributing fixes to trial-and-error guessing without root cause discovery",
                        "Failing to implement automated tests after fixing the issue"
                    ],
                )
            )

        return questions[:count]

    def _generate_role_specific_questions(
        self, job: StandardJobPosting, candidate: CandidateProfile, count: int
    ) -> List[InterviewQuestionItem]:
        questions: List[InterviewQuestionItem] = []
        domain = job.domain or "Software Engineering"
        resp_list = job.responsibilities or []

        resp1 = resp_list[0] if resp_list else f"building reliable {domain} solutions"
        questions.append(
            InterviewQuestionItem(
                question_id=f"Q-ROLE-{len(questions) + 1:02d}",
                category=InterviewQuestionCategory.ROLE_SPECIFIC,
                difficulty="Hard",
                question=f"As a {job.job_title} at {job.company}, a primary responsibility involves {resp1}. How would you approach designing and delivering this in your first 90 days?",
                target_skill_or_topic=job.job_title,
                why_asked=f"Evaluates role readiness, onboarding proactiveness, and strategic execution alignment for {job.job_title}.",
                preparation_guidance=[
                    "Break your approach into 30-60-90 day milestones (listen/learn, execute, optimize)",
                    "Address collaboration with cross-functional peers and engineering leads",
                    "Focus on delivering a quick, high-leverage win while understanding legacy codebases"
                ],
                key_talking_points=[
                    "Rapid code base orientation, local setup, and test execution",
                    "Regular syncs with team stakeholders to clarify functional boundaries",
                    "Shipping incremental, well-tested contributions adhering to internal standards"
                ],
                common_pitfalls=[
                    "Proposing sweeping architectural rewrites before understanding historical context",
                    "Failing to mention code reviews, documentation, or team alignment"
                ],
            )
        )

        resp2 = resp_list[1] if len(resp_list) > 1 else f"maintaining high availability for {domain} services"
        questions.append(
            InterviewQuestionItem(
                question_id=f"Q-ROLE-{len(questions) + 1:02d}",
                category=InterviewQuestionCategory.ROLE_SPECIFIC,
                difficulty="Hard",
                question=f"In the context of {job.company}'s engineering objectives, how do you balance rapid feature prototyping against the strict reliability and security requirements of {domain} systems?",
                target_skill_or_topic=domain,
                why_asked="Checks balance between shipping velocity and production-grade engineering rigor.",
                preparation_guidance=[
                    "Discuss minimum viable architecture with clean interfaces allowing future refactoring",
                    "Emphasize automated linting, security scans (SAST), and unit testing in CI/CD",
                    "Explain feature flagging and canary releases to safely gate new experiments"
                ],
                key_talking_points=[
                    "Feature flags decouple deployment from business release",
                    "Modular domain architecture prevents prototype technical debt from polluting core entities",
                    "Automated security scans in PR workflows ensure compliance without developer friction"
                ],
                common_pitfalls=[
                    "Advocating for cutting testing and security corners in order to meet arbitrary deadlines",
                    "Over-engineering simple prototypes with excessive unneeded abstractions"
                ],
            )
        )

        while len(questions) < count:
            questions.append(
                InterviewQuestionItem(
                    question_id=f"Q-ROLE-{len(questions) + 1:02d}",
                    category=InterviewQuestionCategory.ROLE_SPECIFIC,
                    difficulty="Medium",
                    question=f"How would you establish observability (metrics, logs, traces) for services in the {domain} domain at {job.company} to ensure sub-minute incident detection?",
                    target_skill_or_topic=domain,
                    why_asked="Assesses production engineering instincts, Site Reliability Engineering (SRE) principles, and incident management readiness.",
                    preparation_guidance=[
                        "Reference the four Golden Signals: Latency, Traffic, Errors, and Saturation",
                        "Discuss structured JSON logging and distributed tracing (e.g. OpenTelemetry)",
                        "Describe actionable alerting thresholds vs noisy alerting"
                    ],
                    key_talking_points=[
                        "OpenTelemetry instrumentation for end-to-end request tracing",
                        "Prometheus metrics paired with Grafana dashboards",
                        "SLOs/SLAs driving automated pager escalation for genuine degradation"
                    ],
                    common_pitfalls=[
                        "Relying solely on console print statements for production debugging",
                        "Setting alert thresholds so sensitive that alert fatigue develops"
                    ],
                )
            )

        return questions[:count]

    def _generate_hr_general_questions(
        self, job: StandardJobPosting, candidate: CandidateProfile, count: int
    ) -> List[InterviewQuestionItem]:
        questions: List[InterviewQuestionItem] = []

        questions.append(
            InterviewQuestionItem(
                question_id=f"Q-HR-{len(questions) + 1:02d}",
                category=InterviewQuestionCategory.HR_GENERAL,
                difficulty="Easy",
                question=f"Why are you interested in joining {job.company} specifically, and how does this {job.job_title} internship support your long-term career trajectory?",
                target_skill_or_topic=f"Motivation & Cultural Alignment at {job.company}",
                why_asked=f"Evaluates genuine interest in {job.company}'s mission, role expectations, and candidate ambition.",
                preparation_guidance=[
                    f"Mention specific products, technology blogs, or cultural values of {job.company}",
                    "Connect your past accomplishments to the specific challenges of this role",
                    "Demonstrate high energy, curiosity, and a willingness to learn"
                ],
                key_talking_points=[
                    f"Admiration for {job.company}'s engineering impact and technology stack",
                    "Desire to work in high-standard collaborative engineering environments",
                    "Clear trajectory connecting this internship to long-term software mastery"
                ],
                common_pitfalls=[
                    "Giving generic answers that could apply to any software firm",
                    "Focusing solely on compensation, brand prestige, or perks rather than technical impact"
                ],
            )
        )

        questions.append(
            InterviewQuestionItem(
                question_id=f"Q-HR-{len(questions) + 1:02d}",
                category=InterviewQuestionCategory.HR_GENERAL,
                difficulty="Medium",
                question="Tell me about a time when you experienced a technical disagreement with a teammate or collaborator. How did you handle the situation and achieve a constructive resolution?",
                target_skill_or_topic="Collaboration & Conflict Resolution",
                why_asked="Assesses emotional intelligence, communication skills, constructive empathy, and team-first orientation.",
                preparation_guidance=[
                    "Use the STAR framework (Situation, Task, Action, Result)",
                    "Focus on depersonalizing the conflict and rooting decisions in data or benchmarks",
                    "Showcase active listening, mutual respect, and committing to team alignment"
                ],
                key_talking_points=[
                    "Situation: Opposing architectural or technology approaches",
                    "Action: Built small proof-of-concept prototypes to benchmark objectively",
                    "Result: Consensus reached collaboratively with zero interpersonal friction"
                ],
                common_pitfalls=[
                    "Describing a situation where you simply forced your will or proved the other party stupid",
                    "Claiming you have never had a disagreement in your entire career"
                ],
            )
        )

        while len(questions) < count:
            questions.append(
                InterviewQuestionItem(
                    question_id=f"Q-HR-{len(questions) + 1:02d}",
                    category=InterviewQuestionCategory.HR_GENERAL,
                    difficulty="Medium",
                    question="Describe an occasion where you faced an unexpected roadblock or looming deadline on a project. How did you prioritize your efforts and communicate progress to stakeholders?",
                    target_skill_or_topic="Time Management & Ownership",
                    why_asked="Evaluates resilience, transparency, workload triage, and personal accountability.",
                    preparation_guidance=[
                        "Demonstrate proactive early communication rather than last-minute surprises",
                        "Explain how you de-scoped non-critical features to preserve core functionality",
                        "Discuss the post-mortem analysis conducted to prevent future recurrence"
                    ],
                    key_talking_points=[
                        "Immediate transparent communication of revised timeline estimates",
                        "Ruthless prioritization of critical-path requirements",
                        "Delivery of a robust core feature on schedule with positive feedback"
                    ],
                    common_pitfalls=[
                        "Hero-syndrome where you worked through multiple sleepless nights without communicating",
                        "Blaming dependencies or third parties for missing commitments"
                    ],
                )
            )

        return questions[:count]

    def _generate_revision_topics(
        self,
        job: StandardJobPosting,
        candidate: CandidateProfile,
        all_gaps: List[SkillGapItem],
    ) -> List[RevisionTopicItem]:
        topics: List[RevisionTopicItem] = []

        critical_gaps = [g for g in all_gaps if g.category == GapCategory.CRITICAL_MISSING_SKILLS.value or g.severity == Severity.HIGH]
        other_gaps = [g for g in all_gaps if g not in critical_gaps]

        if critical_gaps:
            top_gap = critical_gaps[0]
            topics.append(
                RevisionTopicItem(
                    topic=f"Bridge Critical Skill Gap: {top_gap.item_name} Core Concepts & Tooling",
                    priority="High",
                    source_basis="Skill Gap",
                    rationale=top_gap.importance_for_role or f"Mandatory qualification required for {job.job_title} at {job.company}.",
                    recommended_focus_areas=[
                        f"Foundational syntax, runtime mechanics, and idioms of {top_gap.item_name}",
                        f"Hands-on building of an integrated micro-service leveraging {top_gap.item_name}",
                        f"Common production anti-patterns and performance optimizations in {top_gap.item_name}"
                    ],
                    estimated_hours=8.0,
                )
            )
        elif other_gaps:
            gap = other_gaps[0]
            topics.append(
                RevisionTopicItem(
                    topic=f"Refine Working Knowledge: {gap.item_name} Best Practices",
                    priority="Medium",
                    source_basis="Skill Gap",
                    rationale=gap.importance_for_role or f"Valuable supplementary skill for {job.job_title}.",
                    recommended_focus_areas=[
                        f"Deepening hands-on proficiency with {gap.item_name}",
                        "Exploring advanced configuration options and ecosystem tools",
                        "Reviewing code snippets and standard design patterns"
                    ],
                    estimated_hours=5.0,
                )
            )
        else:
            domain = job.domain or "Software Engineering"
            topics.append(
                RevisionTopicItem(
                    topic=f"Proactive Stretch: Next-Generation {domain} Technologies",
                    priority="Medium",
                    source_basis="Skill Gap",
                    rationale=f"Candidate already satisfies all baseline requirements; master advanced industry tooling to stand out during technical interviews at {job.company}.",
                    recommended_focus_areas=[
                        "Emerging framework paradigms and experimental libraries",
                        "High-throughput enterprise architectural patterns",
                        "Advanced memory profiling and latency benchmarking"
                    ],
                    estimated_hours=6.0,
                )
            )

        req_skills = job.required_skills or ["Modern Software Engineering"]
        primary_req = req_skills[0]
        topics.append(
            RevisionTopicItem(
                topic=f"Mastery of {primary_req} for Production Systems",
                priority="High",
                source_basis="Job Requirement",
                rationale=f"{primary_req} is explicitly listed as a non-negotiable core skill for {job.job_title} at {job.company}.",
                recommended_focus_areas=[
                    f"Advanced features, memory architecture, and concurrency paradigms in {primary_req}",
                    f"Standard enterprise design patterns and idiomatic structuring in {primary_req}",
                    f"Comprehensive automated testing, mocking, and CI/CD validation in {primary_req}"
                ],
                estimated_hours=6.0,
            )
        )

        domain = job.domain or "Distributed Software Systems"
        topics.append(
            RevisionTopicItem(
                topic=f"{domain} System Architecture & Scalability Fundamentals",
                priority="High",
                source_basis="Expected Technical Knowledge",
                rationale=f"Foundational architectural and distributed systems knowledge expected of candidates interviewing for {domain} roles.",
                recommended_focus_areas=[
                    "Scalability fundamentals: horizontal vs vertical partitioning, load balancing, and caching",
                    "Database optimization: indexing execution plans, connection pooling, and CAP theorem trade-offs",
                    "API contracts: idempotent REST/gRPC endpoints, rate limiting, and observability"
                ],
                estimated_hours=8.0,
            )
        )

        if candidate.projects:
            proj = candidate.projects[0]
            title = proj.get("title") if isinstance(proj, dict) else getattr(proj, "title", "Featured Technical Project")
            techs = proj.get("technologies") or proj.get("technologies_used") if isinstance(proj, dict) else (getattr(proj, "technologies", []) or getattr(proj, "technologies_used", []))
            tech_phrase = ", ".join(techs[:3]) if techs else "core technologies"

            topics.append(
                RevisionTopicItem(
                    topic=f"Technical Defense & Deep-Dive into '{title}'",
                    priority="High",
                    source_basis="Candidate Project & Experience",
                    rationale=f"Interviewers will probe architecture decisions, trade-offs, and metrics of '{title}' to verify claimed project experience.",
                    recommended_focus_areas=[
                        f"Formulating crisp STAR stories detailing the architecture and design of '{title}'",
                        f"Justifying why {tech_phrase} was selected over competing alternatives",
                        "Articulating concrete performance benchmarks, query latencies, and scalability limits"
                    ],
                    estimated_hours=4.0,
                )
            )
        else:
            cand_skills = self._extract_candidate_verified_skills(candidate)
            highlight_skill = cand_skills[0] if cand_skills else "Software Engineering"
            topics.append(
                RevisionTopicItem(
                    topic=f"Practical Defense of Hands-On Experience with {highlight_skill}",
                    priority="Medium",
                    source_basis="Candidate Project & Experience",
                    rationale=f"Preparing comprehensive technical narratives around practical coursework and laboratory implementations using {highlight_skill}.",
                    recommended_focus_areas=[
                        f"Structuring STAR narratives detailing problem-solving with {highlight_skill}",
                        "Explaining algorithmic approaches implemented in academic projects",
                        "Articulating lessons learned and refactoring choices made during development"
                    ],
                    estimated_hours=4.0,
                )
            )

        return topics

    def generate_prep_plan(
        self,
        job: StandardJobPosting,
        candidate: CandidateProfile,
        questions_per_category: int = 2,
        skill_gap_summary: Optional[Dict[str, Any]] = None,
        use_llm: bool = False,
    ) -> InterviewPrepResponse:
        q_count = max(1, min(5, questions_per_category))

        gap_analysis = None
        if not skill_gap_summary:
            gap_analysis = self.skill_gap_agent.analyze_gap(candidate=candidate, job=job, use_llm=use_llm)
            readiness_level = gap_analysis.readiness_level
            all_gaps = gap_analysis.all_gaps
        else:
            readiness_level = skill_gap_summary.get("readiness_level", "High Readiness")
            raw_gaps = skill_gap_summary.get("all_gaps", [])
            all_gaps = []
            for g in raw_gaps:
                if isinstance(g, SkillGapItem):
                    all_gaps.append(g)
                elif isinstance(g, dict):
                    all_gaps.append(SkillGapItem.model_validate(g))

        tech_qs = self._generate_technical_questions(job, candidate, q_count)
        resume_qs = self._generate_resume_based_questions(job, candidate, q_count)
        proj_qs = self._generate_project_based_questions(job, candidate, q_count)
        role_qs = self._generate_role_specific_questions(job, candidate, q_count)
        hr_qs = self._generate_hr_general_questions(job, candidate, q_count)

        questions_by_category = {
            InterviewQuestionCategory.TECHNICAL.value: tech_qs,
            InterviewQuestionCategory.RESUME_BASED.value: resume_qs,
            InterviewQuestionCategory.PROJECT_BASED.value: proj_qs,
            InterviewQuestionCategory.ROLE_SPECIFIC.value: role_qs,
            InterviewQuestionCategory.HR_GENERAL.value: hr_qs,
        }

        all_questions = tech_qs + resume_qs + proj_qs + role_qs + hr_qs
        revision_topics = self._generate_revision_topics(job, candidate, all_gaps)

        strategy = [
            f"1. Target high-priority skill gaps and job requirements for {job.job_title} at {job.company}.",
            "2. Master technical and architectural defenses for all highlighted resume projects.",
            "3. Deepen foundational knowledge across system design, scalability, and database patterns.",
            "4. Formulate structured STAR responses for behavioral and role-specific operational scenarios.",
            "5. Execute interactive mock interview sessions to test conciseness and technical accuracy."
        ]

        return InterviewPrepResponse(
            job_id=job.id,
            job_title=job.job_title,
            company=job.company,
            candidate_name=candidate.candidate_name or "Candidate",
            domain=job.domain or "Software Engineering",
            readiness_level=readiness_level,
            preparation_strategy=strategy,
            questions_by_category=questions_by_category,
            all_questions=all_questions,
            revision_topics=revision_topics,
            generation_mode="grounded_deterministic",
        )

    def start_mock_interview(
        self,
        job: StandardJobPosting,
        candidate: CandidateProfile,
        num_questions: int = 5,
        focus_categories: Optional[List[InterviewQuestionCategory]] = None,
        use_llm: bool = False,
    ) -> MockInterviewStartResponse:
        prep_plan = self.generate_prep_plan(
            job=job,
            candidate=candidate,
            questions_per_category=max(2, (num_questions + 4) // 5),
            use_llm=use_llm,
        )

        selected_questions: List[InterviewQuestionItem] = []

        if focus_categories:
            focus_cat_values = {fc.value if hasattr(fc, "value") else str(fc) for fc in focus_categories}
            for q in prep_plan.all_questions:
                if q.category.value in focus_cat_values:
                    selected_questions.append(q)
                if len(selected_questions) >= num_questions:
                    break

        if len(selected_questions) < num_questions:
            for q in prep_plan.all_questions:
                if q not in selected_questions:
                    selected_questions.append(q)
                if len(selected_questions) >= num_questions:
                    break

        selected_questions = selected_questions[:num_questions]
        session_id = f"mock_{uuid.uuid4().hex[:12]}"

        self._sessions[session_id] = {
            "session_id": session_id,
            "job": job,
            "candidate": candidate,
            "questions": selected_questions,
            "current_index": 0,
            "evaluations": [],
            "is_completed": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        instructions = (
            "Welcome to your interactive mock interview. Provide detailed, well-structured answers using the "
            "STAR technique (Situation, Task, Action, Result) for behavioral or project questions, and articulate "
            "clear architectural trade-offs, code conventions, and performance considerations for technical questions."
        )

        return MockInterviewStartResponse(
            session_id=session_id,
            job_id=job.id,
            job_title=job.job_title,
            company=job.company,
            total_questions=len(selected_questions),
            current_question_index=0,
            current_question=selected_questions[0],
            instructions=instructions,
        )

    def evaluate_mock_answer(
        self,
        session_id: str,
        answer: str,
        use_llm: bool = False,
    ) -> MockInterviewAnswerResponse:
        if session_id not in self._sessions:
            raise ValueError(f"Mock interview session '{session_id}' not found.")

        session = self._sessions[session_id]

        if session["is_completed"]:
            last_idx = min(session["current_index"], len(session["questions"]) - 1)
            last_q = session["questions"][last_idx]
            last_eval = session["evaluations"][-1]["evaluation"] if session["evaluations"] else {}
            return MockInterviewAnswerResponse(
                session_id=session_id,
                question_answered=last_q,
                evaluation=AnswerEvaluation.model_validate(last_eval),
                is_completed=True,
                next_question=None,
                overall_session_summary=session.get("overall_session_summary"),
            )

        current_idx = session["current_index"]
        question = session["questions"][current_idx]

        words = [w for w in answer.strip().split() if w]
        wc = len(words)
        ans_lower = answer.lower()

        star_indicators = [
            "situation", "task", "action", "result", "because", "implemented", "optimized",
            "measured", "designed", "metric", "latency", "throughput", "scaled", "debugged",
            "trade-off", "architecture", "resolved", "improved", "monitored"
        ]
        matched_star = [w for w in star_indicators if w in ans_lower]

        topic_words = [w for w in re.findall(r"\w+", question.target_skill_or_topic.lower()) if len(w) > 2]
        matched_topic = [w for w in topic_words if w in ans_lower]

        missing_concepts = [
            p for p in question.key_talking_points
            if not any(w in ans_lower for w in re.findall(r"\w+", p.lower()) if len(w) > 3)
        ]
        if not missing_concepts:
            missing_concepts = ["Edge-case error handling and automated recovery", "Long-term monitoring, alerting, and telemetry"]

        if wc < 25:
            score = round(max(2.0, min(4.5, 2.0 + wc * 0.1)), 1)
            verdict = "Needs Improvement"
            strengths = [f"Directly acknowledged the topic of {question.target_skill_or_topic}"] if wc > 10 else ["Initial answer recorded"]
            improvements = [
                "Significantly expand your explanation with technical specificity and concrete architecture choices",
                "Structure your answer using the STAR methodology (Situation, Task, Action, Result)",
                "Mention concrete trade-offs, operational failure modes, and quantifiable metrics"
            ]
        elif wc < 65:
            base = 5.0 + min(1.5, len(matched_star) * 0.3) + min(1.0, len(matched_topic) * 0.5)
            score = round(min(7.4, base), 1)
            verdict = "Good"
            strengths = [
                f"Clearly addressed the core subject matter regarding {question.target_skill_or_topic}",
                "Demonstrated foundational technical understanding of relevant engineering patterns",
            ]
            if matched_star:
                strengths.append(f"Included structured reasoning elements ({', '.join(matched_star[:2])})")
            improvements = [
                "Deepen technical rigor by referencing concrete libraries, concurrency primitives, or benchmarks",
                "Quantify performance improvements and trade-offs rather than stating general conclusions"
            ]
        else:
            base = 7.5 + min(1.5, len(matched_star) * 0.25) + min(1.0, len(matched_topic) * 0.4)
            score = round(min(9.8, base), 1)
            verdict = "Strong"
            strengths = [
                f"Comprehensive and rigorous answer demonstrating deep familiarity with {question.target_skill_or_topic}",
                "Effectively utilized structured engineering reasoning and articulated practical trade-offs",
                "Directly connected architecture choices to production-grade reliability and latency metrics"
            ]
            improvements = [
                "Maintain high signal-to-noise ratio and executive conciseness during time-limited technical screens",
                "Proactively highlight distributed system edge cases, network partition handling, or telemetry"
            ]

        talking_pt = question.key_talking_points[0] if question.key_talking_points else "production scalability"
        suggested_better_answer = (
            f"In my previous work with {question.target_skill_or_topic}, I encountered a high-throughput requirement demanding sub-50ms p95 latency. "
            f"I architected a decoupled service layer adhering to {talking_pt}, implementing asynchronous task queuing, robust connection pooling, and comprehensive regression testing. "
            f"As a result, we successfully sustained peak loads without memory leakage or degradation, validating our architectural trade-offs."
        )

        follow_up_tip = f"Expect the interviewer to probe deeper into {question.target_skill_or_topic} failure modes, concurrency edge cases, or how your design scales under 10x traffic."

        evaluation = AnswerEvaluation(
            score=score,
            verdict=verdict,
            strengths=strengths,
            improvements=improvements,
            missing_key_concepts=missing_concepts[:3],
            suggested_better_answer=suggested_better_answer,
            follow_up_tip=follow_up_tip,
        )

        session["evaluations"].append({
            "question_id": question.question_id,
            "question": question.question,
            "answer": answer,
            "evaluation": evaluation.model_dump(),
        })

        session["current_index"] += 1
        is_completed = session["current_index"] >= len(session["questions"])
        session["is_completed"] = is_completed

        next_question = None if is_completed else session["questions"][session["current_index"]]
        overall_session_summary = None

        if is_completed:
            scores = [e["evaluation"]["score"] for e in session["evaluations"]]
            avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0
            perf_level = "Strong Candidate" if avg_score >= 7.5 else ("Promising Candidate" if avg_score >= 5.5 else "Needs Further Practice")

            overall_session_summary = {
                "total_questions_answered": len(session["evaluations"]),
                "average_score": avg_score,
                "performance_level": perf_level,
                "verdicts_breakdown": {
                    "Strong": sum(1 for e in session["evaluations"] if e["evaluation"]["verdict"] == "Strong"),
                    "Good": sum(1 for e in session["evaluations"] if e["evaluation"]["verdict"] == "Good"),
                    "Needs Improvement": sum(1 for e in session["evaluations"] if e["evaluation"]["verdict"] == "Needs Improvement"),
                },
                "overall_feedback": f"Completed mock interview session for {session['job'].job_title} at {session['job'].company}. Performance rating: {perf_level} ({avg_score}/10).",
                "recommended_next_steps": [
                    "Review identified missing key concepts and recommended focus areas",
                    "Practice 2-minute timed STAR responses for complex project deep dives",
                    "Review the generated revision topics before live technical rounds"
                ],
            }
            session["overall_session_summary"] = overall_session_summary

        return MockInterviewAnswerResponse(
            session_id=session_id,
            question_answered=question,
            evaluation=evaluation,
            is_completed=is_completed,
            next_question=next_question,
            overall_session_summary=overall_session_summary,
        )
