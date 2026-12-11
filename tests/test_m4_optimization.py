import json
from pathlib import Path
import sys
import time

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.schemas.job import StandardJobPosting  # noqa: E402
from app.schemas.matching import CandidateProfile, MatchRequest  # noqa: E402
from app.services.career_assistant import ConversationalCareerAssistant  # noqa: E402
from app.services.chunking_service import ChunkingService  # noqa: E402
from app.services.customization_agent import ResumeCoverLetterCustomizationAgent  # noqa: E402
from app.services.dataset_loader import DatasetLoaderService  # noqa: E402
from app.services.embedding_service import LocalEmbeddingService  # noqa: E402
from app.services.interview_prep_agent import InterviewPreparationAgent  # noqa: E402
from app.services.matching_agent import JobResumeMatchingAgent  # noqa: E402
from app.services.optimized_prompts import estimate_tokens, get_all_prompt_templates  # noqa: E402
from app.services.retrieval_service import HybridRetrievalService  # noqa: E402
from app.services.skill_gap_agent import SkillGapAgent  # noqa: E402


def test_canonical_skill_alias_normalization_and_required_vs_preferred_weighting():
    agent = JobResumeMatchingAgent.get_instance("data/jobs/internships_curated.json")
    alias_candidate_skills = {
        agent._normalize_token(s)
        for s in ["k8s", "postgres", "js", "ts", "ml", "genai", "react.js", "node", "cicd", "fast-api"]
    }
    expected_canonical_targets = [
        "Kubernetes",
        "PostgreSQL",
        "JavaScript",
        "TypeScript",
        "Machine Learning",
        "LLMs",
        "React",
        "Node.js",
        "CI/CD",
        "FastAPI",
    ]
    for target in expected_canonical_targets:
        assert agent._match_skill(alias_candidate_skills, target), f"Alias match failed for {target}"

    # Verify Required vs Preferred weight differentiation (Required 40% vs Preferred 8%)
    assert agent.FACET_WEIGHTS["required_skills"] > agent.FACET_WEIGHTS["preferred_skills"] * 4
    cand = CandidateProfile(
        candidate_name="Alias Tester",
        degree_major="B.Tech in Computer Science",
        gpa=3.8,
        skills=["Python", "FastAPI", "Docker"],
        projects=[{"title": "API", "technologies": ["Python", "FastAPI"]}],
    )
    job_missing_req = StandardJobPosting(
        id="opt_job_req_miss",
        job_title="Backend Intern",
        company="TestCo",
        domain="Backend & Distributed Systems",
        location="Remote",
        is_remote=True,
        job_description="Build Python APIs.",
        required_skills=["Python", "Kubernetes"],
        preferred_skills=["Docker"],
    )
    job_missing_pref = StandardJobPosting(
        id="opt_job_pref_miss",
        job_title="Backend Intern",
        company="TestCo",
        domain="Backend & Distributed Systems",
        location="Remote",
        is_remote=True,
        job_description="Build Python APIs.",
        required_skills=["Python", "FastAPI"],
        preferred_skills=["Kubernetes"],
    )

    cand_norm = {agent._normalize_token(s) for s in cand.skills}
    req_a = sum(1 for s in job_missing_req.required_skills if agent._match_skill(cand_norm, s)) / 2 * 100
    pref_a = sum(1 for s in job_missing_req.preferred_skills if agent._match_skill(cand_norm, s)) / 1 * 100
    req_b = sum(1 for s in job_missing_pref.required_skills if agent._match_skill(cand_norm, s)) / 2 * 100
    pref_b = sum(1 for s in job_missing_pref.preferred_skills if agent._match_skill(cand_norm, s)) / 1 * 100

    w = agent.FACET_WEIGHTS
    weighted_a = w["required_skills"] * req_a + w["preferred_skills"] * pref_a
    weighted_b = w["required_skills"] * req_b + w["preferred_skills"] * pref_b
    assert weighted_b > weighted_a


def test_experience_and_education_facet_calibration():
    agent = JobResumeMatchingAgent.get_instance("data/jobs/internships_curated.json")
    loader = DatasetLoaderService.get_instance("data/jobs/internships_curated.json")
    job_001 = loader.get_posting_by_id("job_001")
    assert job_001 is not None

    strong_cand = CandidateProfile(
        candidate_name="Strong Profile",
        degree_major="B.Tech in Computer Science and Engineering",
        gpa=3.9,
        skills=["Python", "LangChain", "PyTorch", "FastAPI"],
        projects=[{"title": "GenAI RAG Assistant", "technologies": ["Python", "LangChain", "FastAPI"], "description": "AI LLM search"}],
        work_experiences=[{"company_name": "AI Labs", "role_title": "ML Intern", "technologies_used": ["Python", "PyTorch"], "description": "Built AI pipelines"}],
        certifications=["AWS Machine Learning"],
    )
    weak_cand = CandidateProfile(
        candidate_name="Weak Profile",
        degree_major="B.A. in History",
        gpa=2.7,
        skills=["Python"],
        projects=[],
        work_experiences=[],
        certifications=[],
    )

    assert agent._compute_project_score(strong_cand, job_001) > agent._compute_project_score(weak_cand, job_001) + 30.0
    assert agent._compute_education_score(strong_cand, job_001) > agent._compute_education_score(weak_cand, job_001) + 25.0


def test_rag_chunking_index_config_and_cache_speedup():
    cfg = ChunkingService.get_chunking_config()
    assert cfg["strategy"] == "section_aware"
    assert cfg["chunk_size_tokens"] == 512
    assert cfg["chunk_overlap_tokens"] == 64
    assert cfg["sections_per_job"] == 4

    emb_service = LocalEmbeddingService.get_instance()
    idx_cfg = emb_service.get_index_config()
    assert idx_cfg["hnsw:space"] == "cosine"

    retrieval = HybridRetrievalService.get_instance("data/jobs/internships_curated.json", "data/vectorstore")
    retrieval.clear_cache()
    emb_service.clear_embedding_cache()

    query = "Python FastAPI distributed backend systems PostgreSQL Redis Docker"
    t0 = time.perf_counter()
    cold_res = retrieval.search(query=query, top_k=5, use_reranker=True)
    cold_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    warm_res = retrieval.search(query=query, top_k=5, use_reranker=True)
    warm_ms = (time.perf_counter() - t1) * 1000.0

    assert len(cold_res.results) == 5
    assert [r.job.id for r in cold_res.results] == [r.job.id for r in warm_res.results]
    stats = retrieval.get_cache_stats()
    assert stats["cache_hits"] >= 1
    assert warm_ms < cold_ms and warm_ms < 10.0

    # Verify out-of-domain suppression remains intact
    ood = retrieval.search("deep sea marine biologist scuba diver", top_k=3, use_reranker=True)
    assert ood.results[0].relevance_score < 0.05


def test_optimized_prompts_and_payload_compression():
    prompts = get_all_prompt_templates()
    expected_workflows = {
        "job_resume_matching",
        "skill_gap_identification",
        "resume_customization",
        "cover_letter_generation",
        "interview_question_generation",
        "conversational_career_assistance",
    }
    assert set(prompts.keys()) == expected_workflows
    for name, prompt_text in prompts.items():
        tok = estimate_tokens(prompt_text)
        assert 10 <= tok <= 85, f"Prompt '{name}' exceeded compact token target ({tok} tokens)"

    baseline_path = ROOT_DIR / "docs" / "m4_baseline_metrics.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    baseline_chars = baseline["payload_estimates"]["total_pipeline_chars"]

    loader = DatasetLoaderService.get_instance("data/jobs/internships_curated.json")
    job_001 = loader.get_posting_by_id("job_001")
    cand = CandidateProfile(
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

    m_res = JobResumeMatchingAgent.get_instance("data/jobs/internships_curated.json").match_jobs(
        MatchRequest(candidate_profile=cand, top_k=5)
    )
    g_res = SkillGapAgent.get_instance("data/jobs/internships_curated.json").analyze_gap(cand, job_001)
    c_res = ResumeCoverLetterCustomizationAgent.get_instance("data/jobs/internships_curated.json").customize_application(job_001, cand)
    i_res = InterviewPreparationAgent.get_instance("data/jobs/internships_curated.json").generate_prep_plan(job_001, cand)
    a_res = ConversationalCareerAssistant.get_instance("data/jobs/internships_curated.json").chat(
        candidate=cand, message="What are my skill gaps for job_001?", selected_job_id="job_001"
    )

    optimized_chars = sum(
        len(obj.model_dump_json()) for obj in (m_res, g_res, c_res, i_res, a_res)
    )
    assert optimized_chars < baseline_chars, (
        f"Expected optimized payload ({optimized_chars}) < baseline ({baseline_chars})"
    )


def test_top_k_llm_reasoning_concurrency_lru_and_pdf_hash_cache(monkeypatch):
    agent = JobResumeMatchingAgent.get_instance("data/jobs/internships_curated.json")
    agent.clear_llm_reasoning_cache()

    cand = CandidateProfile(
        candidate_name="LLM Speed Tester",
        degree_major="B.Tech in Computer Science",
        gpa=3.85,
        skills=["Python", "FastAPI", "LangChain", "Docker", "PostgreSQL"],
        projects=[{"title": "RAG System", "technologies": ["Python", "FastAPI", "LangChain"]}],
    )

    calls = {"count": 0}

    def fake_ollama(candidate, job, matched_req, missing_req, matched_pref=None):
        calls["count"] += 1
        time.sleep(0.05)
        return f"Grounded LLM summary for {job.job_title} at {job.company}."

    monkeypatch.setattr(agent, "_try_ollama_reasoning", fake_ollama)

    # First run with Top-5 + use_llm_reasoning=True MUST only invoke LLM 5 times concurrently (~0.05s, not 50*0.05s)
    t0 = time.perf_counter()
    res1 = agent.match_jobs(MatchRequest(candidate_profile=cand, top_k=5, use_llm_reasoning=True))
    first_ms = (time.perf_counter() - t0) * 1000.0
    assert len(res1.results) == 5
    assert calls["count"] == 5
    assert all(r.reasoning.startswith("Grounded LLM summary for ") for r in res1.results)

    # Second run MUST hit the bounded LLM LRU cache (0 new LLM calls)
    t1 = time.perf_counter()
    res2 = agent.match_jobs(MatchRequest(candidate_profile=cand, top_k=5, use_llm_reasoning=True))
    second_ms = (time.perf_counter() - t1) * 1000.0
    assert calls["count"] == 5
    assert agent.llm_cache_hits >= 5
    assert second_ms < first_ms
    assert [r.reasoning for r in res1.results] == [r.reasoning for r in res2.results]

    # Verify /api/v1/jobs/match-resume SHA-256 PDF parse cache skips redundant parsing
    from fastapi.testclient import TestClient
    import pymupdf
    from app.api.v1.endpoints import jobs as jobs_endpoint
    from app.main import app
    from app.services.parser_service import ParsedResumeOutput, ParsedSkillItem

    jobs_endpoint._PARSED_RESUME_CACHE.clear()
    parse_calls = {"count": 0}

    async def fake_parse_resume_text(raw_text: str):
        parse_calls["count"] += 1
        return ParsedResumeOutput(
            candidate_name="Cache Tester",
            degree_major="B.Tech in Computer Science",
            gpa=3.8,
            skills=[ParsedSkillItem(name="Python"), ParsedSkillItem(name="FastAPI")],
        )

    monkeypatch.setattr(jobs_endpoint.ResumeParserService, "parse_resume_text", fake_parse_resume_text)

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 50), "Cache Tester\nPython FastAPI", fontsize=11)
    pdf_bytes = doc.tobytes()
    doc.close()

    with TestClient(app) as client:
        r_a = client.post(
            "/api/v1/jobs/match-resume",
            files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
            data={"top_k": "5", "use_llm_reasoning": "false"},
        )
        assert r_a.status_code == 200
        assert parse_calls["count"] == 1

        r_b = client.post(
            "/api/v1/jobs/match-resume",
            files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
            data={"top_k": "10", "domain": "Backend & Distributed Systems", "use_llm_reasoning": "false"},
        )
        assert r_b.status_code == 200
        assert parse_calls["count"] == 1  # Served cleanly from SHA-256 cache!
