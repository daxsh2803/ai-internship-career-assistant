import asyncio
import os
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.api.v1.endpoints.career_agents import analyze_skill_gap
from app.models.m3_schemas import (
    GapCategory,
    SkillGapAnalysisRequest,
    SkillGapAnalysisResponse,
    SkillGapItem,
)
from app.schemas.matching import CandidateProfile
from app.services.dataset_loader import DatasetLoaderService
from app.services.skill_gap_agent import SkillGapAgent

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
                "highlights": ["High-throughput distributed indexing pipeline with fault tolerance."],
            },
            {
                "title": "AI Lawyer Chatbot & RAG Engine",
                "technologies": ["Python", "FastAPI", "LangChain", "PostgreSQL"],
                "highlights": ["Domain-specific retrieval-augmented generation engine with hybrid search."],
            },
            {
                "title": "Interview Sandbox",
                "technologies": ["React", "Node.js", "Redis", "WebSockets"],
                "highlights": ["Real-time collaborative code editor and execution sandbox."],
            },
        ],
        work_experiences=[
            {
                "company_name": "Tech Corp",
                "role_title": "Software Engineering Intern",
                "technologies_used": ["Python", "FastAPI", "Docker"],
                "bullets": ["Engineered RESTful microservices and containerized deployment pipelines."],
            }
        ],
        certifications=["AWS Certified Cloud Practitioner"],
    )

def test_skill_gap_strong_match_role():
    agent = SkillGapAgent.get_instance("data/jobs/internships_curated.json")
    candidate = get_sample_candidate()
    job = agent.all_jobs["job_001"]

    response = agent.analyze_gap(candidate, job)

    assert isinstance(response, SkillGapAnalysisResponse)
    assert response.job_id == "job_001"
    assert response.job_title == "Generative AI & LLM Engineering Intern"
    assert response.company == "Google"
    assert response.candidate_name == "Daksh Singh"
    assert 60.0 <= response.overall_readiness_score <= 100.0
    assert response.readiness_level in ["Ready to Apply", "Minor Gaps", "Moderate Upskilling Needed"]

    cats = response.gaps_by_category
    assert GapCategory.CRITICAL_MISSING_SKILLS.value in cats
    assert GapCategory.PARTIALLY_DEMONSTRATED_SKILLS.value in cats
    assert GapCategory.PREFERRED_SKILLS.value in cats
    assert GapCategory.EXPERIENCE_GAPS.value in cats
    assert GapCategory.QUALIFICATION_GAPS.value in cats

    assert len(response.all_gaps) > 0
    for gap in response.all_gaps:
        assert isinstance(gap, SkillGapItem)
        assert gap.item_name
        assert gap.category in GapCategory
        assert gap.severity in ["High", "Medium", "Low"]
        assert len(gap.importance_for_role) > 15
        assert len(gap.recommendation) > 20

    dim = response.dimension_comparison
    assert len(dim.candidate.technical_skills) > 0
    assert len(dim.candidate.projects) == 3
    assert len(dim.candidate.education) > 0
    assert len(dim.job.required_skills) == 4
    assert len(dim.job.responsibilities) > 0

    assert len(response.strengths_summary) > 0
    assert any("Python" in s or "technical" in s.lower() for s in response.strengths_summary)
    assert len(response.personalized_action_plan) > 0

    print("[PASSED] test_skill_gap_strong_match_role: Verified high readiness and grounded reasoning.")

def test_skill_gap_stretch_role():
    agent = SkillGapAgent.get_instance("data/jobs/internships_curated.json")
    candidate = get_sample_candidate()
    job = agent.all_jobs["job_027"]

    response = agent.analyze_gap(candidate, job)

    assert isinstance(response, SkillGapAnalysisResponse)
    assert response.job_id == "job_027"
    assert response.overall_readiness_score < 75.0
    assert response.readiness_level in ["Moderate Upskilling Needed", "Significant Preparation Needed", "Minor Gaps"]

    critical_items = [g.item_name for g in response.gaps_by_category[GapCategory.CRITICAL_MISSING_SKILLS.value]]
    partial_items = [g.item_name for g in response.gaps_by_category[GapCategory.PARTIALLY_DEMONSTRATED_SKILLS.value]]
    pref_items = [g.item_name for g in response.gaps_by_category[GapCategory.PREFERRED_SKILLS.value]]

    assert "TypeScript" in critical_items or "CSS3" in critical_items
    assert "React" in partial_items or "React" in critical_items

    has_nextjs = any("next" in item.lower() for item in pref_items + partial_items)
    assert has_nextjs

    assert len(response.gaps_by_category[GapCategory.EXPERIENCE_GAPS.value]) > 0

    for gap in response.all_gaps:
        rec = gap.recommendation.lower()
        assert "typescript" not in rec or "refactor" in rec or "project" in rec or "migrate" in rec

    print("[PASSED] test_skill_gap_stretch_role: Verified critical gaps, partial demonstration, and domain stretch.")

def test_skill_gap_fastapi_endpoint():
    candidate = get_sample_candidate()
    req = SkillGapAnalysisRequest(
        job_id="job_001",
        resume_data=candidate,
        use_llm=False,
    )

    response = asyncio.run(analyze_skill_gap(req, db=None))
    assert isinstance(response, SkillGapAnalysisResponse)
    assert response.job_id == "job_001"
    assert response.candidate_name == "Daksh Singh"
    assert len(response.all_gaps) > 0
    print("[PASSED] test_skill_gap_fastapi_endpoint: Executed analyze_skill_gap endpoint returning HTTP 200 equivalent.")

def run_all_tests():
    print("=" * 80)
    print("MILESTONE 3 - STEP M3.1 SKILL GAP ANALYSIS AGENT TEST SUITE")
    print("=" * 80)
    test_skill_gap_strong_match_role()
    test_skill_gap_stretch_role()
    test_skill_gap_fastapi_endpoint()
    print("=" * 80)
    print("ALL M3.1 SKILL GAP AGENT TESTS PASSED WITH 100% SUCCESS!")
    print("=" * 80)

if __name__ == "__main__":
    run_all_tests()
