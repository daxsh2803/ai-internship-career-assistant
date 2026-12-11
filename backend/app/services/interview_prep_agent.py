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
from app.services.optimized_prompts import build_interview_prep_llm_prompt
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
        "question": "How do Python's memory model and GIL affect CPU-bound vs. IO-bound concurrency design?",
        "difficulty": "Medium",
        "why_asked": "Tests Python runtime internals and concurrency trade-offs.",
        "preparation_guidance": [
            "Contrast reference counting vs. generational GC",
            "Compare asyncio (IO-bound) vs. multiprocessing (CPU-bound)"
        ],
        "key_talking_points": [
            "GIL serializes native bytecode per process",
            "AsyncIO event loops scale non-blocking IO cleanly"
        ],
        "common_pitfalls": [
            "Claiming threads accelerate CPU-bound math in CPython"
        ]
    },
    "fastapi": {
        "question": "How do Pydantic and Starlette power request validation, DI, and async routing in FastAPI?",
        "difficulty": "Medium",
        "why_asked": "Evaluates modern async Python API architecture.",
        "preparation_guidance": [
            "Compare async def (event loop) vs. def (threadpool)",
            "Trace Depends() scope for DB session lifecycle"
        ],
        "key_talking_points": [
            "Starlette handles ASGI routing and middleware",
            "Pydantic v2 validates schemas in Rust"
        ],
        "common_pitfalls": [
            "Running blocking IO directly inside async def routes"
        ]
    },
    "docker": {
        "question": "How do you optimize Docker images for minimal size, layer caching, and container security?",
        "difficulty": "Medium",
        "why_asked": "Tests containerization hygiene and CI/CD speed.",
        "preparation_guidance": [
            "Use multi-stage builds to strip build toolchains",
            "Order Dockerfile instructions by change frequency"
        ],
        "key_talking_points": [
            "Copy lockfiles before source code for layer reuse",
            "Run non-root users on slim/distroless images"
        ],
        "common_pitfalls": [
            "Copying entire repo before installing dependencies"
        ]
    },
    "postgresql": {
        "question": "How do you diagnose slow PostgreSQL queries and choose between B-tree, GIN, or partitioning?",
        "difficulty": "Hard",
        "why_asked": "Evaluates SQL query tuning and indexing strategy.",
        "preparation_guidance": [
            "Read EXPLAIN ANALYZE scan costs and buffer hits",
            "Match B-tree (ranges) vs. GIN (JSONB/arrays)"
        ],
        "key_talking_points": [
            "Spot Seq Scan vs. Index Scan bottlenecks",
            "Balance read speed against write amplification"
        ],
        "common_pitfalls": [
            "Over-indexing write-heavy tables without profiling"
        ]
    },
    "kafka": {
        "question": "How do Kafka partitions, consumer groups, and idempotent producers ensure throughput and fault tolerance?",
        "difficulty": "Hard",
        "why_asked": "Tests distributed event-streaming architecture.",
        "preparation_guidance": [
            "Map partition ownership within consumer groups",
            "Explain offset commits, retries, and DLQs"
        ],
        "key_talking_points": [
            "Ordering is guaranteed per partition, not globally",
            "Idempotent producers prevent duplicate retries"
        ],
        "common_pitfalls": [
            "Assuming global message order across partitions"
        ]
    },
    "c++": {
        "question": "How do RAII, smart pointers, and move semantics prevent leaks and copies in low-latency C++?",
        "difficulty": "Hard",
        "why_asked": "Assesses systems memory safety and performance.",
        "preparation_guidance": [
            "Contrast unique_ptr, shared_ptr, and weak_ptr",
            "Show how std::move transfers buffer ownership"
        ],
        "key_talking_points": [
            "RAII binds resource cleanup to scope lifetime",
            "Contiguous storage boosts CPU cache locality"
        ],
        "common_pitfalls": [
            "Using moved-from objects or cyclic shared_ptr"
        ]
    },
    "machine learning": {
        "question": "How do you prevent data leakage and overfitting when training ML or deep learning models?",
        "difficulty": "Medium",
        "why_asked": "Validates statistical rigor and evaluation hygiene.",
        "preparation_guidance": [
            "Fit scalers/encoders strictly inside training folds",
            "Apply early stopping, dropout, and L1/L2 tuning"
        ],
        "key_talking_points": [
            "Prevent target leakage prior to train/val split",
            "Track precision-recall vs. accuracy on imbalanced sets"
        ],
        "common_pitfalls": [
            "Normalizing the full dataset before splitting"
        ]
    },
    "rest apis": {
        "question": "How do you design idempotent, backward-compatible REST APIs with cursor pagination and rate limiting?",
        "difficulty": "Medium",
        "why_asked": "Assesses API reliability and contract evolution.",
        "preparation_guidance": [
            "Use Idempotency-Key headers for safe retries",
            "Compare cursor vs. offset pagination at scale"
        ],
        "key_talking_points": [
            "Cursor pagination avoids drift on live inserts",
            "Return HTTP 429 with Retry-After on throttling"
        ],
        "common_pitfalls": [
            "Deep OFFSET scans degrading large table queries"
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
                    question=f"What architectural trade-offs, bottlenecks, and debugging workflows matter most when using {skill_choice} in production?",
                    target_skill_or_topic=skill_choice,
                    why_asked=f"Evaluates practical depth and debugging in {skill_choice}.",
                    preparation_guidance=[
                        f"Review core runtime behavior and failure modes of {skill_choice}",
                        "Prepare a concrete debugging scenario with measured results"
                    ],
                    key_talking_points=[
                        f"Design trade-offs in {skill_choice}",
                        "Profiling, observability, and error handling"
                    ],
                    common_pitfalls=[
                        "Textbook definitions without production context"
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
                    question=f"Your resume highlights {top_skill}. Describe a hard problem you solved with {top_skill} and the measurable outcome.",
                    target_skill_or_topic=top_skill,
                    why_asked=f"Verifies hands-on {top_skill} claims on your resume.",
                    preparation_guidance=[
                        "Anchor to one real repo/project implementation",
                        "Cite latency, accuracy, or reliability gains"
                    ],
                    key_talking_points=[
                        "Constraint/bottleneck and chosen design",
                        "Quantified impact"
                    ],
                    common_pitfalls=[
                        "Vague summaries lacking concrete engineering details"
                    ],
                )
            )

        questions.append(
            InterviewQuestionItem(
                question_id=f"Q-RESUME-{len(questions) + 1:02d}",
                category=InterviewQuestionCategory.RESUME_BASED,
                difficulty="Medium",
                question=f"How have your {degree} studies at {uni} shaped how you approach systems and algorithm trade-offs?",
                target_skill_or_topic=degree,
                why_asked="Evaluates CS fundamentals applied to practical engineering.",
                preparation_guidance=[
                    "Link OS, DBMS, or DSA concepts to real code decisions",
                    "Explain a complexity optimization you made"
                ],
                key_talking_points=[
                    "Time/space trade-offs in production paths",
                    "Applying systems theory to maintainability"
                ],
                common_pitfalls=[
                    "Over-engineering simple modules with heavy abstractions"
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
                    question=f"How do you handle automated testing and CI validation when building with {second_skill}?",
                    target_skill_or_topic=second_skill,
                    why_asked="Checks testing discipline and code quality practices.",
                    preparation_guidance=[
                        "Outline unit, integration, and fixture mocking",
                        "Describe CI checks run on every PR"
                    ],
                    key_talking_points=[
                        "Isolated automated test suites (e.g. pytest)",
                        "Regression prevention via CI gates"
                    ],
                    common_pitfalls=[
                        "Relying only on manual testing"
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
                    question=f"Looking back at your {fallback_skill} work, what architectural choice would you refactor today?",
                    target_skill_or_topic=fallback_skill,
                    why_asked="Assesses technical reflection and maturity.",
                    preparation_guidance=[
                        "Pick a realistic scale or modularity limitation",
                        "Explain the cleaner refactor cleanly"
                    ],
                    key_talking_points=[
                        "Initial constraint vs. hindsight lesson",
                        "Concrete refactoring plan"
                    ],
                    common_pitfalls=[
                        "Claiming past designs had zero flaws"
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
                tech_str = ", ".join(techs[:3]) if techs else "your chosen stack"

                questions.append(
                    InterviewQuestionItem(
                        question_id=f"Q-PROJ-{len(questions) + 1:02d}",
                        category=InterviewQuestionCategory.PROJECT_BASED,
                        difficulty="Hard",
                        question=f"In '{title}', why did you select {tech_str}, and what trade-offs did that stack introduce?",
                        target_skill_or_topic=title,
                        why_asked=f"Probes architecture judgment in '{title}'.",
                        preparation_guidance=[
                            "Contrast chosen stack with rejected alternatives",
                            "Note operational costs or constraints accepted"
                        ],
                        key_talking_points=[
                            "Requirements-driven tech choice",
                            "Latency vs. complexity trade-offs"
                        ],
                        common_pitfalls=[
                            "Saying you picked tools only for familiarity"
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
                        question=f"If '{title}' grew to 100x traffic and data volume, what would bottleneck first and how would you redesign it?",
                        target_skill_or_topic=title,
                        why_asked=f"Tests scalability instincts on '{title}'.",
                        preparation_guidance=[
                            "Identify the hot DB query or synchronous path",
                            "Propose caching, async queues, or partitioning"
                        ],
                        key_talking_points=[
                            "DB indexing, pooling, and Redis/queue offloading",
                            "Stateless horizontal scaling"
                        ],
                        common_pitfalls=[
                            "Assuming vertical scaling alone fixes bottlenecks"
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
                    question=f"Walk through a tough bug or concurrency issue in '{proj_name}' and how you traced it.",
                    target_skill_or_topic=proj_name,
                    why_asked="Assesses systematic root-cause debugging.",
                    preparation_guidance=[
                        "Share reproduction steps and diagnostic tools",
                        "Explain the permanent fix and regression test"
                    ],
                    key_talking_points=[
                        "Log/profiler isolation of root cause",
                        "Preventive test added post-fix"
                    ],
                    common_pitfalls=[
                        "Trial-and-error edits without diagnosing why"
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

        resp1 = resp_list[0] if resp_list else f"building reliable {domain} services"
        questions.append(
            InterviewQuestionItem(
                question_id=f"Q-ROLE-{len(questions) + 1:02d}",
                category=InterviewQuestionCategory.ROLE_SPECIFIC,
                difficulty="Hard",
                question=f"For {job.job_title} at {job.company} ({resp1}), how would you ramp up and ship safely in your first month?",
                target_skill_or_topic=job.job_title,
                why_asked=f"Evaluates onboarding velocity and role fit at {job.company}.",
                preparation_guidance=[
                    "Outline learn -> ship small win -> iterate plan",
                    "Note stakeholder alignment and code reviews"
                ],
                key_talking_points=[
                    "Fast codebase/test setup and small scoped PRs",
                    "Clarifying requirements early with mentors"
                ],
                common_pitfalls=[
                    "Proposing rewrites before learning system context"
                ],
            )
        )

        questions.append(
            InterviewQuestionItem(
                question_id=f"Q-ROLE-{len(questions) + 1:02d}",
                category=InterviewQuestionCategory.ROLE_SPECIFIC,
                difficulty="Hard",
                question=f"At {job.company}, how do you balance fast iteration with reliability and security in {domain}?",
                target_skill_or_topic=domain,
                why_asked="Checks engineering rigor under delivery pressure.",
                preparation_guidance=[
                    "Use clean interfaces, feature flags, and CI tests",
                    "Keep prototypes modular without accruing debt"
                ],
                key_talking_points=[
                    "Feature flags decouple deploy from release",
                    "Automated tests and lint/SAST checks in PRs"
                ],
                common_pitfalls=[
                    "Skipping tests to ship faster"
                ],
            )
        )

        while len(questions) < count:
            questions.append(
                InterviewQuestionItem(
                    question_id=f"Q-ROLE-{len(questions) + 1:02d}",
                    category=InterviewQuestionCategory.ROLE_SPECIFIC,
                    difficulty="Medium",
                    question=f"How would you instrument metrics, logs, and traces for {domain} services at {job.company}?",
                    target_skill_or_topic=domain,
                    why_asked="Assesses production observability instincts.",
                    preparation_guidance=[
                        "Reference Latency, Traffic, Errors, Saturation",
                        "Mention structured logging and OpenTelemetry"
                    ],
                    key_talking_points=[
                        "Actionable SLO alerts avoiding fatigue",
                        "Correlated request IDs across service hops"
                    ],
                    common_pitfalls=[
                        "Relying on unstructured print logs"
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
                question=f"Why {job.company}, and how does this {job.job_title} internship fit your engineering goals?",
                target_skill_or_topic=f"Motivation ({job.company})",
                why_asked=f"Checks genuine alignment with {job.company}.",
                preparation_guidance=[
                    f"Connect your past work to {job.company}'s {job.domain} problems",
                    "Show curiosity and ownership"
                ],
                key_talking_points=[
                    f"Specific interest in {job.company}'s tech stack",
                    "Growth goals aligned with team impact"
                ],
                common_pitfalls=[
                    "Generic copy-paste answers usable for any company"
                ],
            )
        )

        questions.append(
            InterviewQuestionItem(
                question_id=f"Q-HR-{len(questions) + 1:02d}",
                category=InterviewQuestionCategory.HR_GENERAL,
                difficulty="Medium",
                question="Tell me about a technical disagreement with a peer and how you resolved it constructively.",
                target_skill_or_topic="Collaboration & Conflict Resolution",
                why_asked="Assesses communication and data-driven teamwork.",
                preparation_guidance=[
                    "Use STAR focusing on objective benchmarks",
                    "Show respect and commitment to team consensus"
                ],
                key_talking_points=[
                    "Evaluated trade-offs with small PoC or data",
                    "Aligned collaboratively without friction"
                ],
                common_pitfalls=[
                    "Blaming teammates or claiming zero disagreements"
                ],
            )
        )

        while len(questions) < count:
            questions.append(
                InterviewQuestionItem(
                    question_id=f"Q-HR-{len(questions) + 1:02d}",
                    category=InterviewQuestionCategory.HR_GENERAL,
                    difficulty="Medium",
                    question="Describe a tight deadline or unexpected blocker. How did you triage and communicate?",
                    target_skill_or_topic="Time Management & Ownership",
                    why_asked="Evaluates resilience and stakeholder communication.",
                    preparation_guidance=[
                        "Highlight early communication and scope triage",
                        "Explain follow-up fix to prevent recurrence"
                    ],
                    key_talking_points=[
                        "Flagged risk early with revised milestones",
                        "Delivered core scope reliably"
                    ],
                    common_pitfalls=[
                        "Hiding blockers until the deadline passed"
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
                    topic=f"Bridge Gap: {top_gap.item_name}",
                    priority="High",
                    source_basis="Skill Gap",
                    rationale=top_gap.importance_for_role or f"Core requirement for {job.job_title}.",
                    recommended_focus_areas=[
                        f"Core idioms and runtime mechanics of {top_gap.item_name}",
                        f"Small integrated demo using {top_gap.item_name}"
                    ],
                    estimated_hours=8.0,
                )
            )
        elif other_gaps:
            gap = other_gaps[0]
            topics.append(
                RevisionTopicItem(
                    topic=f"Reinforce: {gap.item_name}",
                    priority="Medium",
                    source_basis="Skill Gap",
                    rationale=gap.importance_for_role or f"Supports {job.job_title} delivery.",
                    recommended_focus_areas=[
                        f"Hands-on patterns and config in {gap.item_name}",
                        "Testing and debugging edge cases"
                    ],
                    estimated_hours=5.0,
                )
            )
        else:
            domain = job.domain or "Software Engineering"
            topics.append(
                RevisionTopicItem(
                    topic=f"Stretch Depth: Advanced {domain}",
                    priority="Medium",
                    source_basis="Skill Gap",
                    rationale=f"All baseline requirements met; polish advanced {domain} trade-offs for {job.company}.",
                    recommended_focus_areas=[
                        "High-throughput architecture patterns",
                        "Profiling and latency benchmarking"
                    ],
                    estimated_hours=6.0,
                )
            )

        req_skills = job.required_skills or ["Modern Software Engineering"]
        primary_req = req_skills[0]
        topics.append(
            RevisionTopicItem(
                topic=f"Core Mastery: {primary_req}",
                priority="High",
                source_basis="Job Requirement",
                rationale=f"Mandatory primary skill for {job.job_title} at {job.company}.",
                recommended_focus_areas=[
                    f"Concurrency, internals, and idioms in {primary_req}",
                    f"Automated testing and patterns in {primary_req}"
                ],
                estimated_hours=6.0,
            )
        )

        domain = job.domain or "Distributed Software Systems"
        topics.append(
            RevisionTopicItem(
                topic=f"{domain} Architecture & Scale",
                priority="High",
                source_basis="Expected Technical Knowledge",
                rationale=f"Core system design expectations for {domain} interviews.",
                recommended_focus_areas=[
                    "Scaling, caching, load balancing, and DB indexing",
                    "Idempotent APIs, rate limits, and observability"
                ],
                estimated_hours=8.0,
            )
        )

        if candidate.projects:
            proj = candidate.projects[0]
            title = proj.get("title") if isinstance(proj, dict) else getattr(proj, "title", "Featured Project")
            techs = proj.get("technologies") or proj.get("technologies_used") if isinstance(proj, dict) else (getattr(proj, "technologies", []) or getattr(proj, "technologies_used", []))
            tech_phrase = ", ".join(techs[:3]) if techs else "core stack"

            topics.append(
                RevisionTopicItem(
                    topic=f"Project Deep-Dive: '{title}'",
                    priority="High",
                    source_basis="Candidate Project & Experience",
                    rationale=f"Prepare to defend trade-offs and metrics for '{title}'.",
                    recommended_focus_areas=[
                        f"Concise STAR walkthrough justifying {tech_phrase}",
                        "Concrete latency/throughput benchmarks and scaling limits"
                    ],
                    estimated_hours=4.0,
                )
            )
        else:
            cand_skills = self._extract_candidate_verified_skills(candidate)
            highlight_skill = cand_skills[0] if cand_skills else "Software Engineering"
            topics.append(
                RevisionTopicItem(
                    topic=f"Practical Proof: {highlight_skill}",
                    priority="Medium",
                    source_basis="Candidate Project & Experience",
                    rationale=f"Prepare concrete coursework and lab examples using {highlight_skill}.",
                    recommended_focus_areas=[
                        f"STAR stories highlighting {highlight_skill}",
                        "Design decisions and debugging outcomes"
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
            f"1. Close priority gaps and core requirements for {job.job_title} at {job.company}.",
            "2. Prepare concise STAR defenses for top resume projects.",
            "3. Review system design scalability, caching, and SQL indexing.",
            "4. Run mock interview rounds to sharpen technical conciseness."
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
