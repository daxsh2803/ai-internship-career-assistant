import asyncio
import os
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.api.v1.endpoints.career_agents import (
    chat_with_career_assistant,
    delete_assistant_session,
    get_assistant_session_history,
)
from app.models.m3_schemas import (
    AssistantIntent,
    AssistantSessionHistoryResponse,
    CareerAssistantChatRequest,
    CareerAssistantChatResponse,
)
from app.schemas.matching import CandidateProfile
from app.services.career_assistant import ConversationalCareerAssistant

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

def test_multi_turn_context_retention_flow():
    assistant = ConversationalCareerAssistant.get_instance("data/jobs/internships_curated.json")
    candidate = get_sample_candidate()

    res1 = assistant.chat(
        candidate=candidate,
        message="Recommend AI and backend internships for my profile",
    )
    assert isinstance(res1, CareerAssistantChatResponse)
    assert res1.detected_intent == AssistantIntent.RECOMMEND_INTERNSHIPS
    assert len(res1.referenced_jobs) >= 3
    assert res1.turn_number == 1
    assert "JobResumeMatchingAgent" in res1.agents_invoked
    assert res1.context_snapshot.get("active_job_id") is not None

    session_id = res1.session_id
    active_job_id = res1.context_snapshot["active_job_id"]

    res2 = assistant.chat(
        candidate=candidate,
        message="Why is the first one a good match?",
        session_id=session_id,
    )
    assert isinstance(res2, CareerAssistantChatResponse)
    assert res2.detected_intent == AssistantIntent.EXPLAIN_MATCH
    assert res2.context_snapshot.get("active_job_id") == active_job_id
    assert "JobResumeMatchingAgent" in res2.agents_invoked
    assert "Match Score Breakdown" in res2.reply
    assert res2.turn_number == 2

    res3 = assistant.chat(
        candidate=candidate,
        message="What are my skill gaps for it?",
        session_id=session_id,
    )
    assert isinstance(res3, CareerAssistantChatResponse)
    assert res3.detected_intent == AssistantIntent.EXPLAIN_SKILL_GAPS
    assert res3.context_snapshot.get("active_job_id") == active_job_id
    assert "SkillGapAgent" in res3.agents_invoked
    assert "Skill Gap Analysis" in res3.reply
    assert res3.turn_number == 3

    res4 = assistant.chat(
        candidate=candidate,
        message="Help me customize my resume for this role",
        session_id=session_id,
    )
    assert isinstance(res4, CareerAssistantChatResponse)
    assert res4.detected_intent == AssistantIntent.CUSTOMIZE_APPLICATION
    assert res4.context_snapshot.get("active_job_id") == active_job_id
    assert "ResumeCoverLetterCustomizationAgent" in res4.agents_invoked
    assert "Tailored Application Package" in res4.reply
    assert res4.turn_number == 4

    res5 = assistant.chat(
        candidate=candidate,
        message="Give me an interview prep plan for it",
        session_id=session_id,
    )
    assert isinstance(res5, CareerAssistantChatResponse)
    assert res5.detected_intent == AssistantIntent.GENERATE_INTERVIEW_PREP
    assert res5.context_snapshot.get("active_job_id") == active_job_id
    assert "InterviewPreparationAgent" in res5.agents_invoked
    assert "Interview Preparation Blueprint" in res5.reply
    assert res5.turn_number == 5

    history_res = assistant.get_session_history(session_id)
    assert isinstance(history_res, AssistantSessionHistoryResponse)
    assert len(history_res.messages) == 10
    assert history_res.active_job_id == active_job_id

    print("[PASSED] test_multi_turn_context_retention_flow: 5-turn context retention, pronoun resolution, and agent dispatch verified.")

def test_comparison_and_decision_support_flow():
    assistant = ConversationalCareerAssistant.get_instance("data/jobs/internships_curated.json")
    candidate = get_sample_candidate()

    res_init = assistant.chat(
        candidate=candidate,
        message="Recommend the best machine learning internships",
    )
    session_id = res_init.session_id

    res_cmp = assistant.chat(
        candidate=candidate,
        message="Compare the top two internships",
        session_id=session_id,
    )
    assert isinstance(res_cmp, CareerAssistantChatResponse)
    assert res_cmp.detected_intent == AssistantIntent.COMPARE_INTERNSHIPS
    assert len(res_cmp.referenced_jobs) == 2
    assert "Side-by-Side Comparison" in res_cmp.reply
    assert "Overall Match Score" in res_cmp.reply

    res_dec = assistant.chat(
        candidate=candidate,
        message="Should I apply to it now or upskill first?",
        session_id=session_id,
    )
    assert isinstance(res_dec, CareerAssistantChatResponse)
    assert res_dec.detected_intent == AssistantIntent.APPLICATION_DECISION_SUPPORT
    assert "Application Decision Verdict" in res_dec.reply
    assert "Recommendation:" in res_dec.reply

    res_up = assistant.chat(
        candidate=candidate,
        message="What skills or projects should I build to improve my employability?",
        session_id=session_id,
    )
    assert isinstance(res_up, CareerAssistantChatResponse)
    assert res_up.detected_intent == AssistantIntent.SUGGEST_EMPLOYABILITY_IMPROVEMENTS
    assert "Targeted Employability & Portfolio Roadmap" in res_up.reply
    assert "Recommended Portfolio Projects" in res_up.reply

    print("[PASSED] test_comparison_and_decision_support_flow: Comparison, decision verdict, and upskilling roadmap verified.")

def test_job_requirements_lookup_and_grounding():
    assistant = ConversationalCareerAssistant.get_instance("data/jobs/internships_curated.json")
    candidate = get_sample_candidate()

    res = assistant.chat(
        candidate=candidate,
        message="What are the requirements, responsibilities, and stipend for job_001?",
    )
    assert isinstance(res, CareerAssistantChatResponse)
    assert res.detected_intent == AssistantIntent.ANSWER_JOB_REQUIREMENTS
    assert "Google" in res.reply
    assert "job_001" in res.reply
    assert "Required Technical Skills" in res.reply
    assert "Stipend" in res.reply
    assert len(res.referenced_jobs) == 1
    assert res.referenced_jobs[0]["job_id"] == "job_001"

    print("[PASSED] test_job_requirements_lookup_and_grounding: Exact job specs and zero-hallucination grounding verified.")

def test_fastapi_endpoints():
    candidate = get_sample_candidate()

    chat_req = CareerAssistantChatRequest(
        message="Recommend internships for my profile",
        resume_data=candidate,
    )
    chat_res = asyncio.run(chat_with_career_assistant(chat_req, db=None))
    assert isinstance(chat_res, CareerAssistantChatResponse)
    assert chat_res.session_id
    assert chat_res.detected_intent == AssistantIntent.RECOMMEND_INTERNSHIPS

    sid = chat_res.session_id

    hist_res = asyncio.run(get_assistant_session_history(sid))
    assert isinstance(hist_res, AssistantSessionHistoryResponse)
    assert hist_res.session_id == sid
    assert len(hist_res.messages) == 2

    del_res = asyncio.run(delete_assistant_session(sid))
    assert del_res["status"] == "deleted"
    assert del_res["session_id"] == sid

    print("[PASSED] test_fastapi_endpoints: Verified /assistant/chat, GET session, and DELETE session.")

def run_all_tests():
    print("=" * 80)
    print("MILESTONE 3 - STEP M3.4 CONVERSATIONAL CAREER ASSISTANT TEST SUITE")
    print("=" * 80)
    test_multi_turn_context_retention_flow()
    test_comparison_and_decision_support_flow()
    test_job_requirements_lookup_and_grounding()
    test_fastapi_endpoints()
    print("=" * 80)
    print("ALL M3.4 CAREER ASSISTANT TESTS COMPLETED SUCCESSFULLY!")
    print("=" * 80)

if __name__ == "__main__":
    run_all_tests()
