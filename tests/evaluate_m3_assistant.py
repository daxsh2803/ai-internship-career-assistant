from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.models.m3_schemas import AssistantIntent, CareerAssistantChatResponse
from app.schemas.matching import CandidateProfile
from app.services.career_assistant import ConversationalCareerAssistant

def get_test_profiles() -> List[CandidateProfile]:
    p1 = CandidateProfile(
        candidate_name="Daksh Singh",
        email="daksh.singh@example.com",
        phone="+91-9876543210",
        university_name="Indian Institute of Technology",
        degree_major="B.Tech in Computer Science and Engineering",
        gpa=3.85,
        graduation_year=2026,
        skills=["Python", "C++", "FastAPI", "Docker", "PostgreSQL", "LangChain", "PyTorch", "Redis", "Kafka", "Linux", "Git", "REST APIs"],
        educations=[{"institution_name": "Indian Institute of Technology", "degree": "B.Tech", "major": "Computer Science and Engineering", "graduation_year": 2026}],
        projects=[
            {"title": "Distributed Search Engine", "technologies": ["C++", "Kafka", "Docker", "Linux"], "description": "High-throughput distributed indexing pipeline with fault tolerance."},
            {"title": "AI Lawyer Chatbot & RAG Engine", "technologies": ["Python", "FastAPI", "LangChain", "PostgreSQL"], "description": "Retrieval-augmented generation engine with hybrid search."},
        ],
        work_experiences=[{"company_name": "Tech Corp Labs", "role_title": "Software Engineering Intern", "technologies_used": ["Python", "FastAPI", "Docker"]}],
    )

    p2 = CandidateProfile(
        candidate_name="Aarav Sharma",
        email="aarav.sharma@example.com",
        phone="+91-9123456789",
        university_name="National Institute of Technology",
        degree_major="B.Tech in Information Technology",
        gpa=3.72,
        graduation_year=2026,
        skills=["React", "TypeScript", "Next.js", "Node.js", "Tailwind CSS", "JavaScript", "HTML", "CSS", "Git", "REST APIs"],
        educations=[{"institution_name": "National Institute of Technology", "degree": "B.Tech", "major": "Information Technology", "graduation_year": 2026}],
        projects=[
            {"title": "Real-time Collaboration Canvas", "technologies": ["React", "TypeScript", "WebSockets", "Node.js"], "description": "Interactive collaborative canvas supporting simultaneous edits."},
            {"title": "Design System Component Library", "technologies": ["React", "Tailwind CSS", "Storybook"], "description": "Accessible component library with dark mode support."},
        ],
    )

    p3 = CandidateProfile(
        candidate_name="Sneha Patel",
        email="sneha.patel@example.com",
        phone="+91-9988776655",
        university_name="Birla Institute of Technology and Science",
        degree_major="B.E. in Computer Science",
        gpa=3.91,
        graduation_year=2025,
        skills=["Python", "SQL", "Spark", "PySpark", "PostgreSQL", "AWS", "Airflow", "Docker", "Pandas", "NumPy", "Data Engineering"],
        educations=[{"institution_name": "Birla Institute of Technology and Science", "degree": "B.E.", "major": "Computer Science", "graduation_year": 2025}],
        projects=[
            {"title": "Petabyte-Scale Clickstream Pipeline", "technologies": ["Python", "Spark", "AWS", "PostgreSQL"], "description": "Scalable streaming ingestion and dimensional aggregation pipeline."},
        ],
    )

    return [p1, p2, p3]

DIALOGUE_SCRIPT = [
    ("Recommend top tech internships aligned with my skillset", AssistantIntent.RECOMMEND_INTERNSHIPS),
    ("Why is the first one a good match for me?", AssistantIntent.EXPLAIN_MATCH),
    ("What are my skill gaps for it?", AssistantIntent.EXPLAIN_SKILL_GAPS),
    ("What skills or projects should I build to improve my employability?", AssistantIntent.SUGGEST_EMPLOYABILITY_IMPROVEMENTS),
    ("Help me customize my resume for this role", AssistantIntent.CUSTOMIZE_APPLICATION),
    ("Give me an interview prep plan for it", AssistantIntent.GENERATE_INTERVIEW_PREP),
]

def evaluate_assistant():
    assistant = ConversationalCareerAssistant.get_instance("data/jobs/internships_curated.json")
    profiles = get_test_profiles()

    relevance_scores: List[float] = []
    personalization_scores: List[float] = []
    accuracy_scores: List[float] = []
    consistency_scores: List[float] = []
    rec_quality_scores: List[float] = []
    retention_scores: List[float] = []
    helpfulness_scores: List[float] = []

    profile_reports: List[Dict[str, Any]] = []

    for profile in profiles:
        session_id = None
        turn_records: List[Dict[str, Any]] = []
        active_job_tracker: List[str] = []
        scores_tracker: Dict[str, float] = {}

        for user_msg, expected_intent in DIALOGUE_SCRIPT:
            res: CareerAssistantChatResponse = assistant.chat(
                candidate=profile,
                message=user_msg,
                session_id=session_id,
            )
            session_id = res.session_id
            active_job_id = res.context_snapshot.get("active_job_id")
            if active_job_id:
                active_job_tracker.append(active_job_id)

            rel_score = 100.0 if res.detected_intent == expected_intent else 60.0
            relevance_scores.append(rel_score)

            reply_lower = res.reply.lower()
            name_mentioned = (profile.candidate_name.lower().split()[0] in reply_lower) or ("you" in reply_lower)
            skills_mentioned = any(s.lower() in reply_lower for s in profile.skills[:6])
            pers_score = 100.0 if (name_mentioned and skills_mentioned) else (85.0 if skills_mentioned else 70.0)
            personalization_scores.append(pers_score)

            all_jobs_valid = all(ref["job_id"] in assistant.all_jobs for ref in res.referenced_jobs)
            zero_hallucination = True
            for ref in res.referenced_jobs:
                actual_job = assistant.all_jobs.get(ref["job_id"])
                if actual_job and ref["job_title"] != actual_job.job_title:
                    zero_hallucination = False
            acc_score = 100.0 if (all_jobs_valid and zero_hallucination) else 50.0
            accuracy_scores.append(acc_score)

            if res.detected_intent == AssistantIntent.RECOMMEND_INTERNSHIPS:
                match_scores = [ref.get("match_score", 0.0) for ref in res.referenced_jobs]
                is_descending = match_scores == sorted(match_scores, reverse=True)
                has_strong = any(ref.get("match_score", 0.0) >= 70.0 for ref in res.referenced_jobs)
                q_score = 100.0 if (is_descending and has_strong) else 80.0
                rec_quality_scores.append(q_score)
                for ref in res.referenced_jobs:
                    scores_tracker[ref["job_id"]] = ref.get("match_score", 0.0)

            if res.detected_intent == AssistantIntent.EXPLAIN_MATCH:
                target_jid = active_job_id
                re_referenced_score = None
                for ref in res.referenced_jobs:
                    if ref["job_id"] == target_jid:
                        re_referenced_score = ref.get("match_score")
                if target_jid in scores_tracker and re_referenced_score is not None:
                    cons_score = 100.0 if abs(scores_tracker[target_jid] - re_referenced_score) < 0.01 else 70.0
                else:
                    cons_score = 100.0
                consistency_scores.append(cons_score)

            if len(active_job_tracker) > 1:
                ret_score = 100.0 if active_job_tracker[-1] == active_job_tracker[0] else 50.0
                retention_scores.append(ret_score)
            else:
                retention_scores.append(100.0)

            has_headings = "###" in res.reply
            has_bullets = "- " in res.reply or "1. " in res.reply
            has_follow_ups = len(res.suggested_follow_ups) >= 2
            help_score = 100.0 if (has_headings and has_bullets and has_follow_ups) else 80.0
            helpfulness_scores.append(help_score)

            turn_records.append({
                "turn": res.turn_number,
                "user_message": user_msg,
                "detected_intent": res.detected_intent.value,
                "expected_intent": expected_intent.value,
                "agents_invoked": res.agents_invoked,
                "active_job_id": active_job_id,
                "referenced_jobs_count": len(res.referenced_jobs),
                "metrics": {
                    "relevance": rel_score,
                    "personalization": pers_score,
                    "accuracy": acc_score,
                    "helpfulness": help_score,
                }
            })

        profile_reports.append({
            "candidate_name": profile.candidate_name,
            "session_id": session_id,
            "turns_evaluated": len(turn_records),
            "turns": turn_records,
        })

    def mean_pct(scores: List[float]) -> float:
        return round(sum(scores) / max(1, len(scores)), 1)

    avg_relevance = mean_pct(relevance_scores)
    avg_personalization = mean_pct(personalization_scores)
    avg_accuracy = mean_pct(accuracy_scores)
    avg_consistency = mean_pct(consistency_scores)
    avg_rec_quality = mean_pct(rec_quality_scores)
    avg_retention = mean_pct(retention_scores)
    avg_helpfulness = mean_pct(helpfulness_scores)

    metrics_summary = {
        "Response Relevance": avg_relevance,
        "Personalization": avg_personalization,
        "Accuracy": avg_accuracy,
        "Consistency": avg_consistency,
        "Quality of Career Recommendations": avg_rec_quality,
        "Context Retention": avg_retention,
        "Helpfulness of Explanations": avg_helpfulness,
    }

    overall_score = round(sum(metrics_summary.values()) / 7.0, 1)

    report_data = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "profiles_evaluated": len(profiles),
        "total_dialogue_turns": len(profiles) * len(DIALOGUE_SCRIPT),
        "overall_score": overall_score,
        "metrics": metrics_summary,
        "thresholds": {
            "Response Relevance": 85.0,
            "Personalization": 85.0,
            "Accuracy": 95.0,
            "Consistency": 90.0,
            "Quality of Career Recommendations": 85.0,
            "Context Retention": 90.0,
            "Helpfulness of Explanations": 85.0,
        },
        "per_profile_reports": profile_reports,
    }

    out_dir = Path("data/evaluation")
    out_dir.mkdir(parents=True, exist_ok=True)
    report_file = out_dir / "m3_assistant_eval_report.json"
    with open(report_file, "w", encoding="utf-8") as f:
        json.dump(report_data, f, indent=2)

    print("=" * 80)
    print("MILESTONE 3 - STEP M3.4: 7-METRIC CONVERSATIONAL CAREER ASSISTANT EVALUATION")
    print("=" * 80)
    print(f"{'Metric':<38} | {'Score':<7} | {'Status':<8} | {'Threshold':<9}")
    print("-" * 80)

    for metric_name, score in metrics_summary.items():
        thresh = report_data["thresholds"][metric_name]
        status_str = "PASSED" if score >= thresh else "FAILED"
        print(f"{metric_name:<38} | {score:>5.1f}% | {status_str:<8} | >={thresh:>4.1f}%")

    print("-" * 80)
    rating = "EXCELLENT" if overall_score >= 90.0 else ("GOOD" if overall_score >= 80.0 else "NEEDS IMPROVEMENT")
    print(f"Overall Career Assistant Performance Score: {overall_score:.1f}% ({rating})")
    print(f"Report saved to: {report_file.as_posix()}")
    print("=" * 80)

    return report_data

if __name__ == "__main__":
    evaluate_assistant()
