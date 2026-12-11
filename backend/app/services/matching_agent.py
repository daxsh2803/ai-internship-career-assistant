from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import re
from typing import Any, Dict, List, Optional, Set, Tuple
import httpx
import numpy as np

from app.core.config import settings
from app.schemas.job import StandardJobPosting
from app.schemas.matching import (
    CandidateProfile,
    JobMatchResult,
    MatchRequest,
    MatchResponse,
    ScoreBreakdown,
)
from app.services.dataset_loader import DatasetLoaderService
from app.services.embedding_service import LocalEmbeddingService
from app.services.optimized_prompts import (
    build_concise_match_reasoning,
    build_matching_llm_prompt,
)
from app.services.retrieval_service import HybridRetrievalService

SYNONYM_MAP: Dict[str, Set[str]] = {
    "python": {"python", "python3", "py"},
    "c++": {"c++", "cpp", "c++17", "c++20", "cplusplus"},
    "c": {"c", "c-lang"},
    "javascript": {"javascript", "js", "ecmascript"},
    "typescript": {"typescript", "ts"},
    "react": {"react", "react.js", "reactjs"},
    "next.js": {"next.js", "nextjs", "next"},
    "node.js": {"node.js", "nodejs", "node"},
    "fastapi": {"fastapi", "fast-api", "fast api"},
    "docker": {"docker", "containerization", "containers"},
    "kubernetes": {"kubernetes", "k8s"},
    "postgresql": {"postgresql", "postgres", "psql"},
    "mysql": {"mysql"},
    "mongodb": {"mongodb", "mongo"},
    "redis": {"redis"},
    "kafka": {"kafka", "apache kafka"},
    "aws": {"aws", "amazon web services"},
    "gcp": {"gcp", "google cloud", "google cloud platform"},
    "azure": {"azure", "microsoft azure"},
    "git": {"git", "github", "gitlab"},
    "linux": {"linux", "unix", "ubuntu"},
    "bash": {"bash", "shell", "shell scripting"},
    "langchain": {"langchain", "lang-chain"},
    "pytorch": {"pytorch", "torch"},
    "tensorflow": {"tensorflow", "tf"},
    "machine learning": {"machine learning", "ml"},
    "deep learning": {"deep learning", "dl"},
    "generative ai": {"generative ai", "genai", "gen ai", "llms", "llm"},
    "llms": {"llms", "llm", "large language models", "large language model", "genai", "generative ai"},
    "rag": {"rag", "retrieval-augmented generation", "retrieval augmented generation"},
    "tailwind css": {"tailwind css", "tailwind", "tailwindcss"},
    "html5/css3": {"html5/css3", "html", "html5", "css", "css3"},
    "sql": {"sql", "relational database", "postgresql", "mysql"},
    "rest": {"rest", "restful", "rest api", "rest apis", "restful apis"},
    "graphql": {"graphql"},
    "ci/cd": {"ci/cd", "cicd", "continuous integration", "github actions", "gitlab ci"},
    "spark": {"spark", "apache spark", "pyspark"},
}

ALIAS_TO_SYNONYMS: Dict[str, Set[str]] = {}
for _canon, _syns in SYNONYM_MAP.items():
    _group = {_canon} | set(_syns)
    for _alias in _group:
        ALIAS_TO_SYNONYMS[_alias] = ALIAS_TO_SYNONYMS.get(_alias, set()) | _group

class JobResumeMatchingAgent:
    _instance: Optional["JobResumeMatchingAgent"] = None
    FACET_WEIGHTS: Dict[str, float] = {
        "required_skills": 0.40,
        "semantic_relevance": 0.22,
        "projects_experience": 0.20,
        "education_qualifications": 0.10,
        "preferred_skills": 0.08,
    }

    def __init__(self, data_file: Optional[str] = None):
        self.retrieval_service = HybridRetrievalService.get_instance(data_file)
        self.dataset_loader = DatasetLoaderService.get_instance(data_file)
        self.embedding_service = LocalEmbeddingService.get_instance()
        self.all_jobs: Dict[str, StandardJobPosting] = {
            j.id: j for j in self.dataset_loader.get_all_postings()
        }
        self._job_embeddings: Dict[str, List[float]] = {}
        self._job_emb_vectors: Dict[str, np.ndarray] = {}
        self._llm_reasoning_cache_size: int = 256
        self._llm_reasoning_cache: "OrderedDict[Tuple[str, str, float], str]" = OrderedDict()
        self.llm_cache_hits: int = 0
        self.llm_cache_misses: int = 0
        self._ensure_all_job_embeddings()

    @classmethod
    def get_instance(cls, data_file: Optional[str] = None) -> "JobResumeMatchingAgent":
        if cls._instance is None:
            cls._instance = cls(data_file)
        return cls._instance

    @staticmethod
    def _normalize_token(text: str) -> str:
        cleaned = re.sub(r"[^\w\+\#\./-]+", " ", text.lower()).strip()
        return " ".join(cleaned.split())

    def _ensure_all_job_embeddings(self) -> None:
        """Batch-precompute and normalize embeddings for all curated jobs once per singleton."""
        uncached = [j for j in self.all_jobs.values() if j.id not in self._job_embeddings]
        if not uncached:
            return
        texts = [
            f"Title: {j.job_title}. Company: {j.company}. Domain: {j.domain}. "
            f"Required Skills: {', '.join(j.required_skills)}. Overview: {(j.job_description or '')[:320]}"
            for j in uncached
        ]
        embs = self.embedding_service.get_embeddings(texts, batch_size=64)
        for job, emb in zip(uncached, embs):
            self._job_embeddings[job.id] = emb
            arr = np.asarray(emb, dtype=np.float32)
            norm = float(np.linalg.norm(arr))
            self._job_emb_vectors[job.id] = (arr / norm) if norm > 1e-6 else arr

    def _extract_all_candidate_skills(self, candidate: CandidateProfile) -> List[str]:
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

        for proj in candidate.projects:
            techs = []
            if isinstance(proj, dict):
                techs = proj.get("technologies") or proj.get("technologies_used") or []
            elif hasattr(proj, "technologies"):
                techs = getattr(proj, "technologies", [])
            elif hasattr(proj, "technologies_used"):
                techs = getattr(proj, "technologies_used", [])

            for t in techs:
                t_str = str(t).strip()
                if t_str and t_str.lower() not in seen:
                    seen.add(t_str.lower())
                    skill_set.append(t_str)

        for we in candidate.work_experiences:
            techs = []
            if isinstance(we, dict):
                techs = we.get("technologies_used") or []
            elif hasattr(we, "technologies_used"):
                techs = getattr(we, "technologies_used", [])

            for t in techs:
                t_str = str(t).strip()
                if t_str and t_str.lower() not in seen:
                    seen.add(t_str.lower())
                    skill_set.append(t_str)

        return skill_set

    def _match_skill(self, candidate_skills_norm: Set[str], target_skill: str) -> bool:
        norm_target = self._normalize_token(target_skill)
        if not norm_target:
            return False
        if norm_target in candidate_skills_norm:
            return True

        target_synonyms = ALIAS_TO_SYNONYMS.get(norm_target) or SYNONYM_MAP.get(norm_target, {norm_target})
        if any(syn in candidate_skills_norm for syn in target_synonyms):
            return True

        for c_skill in candidate_skills_norm:
            c_synonyms = ALIAS_TO_SYNONYMS.get(c_skill, {c_skill})
            if norm_target in c_synonyms or c_skill in target_synonyms:
                return True
            if len(norm_target) > 3 and norm_target in c_skill:
                return True
            if len(c_skill) > 3 and c_skill in norm_target:
                return True

        return False

    def _build_search_query(self, candidate: CandidateProfile, skills: List[str]) -> str:
        major = candidate.degree_major or "Computer Science Engineering"
        uni = candidate.university_name or ""
        top_skills = ", ".join(skills[:10])

        proj_titles = []
        for p in candidate.projects[:3]:
            if isinstance(p, dict):
                proj_titles.append(p.get("title", ""))
            elif hasattr(p, "title"):
                proj_titles.append(getattr(p, "title", ""))
        proj_str = ", ".join([t for t in proj_titles if t])

        query_parts = [major, uni, f"Skills: {top_skills}"]
        if proj_str:
            query_parts.append(f"Projects: {proj_str}")
        if candidate.summary:
            query_parts.append(candidate.summary)

        return " ".join(query_parts)

    def _get_job_embedding(self, job: StandardJobPosting) -> List[float]:
        if job.id not in self._job_embeddings:
            req_str = ", ".join(job.required_skills)
            job_text = f"Title: {job.job_title}. Company: {job.company}. Domain: {job.domain}. Required Skills: {req_str}. Description: {job.job_description}"
            self._job_embeddings[job.id] = self.embedding_service.get_embedding(job_text)
        return self._job_embeddings[job.id]

    def match_jobs(self, request: MatchRequest) -> MatchResponse:
        candidate = request.candidate_profile
        candidate_skills = self._extract_all_candidate_skills(candidate)
        candidate_skills_norm: Set[str] = {self._normalize_token(s) for s in candidate_skills}

        search_query = self._build_search_query(candidate, candidate_skills)
        retrieval_limit = min(80, max(35, request.top_k * 5))

        # Use fast Dense + BM25 RRF fusion for candidate pool generation (weights calibrated in 5-facet scorer)
        search_response = self.retrieval_service.search(
            query=search_query,
            domain=request.domain,
            is_remote=request.is_remote,
            top_k=retrieval_limit,
            use_reranker=False,
        )

        candidate_jobs_dict: Dict[str, Tuple[StandardJobPosting, float]] = {}
        for item in search_response.results:
            candidate_jobs_dict[item.job.id] = (item.job, item.relevance_score)

        if len(candidate_jobs_dict) < request.top_k:
            for jid, job in self.all_jobs.items():
                if jid in candidate_jobs_dict:
                    continue
                if request.domain and request.domain.lower() not in job.domain.lower():
                    continue
                if request.is_remote is not None and job.is_remote != request.is_remote:
                    continue
                candidate_jobs_dict[jid] = (job, 0.45)

        candidate_emb = self.embedding_service.get_embedding(search_query)
        cand_arr = np.asarray(candidate_emb, dtype=np.float32)
        cand_norm = float(np.linalg.norm(cand_arr))
        cand_vec = (cand_arr / cand_norm) if cand_norm > 1e-6 else cand_arr

        evaluated_results: List[JobMatchResult] = []
        w = self.FACET_WEIGHTS
        faceted_metadata: Dict[str, Tuple[List[str], List[str], List[str]]] = {}

        for jid, (job, _) in candidate_jobs_dict.items():
            matched_req = [s for s in job.required_skills if self._match_skill(candidate_skills_norm, s)]
            missing_req = [s for s in job.required_skills if s not in matched_req]
            req_score = (len(matched_req) / max(1, len(job.required_skills))) * 100.0

            matched_pref = [s for s in job.preferred_skills if self._match_skill(candidate_skills_norm, s)]
            missing_pref = [s for s in job.preferred_skills if s not in matched_pref]
            pref_score = (len(matched_pref) / max(1, len(job.preferred_skills))) * 100.0 if job.preferred_skills else 100.0

            proj_score = self._compute_project_score(candidate, job)
            edu_score = self._compute_education_score(candidate, job)

            job_vec = self._job_emb_vectors.get(job.id)
            if job_vec is None:
                job_emb = self._get_job_embedding(job)
                cos_sim = self.embedding_service.cosine_similarity(candidate_emb, job_emb)
            else:
                cos_sim = float(np.dot(cand_vec, job_vec))
            sem_score = min(100.0, max(0.0, cos_sim * 100.0))

            overall_score = (
                w["required_skills"] * req_score
                + w["semantic_relevance"] * sem_score
                + w["projects_experience"] * proj_score
                + w["preferred_skills"] * pref_score
                + w["education_qualifications"] * edu_score
            )
            overall_score = round(min(100.0, max(0.0, overall_score)), 2)

            tier = self._determine_tier(overall_score)
            # Generate fast deterministic reasoning first; enrich only Top-K if use_llm_reasoning=True
            reasoning = self._generate_grounded_reasoning(
                candidate=candidate,
                job=job,
                matched_req=matched_req,
                missing_req=missing_req,
                matched_pref=matched_pref,
                missing_pref=missing_pref,
                use_llm=False,
            )
            faceted_metadata[job.id] = (matched_req, missing_req, matched_pref)

            breakdown = ScoreBreakdown(
                required_skills_score=round(req_score, 2),
                preferred_skills_score=round(pref_score, 2),
                projects_experience_score=round(proj_score, 2),
                education_qualifications_score=round(edu_score, 2),
                semantic_relevance_score=round(sem_score, 2),
            )

            all_matched = list(dict.fromkeys(matched_req + matched_pref))

            evaluated_results.append(
                JobMatchResult(
                    job=job,
                    overall_match_score=overall_score,
                    score_breakdown=breakdown,
                    matched_skills=all_matched,
                    missing_required_skills=missing_req,
                    missing_preferred_skills=missing_pref,
                    reasoning=reasoning,
                    recommendation_tier=tier,
                )
            )

        evaluated_results.sort(key=lambda x: x.overall_match_score, reverse=True)
        top_results = evaluated_results[: request.top_k]

        if request.use_llm_reasoning and top_results:
            self._enrich_top_k_llm_reasoning(candidate, top_results, faceted_metadata)

        return MatchResponse(
            candidate_name=candidate.candidate_name,
            candidate_skills=candidate_skills,
            total_evaluated_jobs=len(candidate_jobs_dict),
            results=top_results,
        )

    @staticmethod
    def _compute_resume_hash(candidate: CandidateProfile) -> str:
        payload = json.dumps(
            {
                "name": candidate.candidate_name or "",
                "major": candidate.degree_major or "",
                "gpa": candidate.gpa,
                "skills": candidate.skills,
                "projects": candidate.projects,
                "work_experiences": candidate.work_experiences,
            },
            sort_keys=True,
            default=str,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def clear_llm_reasoning_cache(self) -> None:
        self._llm_reasoning_cache.clear()
        self.llm_cache_hits = 0
        self.llm_cache_misses = 0

    def _enrich_top_k_llm_reasoning(
        self,
        candidate: CandidateProfile,
        top_results: List[JobMatchResult],
        faceted_metadata: Dict[str, Tuple[List[str], List[str], List[str]]],
    ) -> None:
        """Populate LLM reasoning ONLY for Top-K results concurrently, backed by bounded LRU cache."""
        resume_hash = self._compute_resume_hash(candidate)
        uncached: List[JobMatchResult] = []

        for res in top_results:
            cache_key = (resume_hash, res.job.id, round(res.overall_match_score, 2))
            cached = self._llm_reasoning_cache.get(cache_key)
            if cached is not None:
                self.llm_cache_hits += 1
                self._llm_reasoning_cache.move_to_end(cache_key)
                res.reasoning = cached
            else:
                self.llm_cache_misses += 1
                uncached.append(res)

        if not uncached:
            return

        def _fetch_one(item: JobMatchResult) -> Tuple[JobMatchResult, Optional[str]]:
            matched_req, missing_req, matched_pref = faceted_metadata.get(item.job.id, ([], [], []))
            llm_text = self._try_ollama_reasoning(
                candidate=candidate,
                job=item.job,
                matched_req=matched_req,
                missing_req=missing_req,
                matched_pref=matched_pref,
            )
            return item, llm_text

        with ThreadPoolExecutor(max_workers=min(5, len(uncached))) as executor:
            for item, llm_text in executor.map(_fetch_one, uncached):
                if llm_text:
                    item.reasoning = llm_text
                cache_key = (resume_hash, item.job.id, round(item.overall_match_score, 2))
                self._llm_reasoning_cache[cache_key] = item.reasoning
                if len(self._llm_reasoning_cache) > self._llm_reasoning_cache_size:
                    self._llm_reasoning_cache.popitem(last=False)

    def _compute_project_score(self, candidate: CandidateProfile, job: StandardJobPosting) -> float:
        if not candidate.projects and not candidate.work_experiences:
            return 35.0

        all_target_skills = list(job.required_skills) + list(job.preferred_skills)
        applied_skills: Set[str] = set()
        domain_tokens = {w for w in re.split(r"[^\w]+", (job.domain or "").lower()) if len(w) > 3}
        domain_aligned_items = 0

        def _scan_items(items: List[Any], field_names: Tuple[str, ...]) -> None:
            nonlocal domain_aligned_items
            for item in items:
                techs: List[Any] = []
                text_parts: List[str] = []
                if isinstance(item, dict):
                    for fn in field_names:
                        if item.get(fn):
                            techs = item.get(fn) or []
                            break
                    text_parts = [
                        str(item.get("title") or item.get("role_title") or ""),
                        str(item.get("description") or item.get("summary") or ""),
                    ]
                else:
                    for fn in field_names:
                        val = getattr(item, fn, None)
                        if val:
                            techs = val
                            break
                    text_parts = [
                        str(getattr(item, "title", "") or getattr(item, "role_title", "") or ""),
                        str(getattr(item, "description", "") or getattr(item, "summary", "") or ""),
                    ]

                item_norms = {self._normalize_token(str(t)) for t in techs if t}
                for target in all_target_skills:
                    if self._match_skill(item_norms, target):
                        applied_skills.add(self._normalize_token(target))

                combined = " ".join(text_parts).lower()
                if any(dt in combined for dt in domain_tokens):
                    domain_aligned_items += 1

        _scan_items(candidate.projects or [], ("technologies", "technologies_used", "tech_stack"))
        _scan_items(candidate.work_experiences or [], ("technologies_used", "technologies", "skills"))

        req_cov = sum(1 for req in job.required_skills if self._normalize_token(req) in applied_skills)
        req_ratio = req_cov / max(1, len(job.required_skills))
        exp_bonus = min(15.0, len(candidate.work_experiences or []) * 10.0)
        domain_bonus = min(10.0, domain_aligned_items * 5.0)
        base_score = 40.0 + (req_ratio * 45.0) + exp_bonus + domain_bonus
        return round(min(100.0, base_score), 2)

    @staticmethod
    def _compute_education_score(candidate: CandidateProfile, job: StandardJobPosting) -> float:
        major = (candidate.degree_major or "").lower()
        edu_req = (job.education_requirements or "").lower()

        is_cs_related = any(
            kw in major
            for kw in ["computer", "software", "information", "data", "ai", "artificial", "engineering", "b.tech", "b.e.", "b.sc", "m.tech", "ms"]
        )
        score = 72.0 if is_cs_related else 55.0

        # Degree level match against job's education requirement
        has_bachelor_or_higher = any(kw in major for kw in ["b.tech", "b.e.", "bachelor", "b.sc", "m.tech", "master", "ms", "m.sc"])
        if has_bachelor_or_higher and any(kw in edu_req for kw in ["bachelor", "master", "degree", "pursuing", "undergraduate"]):
            score += 12.0

        # GPA calibration
        if candidate.gpa is not None:
            if candidate.gpa >= 3.5:
                score += 12.0
            elif candidate.gpa >= 3.0:
                score += 7.0
            else:
                score += 2.0
        else:
            score += 4.0

        # Certifications signal
        if candidate.certifications:
            score += min(6.0, len(candidate.certifications) * 3.0)

        return round(min(100.0, score), 2)

    @staticmethod
    def _determine_tier(score: float) -> str:
        if score >= 80.0:
            return "Strong Match"
        if score >= 65.0:
            return "Good Match"
        if score >= 50.0:
            return "Partial Match"
        return "Stretch Role"

    def _generate_grounded_reasoning(
        self,
        candidate: CandidateProfile,
        job: StandardJobPosting,
        matched_req: List[str],
        missing_req: List[str],
        matched_pref: List[str],
        missing_pref: List[str],
        use_llm: bool = False,
    ) -> str:
        if use_llm:
            llm_text = self._try_ollama_reasoning(candidate, job, matched_req, missing_req, matched_pref)
            if llm_text:
                return llm_text

        relevant_evidence: List[str] = []
        for p in candidate.projects:
            title = p.get("title", "") if isinstance(p, dict) else getattr(p, "title", "")
            techs = (
                p.get("technologies") or p.get("technologies_used") or []
                if isinstance(p, dict)
                else (getattr(p, "technologies", []) or getattr(p, "technologies_used", []))
            )
            overlap = [t for t in techs if any(self._match_skill({self._normalize_token(str(t))}, req) for req in job.required_skills)]
            if overlap and title:
                relevant_evidence.append(f"'{title}' ({', '.join(str(x) for x in overlap[:3])})")

        return build_concise_match_reasoning(
            matched_req=matched_req,
            missing_req=missing_req,
            matched_pref=matched_pref,
            missing_pref=missing_pref,
            relevant_evidence=relevant_evidence,
        )

    @staticmethod
    def _try_ollama_reasoning(
        candidate: CandidateProfile,
        job: StandardJobPosting,
        matched_req: List[str],
        missing_req: List[str],
        matched_pref: Optional[List[str]] = None,
    ) -> Optional[str]:
        try:
            prompt = build_matching_llm_prompt(
                candidate_name=candidate.candidate_name or "Candidate",
                degree_major=candidate.degree_major or "CS",
                matched_req=matched_req,
                missing_req=missing_req,
                matched_pref=matched_pref or [],
                job_title=job.job_title,
                company=job.company,
            )
            payload = {
                "model": settings.OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
            }
            with httpx.Client(timeout=httpx.Timeout(connect=0.5, read=2.5, write=1.0, pool=1.0)) as client:
                res = client.post(f"{settings.OLLAMA_BASE_URL}/api/generate", json=payload)
                if res.status_code == 200:
                    text = res.json().get("response", "").strip()
                    if text:
                        return text
        except Exception:
            pass
        return None
