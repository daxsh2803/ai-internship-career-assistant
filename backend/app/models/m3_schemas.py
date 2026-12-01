from enum import Enum
from typing import Any, Dict, List, Optional, Union
import uuid
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.job import StandardJobPosting
from app.schemas.matching import CandidateProfile

class GapCategory(str, Enum):
    CRITICAL_MISSING_SKILLS = "critical_missing_skills"
    PARTIALLY_DEMONSTRATED_SKILLS = "partially_demonstrated_skills"
    PREFERRED_SKILLS = "preferred_skills"
    EXPERIENCE_GAPS = "experience_gaps"
    QUALIFICATION_GAPS = "qualification_gaps"

class Severity(str, Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"

class SkillGapItem(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    item_name: str
    category: GapCategory
    severity: str
    current_evidence: Optional[str] = None
    importance_for_role: str
    recommendation: str

class CandidateFacets(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    technical_skills: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    education: List[str] = Field(default_factory=list)
    experience: List[str] = Field(default_factory=list)
    projects: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    tools_technologies: List[str] = Field(default_factory=list)

class JobFacets(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    qualifications: List[str] = Field(default_factory=list)
    experience_requirements: List[str] = Field(default_factory=list)
    education_requirements: List[str] = Field(default_factory=list)
    responsibilities: List[str] = Field(default_factory=list)

class DimensionComparison(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    candidate: CandidateFacets = Field(default_factory=CandidateFacets)
    job: JobFacets = Field(default_factory=JobFacets)
    technical_skills: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    education: List[str] = Field(default_factory=list)
    experience: List[str] = Field(default_factory=list)
    projects: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    tools_technologies: List[str] = Field(default_factory=list)
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    qualifications: List[str] = Field(default_factory=list)
    experience_requirements: List[str] = Field(default_factory=list)
    education_requirements: List[str] = Field(default_factory=list)
    responsibilities: List[str] = Field(default_factory=list)

class SkillGapAnalysisRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: str
    user_id: Optional[Union[uuid.UUID, str]] = None
    resume_data: Optional[Union[CandidateProfile, Dict[str, Any]]] = None
    resume_text: Optional[str] = None
    use_llm: bool = False

class SkillGapAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: str
    job_title: str
    company: str
    candidate_name: str
    overall_readiness_score: float = Field(..., ge=0.0, le=100.0)
    readiness_level: str
    dimension_comparison: DimensionComparison
    gaps_by_category: Dict[str, List[SkillGapItem]]
    all_gaps: List[SkillGapItem]
    strengths_summary: List[str]
    personalized_action_plan: List[str]

class SectionPriority(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    section_name: str
    priority_rank: int
    reason: str

class HighlightedProject(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str
    matched_technologies: List[str] = Field(default_factory=list)
    relevance_reason: str
    tailored_description: str

class BulletImprovement(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    section: str
    item_title: str
    original_bullet: str
    improved_bullet: str
    incorporated_keywords: List[str] = Field(default_factory=list)
    rationale: str

class TailoredResumeOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    candidate_name: str
    target_role: str
    target_company: str
    tailored_summary: str
    highlighted_skills: List[str] = Field(default_factory=list)
    prioritized_sections: List[SectionPriority] = Field(default_factory=list)
    highlighted_projects: List[HighlightedProject] = Field(default_factory=list)
    bullet_improvements: List[BulletImprovement] = Field(default_factory=list)
    incorporated_jd_keywords: List[str] = Field(default_factory=list)
    tailored_resume_markdown: str
    grounding_audit: Dict[str, Any] = Field(default_factory=dict)

class CoverLetterOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    subject_line: str
    salutation: str
    opening_paragraph: str
    body_paragraphs: List[str] = Field(default_factory=list)
    closing_paragraph: str
    sign_off: str
    full_cover_letter: str
    highlighted_strengths: List[str] = Field(default_factory=list)
    connected_projects: List[str] = Field(default_factory=list)
    tone: str

class ApplicationCustomizationRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: str
    user_id: Optional[Union[uuid.UUID, str]] = None
    resume_data: Optional[Union[CandidateProfile, Dict[str, Any]]] = None
    resume_text: Optional[str] = None
    tone: str = "professional"
    custom_instructions: Optional[str] = None
    use_llm: bool = False

class ApplicationCustomizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: str
    job_title: str
    company: str
    candidate_name: str
    tailored_resume: TailoredResumeOutput
    cover_letter: CoverLetterOutput
    generation_mode: str

class RefineApplicationMaterialRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    material_type: str = "resume"
    job_id: str
    current_content: str
    feedback: str
    user_id: Optional[Union[uuid.UUID, str]] = None
    resume_data: Optional[Union[CandidateProfile, Dict[str, Any]]] = None
    resume_text: Optional[str] = None
    target_section: Optional[str] = None
    section: Optional[str] = None
    use_llm: bool = False

class RefineApplicationMaterialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    material_type: str
    refined_content: str
    updated_content: Optional[str] = None
    applied_changes: List[str] = Field(default_factory=list)
    grounding_preserved: bool = True
    rejected_unsupported_requests: List[str] = Field(default_factory=list)

class InterviewQuestionCategory(str, Enum):
    TECHNICAL = "technical"
    RESUME_BASED = "resume_based"
    PROJECT_BASED = "project_based"
    ROLE_SPECIFIC = "role_specific"
    HR_GENERAL = "hr_general"

class InterviewQuestionItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    question_id: str
    category: InterviewQuestionCategory
    difficulty: str
    question: str
    target_skill_or_topic: str
    why_asked: str
    preparation_guidance: List[str] = Field(default_factory=list)
    key_talking_points: List[str] = Field(default_factory=list)
    common_pitfalls: List[str] = Field(default_factory=list)

class RevisionTopicItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    topic: str
    priority: str
    source_basis: str
    rationale: str
    recommended_focus_areas: List[str] = Field(default_factory=list)
    estimated_hours: float

class InterviewPrepRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: str
    user_id: Optional[Union[uuid.UUID, str]] = None
    resume_data: Optional[Union[CandidateProfile, Dict[str, Any]]] = None
    resume_text: Optional[str] = None
    skill_gap_summary: Optional[Dict[str, Any]] = None
    questions_per_category: int = Field(default=2, ge=1, le=5)
    use_llm: bool = False

class InterviewPrepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: str
    job_title: str
    company: str
    candidate_name: str
    domain: str
    readiness_level: str
    preparation_strategy: List[str] = Field(default_factory=list)
    questions_by_category: Dict[str, List[InterviewQuestionItem]] = Field(default_factory=dict)
    all_questions: List[InterviewQuestionItem] = Field(default_factory=list)
    revision_topics: List[RevisionTopicItem] = Field(default_factory=list)
    generation_mode: str

class MockInterviewStartRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: str
    user_id: Optional[Union[uuid.UUID, str]] = None
    resume_data: Optional[Union[CandidateProfile, Dict[str, Any]]] = None
    resume_text: Optional[str] = None
    num_questions: int = Field(default=5, ge=3, le=10)
    focus_categories: Optional[List[InterviewQuestionCategory]] = None
    use_llm: bool = False

class MockInterviewStartResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: str
    job_id: str
    job_title: str
    company: str
    total_questions: int
    current_question_index: int
    current_question: InterviewQuestionItem
    instructions: str

class MockInterviewAnswerRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: str
    answer: str
    use_llm: bool = False

class AnswerEvaluation(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    score: float
    verdict: str
    strengths: List[str] = Field(default_factory=list)
    improvements: List[str] = Field(default_factory=list)
    missing_key_concepts: List[str] = Field(default_factory=list)
    suggested_better_answer: str
    follow_up_tip: str

class MockInterviewAnswerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: str
    question_answered: InterviewQuestionItem
    evaluation: AnswerEvaluation
    is_completed: bool
    next_question: Optional[InterviewQuestionItem] = None
    overall_session_summary: Optional[Dict[str, Any]] = None

class AssistantIntent(str, Enum):
    RECOMMEND_INTERNSHIPS = "recommend_internships"
    EXPLAIN_MATCH = "explain_match"
    EXPLAIN_SKILL_GAPS = "explain_skill_gaps"
    SUGGEST_EMPLOYABILITY_IMPROVEMENTS = "suggest_employability_improvements"
    CUSTOMIZE_APPLICATION = "customize_application"
    GENERATE_INTERVIEW_PREP = "generate_interview_prep"
    ANSWER_JOB_REQUIREMENTS = "answer_job_requirements"
    COMPARE_INTERNSHIPS = "compare_internships"
    APPLICATION_DECISION_SUPPORT = "application_decision_support"
    GENERAL_CAREER_GUIDANCE = "general_career_guidance"

class ChatMessage(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    role: str
    content: str
    timestamp: str
    detected_intent: Optional[AssistantIntent] = None
    referenced_job_ids: List[str] = Field(default_factory=list)

class CareerAssistantChatRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: Optional[str] = None
    message: str
    user_id: Optional[Union[uuid.UUID, str]] = None
    resume_data: Optional[Union[CandidateProfile, Dict[str, Any]]] = None
    resume_text: Optional[str] = None
    selected_job_id: Optional[str] = None
    compare_job_ids: Optional[List[str]] = None
    use_llm: bool = False

class CareerAssistantChatResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: str
    turn_number: int
    detected_intent: AssistantIntent
    agents_invoked: List[str] = Field(default_factory=list)
    reply: str
    referenced_jobs: List[Dict[str, Any]] = Field(default_factory=list)
    structured_data: Optional[Dict[str, Any]] = None
    suggested_follow_ups: List[str] = Field(default_factory=list)
    context_snapshot: Dict[str, Any] = Field(default_factory=dict)
    generation_mode: str

class AssistantSessionHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: str
    candidate_name: str
    active_job_id: Optional[str] = None
    discussed_job_ids: List[str] = Field(default_factory=list)
    messages: List[ChatMessage] = Field(default_factory=list)
