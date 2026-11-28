import asyncio
import os
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.api.v1.endpoints.career_agents import (
    evaluate_mock_interview_answer,
    generate_interview_prep,
    start_mock_interview,
)
from app.models.m3_schemas import (
    InterviewPrepRequest,
    InterviewPrepResponse,
    InterviewQuestionCategory,
    MockInterviewAnswerRequest,
    MockInterviewAnswerResponse,
    MockInterviewStartRequest,
    MockInterviewStartResponse,
)
from app.schemas.matching import CandidateProfile
from app.services.interview_prep_agent import InterviewPreparationAgent

def get_sample_candidate() -> CandidateProfile:
    return CandidateProfile(
        candidate_name="Daksh Singh",
        email="daksh.singh@example.com",
        phone="+91-9876543210",
        university_name="Indian Institute of Technology",
        degree_major="B.Tech in Computer Science and Engineering",
        gpa=3.85,
        graduation_year=2026,
        batch="2022-2026",
        skills=[
            "Python",
            "C++",
            "FastAPI",
            "Docker",
            "PostgreSQL",
            "LangChain",
            "PyTorch",
            "Redis",
            "Kafka",
            "Linux",
            "Git",
            "REST APIs",
        ],
        educations=[
            {
                "institution_name": "Indian Institute of Technology",
                "degree": "B.Tech",
                "major": "Computer Science and Engineering",
                "graduation_year": 2026,
                "gpa": 3.85,
            }
        ],
        projects=[
            {
                "title": "Distributed Search Engine",
                "technologies": ["C++", "Kafka", "Docker", "Linux"],
                "description": "Engineered high-throughput distributed indexing pipeline with fault tolerance and low latency queries.",
            },
            {
                "title": "AI Lawyer Chatbot & RAG Engine",
                "technologies": ["Python", "FastAPI", "LangChain", "PostgreSQL"],
                "description": "Architected domain-specific retrieval-augmented generation engine with hybrid search and vector embeddings.",
            },
            {
                "title": "Interview Sandbox",
                "technologies": ["React", "Node.js", "Redis", "WebSockets"],
                "description": "Constructed real-time collaborative code editor and execution sandbox with WebSocket synchronization.",
            },
        ],
        work_experiences=[
            {
                "company_name": "Tech Corp Labs",
                "role_title": "Software Engineering Intern",
                "start_date": "2024-05",
                "end_date": "2024-08",
                "description": "Implemented microservice APIs and event ingestion pipelines using FastAPI and Kafka.",
                "technologies_used": ["Python", "FastAPI", "Kafka", "Docker"],
            }
        ],
        certifications=["AWS Certified Solutions Architect - Associate"],
    )

def test_interview_prep_strong_match_role():
    agent = InterviewPreparationAgent.get_instance("data/jobs/internships_curated.json")
    candidate = get_sample_candidate()
    job = agent.all_jobs["job_001"]

    prep = agent.generate_prep_plan(
        job=job,
        candidate=candidate,
        questions_per_category=2,
    )

    assert isinstance(prep, InterviewPrepResponse)
    assert prep.job_id == "job_001"
    assert prep.job_title == job.job_title
    assert prep.company == job.company
    assert prep.candidate_name == candidate.candidate_name
    assert prep.generation_mode == "grounded_deterministic"
    assert len(prep.preparation_strategy) >= 4

    expected_categories = {
        InterviewQuestionCategory.TECHNICAL.value,
        InterviewQuestionCategory.RESUME_BASED.value,
        InterviewQuestionCategory.PROJECT_BASED.value,
        InterviewQuestionCategory.ROLE_SPECIFIC.value,
        InterviewQuestionCategory.HR_GENERAL.value,
    }

    assert set(prep.questions_by_category.keys()) == expected_categories

    for cat_name, q_list in prep.questions_by_category.items():
        assert len(q_list) == 2, f"Category {cat_name} does not have exactly 2 questions"
        for q in q_list:
            assert q.question_id
            assert q.question
            assert q.difficulty in ["Easy", "Medium", "Hard"]
            assert q.target_skill_or_topic
            assert q.why_asked
            assert len(q.preparation_guidance) > 0
            assert len(q.key_talking_points) > 0
            assert len(q.common_pitfalls) > 0

    assert len(prep.all_questions) == 10

    print("[PASSED] test_interview_prep_strong_match_role: Verified 5 question categories and structured question item fields.")

def test_revision_topics_coverage_and_stretch_role():
    agent = InterviewPreparationAgent.get_instance("data/jobs/internships_curated.json")
    candidate = get_sample_candidate()
    job = agent.all_jobs["job_001"]

    prep = agent.generate_prep_plan(
        job=job,
        candidate=candidate,
        questions_per_category=2,
    )

    assert len(prep.revision_topics) >= 4
    covered_bases = {rt.source_basis for rt in prep.revision_topics}
    required_bases = {
        "Skill Gap",
        "Job Requirement",
        "Expected Technical Knowledge",
        "Candidate Project & Experience",
    }
    assert required_bases.issubset(covered_bases), f"Missing source bases: {required_bases - covered_bases}"

    for rt in prep.revision_topics:
        assert rt.topic
        assert rt.priority in ["High", "Medium", "Low"]
        assert rt.rationale
        assert len(rt.recommended_focus_areas) >= 2
        assert rt.estimated_hours > 0

    stretch_job = agent.all_jobs["job_026"]
    stretch_prep = agent.generate_prep_plan(
        job=stretch_job,
        candidate=candidate,
        questions_per_category=1,
    )
    stretch_bases = {rt.source_basis for rt in stretch_prep.revision_topics}
    assert required_bases.issubset(stretch_bases)
    assert len(stretch_prep.all_questions) == 5

    print("[PASSED] test_revision_topics_coverage_and_stretch_role: Verified all 4 source bases across strong match and stretch roles.")

def test_mock_interview_session_lifecycle():
    agent = InterviewPreparationAgent.get_instance("data/jobs/internships_curated.json")
    candidate = get_sample_candidate()
    job = agent.all_jobs["job_001"]

    start_res = agent.start_mock_interview(
        job=job,
        candidate=candidate,
        num_questions=3,
    )

    assert isinstance(start_res, MockInterviewStartResponse)
    assert start_res.total_questions == 3
    assert start_res.current_question_index == 0
    assert start_res.current_question is not None
    assert start_res.session_id.startswith("mock_")
    assert len(start_res.instructions) > 0

    session_id = start_res.session_id

    short_answer = "I used Python and some libraries to write scripts."
    ans_res_1 = agent.evaluate_mock_answer(
        session_id=session_id,
        answer=short_answer,
    )

    assert isinstance(ans_res_1, MockInterviewAnswerResponse)
    assert ans_res_1.evaluation.verdict == "Needs Improvement"
    assert ans_res_1.evaluation.score <= 4.5
    assert ans_res_1.is_completed is False
    assert ans_res_1.next_question is not None
    assert len(ans_res_1.evaluation.improvements) > 0
    assert len(ans_res_1.evaluation.suggested_better_answer) > 0

    medium_answer = (
        "In our project, the situation was handling high traffic because our API was bottlenecked. "
        "The task was optimizing query latency. The action I took was implementing Redis caching and "
        "database indexing. As a result, we improved response times significantly."
    )
    ans_res_2 = agent.evaluate_mock_answer(
        session_id=session_id,
        answer=medium_answer,
    )

    assert isinstance(ans_res_2, MockInterviewAnswerResponse)
    assert ans_res_2.evaluation.verdict in ["Good", "Strong"]
    assert ans_res_2.evaluation.score >= 5.0
    assert ans_res_2.is_completed is False
    assert ans_res_2.next_question is not None

    detailed_answer = (
        "In my project AI Lawyer Chatbot & RAG Engine, we faced an architecture bottleneck where high concurrent "
        "user queries caused significant vector search latency and memory saturation. My task was to architect a "
        "high-throughput retrieval pipeline while maintaining deterministic citation grounding. To resolve this, "
        "I implemented a hybrid retrieval strategy combining ChromaDB dense vector embeddings with BM25 sparse "
        "lexical search, orchestrated via FastAPI and LangChain. I designed connection pooling with PostgreSQL and "
        "integrated Redis for caching frequent embeddings. As a result, we reduced p95 latency by 68% to under 45ms "
        "and achieved zero hallucination on verified legal benchmarks. When balancing throughput against consistency, "
        "we made intentional trade-offs in index refresh intervals to optimize real-time serving."
    )
    ans_res_3 = agent.evaluate_mock_answer(
        session_id=session_id,
        answer=detailed_answer,
    )

    assert isinstance(ans_res_3, MockInterviewAnswerResponse)
    assert ans_res_3.evaluation.verdict == "Strong"
    assert ans_res_3.evaluation.score >= 7.5
    assert ans_res_3.is_completed is True
    assert ans_res_3.next_question is None
    assert ans_res_3.overall_session_summary is not None
    assert ans_res_3.overall_session_summary["total_questions_answered"] == 3
    assert ans_res_3.overall_session_summary["average_score"] > 0
    assert ans_res_3.overall_session_summary["performance_level"] in [
        "Strong Candidate",
        "Promising Candidate",
        "Needs Further Practice",
    ]

    print("[PASSED] test_mock_interview_session_lifecycle: Verified complete start -> evaluate -> complete lifecycle with scoring heuristics.")

def test_fastapi_endpoints():
    candidate = get_sample_candidate()

    prep_req = InterviewPrepRequest(
        job_id="job_001",
        resume_data=candidate,
        questions_per_category=2,
    )
    prep_res = asyncio.run(generate_interview_prep(prep_req, db=None))
    assert isinstance(prep_res, InterviewPrepResponse)
    assert prep_res.job_id == "job_001"
    assert prep_res.candidate_name == "Daksh Singh"
    assert len(prep_res.all_questions) == 10

    mock_req = MockInterviewStartRequest(
        job_id="job_001",
        resume_data=candidate,
        num_questions=3,
        focus_categories=[InterviewQuestionCategory.TECHNICAL, InterviewQuestionCategory.PROJECT_BASED],
    )
    start_res = asyncio.run(start_mock_interview(mock_req, db=None))
    assert isinstance(start_res, MockInterviewStartResponse)
    assert start_res.total_questions == 3
    assert start_res.current_question_index == 0

    answer_req = MockInterviewAnswerRequest(
        session_id=start_res.session_id,
        answer="I have used Python and FastAPI for several backend APIs with asynchronous route handlers and PostgreSQL connection pooling.",
    )
    ans_res = asyncio.run(evaluate_mock_interview_answer(answer_req))
    assert isinstance(ans_res, MockInterviewAnswerResponse)
    assert ans_res.session_id == start_res.session_id
    assert ans_res.evaluation.score > 0
    assert ans_res.evaluation.verdict in ["Good", "Strong", "Needs Improvement"]

    print("[PASSED] test_fastapi_endpoints: Verified /interview-prep, /mock/start, and /mock/evaluate endpoints.")

def run_all_tests():
    print("=" * 80)
    print("MILESTONE 3 - STEP M3.3 INTERVIEW PREPARATION AGENT TEST SUITE")
    print("=" * 80)
    test_interview_prep_strong_match_role()
    test_revision_topics_coverage_and_stretch_role()
    test_mock_interview_session_lifecycle()
    test_fastapi_endpoints()
    print("=" * 80)
    print("ALL M3.3 TESTS COMPLETED SUCCESSFULLY!")
    print("=" * 80)

if __name__ == "__main__":
    run_all_tests()
