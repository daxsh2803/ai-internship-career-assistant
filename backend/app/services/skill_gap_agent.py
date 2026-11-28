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
from app.services.matching_agent import SYNONYM_MAP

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
        if norm_target in candidate_skills_norm:
            return True

        target_synonyms = SYNONYM_MAP.get(norm_target, {norm_target})
        if any(syn in candidate_skills_norm for syn in target_synonyms):
            return True

        for c_skill in candidate_skills_norm:
            if c_skill in target_synonyms:
                return True
            if len(norm_target) > 3 and norm_target in c_skill:
                return True
            if len(c_skill) > 3 and c_skill in norm_target:
                return True

        return False

    def _is_ecosystem_related(self, skill_norm: str, candidate_skills_norm: Set[str]) -> Tuple[bool, Optional[str]]:
        eco = ECOSYSTEM_MAP.get(skill_norm, set())
        for syn in SYNONYM_MAP.get(skill_norm, set()):
            eco.update(ECOSYSTEM_MAP.get(syn, set()))

        overlap = eco.intersection(candidate_skills_norm)
        if overlap:
            matched_tool = sorted(list(overlap))[0]
            return True, matched_tool.capitalize()
        return False, None

    def _generate_importance(self, item_name: str, category: GapCategory, job: StandardJobPosting) -> str:
        norm_item = self._normalize_token(item_name)
        synonyms = SYNONYM_MAP.get(norm_item, {norm_item})

        matching_resp = [
            r for r in job.responsibilities
            if any(tok in r.lower() for tok in [norm_item] + list(synonyms))
        ]

        if matching_resp:
            duty = matching_resp[0].rstrip(".")
            return f"Crucial for core operational responsibility: '{duty}'. At {job.company}, proficiency in {item_name} ensures reliable execution of {job.domain} workflows."

        if category == GapCategory.CRITICAL_MISSING_SKILLS:
            return f"Mandatory technical prerequisite for the {job.job_title} role. {job.company}'s {job.domain} team relies on {item_name} for production implementation."
        elif category == GapCategory.PARTIALLY_DEMONSTRATED_SKILLS:
            return f"Directly supports {job.job_title} duties. While adjacent foundation is present, solidifying {item_name} with end-to-end evidence is necessary for unassisted execution."
        elif category == GapCategory.PREFERRED_SKILLS:
            return f"Competitive differentiator for {job.job_title}. Mastering {item_name} sets candidates apart during technical evaluation for {job.company}."
        elif category == GapCategory.EXPERIENCE_GAPS:
            return f"Provides confidence in candidate's ability to navigate commercial software engineering practices and collaborative agile delivery at {job.company}."
        else:
            return f"Establishes theoretical foundation and compliance with {job.company}'s academic and qualification standards for {job.domain} internships."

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
        top_skills = [s for s in explicit_skills if s and s.lower() != norm_item][:3]
        stack_str = ", ".join(top_skills) if top_skills else "Python and core CS principles"

        if norm_item in ["kafka", "rabbitmq"]:
            return f"Build on your existing {stack_str} foundation by developing an event-driven microservice utilizing {item_name} for asynchronous message streaming, containerized with Docker."
        elif norm_item in ["kubernetes", "k8s"]:
            return f"Extend your Docker containerization experience by deploying a multi-service workload to a local Kubernetes (Minikube or Kind) cluster with custom Ingress, ConfigMaps, and health probes."
        elif norm_item in ["redis"]:
            return f"Incorporate Redis caching and session management into your existing FastAPI and database services to demonstrate latency reduction under load."
        elif norm_item in ["next.js", "react"]:
            return f"Construct a modern responsive interface using Next.js 15 App Router that consumes your existing {stack_str} REST API endpoints, with clean state management."
        elif norm_item in ["typescript"]:
            return f"Migrate a JavaScript or frontend project to TypeScript, implementing strict interfaces, generic API contracts, and robust type checking."
        elif norm_item in ["aws", "gcp", "azure"]:
            return f"Deploy your containerized {stack_str} application to {item_name} (using ECS, Cloud Run, or App Service), provisioning IAM roles and monitoring."
        elif norm_item in ["pytorch", "tensorflow"]:
            return f"Implement and train a custom neural network using {item_name} alongside your Python background, logging evaluation loss curves and benchmark metrics."
        elif norm_item in ["langchain", "llms", "rag"]:
            return f"Architect a retrieval-augmented generation pipeline using {item_name} with local vector search (ChromaDB) connected to a FastAPI backend."
        elif norm_item in ["c++"]:
            return f"Implement high-throughput data structures and multithreaded networking utilities in modern C++20, drawing on your Linux systems background."
        elif norm_item in ["sql", "postgresql", "mysql"]:
            return f"Design a normalized relational schema with indexing and migration scripts, integrating it into your existing {stack_str} application."
        elif norm_item in ["ci/cd", "docker"]:
            return f"Create a GitHub Actions CI/CD workflow that automates testing, linting, and Docker container builds on every pull request."
        elif category == GapCategory.EXPERIENCE_GAPS:
            return f"Contribute to open-source repositories or lead a collaborative sprint using Git branch workflows, pull request reviews, and automated CI pipelines to demonstrate commercial team readiness."
        elif category == GapCategory.QUALIFICATION_GAPS:
            return f"Emphasize your core engineering coursework, high academic standing, and applied technical projects in your resume header to demonstrate equivalent competency."
        else:
            return f"Build a focused demonstration project integrating {item_name} with your proven {stack_str} stack, documenting architectural patterns and test coverage in a GitHub repository."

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
            top_m = ", ".join(fully_matched_req[:4])
            strengths.append(f"Strong core technical alignment on mandatory requirements: {top_m}.")

        if candidate.projects:
            first_proj = candidate.projects[0]
            p_title = first_proj.get("title", "Applied Engineering") if isinstance(first_proj, dict) else getattr(first_proj, "title", "Applied Engineering")
            strengths.append(f"Demonstrated hands-on architectural experience through verified project '{p_title}'.")

        if fully_matched_pref:
            top_p = ", ".join(fully_matched_pref[:3])
            strengths.append(f"Bonus qualification match on preferred tools: {top_p}.")

        if candidate.gpa and candidate.gpa >= 3.5:
            strengths.append(f"Strong academic foundation with a {candidate.gpa:.2f} GPA in {candidate.degree_major or 'Computer Science'}.")
        elif candidate.degree_major:
            strengths.append(f"Direct degree alignment with academic background in {candidate.degree_major}.")

        if candidate.certifications:
            strengths.append(f"Verified industry certification: {', '.join(candidate.certifications[:2])}.")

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
            plan.append(f"Address critical missing skill '{cg.item_name}': {cg.recommendation}")

        for pg in partial_gaps[:2]:
            plan.append(f"Solidify partially demonstrated skill '{pg.item_name}': Build an end-to-end repository module showcasing practical implementation.")

        for eg in exp_gaps[:1]:
            plan.append(f"Bridge industry experience gap: {eg.recommendation}")

        for prg in pref_gaps[:1]:
            plan.append(f"Gain competitive edge: Spend 1-2 weeks acquiring preferred skill '{prg.item_name}' to exceed standard role criteria.")

        if not plan:
            plan.append("Conduct a comprehensive technical mock interview focusing on system design and algorithmic optimization.")
            plan.append("Polish resume project bullet points with quantified business metrics (latency reduction, throughput gains).")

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
                        current_evidence="Listed in candidate's technical skills profile, but lacks practical project or internship implementation evidence.",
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
                        current_evidence=f"Demonstrated in project/experience descriptions ({cite_str}), but omitted from primary technical skills section.",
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
                            current_evidence="Mentioned contextually within project or profile narrative, but lacks dedicated technical breakdown.",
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
                            current_evidence=f"Candidate possesses related ecosystem foundation in {related_tool}, but lacks direct {req_skill} implementation.",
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
                            current_evidence="No demonstrated evidence found in skills, projects, or work history.",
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
                        current_evidence="Listed in technical skills, but lacks practical repository or internship implementation.",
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
                        current_evidence="Optional preferred skill; not currently evidenced in candidate profile.",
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
                    current_evidence=f"Candidate has {len(candidate.projects)} verified academic/personal projects, but no prior formal commercial software engineering internships.",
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
                    current_evidence=f"Prior internship experience is centered on general software engineering rather than specialized {job.domain} development.",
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
                    current_evidence=f"Candidate has {len(domain_projects)} dedicated {job.domain} project(s), whereas competitive applicants typically demonstrate multiple focused repositories.",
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
                    current_evidence=f"Candidate major is '{candidate.degree_major}', while job specifies Computer Science or related STEM disciplines.",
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
                    current_evidence=f"Candidate GPA is {candidate.gpa:.2f}, which is below preferred academic thresholds (>= 3.00).",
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
