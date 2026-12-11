"""Centralized, compact, zero-hallucination prompt templates and grounded formatters for all 6 AI workflows."""

import math
from typing import Dict, List, Optional


PROMPT_METADATA: Dict[str, Dict[str, str]] = {
    "job_resume_matching": {
        "workflow": "Job-Resume Matching",
        "goal": "2-sentence grounded compatibility summary differentiating required vs. preferred skills.",
        "guardrail": "Cite only verified candidate skills/projects and explicit job requirements.",
    },
    "skill_gap_identification": {
        "workflow": "Skill Gap Identification",
        "goal": "Prioritized skill gap diagnosis and actionable project bridge without boilerplate.",
        "guardrail": "Never invent missing experience; link gap recommendations to candidate's existing stack.",
    },
    "resume_customization": {
        "workflow": "Resume Customization",
        "goal": "ATS-aligned summary and action-verb bullet upgrades grounded 100% in candidate profile.",
        "guardrail": "Never inject unowned job keywords or fabricated metrics into tailored bullets.",
    },
    "cover_letter_generation": {
        "workflow": "Cover Letter Generation",
        "goal": "Concise 3-part tailored cover letter connecting candidate projects to target team needs.",
        "guardrail": "Use only candidate projects, degree, and verified tools; format single sign-off.",
    },
    "interview_question_generation": {
        "workflow": "Interview Question Generation",
        "goal": "Focused, role-specific interview prep questions and targeted study plan across 5 facets.",
        "guardrail": "Anchor resume/project probes to actual listed artifacts; eliminate repetitive tips.",
    },
    "conversational_career_assistance": {
        "workflow": "Conversational Career Assistance",
        "goal": "Context-aware, data-grounded internship guidance resolving multi-turn references.",
        "guardrail": "Verify every job ID, company, stipend, and skill against dataset/session facts.",
    },
}


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / 4) if text else 0


def build_matching_llm_prompt(
    candidate_name: str,
    degree_major: str,
    matched_req: List[str],
    missing_req: List[str],
    matched_pref: List[str],
    job_title: str,
    company: str,
) -> str:
    """Compact LLM prompt for Workflow 1: Job-Resume Matching."""
    return (
        f"Role: {job_title} @ {company}. Candidate: {candidate_name} ({degree_major}). "
        f"Req matched: {', '.join(matched_req) or 'None'}. "
        f"Req missing: {', '.join(missing_req) or 'None'}. "
        f"Pref matched: {', '.join(matched_pref[:4]) or 'None'}. "
        "Output 2 concise factual sentences assessing fit without inventing skills."
    )


def build_skill_gap_llm_prompt(
    candidate_name: str,
    candidate_skills: List[str],
    job_title: str,
    company: str,
    critical_gaps: List[str],
    partial_gaps: List[str],
) -> str:
    """Compact LLM prompt for Workflow 2: Skill Gap Identification."""
    return (
        f"Audit {candidate_name} [{', '.join(candidate_skills[:10])}] for {job_title} @ {company}. "
        f"Critical gaps: {', '.join(critical_gaps) or 'None'}. "
        f"Partial gaps: {', '.join(partial_gaps) or 'None'}. "
        "Give 1 concrete build task per critical gap using candidate's current stack; zero hallucination."
    )


def build_resume_customization_llm_prompt(
    candidate_name: str,
    degree_major: str,
    verified_skills: List[str],
    job_title: str,
    company: str,
    tone: str,
) -> str:
    """Compact LLM prompt for Workflow 3: Resume Customization."""
    return (
        f"Tailor {tone} resume summary for {candidate_name} ({degree_major}) targeting {job_title} @ {company}. "
        f"Strictly verified skills only: {', '.join(verified_skills[:8])}. "
        "Max 2 crisp sentences; do not add unowned tools."
    )


def build_cover_letter_llm_prompt(
    candidate_name: str,
    project_name: str,
    verified_skills: List[str],
    job_title: str,
    company: str,
    tone: str,
    custom_instructions: Optional[str] = None,
) -> str:
    """Compact LLM prompt for Workflow 4: Cover Letter Generation."""
    extra = f" Focus: {custom_instructions.strip()}." if custom_instructions else ""
    return (
        f"Write a concise {tone} cover letter from {candidate_name} for {job_title} @ {company}. "
        f"Ground in project '{project_name}' and skills [{', '.join(verified_skills[:5])}].{extra} "
        "Zero fabricated claims; end with 'Sincerely,\\n{candidate_name}'."
    )


def build_interview_prep_llm_prompt(
    job_title: str,
    company: str,
    domain: str,
    req_skills: List[str],
    project_titles: List[str],
) -> str:
    """Compact LLM prompt for Workflow 5: Interview Question Generation."""
    return (
        f"Generate concise interview prep for {job_title} @ {company} ({domain}). "
        f"Required: {', '.join(req_skills[:5])}. Projects: {', '.join(project_titles[:2]) or 'None'}. "
        "Include crisp talking points and 1 pitfall per question; avoid generic filler."
    )


def build_assistant_llm_prompt(
    candidate_name: str,
    active_job_title: Optional[str],
    active_company: Optional[str],
    intent: str,
    user_message: str,
) -> str:
    """Compact LLM prompt for Workflow 6: Conversational Career Assistance."""
    target = f"{active_job_title} @ {active_company}" if active_job_title and active_company else "No active role"
    return (
        f"Career Assistant ({intent}) for {candidate_name} | Target: {target}. "
        f"Query: {user_message.strip()} "
        "Respond concisely using only verified dataset/profile facts."
    )


def build_concise_match_reasoning(
    matched_req: List[str],
    missing_req: List[str],
    matched_pref: List[str],
    missing_pref: List[str],
    relevant_evidence: List[str],
) -> str:
    """Build non-repetitive, high-signal match explanation differentiating required vs. preferred skills."""
    parts: List[str] = []
    if matched_req:
        parts.append(f"Core match: {', '.join(matched_req)}.")
    else:
        parts.append("No direct required-skill keyword overlap yet.")

    if relevant_evidence:
        parts.append(f"Applied evidence: {', '.join(relevant_evidence[:2])}.")

    if matched_pref:
        parts.append(f"Preferred fit: {', '.join(matched_pref)}.")

    if missing_req:
        parts.append(f"Priority gaps (required): {', '.join(missing_req)}.")
    elif missing_pref:
        parts.append(f"Nice-to-have gaps (preferred): {', '.join(missing_pref[:3])}.")
    else:
        parts.append("Full alignment across required and preferred skills.")

    return " ".join(parts)


def get_all_prompt_templates() -> Dict[str, str]:
    """Return representative prompt templates for all 6 AI workflows for auditing/benchmarking."""
    return {
        "job_resume_matching": build_matching_llm_prompt(
            "Candidate", "B.Tech CS", ["Python", "FastAPI"], ["Kafka"], ["Docker"], "Backend Intern", "Acme"
        ),
        "skill_gap_identification": build_skill_gap_llm_prompt(
            "Candidate", ["Python", "FastAPI"], "Backend Intern", "Acme", ["Kafka"], ["Docker"]
        ),
        "resume_customization": build_resume_customization_llm_prompt(
            "Candidate", "B.Tech CS", ["Python", "FastAPI", "Docker"], "Backend Intern", "Acme", "professional"
        ),
        "cover_letter_generation": build_cover_letter_llm_prompt(
            "Candidate", "RAG Engine", ["Python", "FastAPI"], "Backend Intern", "Acme", "professional"
        ),
        "interview_question_generation": build_interview_prep_llm_prompt(
            "Backend Intern", "Acme", "Backend", ["Python", "FastAPI"], ["RAG Engine"]
        ),
        "conversational_career_assistance": build_assistant_llm_prompt(
            "Candidate", "Backend Intern", "Acme", "EXPLAIN_MATCH", "Why am I a good fit?"
        ),
    }
