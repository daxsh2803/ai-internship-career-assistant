from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
import tempfile
import time
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.models.m4_schemas import ApplicationStage, TrackedApplicationCreate, TrackedApplicationStatusUpdate  # noqa: E402
from app.schemas.matching import CandidateProfile, MatchRequest  # noqa: E402
from app.services.application_tracker_service import ApplicationTrackerService  # noqa: E402
from app.services.career_assistant import ConversationalCareerAssistant  # noqa: E402
from app.services.customization_agent import ResumeCoverLetterCustomizationAgent  # noqa: E402
from app.services.dataset_loader import DatasetLoaderService  # noqa: E402
from app.services.interview_prep_agent import InterviewPreparationAgent  # noqa: E402
from app.services.matching_agent import JobResumeMatchingAgent  # noqa: E402
from app.services.retrieval_service import HybridRetrievalService  # noqa: E402
from app.services.skill_gap_agent import SkillGapAgent  # noqa: E402


IN_DOMAIN_BENCHMARK = [
    {
        "track": "Backend/Python",
        "query": "Python FastAPI distributed backend systems PostgreSQL Redis Docker",
        "expected_domains": {"Backend & Distributed Systems"},
        "expected_skills": {"python", "fastapi", "docker", "postgresql", "redis"},
    },
    {
        "track": "Machine Learning/AI",
        "query": "Generative AI LLM fine-tuning LangChain PyTorch RAG retrieval",
        "expected_domains": {"AI / Machine Learning & GenAI"},
        "expected_skills": {"python", "langchain", "pytorch", "llms"},
    },
    {
        "track": "Frontend/React",
        "query": "React TypeScript Next.js Tailwind CSS frontend engineering UI",
        "expected_domains": {"Full-Stack Web & Applications"},
        "expected_skills": {"react", "typescript", "next.js", "tailwind css"},
    },
    {
        "track": "Data Engineering",
        "query": "Apache Spark PySpark SQL ETL Airflow data pipelines analytics",
        "expected_domains": {"Data Engineering & Analytics"},
        "expected_skills": {"spark", "sql", "python", "airflow", "postgresql"},
    },
    {
        "track": "Cloud/DevOps",
        "query": "AWS Kubernetes Terraform Docker CI/CD cloud infrastructure SRE",
        "expected_domains": {"Cloud, DevOps, Platform & SRE"},
        "expected_skills": {"aws", "docker", "kubernetes", "terraform", "ci/cd"},
    },
]

OUT_OF_DOMAIN_BENCHMARK = [
    "deep sea marine biologist scuba diver coral reef conservation",
    "michelin star french pastry chef sourdough croissant bakery",
    "certified pediatric orthopedic surgeon hospital residency",
]


def _estimate_payload_size(model_obj: Any) -> Dict[str, int]:
    serialized = (
        model_obj.model_dump_json()
        if hasattr(model_obj, "model_dump_json")
        else json.dumps(model_obj, default=str)
    )
    chars = len(serialized)
    return {
        "char_count": chars,
        "estimated_tokens": math.ceil(chars / 4),
    }


def run_benchmark() -> Dict[str, Any]:
    data_file = "data/jobs/internships_curated.json"
    vectorstore_dir = "data/vectorstore"

    loader = DatasetLoaderService.get_instance(data_file)
    retrieval = HybridRetrievalService.get_instance(data_file=data_file, vectorstore_dir=vectorstore_dir)
    matching_agent = JobResumeMatchingAgent.get_instance(data_file=data_file)
    skill_gap_agent = SkillGapAgent.get_instance(data_file=data_file)
    custom_agent = ResumeCoverLetterCustomizationAgent.get_instance(data_file=data_file)
    interview_agent = InterviewPreparationAgent.get_instance(data_file=data_file)
    assistant = ConversationalCareerAssistant.get_instance(data_file=data_file)

    # Warm-up one embedding/retrieval call so cold model load does not skew steady-state latencies
    _ = retrieval.search("Python FastAPI", top_k=3, use_reranker=True)

    # 1. RAG Metrics: Hit@1, Hit@5, MRR, Score Separation
    hit_1_count = 0
    hit_5_count = 0
    reciprocal_ranks: List[float] = []
    in_domain_top_scores: List[float] = []
    rag_latencies_ms: List[float] = []

    for item in IN_DOMAIN_BENCHMARK:
        t0 = time.perf_counter()
        res = retrieval.search(query=item["query"], top_k=5, use_reranker=True)
        rag_latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        if res.results:
            in_domain_top_scores.append(res.results[0].relevance_score)

        first_rel_rank = None
        for rank_idx, r in enumerate(res.results, start=1):
            job_skills = {s.lower() for s in (r.job.required_skills + r.job.preferred_skills)}
            is_relevant = (
                r.job.domain in item["expected_domains"]
                and bool(job_skills & item["expected_skills"])
            )
            if is_relevant and first_rel_rank is None:
                first_rel_rank = rank_idx
                break

        if first_rel_rank == 1:
            hit_1_count += 1
        if first_rel_rank is not None:
            hit_5_count += 1
            reciprocal_ranks.append(1.0 / first_rel_rank)
        else:
            reciprocal_ranks.append(0.0)

    out_domain_top_scores: List[float] = []
    for ood_q in OUT_OF_DOMAIN_BENCHMARK:
        ood_res = retrieval.search(query=ood_q, top_k=3, use_reranker=True)
        if ood_res.results:
            out_domain_top_scores.append(ood_res.results[0].relevance_score)

    mean_in = sum(in_domain_top_scores) / max(1, len(in_domain_top_scores))
    mean_out = sum(out_domain_top_scores) / max(1, len(out_domain_top_scores))

    # 2. Matching Agent Accuracy on Labeled Strong vs Weak Candidate-Job Pairs
    ai_candidate = CandidateProfile(
        candidate_name="Daksh Singh",
        degree_major="B.Tech in Computer Science and Engineering",
        university_name="Indian Institute of Technology",
        gpa=3.85,
        graduation_year=2026,
        skills=["Python", "FastAPI", "LangChain", "PyTorch", "Docker", "PostgreSQL", "LLMs", "Git"],
        projects=[
            {
                "title": "AI Lawyer Chatbot & RAG Engine",
                "technologies": ["Python", "FastAPI", "LangChain", "PostgreSQL"],
                "highlights": ["Built retrieval-augmented generation pipeline with hybrid search."],
            }
        ],
    )
    fe_candidate = CandidateProfile(
        candidate_name="Aarav Sharma",
        degree_major="B.Tech in Information Technology",
        university_name="NIT",
        gpa=3.75,
        graduation_year=2026,
        skills=["React", "TypeScript", "Next.js", "Tailwind CSS", "HTML5/CSS3", "Node.js", "Git"],
        projects=[
            {
                "title": "Next.js Collaborative Canvas",
                "technologies": ["React", "TypeScript", "Next.js", "Tailwind CSS"],
                "highlights": ["Built accessible real-time web interface."],
            }
        ],
    )

    labeled_pairs = [
        (ai_candidate, "job_001", "strong"),   # AI candidate -> Google GenAI Intern
        (ai_candidate, "job_027", "weak"),     # AI candidate -> Vercel Frontend Intern
        (fe_candidate, "job_027", "strong"),   # Frontend candidate -> Vercel Frontend Intern
        (fe_candidate, "job_001", "weak"),     # Frontend candidate -> Google GenAI Intern
    ]

    pair_correct = 0
    pair_details: List[Dict[str, Any]] = []
    match_latencies_ms: List[float] = []

    for cand, jid, expected_label in labeled_pairs:
        target_job = loader.get_posting_by_id(jid)
        t0 = time.perf_counter()
        m_res = matching_agent.match_jobs(
            MatchRequest(candidate_profile=cand, top_k=50, domain=target_job.domain if target_job else None)
        )
        match_latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        matched_entry = next((r for r in m_res.results if r.job.id == jid), None)
        score = matched_entry.overall_match_score if matched_entry else 0.0
        predicted = "strong" if score >= 65.0 else "weak"
        is_ok = predicted == expected_label
        if is_ok:
            pair_correct += 1
        pair_details.append(
            {
                "candidate": cand.candidate_name,
                "job_id": jid,
                "expected": expected_label,
                "predicted": predicted,
                "score": round(score, 2),
                "correct": is_ok,
            }
        )

    # 3. Per-Agent Response Latencies & Token/Char Estimates
    job_001 = loader.get_posting_by_id("job_001")

    t0 = time.perf_counter()
    full_match_res = matching_agent.match_jobs(MatchRequest(candidate_profile=ai_candidate, top_k=5))
    matching_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    gap_res = skill_gap_agent.analyze_gap(candidate=ai_candidate, job=job_001, use_llm=False)
    skill_gap_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    custom_res = custom_agent.customize_application(job=job_001, candidate=ai_candidate, use_llm=False)
    custom_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    prep_res = interview_agent.generate_prep_plan(job=job_001, candidate=ai_candidate, use_llm=False)
    interview_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    chat_res = assistant.chat(
        candidate=ai_candidate,
        message="What are my skill gaps for job_001?",
        selected_job_id="job_001",
        use_llm=False,
    )
    assistant_ms = (time.perf_counter() - t0) * 1000.0

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        tracker = ApplicationTrackerService(db_path=Path(tmp_dir) / "bench.db")
        t0 = time.perf_counter()
        created = tracker.create_application(
            TrackedApplicationCreate(
                job_id="job_001",
                company_name=job_001.company,
                role_title=job_001.job_title,
                status=ApplicationStage.SAVED,
            )
        )
        tracker.transition_status(
            created.id,
            TrackedApplicationStatusUpdate(new_stage=ApplicationStage.APPLIED, note="Benchmark"),
        )
        tracker.get_dashboard()
        tracker.get_reminders(7)
        tracker_ms = (time.perf_counter() - t0) * 1000.0

    payload_estimates = {
        "matching_agent": _estimate_payload_size(full_match_res),
        "skill_gap_agent": _estimate_payload_size(gap_res),
        "customization_agent": _estimate_payload_size(custom_res),
        "interview_prep_agent": _estimate_payload_size(prep_res),
        "career_assistant": _estimate_payload_size(chat_res),
    }
    total_chars = sum(v["char_count"] for v in payload_estimates.values())
    total_tokens = sum(v["estimated_tokens"] for v in payload_estimates.values())

    report: Dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_total_jobs": loader.get_total_count(),
        "rag_metrics": {
            "queries_evaluated": len(IN_DOMAIN_BENCHMARK),
            "hit_at_1": round(hit_1_count / len(IN_DOMAIN_BENCHMARK), 4),
            "hit_at_5": round(hit_5_count / len(IN_DOMAIN_BENCHMARK), 4),
            "mrr": round(sum(reciprocal_ranks) / len(IN_DOMAIN_BENCHMARK), 4),
            "mean_in_domain_top_score": round(mean_in, 4),
            "mean_out_of_domain_top_score": round(mean_out, 4),
            "score_separation": round(mean_in - mean_out, 4),
            "mean_query_latency_ms": round(sum(rag_latencies_ms) / len(rag_latencies_ms), 2),
        },
        "matching_accuracy": {
            "labeled_pairs_total": len(labeled_pairs),
            "labeled_pairs_correct": pair_correct,
            "accuracy": round(pair_correct / len(labeled_pairs), 4),
            "pairs": pair_details,
        },
        "agent_latency_ms": {
            "rag_semantic_search_mean_ms": round(sum(rag_latencies_ms) / len(rag_latencies_ms), 2),
            "matching_agent_ms": round(matching_ms, 2),
            "skill_gap_agent_ms": round(skill_gap_ms, 2),
            "customization_agent_ms": round(custom_ms, 2),
            "interview_prep_agent_ms": round(interview_ms, 2),
            "career_assistant_ms": round(assistant_ms, 2),
            "application_tracker_workflow_ms": round(tracker_ms, 2),
        },
        "payload_estimates": {
            "per_agent": payload_estimates,
            "total_pipeline_chars": total_chars,
            "total_pipeline_estimated_tokens": total_tokens,
        },
    }

    out_path = ROOT_DIR / "docs" / "m4_baseline_metrics.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("=" * 72)
    print("M4.2 BASELINE VALIDATION & BENCHMARK SUMMARY")
    print("=" * 72)
    print(f"RAG Hit@1: {report['rag_metrics']['hit_at_1']:.2%} | Hit@5: {report['rag_metrics']['hit_at_5']:.2%} | MRR: {report['rag_metrics']['mrr']:.4f}")
    print(
        f"Score Separation: In-Domain={report['rag_metrics']['mean_in_domain_top_score']:.4f} "
        f"vs Out-of-Domain={report['rag_metrics']['mean_out_of_domain_top_score']:.4f} "
        f"(Diff={report['rag_metrics']['score_separation']:.4f})"
    )
    print(
        f"Matching Pair Accuracy: {pair_correct}/{len(labeled_pairs)} ({report['matching_accuracy']['accuracy']:.2%})"
    )
    print("Agent Latencies (ms):", json.dumps(report["agent_latency_ms"]))
    print(
        f"Total Payload Size: {total_chars} chars (~{total_tokens} estimated tokens)"
    )
    print(f"Saved baseline report to: {out_path}")
    print("=" * 72)
    return report


if __name__ == "__main__":
    run_benchmark()
