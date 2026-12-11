import json
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple, Union
import httpx

from app.core.config import settings
from app.models.m3_schemas import (
    CandidateFacets,
    DimensionComparison,
    GapCategory,
    JobFacets,
    Severity,
    SkillGapAnalysisResponse,
    SkillGapItem,
)
from app.schemas.job import StandardJobPosting
from app.schemas.matching import CandidateProfile
from app.services.dataset_loader import DatasetLoaderService
from app.services.matching_agent import ALIAS_TO_SYNONYMS, SYNONYM_MAP
from app.services.optimized_prompts import build_skill_gap_llm_prompt

ECOSYSTEM_MAP: Dict[str, Set[str]] = {
    "kafka": {"redis", "rabbitmq", "celery", "fastapi", "docker", "event-driven", "backend"},
    "kubernetes": {"docker", "containerization", "linux", "cloud", "aws", "gcp", "azure", "devops"},
    "next.js": {"react", "javascript", "typescript", "frontend", "web", "html", "css", "node.js"},
    "typescript": {"javascript", "node.js", "react", "next.js", "frontend"},
    "langchain": {"python", "llms", "fastapi", "rag", "pytorch", "transformers", "vector search"},
    "llms": {"langchain", "transformers", "pytorch", "hugging face", "python", "generative ai", "ai"},
    "rag": {"langchain", "vector databases", "chromadb", "embeddings", "python", "search"},
    "pytorch": {"python", "tensorflow", "scikit-learn", "numpy", "machine learning", "deep learning"},
    "tensorflow": {"python", "pytorch", "keras", "machine learning", "deep learning"},
    "aws": {"docker", "linux", "cloud", "devops", "ci/cd", "kubernetes"},
    "gcp": {"docker", "linux", "cloud", "kubernetes", "devops"},
    "azure": {"docker", "linux", "cloud", "c#", "devops"},
    "postgresql": {"sql", "mysql", "databases", "sqlite", "fastapi", "backend"},
    "redis": {"caching", "fastapi", "backend", "postgresql", "docker"},
    "spark": {"python", "sql", "pyspark", "data engineering", "big data", "hadoop"},
    "fastapi": {"python", "rest apis", "flask", "django", "backend"},
    "docker": {"linux", "containerization", "devops", "git"},
    "ci/cd": {"git", "github", "docker", "testing", "linux"},
    "graphql": {"rest apis", "react", "node.js", "fastapi"},
    "c++": {"c", "linux", "systems programming", "multithreading", "algorithms"},
    "tailwind": {"css", "html", "react", "next.js"},
    "scikit-learn": {"python", "numpy", "pandas", "machine learning", "data science"},
}

class SkillGapAgent:
    _instance: Optional["SkillGapAgent"] = None

    def __init__(self, data_file: Optional[str] = None):
        self.dataset_loader = DatasetLoaderService.get_instance(data_file)
        self.all_jobs: Dict[str, StandardJobPosting] = {
            j.id: j for j in self.dataset_loader.get_all_postings()
        }

    @classmethod
    def get_instance(cls, data_file: Optional[str] = None) -> "SkillGapAgent":
        if cls._instance is None:
            cls._instance = cls(data_file)
        return cls._instance

    @staticmethod
    def _normalize_token(text: str) -> str:
        cleaned = re.sub(r"[^\w\+\#\.]+", " ", text.lower()).strip()
        return cleaned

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

    def _extract_project_mapping(self, candidate: CandidateProfile) -> Dict[str, List[str]]:
        mapping: Dict[str, List[str]] = {}
        for proj in candidate.projects:
            title = ""
            techs = []
            if isinstance(proj, dict):
                title = proj.get("title", "")
                techs = proj.get("technologies") or proj.get("technologies_used") or []
            elif hasattr(proj, "title"):
                title = getattr(proj, "title", "")
                techs = getattr(proj, "technologies", []) or getattr(proj, "technologies_used", [])

            for t in techs:
                norm_t = self._normalize_token(str(t))
                if norm_t not in mapping:
                    mapping[norm_t] = []
                if title and title not in mapping[norm_t]:
                    mapping[norm_t].append(title)
        return mapping

    def _extract_experience_mapping(self, candidate: CandidateProfile) -> Dict[str, List[str]]:
        mapping: Dict[str, List[str]] = {}
        for we in candidate.work_experiences:
            comp = ""
            techs = []
            if isinstance(we, dict):
                comp = we.get("company_name", "")
                techs = we.get("technologies_used", [])
            elif hasattr(we, "company_name"):
                comp = getattr(we, "company_name", "")
                techs = getattr(we, "technologies_used", [])

            for t in techs:
                norm_t = self._normalize_token(str(t))
                if norm_t not in mapping:
                    mapping[norm_t] = []
                if comp and comp not in mapping[norm_t]:
                    mapping[norm_t].append(comp)
        return mapping

    def _extract_text_corpus(self, candidate: CandidateProfile) -> str:
        parts: List[str] = []
        if candidate.summary:
            parts.append(candidate.summary)

        for proj in candidate.projects:
            if isinstance(proj, dict):
                parts.append(proj.get("title", ""))
                parts.append(proj.get("summary", ""))
                for h in proj.get("highlights", []) or proj.get("bullets", []):
                    parts.append(str(h))
            else:
                parts.append(getattr(proj, "title", ""))
                parts.append(getattr(proj, "summary", ""))
                for h in getattr(proj, "highlights", []) or getattr(proj, "bullets", []):
                    parts.append(str(h))

        for we in candidate.work_experiences:
            if isinstance(we, dict):
                parts.append(we.get("role_title", ""))
                parts.append(we.get("company_name", ""))
                for b in we.get("bullets", []):
                    parts.append(str(b))
            else:
                parts.append(getattr(we, "role_title", ""))
                parts.append(getattr(we, "company_name", ""))
                for b in getattr(we, "bullets", []):
                    parts.append(str(b))

        return " ".join(parts).lower()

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

    def _is_ecosystem_related(self, skill_norm: str, candidate_skills_norm: Set[str]) -> Tuple[bool, Optional[str]]:
        eco = set(ECOSYSTEM_MAP.get(skill_norm, set()))
        for syn in ALIAS_TO_SYNONYMS.get(skill_norm, SYNONYM_MAP.get(skill_norm, set())):
            eco.update(ECOSYSTEM_MAP.get(syn, set()))

        overlap = eco.intersection(candidate_skills_norm)
        if overlap:
            matched_tool = sorted(list(overlap))[0]
            return True, matched_tool.capitalize()
        return False, None

    def _generate_importance(self, item_name: str, category: GapCategory, job: StandardJobPosting) -> str:
        norm_item = self._normalize_token(item_name)
        synonyms = ALIAS_TO_SYNONYMS.get(norm_item) or SYNONYM_MAP.get(norm_item, {norm_item})

        matching_resp = [
            r for r in job.responsibilities
            if any(tok in r.lower() for tok in [norm_item] + list(synonyms))
        ]

        if matching_resp:
            duty = matching_resp[0].rstrip(".")
            if len(duty) > 90:
                duty = duty[:87].rsplit(" ", 1)[0] + "..."
            return f"Directly supports {job.job_title} duty: '{duty}'."

        if category == GapCategory.CRITICAL_MISSING_SKILLS:
            return f"Required core competency for {job.job_title} at {job.company}."
        if category == GapCategory.PARTIALLY_DEMONSTRATED_SKILLS:
            return f"Supports {job.job_title} delivery; needs applied project proof."
        if category == GapCategory.PREFERRED_SKILLS:
            return f"Preferred differentiator for {job.company}'s {job.domain} team."
        if category == GapCategory.EXPERIENCE_GAPS:
            return f"Signals commercial workflow readiness for {job.company}."
        return f"Baseline academic fit for {job.company}'s {job.domain} role."

    def _generate_recommendation(
        self,
        item_name: str,
        category: GapCategory,
        candidate: CandidateProfile,
        job: StandardJobPosting,
    ) -> str:
        norm_item = self._normalize_token(item_name)
        explicit_skills = [
            s if isinstance(s, str) else s.get("name", "")
            for s in candidate.skills
        ]
        top_skills = [s for s in explicit_skills if s and s.lower() != norm_item][:2]
        stack_str = ", ".join(top_skills) if top_skills else "Python"

        if norm_item in ["kafka", "rabbitmq"]:
            return f"Build an async {item_name} microservice paired with your {stack_str} stack."
        if norm_item in ["kubernetes", "k8s"]:
            return f"Deploy your Dockerized {stack_str} app to local Kubernetes (Kind/Minikube) with health probes."
        if norm_item in ["redis"]:
            return f"Add Redis caching to your {stack_str} API and benchmark latency gains."
        if norm_item in ["next.js", "react"]:
            return f"Build a responsive Next.js/React frontend consuming your {stack_str} REST API."
        if norm_item in ["typescript"]:
            return f"Migrate an existing JS project to TypeScript with strict API interface contracts."
        if norm_item in ["aws", "gcp", "azure"]:
            return f"Deploy your {stack_str} service on {item_name} with IAM roles and basic telemetry."
        if norm_item in ["pytorch", "tensorflow"]:
            return f"Train and benchmark a small {item_name} model using your Python stack."
        if norm_item in ["langchain", "llms", "rag", "generative ai"]:
            return f"Build a {item_name} RAG pipeline backed by ChromaDB and FastAPI."
        if norm_item in ["c++"]:
            return f"Implement a multithreaded C++20 module demonstrating memory-safe RAII."
        if norm_item in ["sql", "postgresql", "mysql"]:
            return f"Design an indexed {item_name} schema and integrate migrations into {stack_str}."
        if norm_item in ["ci/cd", "docker"]:
            return f"Add a GitHub Actions CI/CD workflow running pytest and Docker builds on PRs."
        if category == GapCategory.EXPERIENCE_GAPS:
            return "Ship open-source PRs or sprint deliverables using Git reviews and CI checks."
        if category == GapCategory.QUALIFICATION_GAPS:
            return "Highlight relevant CS coursework, GPA, and applied projects at the top of your resume."
        return f"Build a focused GitHub project pairing {item_name} with your {stack_str} stack."

    def _build_dimension_comparison(self, candidate: CandidateProfile, job: StandardJobPosting) -> DimensionComparison:
        explicit_skills: List[str] = []
        for s in candidate.skills:
            if isinstance(s, str):
                explicit_skills.append(s.strip())
            elif isinstance(s, dict):
                name = s.get("name") or s.get("skill") or ""
                if name:
                    explicit_skills.append(name.strip())

        soft_skills: List[str] = [
            "Analytical Problem Solving",
            "Technical Communication",
            "Agile Collaboration",
            "System Architecture Design",
        ]

        educations: List[str] = []
        for e in candidate.educations:
            inst = e.get("institution_name", "")
            deg = e.get("degree", "")
            maj = e.get("major", "")
            gpa = e.get("gpa")
            year = e.get("graduation_year")
            summary_str = f"{deg} in {maj} - {inst}"
            if gpa:
                summary_str += f" (GPA: {gpa})"
            if year:
                summary_str += f", Class of {year}"
            educations.append(summary_str)

        if not educations and candidate.degree_major:
            fallback_edu = f"{candidate.degree_major} - {candidate.university_name or 'University'}"
            if candidate.gpa:
                fallback_edu += f" (GPA: {candidate.gpa})"
            if candidate.graduation_year:
                fallback_edu += f", Class of {candidate.graduation_year}"
            educations.append(fallback_edu)

        experiences: List[str] = []
        for we in candidate.work_experiences:
            comp = we.get("company_name", "")
            role = we.get("role_title", "")
            techs = we.get("technologies_used", [])
            tech_str = f" ({', '.join(techs)})" if techs else ""
            experiences.append(f"{role} @ {comp}{tech_str}")

        projects: List[str] = []
        for proj in candidate.projects:
            title = proj.get("title", "")
            techs = proj.get("technologies", []) or proj.get("technologies_used", [])
            tech_str = f" ({', '.join(techs)})" if techs else ""
            projects.append(f"{title}{tech_str}")

        tools_techs: List[str] = sorted(list(set(self._extract_all_candidate_skills(candidate))))

        exp_req = [job.experience_requirements] if isinstance(job.experience_requirements, str) else job.experience_requirements
        edu_req = [job.education_requirements] if isinstance(job.education_requirements, str) else job.education_requirements

        cand_facets = CandidateFacets(
            technical_skills=explicit_skills,
            soft_skills=soft_skills,
            education=educations,
            experience=experiences,
            projects=projects,
            certifications=list(candidate.certifications),
            tools_technologies=tools_techs,
        )

        job_facets = JobFacets(
            required_skills=list(job.required_skills),
            preferred_skills=list(job.preferred_skills),
            qualifications=list(job.qualifications),
            experience_requirements=list(exp_req),
            education_requirements=list(edu_req),
            responsibilities=list(job.responsibilities),
        )

        return DimensionComparison(
            candidate=cand_facets,
            job=job_facets,
            technical_skills=cand_facets.technical_skills,
            soft_skills=cand_facets.soft_skills,
            education=cand_facets.education,
            experience=cand_facets.experience,
            projects=cand_facets.projects,
            certifications=cand_facets.certifications,
            tools_technologies=cand_facets.tools_technologies,
            required_skills=job_facets.required_skills,
            preferred_skills=job_facets.preferred_skills,
            qualifications=job_facets.qualifications,
            experience_requirements=job_facets.experience_requirements,
            education_requirements=job_facets.education_requirements,
            responsibilities=job_facets.responsibilities,
        )

    def _compute_readiness(
        self,
        critical_gaps: List[SkillGapItem],
        partial_gaps: List[SkillGapItem],
        pref_gaps: List[SkillGapItem],
        exp_gaps: List[SkillGapItem],
        qual_gaps: List[SkillGapItem],
        total_req: int,
        total_pref: int,
        candidate_projects_count: int,
        candidate_gpa: Optional[float],
    ) -> Tuple[float, str]:
        matched_req_count = max(0, total_req - len(critical_gaps) - len(partial_gaps))
        req_score = ((matched_req_count + 0.6 * len(partial_gaps)) / max(1, total_req)) * 100.0

        matched_pref_count = max(0, total_pref - len(pref_gaps))
        pref_score = (matched_pref_count / max(1, total_pref)) * 100.0 if total_pref > 0 else 100.0

        proj_base = 50.0 + min(50.0, candidate_projects_count * 15.0)
        proj_score = max(40.0, proj_base - (len(exp_gaps) * 10.0))

        edu_score = 85.0
        if candidate_gpa:
            if candidate_gpa >= 3.5:
                edu_score += 15.0
            elif candidate_gpa >= 3.0:
                edu_score += 5.0
        edu_score = max(50.0, min(100.0, edu_score - (len(qual_gaps) * 15.0)))

        overall = (0.40 * req_score) + (0.25 * proj_score) + (0.15 * pref_score) + (0.20 * edu_score)
        overall = round(max(0.0, min(100.0, overall)), 2)

        if overall >= 80.0:
            level = "Ready to Apply"
        elif overall >= 65.0:
            level = "Minor Gaps"
        elif overall >= 50.0:
            level = "Moderate Upskilling Needed"
        else:
            level = "Significant Preparation Needed"

        return overall, level

    def _generate_strengths_summary(
        self,
        candidate: CandidateProfile,
        job: StandardJobPosting,
        fully_matched_req: List[str],
        fully_matched_pref: List[str],
    ) -> List[str]:
        strengths: List[str] = []

        if fully_matched_req:
            strengths.append(f"Matched core technical requirements: {', '.join(fully_matched_req[:4])}.")

        if candidate.projects:
            first_proj = candidate.projects[0]
            p_title = first_proj.get("title", "Applied Engineering") if isinstance(first_proj, dict) else getattr(first_proj, "title", "Applied Engineering")
            strengths.append(f"Applied technical project evidence in '{p_title}'.")

        if fully_matched_pref:
            strengths.append(f"Preferred skill match: {', '.join(fully_matched_pref[:3])}.")

        if candidate.gpa and candidate.gpa >= 3.5:
            strengths.append(f"Strong academics: {candidate.gpa:.2f} GPA ({candidate.degree_major or 'CS'}).")
        elif candidate.degree_major:
            strengths.append(f"Degree alignment in {candidate.degree_major}.")

        if candidate.certifications:
            strengths.append(f"Certified: {', '.join(candidate.certifications[:2])}.")

        return strengths[:5]

    def _generate_action_plan(
        self,
        critical_gaps: List[SkillGapItem],
        partial_gaps: List[SkillGapItem],
        pref_gaps: List[SkillGapItem],
        exp_gaps: List[SkillGapItem],
    ) -> List[str]:
        plan: List[str] = []

        for cg in critical_gaps[:2]:
            plan.append(f"[High] {cg.item_name}: {cg.recommendation}")

        for pg in partial_gaps[:2]:
            plan.append(f"[Medium] {pg.item_name}: {pg.recommendation}")

        for eg in exp_gaps[:1]:
            plan.append(f"[Experience] {eg.recommendation}")

        for prg in pref_gaps[:1]:
            plan.append(f"[Preferred] {prg.item_name}: {prg.recommendation}")

        if not plan:
            plan.append("Run timed mock interviews focused on system design and project trade-offs.")
            plan.append("Quantify resume bullet metrics (latency, throughput, test coverage).")

        return plan[:5]

    def analyze_gap(
        self,
        candidate: CandidateProfile,
        job: StandardJobPosting,
        use_llm: bool = False,
    ) -> SkillGapAnalysisResponse:
        candidate_skills = self._extract_all_candidate_skills(candidate)
        candidate_skills_norm: Set[str] = {self._normalize_token(s) for s in candidate_skills}

        explicit_skills: List[str] = []
        for s in candidate.skills:
            if isinstance(s, str):
                explicit_skills.append(s.strip())
            elif isinstance(s, dict):
                name = s.get("name") or s.get("skill") or ""
                if name:
                    explicit_skills.append(name.strip())
        explicit_skills_norm: Set[str] = {self._normalize_token(s) for s in explicit_skills}

        project_mapping = self._extract_project_mapping(candidate)
        experience_mapping = self._extract_experience_mapping(candidate)
        text_corpus = self._extract_text_corpus(candidate)

        critical_missing: List[SkillGapItem] = []
        partially_demonstrated: List[SkillGapItem] = []
        preferred_gaps: List[SkillGapItem] = []
        experience_gaps: List[SkillGapItem] = []
        qualification_gaps: List[SkillGapItem] = []

        fully_matched_req: List[str] = []
        fully_matched_pref: List[str] = []

        for req_skill in job.required_skills:
            norm_s = self._normalize_token(req_skill)
            has_explicit = self._match_skill(explicit_skills_norm, req_skill)
            has_any = self._match_skill(candidate_skills_norm, req_skill)

            project_cites = project_mapping.get(norm_s, [])
            for syn in SYNONYM_MAP.get(norm_s, set()):
                project_cites.extend(project_mapping.get(syn, []))

            exp_cites = experience_mapping.get(norm_s, [])
            for syn in SYNONYM_MAP.get(norm_s, set()):
                exp_cites.extend(experience_mapping.get(syn, []))

            has_evidence = bool(project_cites or exp_cites)

            if has_explicit and has_evidence:
                fully_matched_req.append(req_skill)
            elif has_explicit and not has_evidence:
                imp = self._generate_importance(req_skill, GapCategory.PARTIALLY_DEMONSTRATED_SKILLS, job)
                rec = self._generate_recommendation(req_skill, GapCategory.PARTIALLY_DEMONSTRATED_SKILLS, candidate, job)
                partially_demonstrated.append(
                    SkillGapItem(
                        item_name=req_skill,
                        category=GapCategory.PARTIALLY_DEMONSTRATED_SKILLS,
                        severity=Severity.MEDIUM.value,
                        current_evidence="Listed in skills, but lacks project/internship evidence.",
                        importance_for_role=imp,
                        recommendation=rec,
                    )
                )
            elif not has_explicit and has_evidence:
                matched_sources = list(dict.fromkeys(project_cites + exp_cites))
                cite_str = ", ".join(matched_sources[:2])
                imp = self._generate_importance(req_skill, GapCategory.PARTIALLY_DEMONSTRATED_SKILLS, job)
                rec = self._generate_recommendation(req_skill, GapCategory.PARTIALLY_DEMONSTRATED_SKILLS, candidate, job)
                partially_demonstrated.append(
                    SkillGapItem(
                        item_name=req_skill,
                        category=GapCategory.PARTIALLY_DEMONSTRATED_SKILLS,
                        severity=Severity.MEDIUM.value,
                        current_evidence=f"Used in {cite_str}; missing from primary skills list.",
                        importance_for_role=imp,
                        recommendation=rec,
                    )
                )
            else:
                in_corpus = any(tok in text_corpus for tok in [norm_s] + list(SYNONYM_MAP.get(norm_s, set())))
                is_related, related_tool = self._is_ecosystem_related(norm_s, candidate_skills_norm)

                if in_corpus:
                    imp = self._generate_importance(req_skill, GapCategory.PARTIALLY_DEMONSTRATED_SKILLS, job)
                    rec = self._generate_recommendation(req_skill, GapCategory.PARTIALLY_DEMONSTRATED_SKILLS, candidate, job)
                    partially_demonstrated.append(
                        SkillGapItem(
                            item_name=req_skill,
                            category=GapCategory.PARTIALLY_DEMONSTRATED_SKILLS,
                            severity=Severity.MEDIUM.value,
                            current_evidence="Mentioned in narrative; lacks explicit technical breakdown.",
                            importance_for_role=imp,
                            recommendation=rec,
                        )
                    )
                elif is_related and related_tool:
                    imp = self._generate_importance(req_skill, GapCategory.PARTIALLY_DEMONSTRATED_SKILLS, job)
                    rec = self._generate_recommendation(req_skill, GapCategory.PARTIALLY_DEMONSTRATED_SKILLS, candidate, job)
                    partially_demonstrated.append(
                        SkillGapItem(
                            item_name=req_skill,
                            category=GapCategory.PARTIALLY_DEMONSTRATED_SKILLS,
                            severity=Severity.MEDIUM.value,
                            current_evidence=f"Adjacent skill ({related_tool}) present; no direct {req_skill} proof.",
                            importance_for_role=imp,
                            recommendation=rec,
                        )
                    )
                else:
                    imp = self._generate_importance(req_skill, GapCategory.CRITICAL_MISSING_SKILLS, job)
                    rec = self._generate_recommendation(req_skill, GapCategory.CRITICAL_MISSING_SKILLS, candidate, job)
                    critical_missing.append(
                        SkillGapItem(
                            item_name=req_skill,
                            category=GapCategory.CRITICAL_MISSING_SKILLS,
                            severity=Severity.HIGH.value,
                            current_evidence="Not evidenced in skills, projects, or work history.",
                            importance_for_role=imp,
                            recommendation=rec,
                        )
                    )

        for pref_skill in job.preferred_skills:
            norm_s = self._normalize_token(pref_skill)
            has_explicit = self._match_skill(explicit_skills_norm, pref_skill)
            has_any = self._match_skill(candidate_skills_norm, pref_skill)

            project_cites = project_mapping.get(norm_s, [])
            for syn in SYNONYM_MAP.get(norm_s, set()):
                project_cites.extend(project_mapping.get(syn, []))

            has_evidence = bool(project_cites)

            if has_explicit and has_evidence:
                fully_matched_pref.append(pref_skill)
            elif has_explicit and not has_evidence:
                imp = self._generate_importance(pref_skill, GapCategory.PARTIALLY_DEMONSTRATED_SKILLS, job)
                rec = self._generate_recommendation(pref_skill, GapCategory.PARTIALLY_DEMONSTRATED_SKILLS, candidate, job)
                partially_demonstrated.append(
                    SkillGapItem(
                        item_name=pref_skill,
                        category=GapCategory.PARTIALLY_DEMONSTRATED_SKILLS,
                        severity=Severity.LOW.value,
                        current_evidence="Listed in skills; lacks repo/internship proof.",
                        importance_for_role=imp,
                        recommendation=rec,
                    )
                )
            else:
                imp = self._generate_importance(pref_skill, GapCategory.PREFERRED_SKILLS, job)
                rec = self._generate_recommendation(pref_skill, GapCategory.PREFERRED_SKILLS, candidate, job)
                preferred_gaps.append(
                    SkillGapItem(
                        item_name=pref_skill,
                        category=GapCategory.PREFERRED_SKILLS,
                        severity=Severity.LOW.value,
                        current_evidence="Optional preferred skill not currently in profile.",
                        importance_for_role=imp,
                        recommendation=rec,
                    )
                )

        exp_req_str = str(job.experience_requirements).lower()
        if not candidate.work_experiences:
            imp = self._generate_importance("Commercial Internship Experience", GapCategory.EXPERIENCE_GAPS, job)
            rec = self._generate_recommendation("Commercial Internship Experience", GapCategory.EXPERIENCE_GAPS, candidate, job)
            experience_gaps.append(
                SkillGapItem(
                    item_name="Commercial Internship Experience",
                    category=GapCategory.EXPERIENCE_GAPS,
                    severity=Severity.MEDIUM.value,
                    current_evidence=f"{len(candidate.projects)} verified projects; no formal prior internship listed.",
                    importance_for_role=imp,
                    recommendation=rec,
                )
            )

        domain_keywords = [w for w in re.split(r"[^\w]+", job.domain.lower()) if len(w) > 3 and w not in ["and", "with"]]
        domain_exp_matches = []
        for we in candidate.work_experiences:
            we_text = json.dumps(we).lower() if isinstance(we, dict) else str(we).lower()
            if any(dk in we_text for dk in domain_keywords):
                domain_exp_matches.append(we)

        if not domain_exp_matches and candidate.work_experiences:
            imp = self._generate_importance(f"{job.domain} Industry Experience", GapCategory.EXPERIENCE_GAPS, job)
            rec = self._generate_recommendation(f"{job.domain} Industry Experience", GapCategory.EXPERIENCE_GAPS, candidate, job)
            experience_gaps.append(
                SkillGapItem(
                    item_name=f"{job.domain} Industry Experience",
                    category=GapCategory.EXPERIENCE_GAPS,
                    severity=Severity.MEDIUM.value,
                    current_evidence=f"Prior work focused outside {job.domain}.",
                    importance_for_role=imp,
                    recommendation=rec,
                )
            )

        domain_projects = []
        for p in candidate.projects:
            p_text = json.dumps(p).lower() if isinstance(p, dict) else str(p).lower()
            if any(dk in p_text for dk in domain_keywords):
                domain_projects.append(p)

        if len(domain_projects) < 2 and candidate.projects:
            imp = self._generate_importance(f"{job.domain} Production Projects", GapCategory.EXPERIENCE_GAPS, job)
            rec = self._generate_recommendation(f"{job.domain} Production Projects", GapCategory.EXPERIENCE_GAPS, candidate, job)
            experience_gaps.append(
                SkillGapItem(
                    item_name=f"{job.domain} Production Projects",
                    category=GapCategory.EXPERIENCE_GAPS,
                    severity=Severity.MEDIUM.value,
                    current_evidence=f"{len(domain_projects)} focused {job.domain} project(s) vs. 2+ recommended.",
                    importance_for_role=imp,
                    recommendation=rec,
                )
            )

        candidate_major = (candidate.degree_major or "").lower()
        is_stem_cs = any(w in candidate_major for w in ["computer", "software", "information", "data", "artificial", "ai", "engineer", "math"])
        if candidate_major and not is_stem_cs:
            imp = self._generate_importance("Computer Science Academic Degree", GapCategory.QUALIFICATION_GAPS, job)
            rec = self._generate_recommendation("Computer Science Academic Degree", GapCategory.QUALIFICATION_GAPS, candidate, job)
            qualification_gaps.append(
                SkillGapItem(
                    item_name="Computer Science / STEM Academic Major",
                    category=GapCategory.QUALIFICATION_GAPS,
                    severity=Severity.MEDIUM.value,
                    current_evidence=f"Major '{candidate.degree_major}' differs from typical CS/STEM target.",
                    importance_for_role=imp,
                    recommendation=rec,
                )
            )

        if candidate.gpa is not None and candidate.gpa < 3.0:
            imp = self._generate_importance("Academic GPA Threshold", GapCategory.QUALIFICATION_GAPS, job)
            rec = self._generate_recommendation("Academic GPA Threshold", GapCategory.QUALIFICATION_GAPS, candidate, job)
            qualification_gaps.append(
                SkillGapItem(
                    item_name="Academic GPA Threshold",
                    category=GapCategory.QUALIFICATION_GAPS,
                    severity=Severity.LOW.value,
                    current_evidence=f"GPA {candidate.gpa:.2f} is below preferred >= 3.00.",
                    importance_for_role=imp,
                    recommendation=rec,
                )
            )

        dimension_comparison = self._build_dimension_comparison(candidate, job)

        readiness_score, readiness_level = self._compute_readiness(
            critical_gaps=critical_missing,
            partial_gaps=partially_demonstrated,
            pref_gaps=preferred_gaps,
            exp_gaps=experience_gaps,
            qual_gaps=qualification_gaps,
            total_req=len(job.required_skills),
            total_pref=len(job.preferred_skills),
            candidate_projects_count=len(candidate.projects),
            candidate_gpa=candidate.gpa,
        )

        all_gaps: List[SkillGapItem] = (
            critical_missing
            + partially_demonstrated
            + preferred_gaps
            + experience_gaps
            + qualification_gaps
        )

        gaps_by_cat: Dict[str, List[SkillGapItem]] = {
            GapCategory.CRITICAL_MISSING_SKILLS.value: critical_missing,
            GapCategory.PARTIALLY_DEMONSTRATED_SKILLS.value: partially_demonstrated,
            GapCategory.PREFERRED_SKILLS.value: preferred_gaps,
            GapCategory.EXPERIENCE_GAPS.value: experience_gaps,
            GapCategory.QUALIFICATION_GAPS.value: qualification_gaps,
        }

        strengths = self._generate_strengths_summary(
            candidate=candidate,
            job=job,
            fully_matched_req=fully_matched_req,
            fully_matched_pref=fully_matched_pref,
        )

        action_plan = self._generate_action_plan(
            critical_gaps=critical_missing,
            partial_gaps=partially_demonstrated,
            pref_gaps=preferred_gaps,
            exp_gaps=experience_gaps,
        )

        return SkillGapAnalysisResponse(
            job_id=job.id,
            job_title=job.job_title,
            company=job.company,
            candidate_name=candidate.candidate_name,
            overall_readiness_score=readiness_score,
            readiness_level=readiness_level,
            dimension_comparison=dimension_comparison,
            gaps_by_category=gaps_by_cat,
            all_gaps=all_gaps,
            strengths_summary=strengths,
            personalized_action_plan=action_plan,
        )
