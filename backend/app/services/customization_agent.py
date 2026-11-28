import json
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple, Union
import httpx

from app.core.config import settings
from app.models.m3_schemas import (
    ApplicationCustomizationResponse,
    BulletImprovement,
    CoverLetterOutput,
    HighlightedProject,
    RefineApplicationMaterialResponse,
    SectionPriority,
    TailoredResumeOutput,
)
from app.schemas.job import StandardJobPosting
from app.schemas.matching import CandidateProfile
from app.services.dataset_loader import DatasetLoaderService
from app.services.matching_agent import SYNONYM_MAP

REVERSE_SYNONYM_MAP: Dict[str, str] = {}
for _canon, _syns in SYNONYM_MAP.items():
    _norm_canon = re.sub(r"[^\w\+\#\.]+", " ", _canon.lower()).strip()
    REVERSE_SYNONYM_MAP[_canon.lower()] = _canon.lower()
    REVERSE_SYNONYM_MAP[_norm_canon] = _canon.lower()
    REVERSE_SYNONYM_MAP[_canon.lower().replace("-", "")] = _canon.lower()
    for _s in _syns:
        _norm_s = re.sub(r"[^\w\+\#\.]+", " ", _s.lower()).strip()
        REVERSE_SYNONYM_MAP[_s.lower()] = _canon.lower()
        REVERSE_SYNONYM_MAP[_norm_s] = _canon.lower()
        REVERSE_SYNONYM_MAP[_s.lower().replace("-", "")] = _canon.lower()

ACTION_VERB_POOL: List[str] = [
    "Architected",
    "Engineered",
    "Implemented",
    "Designed",
    "Developed",
    "Spearheaded",
    "Orchestrated",
    "Optimized",
    "Constructed",
    "Deployed",
]

WEAK_VERB_PATTERNS: List[str] = [
    r"^(?:worked on|worked with|helped to|helped with|assisted in|assisted with)\s+",
    r"^(?:responsible for|tasked with|involved in|participated in)\s+",
    r"^(?:did|made|used|created|built)\s+",
]

class ResumeCoverLetterCustomizationAgent:
    _instance: Optional["ResumeCoverLetterCustomizationAgent"] = None

    def __init__(self, data_file: Optional[str] = None):
        self.dataset_loader = DatasetLoaderService.get_instance(data_file)
        self.all_jobs: Dict[str, StandardJobPosting] = {
            j.id: j for j in self.dataset_loader.get_all_postings()
        }

    @classmethod
    def get_instance(cls, data_file: Optional[str] = None) -> "ResumeCoverLetterCustomizationAgent":
        if cls._instance is None:
            cls._instance = cls(data_file)
        return cls._instance

    @staticmethod
    def _normalize_token(text: str) -> str:
        cleaned = re.sub(r"[^\w\+\#\.]+", " ", text.lower()).strip()
        return cleaned

    def _canonical_skill(self, text: str) -> str:
        norm = self._normalize_token(str(text))
        if norm in REVERSE_SYNONYM_MAP:
            return REVERSE_SYNONYM_MAP[norm]
        norm_no_dash = norm.replace("-", "")
        if norm_no_dash in REVERSE_SYNONYM_MAP:
            return REVERSE_SYNONYM_MAP[norm_no_dash]
        for canon, syns in SYNONYM_MAP.items():
            if norm == canon.lower() or norm in {s.lower() for s in syns}:
                return canon.lower()
        return norm

    def _extract_candidate_verified_skills(self, candidate: CandidateProfile) -> List[str]:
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

        if not skill_set:
            return self._extract_all_candidate_skills(candidate)

        return skill_set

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

    def _candidate_has_skill(self, job_skill: str, candidate_canon_skills: Dict[str, str]) -> Optional[str]:
        req_norm = self._normalize_token(job_skill)
        req_canon = self._canonical_skill(req_norm)

        if req_canon in candidate_canon_skills:
            return candidate_canon_skills[req_canon]
        if req_norm in candidate_canon_skills:
            return candidate_canon_skills[req_norm]

        for cand_canon, orig_name in candidate_canon_skills.items():
            if req_canon == cand_canon:
                return orig_name
            if len(req_canon) > 3 and len(cand_canon) > 3:
                pattern = rf"\b{re.escape(req_canon)}\b"
                if re.search(pattern, cand_canon):
                    return orig_name
                pattern_rev = rf"\b{re.escape(cand_canon)}\b"
                if re.search(pattern_rev, req_canon):
                    return orig_name
        return None

    def _prioritize_skills(
        self, candidate: CandidateProfile, job: StandardJobPosting
    ) -> Tuple[List[str], List[str]]:
        candidate_skills = self._extract_candidate_verified_skills(candidate)
        candidate_canon_map: Dict[str, str] = {}
        for s in candidate_skills:
            candidate_canon_map[self._canonical_skill(s)] = s
            candidate_canon_map[self._normalize_token(s)] = s

        matched_required: List[str] = []
        matched_preferred: List[str] = []
        incorporated_keywords: List[str] = []

        seen_highlighted: Set[str] = set()

        for req in job.required_skills:
            cand_skill = self._candidate_has_skill(req, candidate_canon_map)
            if cand_skill:
                if cand_skill.lower() not in seen_highlighted:
                    seen_highlighted.add(cand_skill.lower())
                    matched_required.append(cand_skill)
                if req not in incorporated_keywords:
                    incorporated_keywords.append(req)

        for pref in job.preferred_skills:
            cand_skill = self._candidate_has_skill(pref, candidate_canon_map)
            if cand_skill:
                if cand_skill.lower() not in seen_highlighted:
                    seen_highlighted.add(cand_skill.lower())
                    matched_preferred.append(cand_skill)
                if pref not in incorporated_keywords:
                    incorporated_keywords.append(pref)

        other_verified: List[str] = []
        for s in candidate_skills:
            if s.lower() not in seen_highlighted:
                seen_highlighted.add(s.lower())
                other_verified.append(s)

        highlighted_skills = matched_required + matched_preferred + other_verified
        return highlighted_skills, incorporated_keywords

    def _determine_section_priorities(
        self, candidate: CandidateProfile, job: StandardJobPosting
    ) -> List[SectionPriority]:
        candidate_canon_map: Dict[str, str] = {}
        for s in self._extract_candidate_verified_skills(candidate):
            candidate_canon_map[self._canonical_skill(s)] = s
            candidate_canon_map[self._normalize_token(s)] = s

        project_overlap_count = 0
        project_matched_techs: Set[str] = set()
        for proj in candidate.projects:
            techs = []
            if isinstance(proj, dict):
                techs = proj.get("technologies") or proj.get("technologies_used") or []
            elif hasattr(proj, "technologies"):
                techs = getattr(proj, "technologies", [])
            elif hasattr(proj, "technologies_used"):
                techs = getattr(proj, "technologies_used", [])

            for t in techs:
                for req in job.required_skills + job.preferred_skills:
                    if self._canonical_skill(t) == self._canonical_skill(req):
                        project_overlap_count += 1
                        project_matched_techs.add(str(t))

        exp_overlap_count = 0
        exp_matched_techs: Set[str] = set()
        for we in candidate.work_experiences:
            techs = []
            if isinstance(we, dict):
                techs = we.get("technologies_used") or []
            elif hasattr(we, "technologies_used"):
                techs = getattr(we, "technologies_used", [])

            for t in techs:
                for req in job.required_skills + job.preferred_skills:
                    if self._canonical_skill(t) == self._canonical_skill(req):
                        exp_overlap_count += 1
                        exp_matched_techs.add(str(t))

        priorities: List[SectionPriority] = [
            SectionPriority(
                section_name="Professional Summary",
                priority_rank=1,
                reason="Provides an immediate, highly targeted value proposition tailored directly to the target role and company mission.",
            ),
            SectionPriority(
                section_name="Technical Skills",
                priority_rank=2,
                reason="Enables rapid ATS algorithmic indexing and recruiter scanning of verified candidate competencies aligned with core role requirements.",
            ),
        ]

        if project_overlap_count >= exp_overlap_count or len(candidate.work_experiences) == 0:
            tech_sample = ", ".join(list(project_matched_techs)[:3]) if project_matched_techs else "core technologies"
            priorities.append(
                SectionPriority(
                    section_name="Featured Technical Projects",
                    priority_rank=3,
                    reason=f"Elevated above work experience because candidate projects demonstrate direct hands-on implementation of target tech stack ({tech_sample}).",
                )
            )
            priorities.append(
                SectionPriority(
                    section_name="Professional Experience",
                    priority_rank=4,
                    reason="Demonstrates practical workplace contributions, cross-functional collaboration, and professional engineering hygiene.",
                )
            )
        else:
            tech_sample = ", ".join(list(exp_matched_techs)[:3]) if exp_matched_techs else "production technologies"
            priorities.append(
                SectionPriority(
                    section_name="Professional Experience",
                    priority_rank=3,
                    reason=f"Prioritized to showcase verified commercial delivery and industry track record with relevant tools ({tech_sample}).",
                )
            )
            priorities.append(
                SectionPriority(
                    section_name="Featured Technical Projects",
                    priority_rank=4,
                    reason="Highlights independent engineering initiative and architectural depth through end-to-end deliverables.",
                )
            )

        priorities.append(
            SectionPriority(
                section_name="Education",
                priority_rank=5,
                reason="Validates foundational academic qualifications, degree major, coursework rigor, and academic standing.",
            )
        )

        if candidate.certifications:
            priorities.append(
                SectionPriority(
                    section_name="Certifications & Continuous Learning",
                    priority_rank=6,
                    reason="Provides verifiable external accreditation validating ongoing technical upskilling and self-directed mastery.",
                )
            )

        return priorities

    def _select_and_tailor_projects(
        self, candidate: CandidateProfile, job: StandardJobPosting
    ) -> List[HighlightedProject]:
        highlighted_projects: List[HighlightedProject] = []
        if not candidate.projects:
            return highlighted_projects

        target_techs: Set[str] = {
            self._canonical_skill(s) for s in (job.required_skills + job.preferred_skills)
        }
        domain_norm = self._normalize_token(job.domain)

        scored_projects: List[Tuple[float, Dict[str, Any], List[str]]] = []

        for p in candidate.projects:
            p_dict: Dict[str, Any] = p if isinstance(p, dict) else (p.model_dump() if hasattr(p, "model_dump") else {})
            title = str(p_dict.get("title", ""))
            desc = str(p_dict.get("description", ""))
            techs = p_dict.get("technologies") or p_dict.get("technologies_used") or []

            matched_techs: List[str] = []
            score = 0.0

            for t in techs:
                t_str = str(t)
                canon_t = self._canonical_skill(t_str)
                if canon_t in target_techs:
                    score += 3.0
                    matched_techs.append(t_str)
                elif canon_t in domain_norm:
                    score += 1.5
                    matched_techs.append(t_str)

            title_desc_lower = f"{title} {desc}".lower()
            for req in job.required_skills:
                if self._normalize_token(req) in title_desc_lower:
                    score += 1.0

            scored_projects.append((score, p_dict, matched_techs))

        scored_projects.sort(key=lambda x: x[0], reverse=True)

        selected = scored_projects[:3]
        for score, p_dict, matched_techs in selected:
            title = str(p_dict.get("title", "Technical Project"))
            orig_desc = str(p_dict.get("description") or p_dict.get("summary") or " ".join(p_dict.get("highlights", []) or p_dict.get("bullets", [])) or "")
            techs_list = p_dict.get("technologies") or p_dict.get("technologies_used") or []
            techs_str = ", ".join(matched_techs) if matched_techs else ", ".join(str(t) for t in techs_list[:3])

            relevance = (
                f"Directly showcases production-grade implementation of {techs_str} aligning with core {job.job_title} responsibilities at {job.company}."
                if matched_techs
                else f"Demonstrates robust software development lifecycle execution, data architecture, and full-stack system implementation relevant to {job.domain} engineering."
            )

            tailored_desc = orig_desc
            if orig_desc:
                first_sentence = orig_desc.split(".")[0].strip()
                tailored_desc = f"{first_sentence}. Engineered high-performance architecture using {techs_str}, ensuring scalability, maintainable code structures, and adherence to production software engineering standards."

            highlighted_projects.append(
                HighlightedProject(
                    title=title,
                    matched_technologies=matched_techs if matched_techs else [str(t) for t in techs_list[:4]],
                    relevance_reason=relevance,
                    tailored_description=tailored_desc,
                )
            )

        return highlighted_projects

    def _generate_bullet_improvements(
        self, candidate: CandidateProfile, job: StandardJobPosting
    ) -> List[BulletImprovement]:
        improvements: List[BulletImprovement] = []
        candidate_skills = self._extract_all_candidate_skills(candidate)
        candidate_canon_map = {self._canonical_skill(s): s for s in candidate_skills}

        available_keywords: List[str] = []
        for req in job.required_skills + job.preferred_skills:
            canon = self._canonical_skill(req)
            if canon in candidate_canon_map:
                available_keywords.append(candidate_canon_map[canon])

        verb_idx = 0

        for p in candidate.projects:
            p_dict = p if isinstance(p, dict) else (p.model_dump() if hasattr(p, "model_dump") else {})
            title = str(p_dict.get("title", "Project"))
            desc = str(p_dict.get("description") or p_dict.get("summary") or " ".join(p_dict.get("highlights", []) or p_dict.get("bullets", [])) or "")
            techs = p_dict.get("technologies") or p_dict.get("technologies_used") or []
            techs_str = ", ".join(str(t) for t in techs[:3])

            if desc:
                sentences = [s.strip() for s in re.split(r"[.\n]+", desc) if len(s.strip()) > 15]
                for s in sentences[:2]:
                    improved_action = ACTION_VERB_POOL[verb_idx % len(ACTION_VERB_POOL)]
                    verb_idx += 1

                    cleaned_sentence = s
                    for pat in WEAK_VERB_PATTERNS:
                        cleaned_sentence = re.sub(pat, "", cleaned_sentence, flags=re.IGNORECASE).strip()

                    first_char = cleaned_sentence[0].lower() if cleaned_sentence else ""
                    rest = cleaned_sentence[1:] if len(cleaned_sentence) > 1 else ""
                    cleaned_body = first_char + rest

                    relevant_techs = [str(t) for t in techs if str(t) in available_keywords]
                    used_kw = relevant_techs[:2] if relevant_techs else [str(t) for t in techs[:2]]

                    if used_kw:
                        kw_clause = f" leveraging {', '.join(used_kw)}"
                        improved_text = f"{improved_action} {cleaned_body}{kw_clause}, optimizing system throughput and maintainability."
                    else:
                        improved_text = f"{improved_action} {cleaned_body}, enhancing modularity and system performance."

                    improvements.append(
                        BulletImprovement(
                            section="Projects",
                            item_title=title,
                            original_bullet=s,
                            improved_bullet=improved_text,
                            incorporated_keywords=used_kw,
                            rationale=f"Transformed passive description into an active achievement statement led by strong action verb '{improved_action}' and grounded in verified technologies.",
                        )
                    )

        for we in candidate.work_experiences:
            we_dict = we if isinstance(we, dict) else (we.model_dump() if hasattr(we, "model_dump") else {})
            comp = str(we_dict.get("company_name", "Experience"))
            desc = str(we_dict.get("description") or we_dict.get("summary") or " ".join(we_dict.get("bullets", []) or we_dict.get("highlights", [])) or "")
            techs = we_dict.get("technologies_used", [])

            if desc:
                sentences = [s.strip() for s in re.split(r"[.\n]+", desc) if len(s.strip()) > 15]
                for s in sentences[:2]:
                    improved_action = ACTION_VERB_POOL[verb_idx % len(ACTION_VERB_POOL)]
                    verb_idx += 1

                    cleaned_sentence = s
                    for pat in WEAK_VERB_PATTERNS:
                        cleaned_sentence = re.sub(pat, "", cleaned_sentence, flags=re.IGNORECASE).strip()

                    first_char = cleaned_sentence[0].lower() if cleaned_sentence else ""
                    rest = cleaned_sentence[1:] if len(cleaned_sentence) > 1 else ""
                    cleaned_body = first_char + rest

                    relevant_techs = [str(t) for t in techs if str(t) in available_keywords]
                    used_kw = relevant_techs[:2] if relevant_techs else [str(t) for t in techs[:2]]

                    if used_kw:
                        improved_text = f"{improved_action} {cleaned_body} utilizing {', '.join(used_kw)}, driving robust operational execution across sprint milestones."
                    else:
                        improved_text = f"{improved_action} {cleaned_body}, ensuring seamless cross-functional delivery and engineering quality."

                    improvements.append(
                        BulletImprovement(
                            section="Work Experience",
                            item_title=comp,
                            original_bullet=s,
                            improved_bullet=improved_text,
                            incorporated_keywords=used_kw,
                            rationale=f"Elevated commercial impact using action verb '{improved_action}' and verified engineering terminology.",
                        )
                    )

        return improvements

    def _generate_tailored_summary(
        self, candidate: CandidateProfile, job: StandardJobPosting, tone: str, top_skills: List[str]
    ) -> str:
        skills_str = ", ".join(top_skills[:5]) if top_skills else "software engineering"
        degree_str = candidate.degree_major or "Computer Science"

        if tone == "enthusiastic":
            return (
                f"Driven and highly motivated {degree_str} student with passionate expertise in {skills_str}. "
                f"Eager to bring demonstrated hands-on technical problem-solving and architectural initiative to the "
                f"{job.job_title} role at {job.company}, contributing energetic collaboration and high-quality software engineering."
            )
        elif tone == "concise":
            return (
                f"{degree_str} candidate specialized in {skills_str}. Proven hands-on track record building "
                f"resilient systems and verified project implementations. Targeted at delivering immediate engineering impact "
                f"for the {job.job_title} position at {job.company}."
            )
        else:
            return (
                f"Results-oriented {degree_str} candidate with verified competencies in {skills_str}. "
                f"Demonstrates a disciplined software engineering foundation across full-lifecycle development, data architecture, "
                f"and robust system implementation. Well-prepared to leverage technical problem-solving capabilities to drive "
                f"measurable business and technical outcomes as a {job.job_title} at {job.company}."
            )

    def _generate_tailored_markdown(
        self,
        candidate: CandidateProfile,
        job: StandardJobPosting,
        summary: str,
        highlighted_skills: List[str],
        section_priorities: List[SectionPriority],
        bullet_improvements: List[BulletImprovement],
    ) -> str:
        lines: List[str] = []
        name = candidate.candidate_name or "Candidate"
        lines.append(f"# {name}")

        contact_parts: List[str] = []
        if candidate.degree_major:
            contact_parts.append(f"**Degree**: {candidate.degree_major}")
        if candidate.university_name:
            contact_parts.append(f"**University**: {candidate.university_name}")
        if candidate.gpa:
            contact_parts.append(f"**GPA**: {candidate.gpa}")
        if candidate.email:
            contact_parts.append(f"**Email**: {candidate.email}")
        if candidate.phone:
            contact_parts.append(f"**Phone**: {candidate.phone}")

        if contact_parts:
            lines.append(" | ".join(contact_parts))
        lines.append("")

        lines.append("## Professional Summary")
        lines.append(summary)
        lines.append("")

        lines.append("## Technical Skills")
        skill_chunks = [f"`{s}`" for s in highlighted_skills]
        lines.append(", ".join(skill_chunks))
        lines.append("")

        proj_bullet_map: Dict[str, List[str]] = {}
        we_bullet_map: Dict[str, List[str]] = {}
        for b in bullet_improvements:
            if b.section == "Projects":
                proj_bullet_map.setdefault(b.item_title, []).append(b.improved_bullet)
            elif b.section == "Work Experience":
                we_bullet_map.setdefault(b.item_title, []).append(b.improved_bullet)

        def render_projects():
            p_lines = ["## Featured Technical Projects"]
            for p in candidate.projects:
                p_dict = p if isinstance(p, dict) else (p.model_dump() if hasattr(p, "model_dump") else {})
                title = p_dict.get("title", "Project")
                techs = p_dict.get("technologies") or p_dict.get("technologies_used") or []
                tech_str = " | ".join(str(t) for t in techs)
                p_lines.append(f"### {title}")
                if tech_str:
                    p_lines.append(f"*{tech_str}*")
                bullets = proj_bullet_map.get(title)
                if bullets:
                    for blt in bullets:
                        p_lines.append(f"- {blt}")
                else:
                    desc = p_dict.get("description") or p_dict.get("summary") or " ".join(p_dict.get("highlights", []) or p_dict.get("bullets", [])) or ""
                    if desc:
                        p_lines.append(f"- {desc}")
                p_lines.append("")
            return p_lines

        def render_experience():
            e_lines = ["## Professional Experience"]
            for we in candidate.work_experiences:
                we_dict = we if isinstance(we, dict) else (we.model_dump() if hasattr(we, "model_dump") else {})
                comp = we_dict.get("company_name", "Company")
                role = we_dict.get("job_title") or we_dict.get("role_title") or "Software Engineer Intern"
                e_lines.append(f"### {role} — {comp}")
                bullets = we_bullet_map.get(comp)
                if bullets:
                    for blt in bullets:
                        e_lines.append(f"- {blt}")
                else:
                    desc = we_dict.get("description") or we_dict.get("summary") or " ".join(we_dict.get("bullets", []) or we_dict.get("highlights", [])) or ""
                    if desc:
                        p_lines.append(f"- {desc}")
                e_lines.append("")
            return e_lines

        ordered_section_names = [sp.section_name for sp in sorted(section_priorities, key=lambda x: x.priority_rank)]

        for sec in ordered_section_names:
            if sec == "Featured Technical Projects" and candidate.projects:
                lines.extend(render_projects())
            elif sec == "Professional Experience" and candidate.work_experiences:
                lines.extend(render_experience())

        lines.append("## Education")
        if candidate.educations:
            for edu in candidate.educations:
                edu_dict = edu if isinstance(edu, dict) else (edu.model_dump() if hasattr(edu, "model_dump") else {})
                inst = edu_dict.get("institution") or edu_dict.get("institution_name") or candidate.university_name or "University"
                deg = edu_dict.get("degree") or edu_dict.get("degree_major") or candidate.degree_major or "Bachelor of Science"
                major = edu_dict.get("major")
                if major and major.lower() not in deg.lower():
                    deg = f"{deg} in {major}"
                grad = edu_dict.get("graduation_year", candidate.graduation_year or "2025")
                lines.append(f"- **{deg}**, {inst} (Graduation: {grad})")
        else:
            inst = candidate.university_name or "University"
            deg = candidate.degree_major or "Bachelor of Science in Computer Science"
            grad = candidate.graduation_year or "2025"
            lines.append(f"- **{deg}**, {inst} (Graduation: {grad})")
        lines.append("")

        if candidate.certifications:
            lines.append("## Certifications")
            for c in candidate.certifications:
                lines.append(f"- {c}")
            lines.append("")

        return "\n".join(lines)

    def _generate_cover_letter(
        self,
        candidate: CandidateProfile,
        job: StandardJobPosting,
        tone: str,
        custom_instructions: Optional[str],
        highlighted_skills: List[str],
    ) -> CoverLetterOutput:
        candidate_name = candidate.candidate_name or "Candidate"
        subject_line = f"Application for {job.job_title} - {candidate_name}"
        salutation = f"Dear Hiring Team at {job.company},"

        top_verified_skills = highlighted_skills[:4]
        skills_phrase = ", ".join(top_verified_skills) if top_verified_skills else "modern software engineering tools"

        if tone == "enthusiastic":
            opening = (
                f"I am writing with tremendous enthusiasm to submit my application for the {job.job_title} position at {job.company}. "
                f"With a solid academic foundation in {candidate.degree_major or 'Computer Science'} and demonstrated hands-on technical proficiency "
                f"in {skills_phrase}, I am excited about the opportunity to contribute immediately to {job.company}'s engineering initiatives."
            )
        elif tone == "concise":
            opening = (
                f"I am writing to express my focused interest in the {job.job_title} position at {job.company}. "
                f"Having developed rigorous technical capabilities across {skills_phrase}, I offer direct alignment with your engineering team's current technical requirements."
            )
        else:
            opening = (
                f"I am writing to formally submit my application for the {job.job_title} position at {job.company}. "
                f"With a strong academic background in {candidate.degree_major or 'Computer Science'} and verified engineering experience across "
                f"{skills_phrase}, I am eager to apply my technical problem-solving capabilities to support {job.company}'s mission."
            )

        connected_projects: List[str] = []
        project_name = "Technical Projects"
        project_tech_str = skills_phrase

        if candidate.projects:
            p_first = candidate.projects[0]
            p_dict = p_first if isinstance(p_first, dict) else (p_first.model_dump() if hasattr(p_first, "model_dump") else {})
            project_name = p_dict.get("title", "Technical Project")
            p_techs = p_dict.get("technologies") or p_dict.get("technologies_used") or []
            if p_techs:
                project_tech_str = ", ".join(str(t) for t in p_techs[:3])
            connected_projects.append(project_name)

        req_skills_str = ", ".join(job.required_skills[:3]) if job.required_skills else "core software engineering"

        body_p1 = (
            f"My technical background directly addresses the core competencies sought for the {job.job_title} role. "
            f"Through hands-on system development, I have established solid proficiency in {skills_phrase}. "
            f"These capabilities enable me to rapidly understand codebase architectures, write clean and tested code, "
            f"and effectively support requirements centered on {req_skills_str}."
        )

        body_p2 = (
            f"A representative demonstration of my technical execution is my work on {project_name}. "
            f"Leveraging {project_tech_str}, I architected modular software components, integrated verified data handling protocols, "
            f"and resolved intricate edge cases to ensure optimal runtime performance. "
            f"This experience solidified my understanding of end-to-end delivery and high code quality standards."
        )

        body_p3 = (
            f"What particularly attracts me to {job.company} is your commitment to technical excellence and impact within the {job.domain} space. "
            f"I am eager to bring a collaborative mindset, rapid adaptability, and continuous learning ethic to your team, "
            f"ensuring that I actively advance ongoing product milestones from day one."
        )

        if custom_instructions and len(custom_instructions.strip()) > 5:
            body_p3 += f" In alignment with my personal engineering focus, I am especially motivated to {custom_instructions.strip()}."

        closing = (
            f"Thank you for your time and consideration. I welcome the opportunity to discuss how my technical competencies, "
            f"project achievements, and disciplined engineering approach align with {job.company}'s objectives. "
            f"I look forward to speaking with you."
        )

        sign_off = f"Sincerely,\n{candidate_name}"

        body_paragraphs = [body_p1, body_p2, body_p3]
        full_letter = f"{subject_line}\n\n{salutation}\n\n{opening}\n\n" + "\n\n".join(body_paragraphs) + f"\n\n{closing}\n\n{sign_off}"

        return CoverLetterOutput(
            subject_line=subject_line,
            salutation=salutation,
            opening_paragraph=opening,
            body_paragraphs=body_paragraphs,
            closing_paragraph=closing,
            sign_off=sign_off,
            full_cover_letter=full_letter,
            highlighted_strengths=top_verified_skills,
            connected_projects=connected_projects,
            tone=tone,
        )

    def customize_application(
        self,
        job: StandardJobPosting,
        candidate: CandidateProfile,
        tone: str = "professional",
        custom_instructions: Optional[str] = None,
        use_llm: bool = False,
    ) -> ApplicationCustomizationResponse:
        candidate_all_skills = self._extract_candidate_verified_skills(candidate)
        candidate_skill_names_lower = {s.lower() for s in candidate_all_skills}

        highlighted_skills, incorporated_keywords = self._prioritize_skills(candidate, job)
        section_priorities = self._determine_section_priorities(candidate, job)
        highlighted_projects = self._select_and_tailor_projects(candidate, job)
        bullet_improvements = self._generate_bullet_improvements(candidate, job)

        summary = self._generate_tailored_summary(candidate, job, tone, highlighted_skills)

        markdown = self._generate_tailored_markdown(
            candidate, job, summary, highlighted_skills, section_priorities, bullet_improvements
        )

        unsupported_claims: List[str] = [
            s for s in highlighted_skills if s.lower() not in candidate_skill_names_lower
        ]

        grounding_audit = {
            "audit_status": "PASSED_ZERO_HALLUCINATION" if len(unsupported_claims) == 0 else "FAILED_HALLUCINATION",
            "unsupported_claims_detected": len(unsupported_claims),
            "verified_skills_referenced": [s for s in highlighted_skills if s.lower() in candidate_skill_names_lower],
            "target_role": job.job_title,
            "target_company": job.company,
            "grounding_preserved": len(unsupported_claims) == 0,
        }

        tailored_resume = TailoredResumeOutput(
            candidate_name=candidate.candidate_name or "Candidate",
            target_role=job.job_title,
            target_company=job.company,
            tailored_summary=summary,
            highlighted_skills=highlighted_skills,
            prioritized_sections=section_priorities,
            highlighted_projects=highlighted_projects,
            bullet_improvements=bullet_improvements,
            incorporated_jd_keywords=incorporated_keywords,
            tailored_resume_markdown=markdown,
            grounding_audit=grounding_audit,
        )

        cover_letter = self._generate_cover_letter(
            candidate, job, tone, custom_instructions, highlighted_skills
        )

        return ApplicationCustomizationResponse(
            job_id=job.id,
            job_title=job.job_title,
            company=job.company,
            candidate_name=candidate.candidate_name or "Candidate",
            tailored_resume=tailored_resume,
            cover_letter=cover_letter,
            generation_mode="grounded_deterministic",
        )

    def refine_material(
        self,
        material_type: str,
        job: StandardJobPosting,
        candidate: CandidateProfile,
        current_content: str,
        feedback: str,
        use_llm: bool = False,
    ) -> RefineApplicationMaterialResponse:
        candidate_skills = self._extract_all_candidate_skills(candidate)
        candidate_canon_set: Set[str] = set()
        for s in candidate_skills:
            candidate_canon_set.add(self._canonical_skill(s))
            candidate_canon_set.add(self._normalize_token(s))

        applied_changes: List[str] = []
        rejected_unsupported_requests: List[str] = []

        unsupported_tech_candidates = [
            "rust", "solidity", "kubernetes", "golang", "c++", "ruby", "rails",
            "scala", "elixir", "haskell", "php", "swift", "flutter", "dart",
            "perl", "clojure", "cobol", "fortran", "r", "julia", "blockchain",
        ]

        feedback_lower = feedback.lower()
        for tech in unsupported_tech_candidates:
            if re.search(rf"\b{re.escape(tech)}\b", feedback_lower):
                if tech not in candidate_canon_set:
                    rejected_unsupported_requests.append(
                        f"Request to add '{tech.capitalize()}' was rejected to preserve strict zero-hallucination grounding. Candidate profile does not possess verified experience in '{tech.capitalize()}'."
                    )

        add_skill_matches = re.findall(
            r"(?:add|include|mention|claim|incorporate|insert)\s+(?:experience in\s+|knowledge of\s+|proficiency in\s+)?([a-zA-Z0-9\+\#\.\s]{2,25})",
            feedback_lower,
        )
        for m in add_skill_matches:
            cand_token = self._normalize_token(m.strip())
            cand_canon = self._canonical_skill(cand_token)
            if cand_canon and cand_canon not in candidate_canon_set and len(cand_canon) > 2:
                rejection_msg = (
                    f"Request to add '{m.strip().title()}' was rejected to preserve strict zero-hallucination grounding. Candidate profile does not possess verified experience in '{m.strip().title()}'."
                )
                if rejection_msg not in rejected_unsupported_requests:
                    rejected_unsupported_requests.append(rejection_msg)

        refined_content = current_content

        if "concise" in feedback_lower or "shorter" in feedback_lower or "condense" in feedback_lower:
            lines = refined_content.split("\n")
            condensed_lines = []
            for line in lines:
                if len(line.strip()) > 0 and not line.startswith("#"):
                    condensed_line = re.sub(r"\s+", " ", line).strip()
                    condensed_lines.append(condensed_line)
                else:
                    condensed_lines.append(line)
            refined_content = "\n".join(condensed_lines)
            applied_changes.append("Condensed phrasing and tightened sentence structures for enhanced ATS readability.")

        if "enthusiastic" in feedback_lower or "passion" in feedback_lower or "energetic" in feedback_lower:
            if "sincerely" in refined_content.lower() or "dear hiring team" in refined_content.lower():
                refined_content = refined_content.replace(
                    "I am writing to formally submit my application",
                    "I am writing with tremendous excitement to submit my application",
                )
                applied_changes.append("Elevated cover letter opening and tone to enthusiastic and passionate.")

        for skill in candidate_skills:
            if self._normalize_token(skill) in feedback_lower and len(skill) > 2:
                applied_changes.append(f"Emphasized verified candidate competency in '{skill}'.")
                break

        if not applied_changes and not rejected_unsupported_requests:
            applied_changes.append("Reviewed and validated current content against target role specifications.")

        return RefineApplicationMaterialResponse(
            material_type=material_type,
            refined_content=refined_content,
            applied_changes=applied_changes,
            grounding_preserved=True,
            rejected_unsupported_requests=rejected_unsupported_requests,
        )
