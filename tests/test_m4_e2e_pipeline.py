from datetime import date, timedelta
from pathlib import Path
import sys
from fastapi.testclient import TestClient
import pymupdf
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.main import app  # noqa: E402
from app.models.m3_schemas import GapCategory  # noqa: E402
from app.models.m4_schemas import ApplicationStage, InterviewStatus  # noqa: E402
from app.services.application_tracker_service import ApplicationTrackerService  # noqa: E402


def build_synthetic_resume_pdf() -> bytes:
    """Create a deterministic, self-contained in-memory PDF resume using PyMuPDF."""
    doc = pymupdf.open()
    page = doc.new_page()
    lines = [
        "Daksh Singh",
        "daksh.singh@iiitk.ac.in | +91 98765 43210",
        "",
        "EDUCATION",
        "Indian Institute of Technology",
        "B.Tech in Computer Science and Engineering | Batch 2022-2026 | CGPA: 3.85",
        "",
        "TECHNICAL SKILLS",
        "Python, C++, FastAPI, Docker, PostgreSQL, LangChain, PyTorch, Redis, Linux, Git",
        "",
        "PROJECTS",
        "AI Lawyer Chatbot & RAG Engine | Python, FastAPI, LangChain, PostgreSQL",
        "- Architected a retrieval-augmented generation pipeline with hybrid search and FastAPI endpoints.",
        "Distributed Search Engine | C++, Docker, Linux",
        "- Engineered multi-threaded indexing pipelines in C++ with Docker containerization.",
    ]
    y = 60
    for line in lines:
        if line:
            page.insert_text((50, y), line, fontsize=10)
        y += 16
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.fixture
def isolated_e2e_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "e2e_tracker.db"
    monkeypatch.setenv("APPLICATION_TRACKER_DB_PATH", str(db_file))
    ApplicationTrackerService._instances.clear()
    with TestClient(app) as client:
        yield client, db_file
    ApplicationTrackerService._instances.clear()


def test_complete_9_step_student_workflow(isolated_e2e_client):
    client, db_file = isolated_e2e_client

    # Step 1: Candidate profile setup via PDF resume upload
    pdf_bytes = build_synthetic_resume_pdf()
    parse_res = client.post(
        "/api/v1/agents/parse-resume",
        files={"file": ("daksh_resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert parse_res.status_code == 200
    parsed_profile = parse_res.json()
    assert parsed_profile["candidate_name"] == "Daksh Singh"
    assert parsed_profile["university_name"]
    assert len(parsed_profile["educations"]) >= 1
    extracted_skill_names = {
        (s["name"] if isinstance(s, dict) else s).lower()
        for s in parsed_profile["skills"]
    }
    for expected_skill in ("python", "fastapi", "docker", "langchain", "pytorch"):
        assert expected_skill in extracted_skill_names, (
            f"Expected parsed skill '{expected_skill}' missing from {extracted_skill_names}"
        )
    assert len(parsed_profile["projects"]) >= 2

    # Step 2: Internship retrieval via M2 Hybrid RAG semantic search
    top_skills_query = ", ".join(
        (s["name"] if isinstance(s, dict) else s) for s in parsed_profile["skills"][:6]
    )
    rag_res = client.post(
        "/api/v1/jobs/semantic-search",
        json={
            "query": f"Python Generative AI LangChain FastAPI intern with {top_skills_query}",
            "top_k": 5,
            "use_reranker": True,
        },
    )
    assert rag_res.status_code == 200
    rag_data = rag_res.json()
    assert rag_data["total_matches"] == 5
    assert len(rag_data["results"]) == 5
    assert rag_data["results"][0]["relevance_score"] > 0

    # Step 3: 5-facet Job-Resume Matching on curated jobs using parsed student profile
    match_res = client.post(
        "/api/v1/jobs/match",
        json={
            "candidate_profile": parsed_profile,
            "top_k": 5,
            "use_llm_reasoning": False,
        },
    )
    assert match_res.status_code == 200
    match_data = match_res.json()
    assert len(match_data["results"]) == 5
    scores = [item["overall_match_score"] for item in match_data["results"]]
    assert scores == sorted(scores, reverse=True)
    top_match = match_data["results"][0]
    top_job = top_match["job"]
    assert top_match["reasoning"] and len(top_match["reasoning"]) > 20
    assert top_match["score_breakdown"]["required_skills_score"] >= 0

    # Step 4: Skill Gap Analysis consuming parsed profile + top matched internship
    gap_res = client.post(
        "/api/v1/agents/skill-gap",
        json={
            "job_id": top_job["id"],
            "resume_data": parsed_profile,
            "use_llm": False,
        },
    )
    assert gap_res.status_code == 200
    gap_data = gap_res.json()
    assert gap_data["job_id"] == top_job["id"]
    assert 0.0 <= gap_data["overall_readiness_score"] <= 100.0
    assert gap_data["readiness_level"]
    assert len(gap_data["personalized_action_plan"]) > 0

    # Step 5: Resume & Cover Letter Customization + Interactive Refinement
    custom_res = client.post(
        "/api/v1/agents/customize-application",
        json={
            "job_id": top_job["id"],
            "resume_data": parsed_profile,
            "tone": "professional",
            "use_llm": False,
        },
    )
    assert custom_res.status_code == 200
    custom_data = custom_res.json()
    tailored_resume_md = custom_data["tailored_resume"]["tailored_resume_markdown"]
    cover_letter_md = custom_data["cover_letter"]["full_cover_letter"]
    assert "Daksh Singh" in tailored_resume_md
    assert top_job["company"] in cover_letter_md

    refine_res = client.post(
        "/api/v1/agents/customize-application/refine",
        json={
            "material_type": "cover_letter",
            "target_section": "cover_letter",
            "job_id": top_job["id"],
            "current_content": cover_letter_md,
            "feedback": "Highlight my Docker and FastAPI experience more prominently",
            "resume_data": parsed_profile,
            "use_llm": False,
        },
    )
    assert refine_res.status_code == 200
    refine_data = refine_res.json()
    refined_cover_letter = refine_data["refined_content"]
    assert refined_cover_letter != cover_letter_md
    assert refine_data["grounding_preserved"] is True
    assert len(refine_data["rejected_unsupported_requests"]) == 0

    # Step 6: Interview Preparation + Stateful Mock Interview Start & Answer Evaluation
    prep_res = client.post(
        "/api/v1/agents/interview-prep",
        json={
            "job_id": top_job["id"],
            "resume_data": parsed_profile,
            "questions_per_category": 2,
            "use_llm": False,
        },
    )
    assert prep_res.status_code == 200
    prep_data = prep_res.json()
    assert len(prep_data["questions_by_category"]) == 5
    assert len(prep_data["revision_topics"]) > 0

    mock_start_res = client.post(
        "/api/v1/agents/interview-prep/mock/start",
        json={
            "job_id": top_job["id"],
            "resume_data": parsed_profile,
            "num_questions": 3,
            "use_llm": False,
        },
    )
    assert mock_start_res.status_code == 200
    mock_start_data = mock_start_res.json()
    mock_session_id = mock_start_data["session_id"]
    assert mock_start_data["total_questions"] == 3

    eval_res = client.post(
        "/api/v1/agents/interview-prep/mock/evaluate",
        json={
            "session_id": mock_session_id,
            "answer": (
                "In my AI Lawyer Chatbot & RAG Engine, I used Python, FastAPI, and LangChain "
                "with hybrid search and Docker containers to keep retrieval latency low."
            ),
            "use_llm": False,
        },
    )
    assert eval_res.status_code == 200
    eval_data = eval_res.json()
    assert eval_data["evaluation"]["score"] > 0
    assert eval_data["is_completed"] is False
    assert eval_data["next_question"] is not None

    # Step 7: Application Tracking, Material Attachment, Stage Transitions, Dashboard & Reminders
    deadline_soon = (date.today() + timedelta(days=2)).isoformat()
    create_app_res = client.post(
        "/api/v1/tracker/applications",
        json={
            "job_id": top_job["id"],
            "company_name": top_job["company"],
            "role_title": top_job["job_title"],
            "job_description": top_job["job_description"],
            "location": top_job["location"],
            "deadline_date": deadline_soon,
            "match_score": round(top_match["overall_match_score"], 1),
            "status": ApplicationStage.SAVED.value,
        },
    )
    assert create_app_res.status_code == 201
    tracked_id = create_app_res.json()["id"]
    assert db_file.exists()

    mat_res = client.post(
        f"/api/v1/tracker/applications/{tracked_id}/materials",
        json={
            "tailored_resume_markdown": tailored_resume_md,
            "cover_letter_markdown": refined_cover_letter,
        },
    )
    assert mat_res.status_code == 200
    assert mat_res.json()["tailored_resume_markdown"] == tailored_resume_md
    assert mat_res.json()["cover_letter_markdown"] == refined_cover_letter

    tr_applied = client.patch(
        f"/api/v1/tracker/applications/{tracked_id}/status",
        json={"new_stage": ApplicationStage.APPLIED.value, "note": "Submitted tailored package"},
    )
    assert tr_applied.status_code == 200
    assert tr_applied.json()["applied_date"] == date.today().isoformat()

    interview_soon = (date.today() + timedelta(days=1)).isoformat()
    upd_iv = client.patch(
        f"/api/v1/tracker/applications/{tracked_id}",
        json={
            "status": ApplicationStage.INTERVIEW_SCHEDULED.value,
            "status_note": "Technical interview booked",
            "interview_date": interview_soon,
            "interview_round": "Technical",
            "interview_status": InterviewStatus.SCHEDULED.value,
        },
    )
    assert upd_iv.status_code == 200
    assert len(upd_iv.json()["stage_history"]) == 3
    assert upd_iv.json()["tailored_resume_markdown"] == tailored_resume_md
    assert upd_iv.json()["cover_letter_markdown"] == refined_cover_letter

    dash = client.get("/api/v1/tracker/dashboard").json()
    assert dash["total_applications"] == 1
    assert dash["active_applications"] == 1
    assert dash["interviews_scheduled_count"] == 1
    assert dash["stage_breakdown"][ApplicationStage.INTERVIEW_SCHEDULED.value] == 1

    rem = client.get("/api/v1/tracker/reminders?window_days=7").json()
    assert len(rem["scheduled_interviews"]) == 1
    assert rem["scheduled_interviews"][0]["application_id"] == tracked_id
    assert rem["scheduled_interviews"][0]["urgency"] == "urgent"


def test_cross_agent_consistency_and_zero_hallucination(isolated_e2e_client):
    client, _ = isolated_e2e_client

    backend_ai_profile = {
        "candidate_name": "Daksh Singh",
        "email": "daksh@example.com",
        "university_name": "Indian Institute of Technology",
        "degree_major": "B.Tech in Computer Science and Engineering",
        "gpa": 3.85,
        "graduation_year": 2026,
        "skills": ["Python", "FastAPI", "Docker", "PostgreSQL", "LangChain", "PyTorch"],
        "projects": [
            {
                "title": "AI Lawyer Chatbot & RAG Engine",
                "technologies": ["Python", "FastAPI", "LangChain", "PostgreSQL"],
                "description": "Built a hybrid RAG engine and REST API in Python.",
            }
        ],
        "work_experiences": [],
        "certifications": [],
    }

    # Evaluate against job_027 (Vercel Frontend Intern requiring TypeScript, React, Next.js, Tailwind)
    stretch_job_id = "job_027"

    match_res = client.post(
        "/api/v1/jobs/match",
        json={"candidate_profile": backend_ai_profile, "top_k": 50, "domain": "Full-Stack Web & Applications"},
    )
    assert match_res.status_code == 200
    target_match = next(
        (m for m in match_res.json()["results"] if m["job"]["id"] == stretch_job_id),
        None,
    )
    assert target_match is not None
    matched_skills_lower = {s.lower() for s in target_match["matched_skills"]}

    gap_res = client.post(
        "/api/v1/agents/skill-gap",
        json={"job_id": stretch_job_id, "resume_data": backend_ai_profile, "use_llm": False},
    )
    assert gap_res.status_code == 200
    gap_data = gap_res.json()

    # Context preserved without dropping skills
    candidate_facet_skills = {
        s.lower() for s in gap_data["dimension_comparison"]["candidate"]["technical_skills"]
    }
    for own_skill in ("python", "fastapi", "docker", "postgresql", "langchain", "pytorch"):
        assert own_skill in candidate_facet_skills

    # No contradictory recommendations: skills verified matched in MatchingAgent are NOT flagged critical_missing
    critical_missing_names = {
        g["item_name"].lower()
        for g in gap_data["gaps_by_category"][GapCategory.CRITICAL_MISSING_SKILLS.value]
    }
    assert matched_skills_lower.isdisjoint(critical_missing_names)
    assert "typescript" in critical_missing_names or "react" in critical_missing_names

    # Customizer zero-hallucination on stretch role: unowned skills (TypeScript/React/Next.js)
    # must NOT appear in highlighted_skills or tailored_resume_markdown
    custom_res = client.post(
        "/api/v1/agents/customize-application",
        json={"job_id": stretch_job_id, "resume_data": backend_ai_profile, "use_llm": False},
    )
    assert custom_res.status_code == 200
    custom_data = custom_res.json()
    highlighted_lower = {s.lower() for s in custom_data["tailored_resume"]["highlighted_skills"]}
    for forbidden in ("typescript", "react", "next.js", "tailwind css"):
        assert forbidden not in highlighted_lower
    assert "typescript" not in custom_data["tailored_resume"]["tailored_resume_markdown"].lower()

    # Interactive refinement MUST reject unverified/unowned skills (Rust, Kubernetes)
    resume_md = custom_data["tailored_resume"]["tailored_resume_markdown"]
    refine_reject_res = client.post(
        "/api/v1/agents/customize-application/refine",
        json={
            "material_type": "resume",
            "job_id": stretch_job_id,
            "current_content": resume_md,
            "feedback": "Add Rust and Kubernetes expertise to my skills section",
            "resume_data": backend_ai_profile,
            "use_llm": False,
        },
    )
    assert refine_reject_res.status_code == 200
    ref_reject = refine_reject_res.json()
    assert len(ref_reject["rejected_unsupported_requests"]) >= 2
    assert "rust" not in ref_reject["refined_content"].lower()
    assert "kubernetes" not in ref_reject["refined_content"].lower()

    # Interview Prep and Career Assistant preserve exact candidate & job context
    prep_res = client.post(
        "/api/v1/agents/interview-prep",
        json={"job_id": stretch_job_id, "resume_data": backend_ai_profile, "use_llm": False},
    )
    assert prep_res.status_code == 200
    assert prep_res.json()["candidate_name"] == "Daksh Singh"
    assert prep_res.json()["job_id"] == stretch_job_id

    chat_res = client.post(
        "/api/v1/agents/assistant/chat",
        json={
            "message": f"What are my skill gaps for {stretch_job_id}?",
            "resume_data": backend_ai_profile,
            "selected_job_id": stretch_job_id,
            "use_llm": False,
        },
    )
    assert chat_res.status_code == 200
    chat_data = chat_res.json()
    assert chat_data["context_snapshot"]["active_job_id"] == stretch_job_id
    assert "Infosys" in chat_data["reply"]
