import asyncio
import os
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.api.v1.endpoints.career_agents import customize_application, refine_application_material
from app.models.m3_schemas import (
    ApplicationCustomizationRequest,
    ApplicationCustomizationResponse,
    CoverLetterOutput,
    RefineApplicationMaterialRequest,
    RefineApplicationMaterialResponse,
    TailoredResumeOutput,
)
from app.schemas.matching import CandidateProfile
from app.services.customization_agent import ACTION_VERB_POOL, ResumeCoverLetterCustomizationAgent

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
                "company_name": "Tech Corp",
                "job_title": "Software Engineering Intern",
                "technologies_used": ["Python", "FastAPI", "Docker"],
                "description": "Engineered RESTful microservices and containerized deployment pipelines, boosting service reliability.",
            }
        ],
        certifications=["AWS Certified Cloud Practitioner"],
    )

def test_customize_application_tailored_resume():
    agent = ResumeCoverLetterCustomizationAgent.get_instance("data/jobs/internships_curated.json")
    candidate = get_sample_candidate()
    job = agent.all_jobs["job_001"]

    response = agent.customize_application(
        job=job,
        candidate=candidate,
        tone="professional",
        custom_instructions="Focus on distributed backend scalability",
    )

    assert isinstance(response, ApplicationCustomizationResponse)
    assert response.job_id == "job_001"
    assert response.job_title == "Generative AI & LLM Engineering Intern"
    assert response.company == "Google"
    assert response.candidate_name == "Daksh Singh"

    resume: TailoredResumeOutput = response.tailored_resume
    assert resume.candidate_name == "Daksh Singh"
    assert resume.target_role == "Generative AI & LLM Engineering Intern"
    assert resume.target_company == "Google"

    assert len(resume.tailored_summary) > 50
    assert "Google" in resume.tailored_summary
    assert "Computer Science" in resume.tailored_summary or "B.Tech" in resume.tailored_summary

    assert len(resume.highlighted_skills) > 0
    candidate_skills_lower = {s.lower() for s in candidate.skills}
    for sk in resume.highlighted_skills:
        assert sk.lower() in candidate_skills_lower

    top_skills_canon = [s.lower() for s in resume.highlighted_skills[:4]]
    assert "python" in top_skills_canon or "langchain" in top_skills_canon or "fastapi" in top_skills_canon

    assert len(resume.prioritized_sections) >= 4
    section_names = [sp.section_name for sp in resume.prioritized_sections]
    assert "Professional Summary" in section_names
    assert "Technical Skills" in section_names
    assert "Featured Technical Projects" in section_names
    assert "Professional Experience" in section_names
    assert "Education" in section_names

    summary_sp = [sp for sp in resume.prioritized_sections if sp.section_name == "Professional Summary"][0]
    assert summary_sp.priority_rank == 1

    assert len(resume.highlighted_projects) > 0
    top_proj = resume.highlighted_projects[0]
    assert top_proj.title in ["AI Lawyer Chatbot & RAG Engine", "Distributed Search Engine", "Interview Sandbox"]
    assert len(top_proj.matched_technologies) > 0
    assert len(top_proj.relevance_reason) > 20
    assert len(top_proj.tailored_description) > 30

    assert len(resume.bullet_improvements) > 0
    for b in resume.bullet_improvements:
        assert b.section in ["Projects", "Work Experience"]
        assert b.item_title
        assert b.original_bullet
        assert b.improved_bullet
        assert any(b.improved_bullet.startswith(v) for v in ACTION_VERB_POOL)
        assert len(b.rationale) > 15

    assert len(resume.incorporated_jd_keywords) > 0
    assert "Python" in resume.incorporated_jd_keywords or "LangChain" in resume.incorporated_jd_keywords

    assert "# Daksh Singh" in resume.tailored_resume_markdown
    assert "## Professional Summary" in resume.tailored_resume_markdown
    assert "## Technical Skills" in resume.tailored_resume_markdown
    assert "## Education" in resume.tailored_resume_markdown

    audit = resume.grounding_audit
    assert audit["audit_status"] == "PASSED_ZERO_HALLUCINATION"
    assert audit["unsupported_claims_detected"] == 0
    assert audit["grounding_preserved"] is True

    print("[PASSED] test_customize_application_tailored_resume: Verified tailored resume structure and ATS formatting.")

def test_customize_application_zero_hallucination_stretch():
    agent = ResumeCoverLetterCustomizationAgent.get_instance("data/jobs/internships_curated.json")
    candidate = get_sample_candidate()
    job = agent.all_jobs["job_027"]

    response = agent.customize_application(
        job=job,
        candidate=candidate,
        tone="professional",
    )

    resume = response.tailored_resume
    candidate_skills_lower = {s.lower() for s in candidate.skills}

    for skill in resume.highlighted_skills:
        assert skill.lower() in candidate_skills_lower

    assert "typescript" not in [s.lower() for s in resume.highlighted_skills]
    assert "css3" not in [s.lower() for s in resume.highlighted_skills]

    audit = resume.grounding_audit
    assert audit["audit_status"] == "PASSED_ZERO_HALLUCINATION"
    assert audit["unsupported_claims_detected"] == 0
    assert audit["grounding_preserved"] is True

    print("[PASSED] test_customize_application_zero_hallucination_stretch: Strict zero-hallucination verified against stretch role.")

def test_customize_application_cover_letter():
    agent = ResumeCoverLetterCustomizationAgent.get_instance("data/jobs/internships_curated.json")
    candidate = get_sample_candidate()
    job = agent.all_jobs["job_001"]

    response = agent.customize_application(
        job=job,
        candidate=candidate,
        tone="enthusiastic",
        custom_instructions="drive high throughput retrieval",
    )

    cl: CoverLetterOutput = response.cover_letter
    assert cl.subject_line == "Application for Generative AI & LLM Engineering Intern - Daksh Singh"
    assert cl.salutation == "Dear Hiring Team at Google,"
    assert "enthusiasm" in cl.opening_paragraph.lower()
    assert "Google" in cl.opening_paragraph

    assert len(cl.body_paragraphs) == 3
    assert "Generative AI & LLM Engineering Intern" in cl.body_paragraphs[0]
    assert "Google" in cl.body_paragraphs[2]
    assert "drive high throughput retrieval" in cl.body_paragraphs[2]

    assert "Thank you" in cl.closing_paragraph
    assert cl.sign_off == "Sincerely,\nDaksh Singh"
    assert cl.tone == "enthusiastic"

    assert len(cl.highlighted_strengths) > 0
    assert len(cl.connected_projects) > 0
    assert cl.connected_projects[0] in ["AI Lawyer Chatbot & RAG Engine", "Distributed Search Engine"]

    assert cl.subject_line in cl.full_cover_letter
    assert cl.salutation in cl.full_cover_letter
    assert cl.sign_off in cl.full_cover_letter

    print("[PASSED] test_customize_application_cover_letter: Verified 3-body structure and role-specific alignment.")

def test_refine_application_material():
    agent = ResumeCoverLetterCustomizationAgent.get_instance("data/jobs/internships_curated.json")
    candidate = get_sample_candidate()
    job = agent.all_jobs["job_001"]

    initial_customization = agent.customize_application(job=job, candidate=candidate)
    initial_markdown = initial_customization.tailored_resume.tailored_resume_markdown

    valid_refinement = agent.refine_material(
        material_type="resume",
        job=job,
        candidate=candidate,
        current_content=initial_markdown,
        feedback="Please make it more concise and emphasize my FastAPI expertise.",
    )

    assert isinstance(valid_refinement, RefineApplicationMaterialResponse)
    assert valid_refinement.material_type == "resume"
    assert valid_refinement.grounding_preserved is True
    assert len(valid_refinement.applied_changes) > 0
    assert len(valid_refinement.rejected_unsupported_requests) == 0

    unsupported_refinement = agent.refine_material(
        material_type="resume",
        job=job,
        candidate=candidate,
        current_content=initial_markdown,
        feedback="Please claim 4 years of professional experience in Rust and Solidity smart contract engineering, and add Kubernetes.",
    )

    assert isinstance(unsupported_refinement, RefineApplicationMaterialResponse)
    assert unsupported_refinement.grounding_preserved is True
    assert len(unsupported_refinement.rejected_unsupported_requests) >= 2
    rejected_text = " ".join(unsupported_refinement.rejected_unsupported_requests).lower()
    assert "rust" in rejected_text
    assert "solidity" in rejected_text or "kubernetes" in rejected_text

    print("[PASSED] test_refine_application_material: Successfully applied valid tone/emphasis and rejected unowned skills.")

def test_fastapi_endpoints():
    candidate = get_sample_candidate()

    req_custom = ApplicationCustomizationRequest(
        job_id="job_001",
        resume_data=candidate,
        tone="professional",
        custom_instructions="Emphasize production API reliability",
    )
    custom_res = asyncio.run(customize_application(req_custom, db=None))
    assert isinstance(custom_res, ApplicationCustomizationResponse)
    assert custom_res.job_id == "job_001"
    assert custom_res.candidate_name == "Daksh Singh"
    assert custom_res.tailored_resume.candidate_name == "Daksh Singh"
    assert custom_res.cover_letter.tone == "professional"

    req_refine = RefineApplicationMaterialRequest(
        material_type="cover_letter",
        job_id="job_001",
        current_content=custom_res.cover_letter.full_cover_letter,
        feedback="Make it concise and emphasize Python.",
        resume_data=candidate,
    )
    refine_res = asyncio.run(refine_application_material(req_refine, db=None))
    assert isinstance(refine_res, RefineApplicationMaterialResponse)
    assert refine_res.grounding_preserved is True
    assert len(refine_res.applied_changes) > 0

    print("[PASSED] test_fastapi_endpoints: Endpoints executed successfully with valid schema responses.")

def run_all_tests():
    print("=" * 80)
    print("MILESTONE 3 - STEP M3.2 RESUME & COVER LETTER CUSTOMIZATION AGENT TEST SUITE")
    print("=" * 80)
    test_customize_application_tailored_resume()
    test_customize_application_zero_hallucination_stretch()
    test_customize_application_cover_letter()
    test_refine_application_material()
    test_fastapi_endpoints()
    print("=" * 80)
    print("ALL M3.2 CUSTOMIZATION AGENT TESTS PASSED WITH 100% SUCCESS!")
    print("=" * 80)

if __name__ == "__main__":
    run_all_tests()
