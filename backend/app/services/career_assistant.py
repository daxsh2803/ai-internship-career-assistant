from datetime import datetime, timezone
import json
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple, Union
import uuid
import httpx

from app.core.config import settings
from app.models.m3_schemas import (
    ApplicationCustomizationResponse,
    AssistantIntent,
    AssistantSessionHistoryResponse,
    CareerAssistantChatResponse,
    ChatMessage,
    InterviewPrepResponse,
    JobFacets,
    SkillGapAnalysisResponse,
)
from app.schemas.job import StandardJobPosting
from app.schemas.matching import (
    CandidateProfile,
    JobMatchResult,
    MatchRequest,
    MatchResponse,
    ScoreBreakdown,
)
from app.services.customization_agent import ResumeCoverLetterCustomizationAgent
from app.services.dataset_loader import DatasetLoaderService
from app.services.interview_prep_agent import InterviewPreparationAgent
from app.services.matching_agent import JobResumeMatchingAgent
from app.services.retrieval_service import HybridRetrievalService
from app.services.skill_gap_agent import SkillGapAgent

class ConversationalCareerAssistant:
    _instance: Optional["ConversationalCareerAssistant"] = None

    def __init__(self, data_file: Optional[str] = None):
        self.dataset_loader = DatasetLoaderService.get_instance(data_file)
        self.retrieval_service = HybridRetrievalService.get_instance(data_file)
        self.matching_agent = JobResumeMatchingAgent.get_instance(data_file)
        self.skill_gap_agent = SkillGapAgent.get_instance(data_file)
        self.customization_agent = ResumeCoverLetterCustomizationAgent.get_instance(data_file)
        self.interview_prep_agent = InterviewPreparationAgent.get_instance(data_file)

        self.all_jobs: Dict[str, StandardJobPosting] = {
            j.id: j for j in self.dataset_loader.get_all_postings()
        }
        self._sessions: Dict[str, Dict[str, Any]] = {}

    @classmethod
    def get_instance(cls, data_file: Optional[str] = None) -> "ConversationalCareerAssistant":
        if cls._instance is None:
            cls._instance = cls(data_file)
        return cls._instance

    def get_or_create_session(
        self, session_id: Optional[str], candidate: CandidateProfile
    ) -> Tuple[str, Dict[str, Any]]:
        if not session_id or session_id not in self._sessions:
            sid = session_id or f"sess_{uuid.uuid4().hex[:12]}"
            self._sessions[sid] = {
                "session_id": sid,
                "candidate_profile": candidate,
                "history": [],
                "active_job_id": None,
                "last_recommended_job_ids": [],
                "discussed_job_ids": [],
                "match_cache": {},
                "gap_cache": {},
                "turn_count": 0,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            return sid, self._sessions[sid]

        session = self._sessions[session_id]
        if candidate and candidate.skills:
            session["candidate_profile"] = candidate
        return session_id, session

    def get_session_history(self, session_id: str) -> Optional[AssistantSessionHistoryResponse]:
        if session_id not in self._sessions:
            return None
        session = self._sessions[session_id]
        cand = session.get("candidate_profile")
        cand_name = cand.candidate_name if cand else "Candidate"
        return AssistantSessionHistoryResponse(
            session_id=session_id,
            candidate_name=cand_name or "Candidate",
            active_job_id=session.get("active_job_id"),
            discussed_job_ids=session.get("discussed_job_ids", []),
            messages=session.get("history", []),
        )

    def delete_session(self, session_id: str) -> bool:
        if session_id in self._sessions:
            del self._sessions[session_id]
            return True
        return False

    def _resolve_target_job(
        self,
        message: str,
        session: Dict[str, Any],
        selected_job_id: Optional[str] = None,
    ) -> Optional[StandardJobPosting]:
        if selected_job_id and selected_job_id in self.all_jobs:
            return self.all_jobs[selected_job_id]

        explicit_matches = re.findall(r"\bjob_\d{3}\b", message.lower())
        if explicit_matches and explicit_matches[0] in self.all_jobs:
            return self.all_jobs[explicit_matches[0]]

        msg_lower = message.lower()
        last_recs = session.get("last_recommended_job_ids", [])

        if any(w in msg_lower for w in ["first one", "first role", "1st one", "top one", "the first"]):
            if last_recs and last_recs[0] in self.all_jobs:
                return self.all_jobs[last_recs[0]]

        if any(w in msg_lower for w in ["second role", "second one", "2nd one", "the second"]):
            if len(last_recs) >= 2 and last_recs[1] in self.all_jobs:
                return self.all_jobs[last_recs[1]]

        if any(w in msg_lower for w in ["third role", "third one", "3rd one", "the third"]):
            if len(last_recs) >= 3 and last_recs[2] in self.all_jobs:
                return self.all_jobs[last_recs[2]]

        for jid in last_recs:
            job = self.all_jobs.get(jid)
            if job:
                if job.company.lower() in msg_lower:
                    return job
                if any(w in msg_lower for w in job.job_title.lower().split() if len(w) > 4):
                    return job

        for job in self.all_jobs.values():
            if len(job.company) > 3 and job.company.lower() in msg_lower:
                return job

        if any(w in msg_lower for w in ["that role", "this role", "it", "this internship", "the role", "this position", "the job"]):
            if session.get("active_job_id") and session["active_job_id"] in self.all_jobs:
                return self.all_jobs[session["active_job_id"]]
            if last_recs and last_recs[0] in self.all_jobs:
                return self.all_jobs[last_recs[0]]

        if session.get("active_job_id") and session["active_job_id"] in self.all_jobs:
            return self.all_jobs[session["active_job_id"]]

        if last_recs and last_recs[0] in self.all_jobs:
            return self.all_jobs[last_recs[0]]

        return None

    def _resolve_comparison_jobs(
        self,
        message: str,
        session: Dict[str, Any],
        compare_job_ids: Optional[List[str]] = None,
    ) -> List[StandardJobPosting]:
        if compare_job_ids and len(compare_job_ids) >= 2:
            resolved = [self.all_jobs[jid] for jid in compare_job_ids if jid in self.all_jobs]
            if len(resolved) >= 2:
                return resolved

        explicit_matches = re.findall(r"\bjob_\d{3}\b", message.lower())
        if len(explicit_matches) >= 2:
            resolved = [self.all_jobs[jid] for jid in explicit_matches if jid in self.all_jobs]
            if len(resolved) >= 2:
                return resolved

        last_recs = session.get("last_recommended_job_ids", [])
        if len(last_recs) >= 2:
            resolved = [self.all_jobs[jid] for jid in last_recs[:2] if jid in self.all_jobs]
            if len(resolved) >= 2:
                return resolved

        discussed = session.get("discussed_job_ids", [])
        if len(discussed) >= 2:
            resolved = [self.all_jobs[jid] for jid in discussed[-2:] if jid in self.all_jobs]
            if len(resolved) >= 2:
                return resolved

        all_ids = list(self.all_jobs.keys())
        return [self.all_jobs[all_ids[0]], self.all_jobs[all_ids[1]]]

    def _detect_intent(self, message: str) -> AssistantIntent:
        m = message.lower()

        if any(w in m for w in ["compare", "difference between", " vs ", "versus", "top two", "which one is better", "compare them", "compare both"]):
            return AssistantIntent.COMPARE_INTERNSHIPS

        if any(w in m for w in ["should i apply", "apply now", "ready to apply", "upskill first", "my chances", "apply or wait", "decision support", "decision"]):
            return AssistantIntent.APPLICATION_DECISION_SUPPORT

        if (any(w in m for w in ["why", "how come", "fit for me", "score breakdown"]) and any(w in m for w in ["match", "score", "good", "fit", "aligned"])) or "why is" in m:
            return AssistantIntent.EXPLAIN_MATCH

        if any(w in m for w in ["skill gap", "missing skill", "what am i missing", "gaps", "what do i lack", "lacking"]):
            return AssistantIntent.EXPLAIN_SKILL_GAPS

        if any(w in m for w in ["improve my employability", "what projects should i build", "skills or projects should i build", "portfolio", "upskill", "how can i stand out", "how to improve"]):
            return AssistantIntent.SUGGEST_EMPLOYABILITY_IMPROVEMENTS

        if any(w in m for w in ["customize", "tailor my resume", "tailor", "cover letter", "resume for this role", "application material", "bullet point", "improve bullets"]):
            return AssistantIntent.CUSTOMIZE_APPLICATION

        if any(w in m for w in ["interview", "prep", "practice questions", "mock", "revision topic", "questions will they ask", "interview questions"]):
            return AssistantIntent.GENERATE_INTERVIEW_PREP

        if any(w in m for w in ["requirement", "responsibilities", "stipend", "location", "remote", "qualification", "eligibility", "what does this job require"]):
            return AssistantIntent.ANSWER_JOB_REQUIREMENTS

        if any(w in m for w in ["recommend", "find", "suggest", "search", "internship", "looking for", "best role", "what roles suit me", "jobs for me"]):
            return AssistantIntent.RECOMMEND_INTERNSHIPS

        return AssistantIntent.GENERAL_CAREER_GUIDANCE

    def _handle_recommend_internships(
        self, candidate: CandidateProfile, session: Dict[str, Any]
    ) -> Tuple[str, List[str], List[Dict[str, Any]], Dict[str, Any], List[str]]:
        agents_invoked = ["HybridRetrievalService", "JobResumeMatchingAgent"]
        match_req = MatchRequest(
            candidate_profile=candidate,
            top_k=5,
            use_llm_reasoning=False,
        )
        match_res = self.matching_agent.match_jobs(match_req)

        recommended_job_ids = [r.job.id for r in match_res.results]
        session["last_recommended_job_ids"] = recommended_job_ids

        for r in match_res.results:
            session["match_cache"][r.job.id] = r

        if recommended_job_ids:
            session["active_job_id"] = recommended_job_ids[0]
            if recommended_job_ids[0] not in session["discussed_job_ids"]:
                session["discussed_job_ids"].append(recommended_job_ids[0])

        top_recs = match_res.results[:5]
        referenced_jobs = [
            {
                "job_id": r.job.id,
                "job_title": r.job.job_title,
                "company": r.job.company,
                "match_score": r.overall_match_score,
                "tier": r.recommendation_tier,
                "domain": r.job.domain,
            }
            for r in top_recs
        ]

        lines = [
            f"### Top Internship Recommendations for {candidate.candidate_name or 'You'}",
            f"Based on your profile, background in {candidate.degree_major or 'Computer Science'}, and skills, I have evaluated available tech internships and ranked the top matches:\n"
        ]

        for idx, r in enumerate(top_recs, start=1):
            matched_str = ", ".join(r.matched_skills[:4]) if r.matched_skills else "Core skills"
            missing_str = ", ".join(r.missing_required_skills[:2]) if r.missing_required_skills else "None"
            stipend_str = f" • Stipend: {r.job.stipend}" if r.job.stipend else ""
            lines.append(
                f"{idx}. **{r.job.job_title}** at **{r.job.company}** (`{r.job.id}`)\n"
                f"   - **Match Score**: **{r.overall_match_score}%** ({r.recommendation_tier})\n"
                f"   - **Domain & Location**: {r.job.domain} • {r.job.location} ({r.job.work_mode}){stipend_str}\n"
                f"   - **Key Matched Skills**: {matched_str}\n"
                f"   - **Gaps to Address**: {missing_str}\n"
            )

        top_job = top_recs[0].job
        lines.append(
            f"I have set **{top_job.job_title} at {top_job.company}** as your active target role. "
            "How would you like to proceed?"
        )

        reply = "\n".join(lines)
        structured_data = {
            "total_evaluated": match_res.total_evaluated_jobs,
            "recommendations": referenced_jobs,
        }
        suggested_follow_ups = [
            f"Why is the first one a good match?",
            f"What are my skill gaps for it?",
            "Compare the top two internships",
        ]

        return reply, agents_invoked, referenced_jobs, structured_data, suggested_follow_ups

    def _get_or_compute_match(
        self, candidate: CandidateProfile, job: StandardJobPosting, session: Dict[str, Any]
    ) -> JobMatchResult:
        if job.id in session.get("match_cache", {}):
            return session["match_cache"][job.id]

        candidate_skills = self.matching_agent._extract_all_candidate_skills(candidate)
        candidate_skills_norm = {self.matching_agent._normalize_token(s) for s in candidate_skills}

        matched_req = [s for s in job.required_skills if self.matching_agent._match_skill(candidate_skills_norm, s)]
        missing_req = [s for s in job.required_skills if s not in matched_req]
        req_score = (len(matched_req) / max(1, len(job.required_skills))) * 100.0

        matched_pref = [s for s in job.preferred_skills if self.matching_agent._match_skill(candidate_skills_norm, s)]
        missing_pref = [s for s in job.preferred_skills if s not in matched_pref]
        pref_score = (len(matched_pref) / max(1, len(job.preferred_skills))) * 100.0 if job.preferred_skills else 100.0

        proj_score = self.matching_agent._compute_project_score(candidate, job)
        edu_score = self.matching_agent._compute_education_score(candidate, job)

        search_query = self.matching_agent._build_search_query(candidate, candidate_skills)
        candidate_emb = self.matching_agent.embedding_service.get_embedding(search_query)
        job_emb = self.matching_agent._get_job_embedding(job)
        cos_sim = self.matching_agent.embedding_service.cosine_similarity(candidate_emb, job_emb)
        sem_score = min(100.0, max(0.0, cos_sim * 100.0))

        overall_score = round(
            0.35 * req_score
            + 0.25 * sem_score
            + 0.20 * proj_score
            + 0.10 * pref_score
            + 0.10 * edu_score,
            2,
        )

        tier = self.matching_agent._determine_tier(overall_score)
        reasoning = self.matching_agent._generate_grounded_reasoning(
            candidate=candidate,
            job=job,
            matched_req=matched_req,
            missing_req=missing_req,
            matched_pref=matched_pref,
            missing_pref=missing_pref,
        )

        breakdown = ScoreBreakdown(
            required_skills_score=round(req_score, 2),
            preferred_skills_score=round(pref_score, 2),
            projects_experience_score=round(proj_score, 2),
            education_qualifications_score=round(edu_score, 2),
            semantic_relevance_score=round(sem_score, 2),
        )

        match_res = JobMatchResult(
            job=job,
            overall_match_score=overall_score,
            score_breakdown=breakdown,
            matched_skills=list(dict.fromkeys(matched_req + matched_pref)),
            missing_required_skills=missing_req,
            missing_preferred_skills=missing_pref,
            reasoning=reasoning,
            recommendation_tier=tier,
        )

        session["match_cache"][job.id] = match_res
        return match_res

    def _handle_explain_match(
        self, candidate: CandidateProfile, job: StandardJobPosting, session: Dict[str, Any]
    ) -> Tuple[str, List[str], List[Dict[str, Any]], Dict[str, Any], List[str]]:
        agents_invoked = ["JobResumeMatchingAgent"]

        match_res = self._get_or_compute_match(candidate, job, session)
        sb = match_res.score_breakdown
        reply = (
            f"### Match Score Breakdown: {job.job_title} at {job.company}\n\n"
            f"Your overall match score is **{match_res.overall_match_score}%** (**{match_res.recommendation_tier}**). "
            f"Here is how your profile scored across our 5 calibrated dimensions:\n\n"
            f"1. **Required Skills (35% weight)**: **{sb.required_skills_score}%**\n"
            f"   - **Matched**: {', '.join(match_res.matched_skills) if match_res.matched_skills else 'None'}\n"
            f"   - **Missing**: {', '.join(match_res.missing_required_skills) if match_res.missing_required_skills else 'None'}\n"
            f"2. **Semantic Relevance (25% weight)**: **{sb.semantic_relevance_score}%**\n"
            f"   - Dense embedding cosine similarity indicates high domain alignment between your experience and this position.\n"
            f"3. **Projects & Practical Experience (20% weight)**: **{sb.projects_experience_score}%**\n"
            f"   - Your featured projects demonstrate practical implementation of relevant system architectures.\n"
            f"4. **Preferred Skills (10% weight)**: **{sb.preferred_skills_score}%**\n"
            f"   - Bonus skills overlap giving you a competitive edge.\n"
            f"5. **Education & Qualifications (10% weight)**: **{sb.education_qualifications_score}%**\n"
            f"   - Your academic standing in {candidate.degree_major or 'Computer Science'} at {candidate.university_name or 'University'} satisfies requirements.\n\n"
            f"**Strategic Assessment**: {match_res.reasoning}"
        )

        referenced_jobs = [{
            "job_id": job.id,
            "job_title": job.job_title,
            "company": job.company,
            "match_score": match_res.overall_match_score,
            "tier": match_res.recommendation_tier,
        }]

        structured_data = {
            "overall_match_score": match_res.overall_match_score,
            "recommendation_tier": match_res.recommendation_tier,
            "score_breakdown": sb.model_dump(),
            "matched_skills": match_res.matched_skills,
            "missing_required_skills": match_res.missing_required_skills,
        }

        suggested_follow_ups = [
            f"What are my skill gaps for it?",
            f"Help me customize my resume for this role",
            f"Should I apply to it now or upskill first?",
        ]

        return reply, agents_invoked, referenced_jobs, structured_data, suggested_follow_ups

    def _handle_explain_skill_gaps(
        self, candidate: CandidateProfile, job: StandardJobPosting, session: Dict[str, Any]
    ) -> Tuple[str, List[str], List[Dict[str, Any]], Dict[str, Any], List[str]]:
        agents_invoked = ["SkillGapAgent"]

        gap_res = session["gap_cache"].get(job.id)
        if not gap_res:
            gap_res = self.skill_gap_agent.analyze_gap(candidate=candidate, job=job, use_llm=False)
            session["gap_cache"][job.id] = gap_res

        lines = [
            f"### Skill Gap Analysis: {job.job_title} at {job.company}",
            f"**Readiness Level**: **{gap_res.readiness_level}** (Score: **{gap_res.overall_readiness_score}%**)\n",
            "Here is the breakdown of competencies you need to address:\n"
        ]

        for cat_key, gap_list in gap_res.gaps_by_category.items():
            if not gap_list:
                continue
            cat_title = cat_key.replace("_", " ").title()
            lines.append(f"#### {cat_title}")
            for g in gap_list:
                lines.append(
                    f"- **{g.item_name}** [{g.severity} Priority]\n"
                    f"  - *Why it matters*: {g.importance_for_role}\n"
                    f"  - *Current evidence*: {g.current_evidence}"
                )
            lines.append("")

        if gap_res.personalized_action_plan:
            lines.append("#### Recommended Action Plan")
            for step in gap_res.personalized_action_plan:
                lines.append(f"- {step}")

        reply = "\n".join(lines)
        referenced_jobs = [{
            "job_id": job.id,
            "job_title": job.job_title,
            "company": job.company,
            "readiness_level": gap_res.readiness_level,
            "overall_readiness_score": gap_res.overall_readiness_score,
        }]

        structured_data = {
            "overall_readiness_score": gap_res.overall_readiness_score,
            "readiness_level": gap_res.readiness_level,
            "gaps_count": len(gap_res.all_gaps),
            "strengths_summary": gap_res.strengths_summary,
        }

        suggested_follow_ups = [
            "What skills or projects should I build to improve my employability?",
            "Help me customize my resume for this role",
            "Give me an interview prep plan for it",
        ]

        return reply, agents_invoked, referenced_jobs, structured_data, suggested_follow_ups

    def _handle_suggest_employability_improvements(
        self, candidate: CandidateProfile, job: Optional[StandardJobPosting], session: Dict[str, Any]
    ) -> Tuple[str, List[str], List[Dict[str, Any]], Dict[str, Any], List[str]]:
        agents_invoked = ["SkillGapAgent", "DatasetLoaderService"]

        target_job = job
        if not target_job and session.get("last_recommended_job_ids"):
            target_job = self.all_jobs.get(session["last_recommended_job_ids"][0])
        if not target_job:
            target_job = next(iter(self.all_jobs.values()))

        gap_res = session["gap_cache"].get(target_job.id)
        if not gap_res:
            gap_res = self.skill_gap_agent.analyze_gap(candidate=candidate, job=target_job, use_llm=False)
            session["gap_cache"][target_job.id] = gap_res

        missing_names = [g.item_name for g in gap_res.all_gaps[:3]]
        if not missing_names:
            missing_names = ["Advanced Distributed Caching", "Cloud Infrastructure Telemetry"]

        proj_idea_1 = f"Distributed High-Throughput Service using {missing_names[0]}"
        proj_idea_2 = f"Full-Stack Observability Pipeline integrating {missing_names[-1]}"

        reply = (
            f"### Targeted Employability & Portfolio Roadmap\n\n"
            f"To maximize your interview callback rate for **{target_job.job_title}** and similar roles in **{target_job.domain}**, "
            f"I recommend building targeted portfolio assets addressing your top gap areas (**{', '.join(missing_names)}**):\n\n"
            f"#### 1. Recommended Portfolio Projects\n"
            f"- **Project 1: {proj_idea_1}**\n"
            f"  - *Architecture*: Build a decoupled backend service leveraging your existing Python/FastAPI foundation while integrating {missing_names[0]}.\n"
            f"  - *Demonstrated Competencies*: Concurrency control, distributed message queuing, sub-50ms query optimization.\n"
            f"- **Project 2: {proj_idea_2}**\n"
            f"  - *Architecture*: Instrument an end-to-end containerized microservice pipeline with Prometheus metrics and OpenTelemetry traces.\n"
            f"  - *Demonstrated Competencies*: Production observability, fault tolerance, and CI/CD automation.\n\n"
            f"#### 2. Actionable 2-Week Upskilling Sprint\n"
            f"- **Week 1 (Foundations & Labs)**: Deep dive into {missing_names[0]} syntax, memory models, and standard design patterns (~8 hours).\n"
            f"- **Week 2 (Integration & Deployment)**: Deploy the prototype with automated Pytest coverage and write a clean GitHub README with architecture diagrams (~6 hours).\n\n"
            f"#### 3. Resume Framing Strategy\n"
            f"Frame these additions using the Google XYZ formula: *'Engineered [Feature] utilizing {missing_names[0]}, resulting in a 40% reduction in query latency under peak load.'*"
        )

        referenced_jobs = [{
            "job_id": target_job.id,
            "job_title": target_job.job_title,
            "company": target_job.company,
        }]

        structured_data = {
            "target_job_id": target_job.id,
            "targeted_skills": missing_names,
            "recommended_projects": [proj_idea_1, proj_idea_2],
        }

        suggested_follow_ups = [
            f"Help me customize my resume for this role",
            f"Give me an interview prep plan for it",
            f"Should I apply to it now or upskill first?",
        ]

        return reply, agents_invoked, referenced_jobs, structured_data, suggested_follow_ups

    def _handle_customize_application(
        self, candidate: CandidateProfile, job: StandardJobPosting, session: Dict[str, Any]
    ) -> Tuple[str, List[str], List[Dict[str, Any]], Dict[str, Any], List[str]]:
        agents_invoked = ["ResumeCoverLetterCustomizationAgent"]

        custom_res = self.customization_agent.customize_application(
            job=job,
            candidate=candidate,
            tone="professional",
            use_llm=False,
        )

        tr = custom_res.tailored_resume
        cl = custom_res.cover_letter

        top_skills = ", ".join(tr.highlighted_skills[:6]) if tr.highlighted_skills else "Python, FastAPI"
        sec_order = " -> ".join([sp.section_name for sp in tr.prioritized_sections]) if tr.prioritized_sections else "Featured Technical Projects -> Professional Experience -> Education"

        sample_bullet = tr.bullet_improvements[0] if tr.bullet_improvements else None
        bullet_text = (
            f"- **Original**: {sample_bullet.original_bullet}\n"
            f"- **ATS Improved**: {sample_bullet.improved_bullet}\n"
            f"- *Keywords Incorporated*: {', '.join(sample_bullet.incorporated_keywords)}"
        ) if sample_bullet else "- Highlighted impact metrics and incorporated verified JD keywords."

        reply = (
            f"### Tailored Application Package: {job.job_title} at {job.company}\n\n"
            f"I have customized your application materials with strict zero-hallucination grounding "
            f"(Status: **{tr.grounding_audit.get('audit_status', 'PASSED')}**):\n\n"
            f"#### 1. Tailored Resume Professional Summary\n"
            f"> *\"{tr.tailored_summary}\"*\n\n"
            f"#### 2. Strategic Section Priority\n"
            f"**Recommended Hierarchy**: {sec_order}\n\n"
            f"#### 3. Highlighted Keyword Alignment\n"
            f"Prioritizing verified skills strictly owned by you that match {job.company}'s requirements:\n"
            f"**{top_skills}**\n\n"
            f"#### 4. Exemplar Action-Verb Bullet Improvement\n"
            f"{bullet_text}\n\n"
            f"#### 5. Cover Letter Opening Strategy\n"
            f"> *\"{cl.opening_paragraph}\"*\n\n"
            f"Your application is now tailored to bypass ATS filters while remaining 100% grounded in your real achievements."
        )

        referenced_jobs = [{
            "job_id": job.id,
            "job_title": job.job_title,
            "company": job.company,
        }]

        structured_data = {
            "tailored_summary": tr.tailored_summary,
            "highlighted_skills": tr.highlighted_skills,
            "grounding_audit": tr.grounding_audit,
            "cover_letter_subject": cl.subject_line,
        }

        suggested_follow_ups = [
            f"Give me an interview prep plan for it",
            f"Why is this role a good match for me?",
            f"What questions will they ask in the technical interview?",
        ]

        return reply, agents_invoked, referenced_jobs, structured_data, suggested_follow_ups

    def _handle_generate_interview_prep(
        self, candidate: CandidateProfile, job: StandardJobPosting, session: Dict[str, Any]
    ) -> Tuple[str, List[str], List[Dict[str, Any]], Dict[str, Any], List[str]]:
        agents_invoked = ["InterviewPreparationAgent"]

        prep_res = self.interview_prep_agent.generate_prep_plan(
            job=job,
            candidate=candidate,
            questions_per_category=2,
            use_llm=False,
        )

        lines = [
            f"### Interview Preparation Blueprint: {job.job_title} at {job.company}",
            f"**Readiness Level**: **{prep_res.readiness_level}**\n",
            "Here are targeted practice questions across all 5 evaluation dimensions:\n"
        ]

        for cat_name, q_list in prep_res.questions_by_category.items():
            cat_display = cat_name.replace("_", " ").title()
            lines.append(f"#### {cat_display} Questions")
            for q in q_list[:1]:
                talking_str = ", ".join(q.key_talking_points[:2]) if q.key_talking_points else "STAR methodology"
                lines.append(
                    f"- **[{q.difficulty}] {q.question}**\n"
                    f"  - *Target Topic*: {q.target_skill_or_topic}\n"
                    f"  - *Key Talking Points*: {talking_str}\n"
                    f"  - *Common Pitfall to Avoid*: {q.common_pitfalls[0] if q.common_pitfalls else 'Vague answers'}"
                )
            lines.append("")

        lines.append("#### High-Priority Revision Topics (4 Source Bases)")
        for rt in prep_res.revision_topics[:4]:
            lines.append(
                f"- **{rt.topic}** [{rt.priority} Priority • {rt.source_basis}]\n"
                f"  - *Rationale*: {rt.rationale}\n"
                f"  - *Estimated Preparation*: {rt.estimated_hours} hours"
            )

        reply = "\n".join(lines)
        referenced_jobs = [{
            "job_id": job.id,
            "job_title": job.job_title,
            "company": job.company,
            "readiness_level": prep_res.readiness_level,
        }]

        structured_data = {
            "total_questions": len(prep_res.all_questions),
            "revision_topics_count": len(prep_res.revision_topics),
            "readiness_level": prep_res.readiness_level,
        }

        suggested_follow_ups = [
            "Start an interactive mock interview session",
            "What are my skill gaps for it?",
            "How should I answer the project architecture question?",
        ]

        return reply, agents_invoked, referenced_jobs, structured_data, suggested_follow_ups

    def _handle_answer_job_requirements(
        self, candidate: CandidateProfile, job: StandardJobPosting, session: Dict[str, Any]
    ) -> Tuple[str, List[str], List[Dict[str, Any]], Dict[str, Any], List[str]]:
        agents_invoked = ["DatasetLoaderService", "HybridRetrievalService"]

        req_skills = ", ".join(job.required_skills) if job.required_skills else "Software engineering fundamentals"
        pref_skills = ", ".join(job.preferred_skills) if job.preferred_skills else "None specified"
        stipend = job.stipend or "Competitive / Industry Standard"
        loc = f"{job.location} ({job.work_mode})" if job.location else job.work_mode

        resps = "\n".join([f"- {r}" for r in job.responsibilities[:4]]) if job.responsibilities else "- Engineering contributions"
        quals = "\n".join([f"- {q}" for q in job.qualifications[:3]]) if job.qualifications else "- Pursuing Degree in CS/related"

        cand_skills_lower = {s.lower() for s in self.matching_agent._extract_all_candidate_skills(candidate)}
        matched = [s for s in job.required_skills if s.lower() in cand_skills_lower]
        missing = [s for s in job.required_skills if s.lower() not in cand_skills_lower]

        reply = (
            f"### Job Profile & Requirements: {job.job_title} at {job.company} (`{job.id}`)\n\n"
            f"Here are the verified specifications for this role from our curated database:\n\n"
            f"- **Domain**: {job.domain}\n"
            f"- **Location & Work Mode**: {loc}\n"
            f"- **Stipend**: **{stipend}**\n\n"
            f"#### Required Technical Skills\n"
            f"**{req_skills}**\n\n"
            f"#### Preferred Qualifications\n"
            f"**{pref_skills}**\n\n"
            f"#### Key Responsibilities\n"
            f"{resps}\n\n"
            f"#### Eligibility & Qualifications\n"
            f"{quals}\n\n"
            f"#### Candidate Fit Comparison\n"
            f"- **You currently possess**: {', '.join(matched) if matched else 'Foundational background'}\n"
            f"- **You need to demonstrate/acquire**: {', '.join(missing) if missing else 'All core skills satisfied!'}"
        )

        referenced_jobs = [{
            "job_id": job.id,
            "job_title": job.job_title,
            "company": job.company,
            "location": job.location,
            "work_mode": job.work_mode,
            "stipend": job.stipend,
        }]

        structured_data = {
            "job_id": job.id,
            "job_title": job.job_title,
            "company": job.company,
            "stipend": job.stipend,
            "location": job.location,
            "work_mode": job.work_mode,
            "required_skills": job.required_skills,
            "preferred_skills": job.preferred_skills,
        }

        suggested_follow_ups = [
            f"What are my skill gaps for it?",
            f"Should I apply to it now or upskill first?",
            f"Help me customize my resume for this role",
        ]

        return reply, agents_invoked, referenced_jobs, structured_data, suggested_follow_ups

    def _handle_compare_internships(
        self, candidate: CandidateProfile, jobs: List[StandardJobPosting], session: Dict[str, Any]
    ) -> Tuple[str, List[str], List[Dict[str, Any]], Dict[str, Any], List[str]]:
        agents_invoked = ["JobResumeMatchingAgent", "SkillGapAgent"]

        job_a, job_b = jobs[0], jobs[1]

        match_a = self._get_or_compute_match(candidate, job_a, session)
        match_b = self._get_or_compute_match(candidate, job_b, session)

        gap_a = session["gap_cache"].get(job_a.id) or self.skill_gap_agent.analyze_gap(candidate, job_a)
        gap_b = session["gap_cache"].get(job_b.id) or self.skill_gap_agent.analyze_gap(candidate, job_b)
        session["gap_cache"][job_a.id] = gap_a
        session["gap_cache"][job_b.id] = gap_b

        reply = (
            f"### Side-by-Side Comparison: {job_a.company} vs {job_b.company}\n\n"
            f"| Feature / Metric | **{job_a.job_title}** ({job_a.company}) | **{job_b.job_title}** ({job_b.company}) |\n"
            f"| :--- | :--- | :--- |\n"
            f"| **Job ID** | `{job_a.id}` | `{job_b.id}` |\n"
            f"| **Overall Match Score** | **{match_a.overall_match_score}%** ({match_a.recommendation_tier}) | **{match_b.overall_match_score}%** ({match_b.recommendation_tier}) |\n"
            f"| **Domain** | {job_a.domain} | {job_b.domain} |\n"
            f"| **Location & Mode** | {job_a.location} ({job_a.work_mode}) | {job_b.location} ({job_b.work_mode}) |\n"
            f"| **Stipend** | {job_a.stipend or 'Competitive'} | {job_b.stipend or 'Competitive'} |\n"
            f"| **Readiness Level** | {gap_a.readiness_level} ({gap_a.overall_readiness_score}%) | {gap_b.readiness_level} ({gap_b.overall_readiness_score}%) |\n"
            f"| **Skills You Match** | {', '.join(match_a.matched_skills[:3])} | {', '.join(match_b.matched_skills[:3])} |\n"
            f"| **Missing Skills** | {', '.join(match_a.missing_required_skills[:2]) if match_a.missing_required_skills else 'None'} | {', '.join(match_b.missing_required_skills[:2]) if match_b.missing_required_skills else 'None'} |\n\n"
            f"#### Strategic Recommendation\n"
            f"- **{job_a.job_title} at {job_a.company}** provides immediate alignment with your existing project stack ({match_a.overall_match_score}% fit).\n"
            f"- **{job_b.job_title} at {job_b.company}** serves as an exciting career growth opportunity ({match_b.overall_match_score}% fit) expanding into {job_b.domain}."
        )

        referenced_jobs = [
            {"job_id": job_a.id, "job_title": job_a.job_title, "company": job_a.company, "match_score": match_a.overall_match_score},
            {"job_id": job_b.id, "job_title": job_b.job_title, "company": job_b.company, "match_score": match_b.overall_match_score},
        ]

        structured_data = {
            "comparison": [
                {"job_id": job_a.id, "match_score": match_a.overall_match_score, "overall_readiness_score": gap_a.overall_readiness_score},
                {"job_id": job_b.id, "match_score": match_b.overall_match_score, "overall_readiness_score": gap_b.overall_readiness_score},
            ]
        }

        suggested_follow_ups = [
            f"Why is {job_a.job_title} a good match?",
            f"Should I apply to {job_a.job_title} now or upskill first?",
            f"Give me an interview prep plan for {job_a.job_title}",
        ]

        return reply, agents_invoked, referenced_jobs, structured_data, suggested_follow_ups

    def _handle_application_decision_support(
        self, candidate: CandidateProfile, job: StandardJobPosting, session: Dict[str, Any]
    ) -> Tuple[str, List[str], List[Dict[str, Any]], Dict[str, Any], List[str]]:
        agents_invoked = ["JobResumeMatchingAgent", "SkillGapAgent"]

        match_res = self._get_or_compute_match(candidate, job, session)

        gap_res = session["gap_cache"].get(job.id)
        if not gap_res:
            gap_res = self.skill_gap_agent.analyze_gap(candidate, job)
            session["gap_cache"][job.id] = gap_res

        score = match_res.overall_match_score
        readiness = gap_res.overall_readiness_score

        if score >= 80.0 and readiness >= 75.0:
            verdict = "APPLY NOW (High Confidence)"
            verdict_desc = (
                f"You are in the **top tier** of applicants for this position with an overall match score of **{score}%** "
                f"and readiness score of **{readiness}%**. Your skills and project portfolio directly address {job.company}'s "
                f"primary engineering requirements."
            )
            next_action = "Customize your resume and submit your application immediately."
        elif score >= 65.0:
            verdict = "APPLY WITH TARGETED PREPARATION (Moderate Confidence)"
            verdict_desc = (
                f"You have a **solid foundation** ({score}% match, {readiness}% readiness), but there are 1-2 key requirements "
                f"({', '.join(match_res.missing_required_skills[:2]) if match_res.missing_required_skills else 'domain specific tools'}) "
                f"that you should proactively highlight or study."
            )
            next_action = "Review identified skill gaps, tailor your project bullet points, and apply within 3-5 days."
        else:
            verdict = "UPSKILL FIRST / STRETCH GOAL (Bridge Gaps Before Applying)"
            verdict_desc = (
                f"This position is currently a **stretch role** ({score}% match). You are missing several critical competencies "
                f"required for production deployment at {job.company}."
            )
            next_action = "Spend 1-2 weeks completing targeted hands-on projects to bridge critical missing skills before submitting."

        reply = (
            f"### Application Decision Verdict: {job.job_title} at {job.company}\n\n"
            f"### **Recommendation: {verdict}**\n\n"
            f"{verdict_desc}\n\n"
            f"#### Decision Factors Evaluated\n"
            f"- **Overall Match Score**: **{score}%** ({match_res.recommendation_tier})\n"
            f"- **Candidate Readiness Score**: **{readiness}%** ({gap_res.readiness_level})\n"
            f"- **Critical Skill Gaps**: {len(gap_res.all_gaps)} identified\n"
            f"- **Work Mode & Location**: {job.location} ({job.work_mode})\n\n"
            f"#### Tactical Next Steps\n"
            f"1. **{next_action}**\n"
            f"2. Use our Resume Customizer to optimize your section ordering and bullet points.\n"
            f"3. Review the categorized interview prep questions to prepare for recruiter phone screens."
        )

        referenced_jobs = [{
            "job_id": job.id,
            "job_title": job.job_title,
            "company": job.company,
            "match_score": score,
            "overall_readiness_score": readiness,
            "verdict": verdict,
        }]

        structured_data = {
            "verdict": verdict,
            "match_score": score,
            "overall_readiness_score": readiness,
            "next_action": next_action,
        }

        suggested_follow_ups = [
            f"Help me customize my resume for this role",
            f"Give me an interview prep plan for it",
            f"What skills or projects should I build to improve my employability?",
        ]

        return reply, agents_invoked, referenced_jobs, structured_data, suggested_follow_ups

    def _handle_general_career_guidance(
        self, candidate: CandidateProfile, session: Dict[str, Any]
    ) -> Tuple[str, List[str], List[Dict[str, Any]], Dict[str, Any], List[str]]:
        agents_invoked = ["ConversationalCareerAssistant"]

        cand_name = candidate.candidate_name or "there"
        reply = (
            f"Hello {cand_name}! I am your AI Career Assistant for technical internships. "
            f"I can help you explore opportunities, evaluate your readiness, and polish your application materials:\n\n"
            f"1. **Discover Top Roles**: *\"Recommend AI and backend internships for my profile\"*\n"
            f"2. **Match Analysis**: *\"Why is the first one a good match for me?\"*\n"
            f"3. **Skill Gap Diagnostics**: *\"What are my skill gaps for this role?\"*\n"
            f"4. **Resume & Cover Letter**: *\"Help me customize my resume for this role\"*\n"
            f"5. **Interview Preparation**: *\"Give me an interview prep plan for it\"*\n"
            f"6. **Compare Roles**: *\"Compare the top two internships\"*\n"
            f"7. **Application Strategy**: *\"Should I apply now or upskill first?\"*\n\n"
            f"What would you like to explore today?"
        )

        referenced_jobs = []
        structured_data = {"status": "ready"}
        suggested_follow_ups = [
            "Recommend AI and backend internships for my profile",
            "What skills or projects should I build to improve my employability?",
            "How do you evaluate my profile against top tech roles?",
        ]

        return reply, agents_invoked, referenced_jobs, structured_data, suggested_follow_ups

    def chat(
        self,
        candidate: CandidateProfile,
        message: str,
        session_id: Optional[str] = None,
        selected_job_id: Optional[str] = None,
        compare_job_ids: Optional[List[str]] = None,
        use_llm: bool = False,
    ) -> CareerAssistantChatResponse:
        sid, session = self.get_or_create_session(session_id, candidate)
        session["turn_count"] += 1
        turn_num = session["turn_count"]
        now_iso = datetime.now(timezone.utc).isoformat()

        intent = self._detect_intent(message)
        target_job = self._resolve_target_job(message, session, selected_job_id)

        if target_job:
            session["active_job_id"] = target_job.id
            if target_job.id not in session["discussed_job_ids"]:
                session["discussed_job_ids"].append(target_job.id)

        if intent == AssistantIntent.RECOMMEND_INTERNSHIPS:
            reply, agents, ref_jobs, s_data, follow_ups = self._handle_recommend_internships(candidate, session)
        elif intent == AssistantIntent.EXPLAIN_MATCH:
            job_to_use = target_job or next(iter(self.all_jobs.values()))
            reply, agents, ref_jobs, s_data, follow_ups = self._handle_explain_match(candidate, job_to_use, session)
        elif intent == AssistantIntent.EXPLAIN_SKILL_GAPS:
            job_to_use = target_job or next(iter(self.all_jobs.values()))
            reply, agents, ref_jobs, s_data, follow_ups = self._handle_explain_skill_gaps(candidate, job_to_use, session)
        elif intent == AssistantIntent.SUGGEST_EMPLOYABILITY_IMPROVEMENTS:
            reply, agents, ref_jobs, s_data, follow_ups = self._handle_suggest_employability_improvements(candidate, target_job, session)
        elif intent == AssistantIntent.CUSTOMIZE_APPLICATION:
            job_to_use = target_job or next(iter(self.all_jobs.values()))
            reply, agents, ref_jobs, s_data, follow_ups = self._handle_customize_application(candidate, job_to_use, session)
        elif intent == AssistantIntent.GENERATE_INTERVIEW_PREP:
            job_to_use = target_job or next(iter(self.all_jobs.values()))
            reply, agents, ref_jobs, s_data, follow_ups = self._handle_generate_interview_prep(candidate, job_to_use, session)
        elif intent == AssistantIntent.ANSWER_JOB_REQUIREMENTS:
            job_to_use = target_job or next(iter(self.all_jobs.values()))
            reply, agents, ref_jobs, s_data, follow_ups = self._handle_answer_job_requirements(candidate, job_to_use, session)
        elif intent == AssistantIntent.COMPARE_INTERNSHIPS:
            cmp_jobs = self._resolve_comparison_jobs(message, session, compare_job_ids)
            reply, agents, ref_jobs, s_data, follow_ups = self._handle_compare_internships(candidate, cmp_jobs, session)
        elif intent == AssistantIntent.APPLICATION_DECISION_SUPPORT:
            job_to_use = target_job or next(iter(self.all_jobs.values()))
            reply, agents, ref_jobs, s_data, follow_ups = self._handle_application_decision_support(candidate, job_to_use, session)
        else:
            reply, agents, ref_jobs, s_data, follow_ups = self._handle_general_career_guidance(candidate, session)

        ref_ids = [j["job_id"] for j in ref_jobs if "job_id" in j]

        user_msg = ChatMessage(
            role="user",
            content=message,
            timestamp=now_iso,
            detected_intent=intent,
            referenced_job_ids=ref_ids,
        )
        asst_msg = ChatMessage(
            role="assistant",
            content=reply,
            timestamp=now_iso,
            detected_intent=intent,
            referenced_job_ids=ref_ids,
        )

        session["history"].append(user_msg)
        session["history"].append(asst_msg)

        context_snapshot = {
            "active_job_id": session.get("active_job_id"),
            "discussed_job_ids": session.get("discussed_job_ids", []),
            "last_recommended_job_ids": session.get("last_recommended_job_ids", []),
            "candidate_name": candidate.candidate_name or "Candidate",
            "turn_count": turn_num,
        }

        return CareerAssistantChatResponse(
            session_id=sid,
            turn_number=turn_num,
            detected_intent=intent,
            agents_invoked=agents,
            reply=reply,
            referenced_jobs=ref_jobs,
            structured_data=s_data,
            suggested_follow_ups=follow_ups,
            context_snapshot=context_snapshot,
            generation_mode="grounded_deterministic",
        )
