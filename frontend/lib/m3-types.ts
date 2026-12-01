export type GapCategory =
  | "critical_missing_skills"
  | "partially_demonstrated_skills"
  | "preferred_skills"
  | "experience_gaps"
  | "qualification_gaps";

export type Severity = "High" | "Medium" | "Low";

export interface SkillGapItem {
  item_name: string;
  category: GapCategory;
  severity: Severity | string;
  current_evidence?: string | null;
  importance_for_role: string;
  recommendation: string;
}

export interface CandidateFacets {
  technical_skills: string[];
  soft_skills: string[];
  education: string[];
  experience: string[];
  projects: string[];
  certifications: string[];
  tools_technologies: string[];
}

export interface JobFacets {
  required_skills: string[];
  preferred_skills: string[];
  qualifications: string[];
  experience_requirements: string[];
  education_requirements: string[];
  responsibilities: string[];
}

export interface DimensionComparison {
  candidate: CandidateFacets;
  job: JobFacets;
  technical_skills?: string[];
  soft_skills?: string[];
  education?: string[];
  experience?: string[];
  projects?: string[];
  certifications?: string[];
  tools_technologies?: string[];
  required_skills?: string[];
  preferred_skills?: string[];
  qualifications?: string[];
  experience_requirements?: string[];
  education_requirements?: string[];
  responsibilities?: string[];
}

export interface SkillGapAnalysisRequest {
  job_id: string;
  user_id?: string | null;
  resume_data?: any;
  resume_text?: string | null;
  use_llm?: boolean;
}

export interface SkillGapAnalysisResponse {
  job_id: string;
  job_title: string;
  company: string;
  candidate_name: string;
  overall_readiness_score: number;
  readiness_level: string;
  dimension_comparison: DimensionComparison;
  gaps_by_category: Record<string, SkillGapItem[]>;
  all_gaps: SkillGapItem[];
  strengths_summary: string[];
  personalized_action_plan: string[];
}

export interface SectionPriority {
  section_name: string;
  priority_rank: number;
  reason: string;
}

export interface HighlightedProject {
  title: string;
  matched_technologies: string[];
  relevance_reason: string;
  tailored_description: string;
}

export interface BulletImprovement {
  section: string;
  item_title: string;
  original_bullet: string;
  improved_bullet: string;
  incorporated_keywords: string[];
  rationale: string;
}

export interface GroundingAudit {
  status: string;
  verified_candidate_skills_count: number;
  ungrounded_skills_detected_count: number;
  grounding_compliance_rate: number;
  verified_skills: string[];
  flagged_claims: string[];
  summary: string;
}

export interface TailoredResumeOutput {
  candidate_name: string;
  target_role: string;
  target_company: string;
  tailored_summary: string;
  highlighted_skills: string[];
  prioritized_sections: SectionPriority[];
  highlighted_projects: HighlightedProject[];
  bullet_improvements: BulletImprovement[];
  incorporated_jd_keywords: string[];
  tailored_resume_markdown: string;
  grounding_audit: GroundingAudit | Record<string, any>;
}

export interface CoverLetterOutput {
  subject_line: string;
  salutation: string;
  opening_paragraph: string;
  body_paragraphs: string[];
  closing_paragraph: string;
  sign_off: string;
  full_cover_letter: string;
  highlighted_strengths: string[];
  connected_projects: string[];
  tone: string;
}

export interface ApplicationCustomizationRequest {
  job_id: string;
  user_id?: string | null;
  resume_data?: any;
  resume_text?: string | null;
  tone?: "professional" | "enthusiastic" | "concise" | string;
  custom_instructions?: string | null;
  use_llm?: boolean;
}

export interface ApplicationCustomizationResponse {
  job_id: string;
  job_title: string;
  company: string;
  candidate_name: string;
  tailored_resume: TailoredResumeOutput;
  cover_letter: CoverLetterOutput;
  generation_mode: string;
}

export interface RefineApplicationMaterialRequest {
  material_type: "resume" | "cover_letter" | string;
  target_section?: string;
  section?: string;
  job_id: string;
  current_content: string;
  feedback: string;
  user_id?: string | null;
  resume_data?: any;
  resume_text?: string | null;
  use_llm?: boolean;
}

export interface RefineApplicationMaterialResponse {
  material_type: string;
  refined_content: string;
  updated_content?: string;
  applied_changes: string[];
  grounding_preserved: boolean;
  rejected_unsupported_requests: string[];
}

export type InterviewQuestionCategory =
  | "technical"
  | "resume_based"
  | "project_based"
  | "role_specific"
  | "hr_general";

export interface InterviewQuestionItem {
  question_id: string;
  category: InterviewQuestionCategory | string;
  difficulty: "Easy" | "Medium" | "Hard" | string;
  question: string;
  target_skill_or_topic: string;
  why_asked: string;
  preparation_guidance: string[];
  key_talking_points: string[];
  common_pitfalls: string[];
}

export interface RevisionTopicItem {
  topic: string;
  priority: "High" | "Medium" | "Low" | string;
  source_basis: string;
  rationale: string;
  recommended_focus_areas: string[];
  estimated_hours: number;
}

export interface InterviewPrepRequest {
  job_id: string;
  user_id?: string | null;
  resume_data?: any;
  resume_text?: string | null;
  skill_gap_summary?: any;
  questions_per_category?: number;
  use_llm?: boolean;
}

export interface InterviewPrepResponse {
  job_id: string;
  job_title: string;
  company: string;
  candidate_name: string;
  domain: string;
  readiness_level: string;
  preparation_strategy: string[];
  questions_by_category: Record<string, InterviewQuestionItem[]>;
  all_questions: InterviewQuestionItem[];
  revision_topics: RevisionTopicItem[];
  generation_mode: string;
}

export interface MockInterviewStartRequest {
  job_id: string;
  user_id?: string | null;
  resume_data?: any;
  resume_text?: string | null;
  num_questions?: number;
  focus_categories?: InterviewQuestionCategory[] | null;
  use_llm?: boolean;
}

export interface MockInterviewStartResponse {
  session_id: string;
  job_id: string;
  job_title: string;
  company: string;
  total_questions: number;
  current_question_index: number;
  current_question: InterviewQuestionItem;
  instructions: string;
}

export interface MockInterviewAnswerRequest {
  session_id: string;
  answer: string;
  use_llm?: boolean;
}

export interface AnswerEvaluation {
  score: number;
  verdict: string;
  strengths: string[];
  improvements: string[];
  missing_key_concepts: string[];
  suggested_better_answer: string;
  follow_up_tip: string;
}

export interface OverallSessionSummary {
  session_id: string;
  total_questions_answered: number;
  average_score: number;
  readiness_verdict: string;
  key_strengths: string[];
  priority_improvement_areas: string[];
  answers_breakdown?: Array<{
    question_id: string;
    question_text: string;
    category: string;
    score: number;
    verdict: string;
  }>;
}

export interface MockInterviewAnswerResponse {
  session_id: string;
  question_answered: InterviewQuestionItem;
  evaluation: AnswerEvaluation;
  is_completed: boolean;
  next_question?: InterviewQuestionItem | null;
  overall_session_summary?: OverallSessionSummary | Record<string, any> | null;
}

export type AssistantIntent =
  | "recommend_internships"
  | "explain_match"
  | "explain_skill_gaps"
  | "suggest_employability_improvements"
  | "customize_application"
  | "generate_interview_prep"
  | "answer_job_requirements"
  | "compare_internships"
  | "application_decision_support"
  | "general_career_guidance";

export interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: string;
  detected_intent?: AssistantIntent | string | null;
  referenced_job_ids?: string[];
  agents_invoked?: string[];
}

export interface CareerAssistantChatRequest {
  session_id?: string | null;
  message: string;
  user_id?: string | null;
  resume_data?: any;
  resume_text?: string | null;
  selected_job_id?: string | null;
  compare_job_ids?: string[] | null;
  use_llm?: boolean;
}

export interface ReferencedJob {
  job_id: string;
  job_title: string;
  company: string;
  match_score?: number;
  overall_readiness_score?: number;
  readiness_level?: string;
  domain?: string;
  location?: string;
}

export interface CareerAssistantChatResponse {
  session_id: string;
  turn_number: number;
  detected_intent: AssistantIntent;
  agents_invoked: string[];
  reply: string;
  referenced_jobs: ReferencedJob[];
  structured_data?: Record<string, any> | null;
  suggested_follow_ups: string[];
  context_snapshot: Record<string, any>;
  generation_mode: string;
}

export interface AssistantSessionHistoryResponse {
  session_id: string;
  candidate_name: string;
  active_job_id?: string | null;
  discussed_job_ids: string[];
  messages: ChatMessage[];
}

export interface StandardJobPosting {
  id: string;
  job_title: string;
  company: string;
  location: string;
  work_mode: string;
  is_remote: boolean;
  job_description: string;
  responsibilities: string[];
  required_skills: string[];
  preferred_skills: string[];
  qualifications: string[];
  experience_requirements: string[] | string;
  education_requirements: string[] | string;
  stipend?: string | null;
  domain: string;
  tags?: string[];
  posted_at?: string;
  application_deadline?: string | null;
}

export interface ParsedCandidateProfile {
  candidate_name?: string;
  email?: string | null;
  phone?: string | null;
  university_name?: string | null;
  degree_major?: string | null;
  gpa?: number | null;
  graduation_year?: number | null;
  batch?: string | null;
  skills: Array<string | { name: string; category?: string; proficiency?: string }>;
  educations: Array<{
    institution_name?: string;
    degree?: string;
    major?: string;
    graduation_year?: number;
    gpa?: number | null;
    coursework?: string[];
    [key: string]: any;
  }>;
  projects: Array<{
    title?: string;
    technologies?: string[];
    technologies_used?: string[];
    highlights?: string[];
    bullets?: string[];
    role?: string;
    summary?: string;
    [key: string]: any;
  }>;
  work_experiences: Array<{
    company_name?: string;
    role_title?: string;
    location?: string | null;
    bullets?: string[];
    technologies_used?: string[];
    [key: string]: any;
  }>;
  certifications: string[];
  summary?: string | null;
}
