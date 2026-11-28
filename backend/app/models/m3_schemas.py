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

    material_type: str
    job_id: str
    current_content: str
    feedback: str
    user_id: Optional[Union[uuid.UUID, str]] = None
    resume_data: Optional[Union[CandidateProfile, Dict[str, Any]]] = None
    resume_text: Optional[str] = None
    use_llm: bool = False

class RefineApplicationMaterialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    material_type: str
    refined_content: str
    applied_changes: List[str] = Field(default_factory=list)
    grounding_preserved: bool = True
    rejected_unsupported_requests: List[str] = Field(default_factory=list)
