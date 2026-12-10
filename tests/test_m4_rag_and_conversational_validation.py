from pathlib import Path
import sys
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.main import app  # noqa: E402
from app.models.m3_schemas import AssistantIntent  # noqa: E402
from app.services.dataset_loader import DatasetLoaderService  # noqa: E402
from app.services.retrieval_service import HybridRetrievalService  # noqa: E402


IN_DOMAIN_TRACKS = [
    {
        "track": "Backend/Python",
        "query": "Python FastAPI distributed backend systems PostgreSQL Redis Docker",
        "expected_domains": ["Backend & Distributed Systems"],
        "expected_skills": ["Python", "FastAPI", "Docker", "PostgreSQL", "Redis"],
    },
    {
        "track": "Machine Learning/AI",
        "query": "Generative AI LLM fine-tuning LangChain PyTorch RAG retrieval",
        "expected_domains": ["AI / Machine Learning & GenAI"],
        "expected_skills": ["Python", "LangChain", "PyTorch", "LLMs"],
    },
    {
        "track": "Frontend/React",
        "query": "React TypeScript Next.js Tailwind CSS frontend engineering UI",
        "expected_domains": ["Full-Stack Web & Applications"],
        "expected_skills": ["React", "TypeScript", "Next.js", "Tailwind CSS"],
    },
    {
        "track": "Data Engineering",
        "query": "Apache Spark PySpark SQL ETL Airflow data pipelines analytics",
        "expected_domains": ["Data Engineering & Analytics"],
        "expected_skills": ["Spark", "SQL", "Python", "Airflow", "PostgreSQL"],
    },
    {
        "track": "Cloud/DevOps",
        "query": "AWS Kubernetes Terraform Docker CI/CD cloud infrastructure SRE",
        "expected_domains": ["Cloud, DevOps, Platform & SRE"],
        "expected_skills": ["AWS", "Docker", "Kubernetes", "Terraform", "CI/CD"],
    },
]

OUT_OF_DOMAIN_QUERIES = [
    "deep sea marine biologist scuba diver coral reef conservation",
    "michelin star french pastry chef sourdough croissant bakery",
]


def test_rag_accuracy_and_irrelevant_query_separation():
    loader = DatasetLoaderService.get_instance("data/jobs/internships_curated.json")
    assert loader.get_total_count() == 175

    retrieval = HybridRetrievalService.get_instance(
        data_file="data/jobs/internships_curated.json",
        vectorstore_dir="data/vectorstore",
    )

    in_domain_top_scores = []
    hits_at_5 = 0

    for spec in IN_DOMAIN_TRACKS:
        res = retrieval.search(query=spec["query"], top_k=5, use_reranker=True)
        assert len(res.results) == 5

        scores = [item.relevance_score for item in res.results]
        assert scores == sorted(scores, reverse=True), (
            f"Track {spec['track']} not sorted descending: {scores}"
        )
        in_domain_top_scores.append(scores[0])

        domain_hit = any(
            item.job.domain in spec["expected_domains"] for item in res.results
        )
        skill_overlap = any(
            any(
                exp.lower() in [s.lower() for s in item.job.required_skills + item.job.preferred_skills]
                for exp in spec["expected_skills"]
            )
            for item in res.results
        )
        assert domain_hit and skill_overlap, (
            f"Track {spec['track']} failed relevance check: {[r.job.domain for r in res.results]}"
        )
        hits_at_5 += 1

    hit_rate_5 = hits_at_5 / len(IN_DOMAIN_TRACKS)
    assert hit_rate_5 == 1.0

    # Out-of-domain queries must score far lower than in-domain tech tracks
    out_domain_top_scores = []
    for ood_query in OUT_OF_DOMAIN_QUERIES:
        ood_res = retrieval.search(query=ood_query, top_k=5, use_reranker=True)
        assert len(ood_res.results) > 0
        top_score = ood_res.results[0].relevance_score
        out_domain_top_scores.append(top_score)
        assert top_score < 0.30, (
            f"Out-of-domain query '{ood_query}' produced false-positive high score: {top_score}"
        )

    mean_in_domain = sum(in_domain_top_scores) / len(in_domain_top_scores)
    mean_out_domain = sum(out_domain_top_scores) / len(out_domain_top_scores)
    assert mean_in_domain > mean_out_domain + 0.35, (
        f"Insufficient separation between in-domain ({mean_in_domain:.4f}) and out-of-domain ({mean_out_domain:.4f})"
    )


def test_conversational_multi_turn_and_fact_grounding():
    loader = DatasetLoaderService.get_instance("data/jobs/internships_curated.json")
    job_001 = loader.get_posting_by_id("job_001")
    assert job_001 is not None

    candidate_profile = {
        "candidate_name": "Daksh Singh",
        "email": "daksh@example.com",
        "university_name": "Indian Institute of Technology",
        "degree_major": "B.Tech in Computer Science and Engineering",
        "gpa": 3.85,
        "graduation_year": 2026,
        "skills": [
            "Python",
            "FastAPI",
            "LangChain",
            "PyTorch",
            "Docker",
            "PostgreSQL",
            "Kafka",
            "Redis",
            "Linux",
            "Git",
        ],
        "projects": [
            {
                "title": "AI Lawyer Chatbot & RAG Engine",
                "technologies": ["Python", "FastAPI", "LangChain", "PostgreSQL"],
                "description": "Built a retrieval-augmented generation chatbot with hybrid search.",
            },
            {
                "title": "Distributed Search Engine",
                "technologies": ["C++", "Kafka", "Docker", "Linux"],
                "description": "High-throughput distributed indexing pipeline.",
            },
        ],
    }

    with TestClient(app) as client:
        # Turn 1: Recommend internships matching profile
        t1 = client.post(
            "/api/v1/agents/assistant/chat",
            json={
                "message": "Recommend Python and AI internships matching my profile",
                "resume_data": candidate_profile,
                "use_llm": False,
            },
        )
        assert t1.status_code == 200
        d1 = t1.json()
        session_id = d1["session_id"]
        assert d1["detected_intent"] == AssistantIntent.RECOMMEND_INTERNSHIPS.value
        assert len(d1["referenced_jobs"]) >= 3
        active_job_id = d1["context_snapshot"]["active_job_id"]
        assert active_job_id is not None

        # Verify cited jobs exist verbatim in the 175-job dataset
        for ref in d1["referenced_jobs"]:
            real_job = loader.get_posting_by_id(ref["job_id"])
            assert real_job is not None
            assert ref["company"] == real_job.company
            assert ref["job_title"] == real_job.job_title

        # Turn 2: Coreference follow-up referencing "the first one"
        t2 = client.post(
            "/api/v1/agents/assistant/chat",
            json={
                "session_id": session_id,
                "message": "Why is the first one a good match for my background?",
                "resume_data": candidate_profile,
                "use_llm": False,
            },
        )
        assert t2.status_code == 200
        d2 = t2.json()
        assert d2["detected_intent"] == AssistantIntent.EXPLAIN_MATCH.value
        assert d2["context_snapshot"]["active_job_id"] == active_job_id
        assert d2["turn_number"] == 2
        assert any(
            sk in d2["reply"] for sk in ("Python", "FastAPI", "LangChain", "Docker")
        )

        # Turn 3: Follow-up skill gaps for "it"
        t3 = client.post(
            "/api/v1/agents/assistant/chat",
            json={
                "session_id": session_id,
                "message": "What are my skill gaps for it?",
                "resume_data": candidate_profile,
                "use_llm": False,
            },
        )
        assert t3.status_code == 200
        d3 = t3.json()
        assert d3["detected_intent"] == AssistantIntent.EXPLAIN_SKILL_GAPS.value
        assert d3["context_snapshot"]["active_job_id"] == active_job_id
        assert d3["turn_number"] == 3

        # Turn 4: Multi-role comparison decision support
        t4 = client.post(
            "/api/v1/agents/assistant/chat",
            json={
                "session_id": session_id,
                "message": "Compare the top two internships",
                "resume_data": candidate_profile,
                "use_llm": False,
            },
        )
        assert t4.status_code == 200
        d4 = t4.json()
        assert d4["detected_intent"] == AssistantIntent.COMPARE_INTERNSHIPS.value
        assert len(d4["referenced_jobs"]) == 2
        assert "Side-by-Side Comparison" in d4["reply"]

        # Turn 5: Decision support ("Should I apply to it now or upskill first?")
        t5 = client.post(
            "/api/v1/agents/assistant/chat",
            json={
                "session_id": session_id,
                "message": "Should I apply to it now or upskill first?",
                "resume_data": candidate_profile,
                "use_llm": False,
            },
        )
        assert t5.status_code == 200
        d5 = t5.json()
        assert d5["detected_intent"] == AssistantIntent.APPLICATION_DECISION_SUPPORT.value
        assert "Recommendation:" in d5["reply"]

        # Separate lookup: Verify exact requirements & facts for job_001
        lookup = client.post(
            "/api/v1/agents/assistant/chat",
            json={
                "message": "What are the required skills, responsibilities, and stipend for job_001?",
                "resume_data": candidate_profile,
                "use_llm": False,
            },
        )
        assert lookup.status_code == 200
        lookup_data = lookup.json()
        assert lookup_data["detected_intent"] == AssistantIntent.ANSWER_JOB_REQUIREMENTS.value
        assert job_001.company in lookup_data["reply"]
        assert job_001.job_title in lookup_data["reply"]
        for req_skill in job_001.required_skills:
            assert req_skill in lookup_data["reply"]

        # Clean up session
        del_res = client.delete(f"/api/v1/agents/assistant/session/{session_id}")
        assert del_res.status_code == 200
