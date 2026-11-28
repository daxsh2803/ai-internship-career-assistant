from pathlib import Path
import tempfile
from typing import Any, Dict, Optional, Union
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.m3_schemas import (
    ApplicationCustomizationRequest,
    ApplicationCustomizationResponse,
    AssistantSessionHistoryResponse,
    CareerAssistantChatRequest,
    CareerAssistantChatResponse,
    InterviewPrepRequest,
    InterviewPrepResponse,
    MockInterviewAnswerRequest,
    MockInterviewAnswerResponse,
    MockInterviewStartRequest,
    MockInterviewStartResponse,
    RefineApplicationMaterialRequest,
    RefineApplicationMaterialResponse,
    SkillGapAnalysisRequest,
    SkillGapAnalysisResponse,
)
from app.schemas.job import StandardJobPosting
from app.schemas.matching import CandidateProfile
from app.services.candidate_service import CandidateService
from app.services.career_assistant import ConversationalCareerAssistant
from app.services.customization_agent import ResumeCoverLetterCustomizationAgent
from app.services.dataset_loader import DatasetLoaderService
from app.services.interview_prep_agent import InterviewPreparationAgent
from app.services.parser_service import ResumeParserService
from app.services.pdf_service import PdfService
from app.services.skill_gap_agent import SkillGapAgent

router = APIRouter(prefix="/agents", tags=["Career AI Agents"])

@router.post("/skill-gap", response_model=SkillGapAnalysisResponse)
async def analyze_skill_gap(
    req: SkillGapAnalysisRequest,
    db: AsyncSession = Depends(get_db),
):
    dataset_loader = DatasetLoaderService.get_instance()
    job = dataset_loader.get_posting_by_id(req.job_id)

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job posting with ID '{req.job_id}' not found.",
        )

    candidate: Optional[CandidateProfile] = None

    if req.resume_data:
        if isinstance(req.resume_data, CandidateProfile):
            candidate = req.resume_data
        elif isinstance(req.resume_data, dict):
            candidate = CandidateProfile.model_validate(req.resume_data)
    elif req.resume_text:
        parsed = await ResumeParserService.parse_resume_text(req.resume_text)
        candidate = CandidateProfile(
            candidate_name=parsed.candidate_name,
            email=parsed.email,
            phone=parsed.phone,
            university_name=parsed.university_name,
            degree_major=parsed.degree_major,
            gpa=parsed.gpa,
            graduation_year=parsed.graduation_year,
            batch=parsed.batch,
            skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in parsed.skills],
            educations=[e.model_dump() for e in parsed.educations],
            projects=[p.model_dump() for p in parsed.projects],
            work_experiences=[w.model_dump() for w in parsed.work_experiences],
            certifications=parsed.certifications,
        )
    elif req.user_id:
        try:
            cand_uuid = uuid.UUID(str(req.user_id))
            cand_service = CandidateService(db)
            cand_record = await cand_service.get_candidate_by_user_id(cand_uuid)
            if cand_record:
                candidate = CandidateProfile(
                    candidate_name="Registered Candidate",
                    university_name=cand_record.university_name,
                    degree_major=cand_record.degree_major,
                    gpa=cand_record.gpa,
                    graduation_year=cand_record.graduation_year,
                    skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in cand_record.skills],
                    educations=[e.model_dump() for e in cand_record.educations],
                    projects=[p.model_dump() for p in cand_record.projects],
                    work_experiences=[w.model_dump() for w in cand_record.work_experiences],
                )
        except Exception:
            candidate = None

    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid candidate profile must be provided via resume_data, resume_text, or user_id.",
        )

    agent = SkillGapAgent.get_instance()
    return agent.analyze_gap(candidate=candidate, job=job, use_llm=req.use_llm)

@router.post("/skill-gap/from-resume", response_model=SkillGapAnalysisResponse)
async def analyze_skill_gap_from_resume(
    file: UploadFile = File(..., description="PDF Resume file"),
    job_id: str = Form(..., description="Target Job ID"),
    use_llm: bool = Form(False, description="Optional LLM reasoning flag"),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only valid PDF documents (.pdf) are supported.",
        )

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file is empty.",
        )

    dataset_loader = DatasetLoaderService.get_instance()
    job = dataset_loader.get_posting_by_id(job_id)

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job posting with ID '{job_id}' not found.",
        )

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        raw_text = PdfService.extract_text_from_pdf(tmp_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()

    parsed = await ResumeParserService.parse_resume_text(raw_text)

    candidate = CandidateProfile(
        candidate_name=parsed.candidate_name,
        email=parsed.email,
        phone=parsed.phone,
        university_name=parsed.university_name,
        degree_major=parsed.degree_major,
        gpa=parsed.gpa,
        graduation_year=parsed.graduation_year,
        batch=parsed.batch,
        skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in parsed.skills],
        educations=[e.model_dump() for e in parsed.educations],
        projects=[p.model_dump() for p in parsed.projects],
        work_experiences=[w.model_dump() for w in parsed.work_experiences],
        certifications=parsed.certifications,
    )

    agent = SkillGapAgent.get_instance()
    return agent.analyze_gap(candidate=candidate, job=job, use_llm=use_llm)

@router.post("/customize-application", response_model=ApplicationCustomizationResponse)
async def customize_application(
    req: ApplicationCustomizationRequest,
    db: AsyncSession = Depends(get_db),
):
    dataset_loader = DatasetLoaderService.get_instance()
    job = dataset_loader.get_posting_by_id(req.job_id)

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job posting with ID '{req.job_id}' not found.",
        )

    candidate: Optional[CandidateProfile] = None

    if req.resume_data:
        if isinstance(req.resume_data, CandidateProfile):
            candidate = req.resume_data
        elif isinstance(req.resume_data, dict):
            candidate = CandidateProfile.model_validate(req.resume_data)
    elif req.resume_text:
        parsed = await ResumeParserService.parse_resume_text(req.resume_text)
        candidate = CandidateProfile(
            candidate_name=parsed.candidate_name,
            email=parsed.email,
            phone=parsed.phone,
            university_name=parsed.university_name,
            degree_major=parsed.degree_major,
            gpa=parsed.gpa,
            graduation_year=parsed.graduation_year,
            batch=parsed.batch,
            skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in parsed.skills],
            educations=[e.model_dump() for e in parsed.educations],
            projects=[p.model_dump() for p in parsed.projects],
            work_experiences=[w.model_dump() for w in parsed.work_experiences],
            certifications=parsed.certifications,
        )
    elif req.user_id:
        try:
            cand_uuid = uuid.UUID(str(req.user_id))
            cand_service = CandidateService(db)
            cand_record = await cand_service.get_candidate_by_user_id(cand_uuid)
            if cand_record:
                candidate = CandidateProfile(
                    candidate_name="Registered Candidate",
                    university_name=cand_record.university_name,
                    degree_major=cand_record.degree_major,
                    gpa=cand_record.gpa,
                    graduation_year=cand_record.graduation_year,
                    skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in cand_record.skills],
                    educations=[e.model_dump() for e in cand_record.educations],
                    projects=[p.model_dump() for p in cand_record.projects],
                    work_experiences=[w.model_dump() for w in cand_record.work_experiences],
                )
        except Exception:
            candidate = None

    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid candidate profile must be provided via resume_data, resume_text, or user_id.",
        )

    agent = ResumeCoverLetterCustomizationAgent.get_instance()
    return agent.customize_application(
        job=job,
        candidate=candidate,
        tone=req.tone,
        custom_instructions=req.custom_instructions,
        use_llm=req.use_llm,
    )

@router.post("/customize-application/from-resume", response_model=ApplicationCustomizationResponse)
async def customize_application_from_resume(
    file: UploadFile = File(..., description="PDF Resume file"),
    job_id: str = Form(..., description="Target Job ID"),
    tone: str = Form("professional", description="Desired Tone"),
    custom_instructions: Optional[str] = Form(None, description="Optional custom tailoring instructions"),
    use_llm: bool = Form(False, description="Optional LLM reasoning flag"),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only valid PDF documents (.pdf) are supported.",
        )

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file is empty.",
        )

    dataset_loader = DatasetLoaderService.get_instance()
    job = dataset_loader.get_posting_by_id(job_id)

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job posting with ID '{job_id}' not found.",
        )

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        raw_text = PdfService.extract_text_from_pdf(tmp_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()

    parsed = await ResumeParserService.parse_resume_text(raw_text)

    candidate = CandidateProfile(
        candidate_name=parsed.candidate_name,
        email=parsed.email,
        phone=parsed.phone,
        university_name=parsed.university_name,
        degree_major=parsed.degree_major,
        gpa=parsed.gpa,
        graduation_year=parsed.graduation_year,
        batch=parsed.batch,
        skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in parsed.skills],
        educations=[e.model_dump() for e in parsed.educations],
        projects=[p.model_dump() for p in parsed.projects],
        work_experiences=[w.model_dump() for w in parsed.work_experiences],
        certifications=parsed.certifications,
    )

    agent = ResumeCoverLetterCustomizationAgent.get_instance()
    return agent.customize_application(
        job=job,
        candidate=candidate,
        tone=tone,
        custom_instructions=custom_instructions,
        use_llm=use_llm,
    )

@router.post("/customize-application/refine", response_model=RefineApplicationMaterialResponse)
async def refine_application_material(
    req: RefineApplicationMaterialRequest,
    db: AsyncSession = Depends(get_db),
):
    dataset_loader = DatasetLoaderService.get_instance()
    job = dataset_loader.get_posting_by_id(req.job_id)

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job posting with ID '{req.job_id}' not found.",
        )

    candidate: Optional[CandidateProfile] = None

    if req.resume_data:
        if isinstance(req.resume_data, CandidateProfile):
            candidate = req.resume_data
        elif isinstance(req.resume_data, dict):
            candidate = CandidateProfile.model_validate(req.resume_data)
    elif req.resume_text:
        parsed = await ResumeParserService.parse_resume_text(req.resume_text)
        candidate = CandidateProfile(
            candidate_name=parsed.candidate_name,
            email=parsed.email,
            phone=parsed.phone,
            university_name=parsed.university_name,
            degree_major=parsed.degree_major,
            gpa=parsed.gpa,
            graduation_year=parsed.graduation_year,
            batch=parsed.batch,
            skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in parsed.skills],
            educations=[e.model_dump() for e in parsed.educations],
            projects=[p.model_dump() for p in parsed.projects],
            work_experiences=[w.model_dump() for w in parsed.work_experiences],
            certifications=parsed.certifications,
        )
    elif req.user_id:
        try:
            cand_uuid = uuid.UUID(str(req.user_id))
            cand_service = CandidateService(db)
            cand_record = await cand_service.get_candidate_by_user_id(cand_uuid)
            if cand_record:
                candidate = CandidateProfile(
                    candidate_name="Registered Candidate",
                    university_name=cand_record.university_name,
                    degree_major=cand_record.degree_major,
                    gpa=cand_record.gpa,
                    graduation_year=cand_record.graduation_year,
                    skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in cand_record.skills],
                    educations=[e.model_dump() for e in cand_record.educations],
                    projects=[p.model_dump() for p in cand_record.projects],
                    work_experiences=[w.model_dump() for w in cand_record.work_experiences],
                )
        except Exception:
            candidate = None

    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid candidate profile must be provided via resume_data, resume_text, or user_id.",
        )

    agent = ResumeCoverLetterCustomizationAgent.get_instance()
    return agent.refine_material(
        material_type=req.material_type,
        job=job,
        candidate=candidate,
        current_content=req.current_content,
        feedback=req.feedback,
        use_llm=req.use_llm,
    )

@router.post("/interview-prep", response_model=InterviewPrepResponse)
async def generate_interview_prep(
    req: InterviewPrepRequest,
    db: AsyncSession = Depends(get_db),
):
    dataset_loader = DatasetLoaderService.get_instance()
    job = dataset_loader.get_posting_by_id(req.job_id)

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job posting with ID '{req.job_id}' not found.",
        )

    candidate: Optional[CandidateProfile] = None

    if req.resume_data:
        if isinstance(req.resume_data, CandidateProfile):
            candidate = req.resume_data
        elif isinstance(req.resume_data, dict):
            candidate = CandidateProfile.model_validate(req.resume_data)
    elif req.resume_text:
        parsed = await ResumeParserService.parse_resume_text(req.resume_text)
        candidate = CandidateProfile(
            candidate_name=parsed.candidate_name,
            email=parsed.email,
            phone=parsed.phone,
            university_name=parsed.university_name,
            degree_major=parsed.degree_major,
            gpa=parsed.gpa,
            graduation_year=parsed.graduation_year,
            batch=parsed.batch,
            skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in parsed.skills],
            educations=[e.model_dump() for e in parsed.educations],
            projects=[p.model_dump() for p in parsed.projects],
            work_experiences=[w.model_dump() for w in parsed.work_experiences],
            certifications=parsed.certifications,
        )
    elif req.user_id:
        try:
            cand_uuid = uuid.UUID(str(req.user_id))
            cand_service = CandidateService(db)
            cand_record = await cand_service.get_candidate_by_user_id(cand_uuid)
            if cand_record:
                candidate = CandidateProfile(
                    candidate_name="Registered Candidate",
                    university_name=cand_record.university_name,
                    degree_major=cand_record.degree_major,
                    gpa=cand_record.gpa,
                    graduation_year=cand_record.graduation_year,
                    skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in cand_record.skills],
                    educations=[e.model_dump() for e in cand_record.educations],
                    projects=[p.model_dump() for p in cand_record.projects],
                    work_experiences=[w.model_dump() for w in cand_record.work_experiences],
                )
        except Exception:
            candidate = None

    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid candidate profile must be provided via resume_data, resume_text, or user_id.",
        )

    agent = InterviewPreparationAgent.get_instance()
    return agent.generate_prep_plan(
        job=job,
        candidate=candidate,
        questions_per_category=req.questions_per_category,
        skill_gap_summary=req.skill_gap_summary,
        use_llm=req.use_llm,
    )

@router.post("/interview-prep/from-resume", response_model=InterviewPrepResponse)
async def generate_interview_prep_from_resume(
    file: UploadFile = File(..., description="PDF Resume file"),
    job_id: str = Form(..., description="Target Job ID"),
    questions_per_category: int = Form(2, description="Questions per category (1-5)"),
    use_llm: bool = Form(False, description="Optional LLM reasoning flag"),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only valid PDF documents (.pdf) are supported.",
        )

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file is empty.",
        )

    dataset_loader = DatasetLoaderService.get_instance()
    job = dataset_loader.get_posting_by_id(job_id)

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job posting with ID '{job_id}' not found.",
        )

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        raw_text = PdfService.extract_text_from_pdf(tmp_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()

    parsed = await ResumeParserService.parse_resume_text(raw_text)

    candidate = CandidateProfile(
        candidate_name=parsed.candidate_name,
        email=parsed.email,
        phone=parsed.phone,
        university_name=parsed.university_name,
        degree_major=parsed.degree_major,
        gpa=parsed.gpa,
        graduation_year=parsed.graduation_year,
        batch=parsed.batch,
        skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in parsed.skills],
        educations=[e.model_dump() for e in parsed.educations],
        projects=[p.model_dump() for p in parsed.projects],
        work_experiences=[w.model_dump() for w in parsed.work_experiences],
        certifications=parsed.certifications,
    )

    agent = InterviewPreparationAgent.get_instance()
    return agent.generate_prep_plan(
        job=job,
        candidate=candidate,
        questions_per_category=questions_per_category,
        use_llm=use_llm,
    )

@router.post("/interview-prep/mock/start", response_model=MockInterviewStartResponse)
async def start_mock_interview(
    req: MockInterviewStartRequest,
    db: AsyncSession = Depends(get_db),
):
    dataset_loader = DatasetLoaderService.get_instance()
    job = dataset_loader.get_posting_by_id(req.job_id)

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job posting with ID '{req.job_id}' not found.",
        )

    candidate: Optional[CandidateProfile] = None

    if req.resume_data:
        if isinstance(req.resume_data, CandidateProfile):
            candidate = req.resume_data
        elif isinstance(req.resume_data, dict):
            candidate = CandidateProfile.model_validate(req.resume_data)
    elif req.resume_text:
        parsed = await ResumeParserService.parse_resume_text(req.resume_text)
        candidate = CandidateProfile(
            candidate_name=parsed.candidate_name,
            email=parsed.email,
            phone=parsed.phone,
            university_name=parsed.university_name,
            degree_major=parsed.degree_major,
            gpa=parsed.gpa,
            graduation_year=parsed.graduation_year,
            batch=parsed.batch,
            skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in parsed.skills],
            educations=[e.model_dump() for e in parsed.educations],
            projects=[p.model_dump() for p in parsed.projects],
            work_experiences=[w.model_dump() for w in parsed.work_experiences],
            certifications=parsed.certifications,
        )
    elif req.user_id:
        try:
            cand_uuid = uuid.UUID(str(req.user_id))
            cand_service = CandidateService(db)
            cand_record = await cand_service.get_candidate_by_user_id(cand_uuid)
            if cand_record:
                candidate = CandidateProfile(
                    candidate_name="Registered Candidate",
                    university_name=cand_record.university_name,
                    degree_major=cand_record.degree_major,
                    gpa=cand_record.gpa,
                    graduation_year=cand_record.graduation_year,
                    skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in cand_record.skills],
                    educations=[e.model_dump() for e in cand_record.educations],
                    projects=[p.model_dump() for p in cand_record.projects],
                    work_experiences=[w.model_dump() for w in cand_record.work_experiences],
                )
        except Exception:
            candidate = None

    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid candidate profile must be provided via resume_data, resume_text, or user_id.",
        )

    agent = InterviewPreparationAgent.get_instance()
    return agent.start_mock_interview(
        job=job,
        candidate=candidate,
        num_questions=req.num_questions,
        focus_categories=req.focus_categories,
        use_llm=req.use_llm,
    )

@router.post("/interview-prep/mock/evaluate", response_model=MockInterviewAnswerResponse)
async def evaluate_mock_interview_answer(
    req: MockInterviewAnswerRequest,
):
    agent = InterviewPreparationAgent.get_instance()
    try:
        return agent.evaluate_mock_answer(
            session_id=req.session_id,
            answer=req.answer,
            use_llm=req.use_llm,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )

@router.post("/assistant/chat", response_model=CareerAssistantChatResponse)
async def chat_with_career_assistant(
    req: CareerAssistantChatRequest,
    db: AsyncSession = Depends(get_db),
):
    assistant = ConversationalCareerAssistant.get_instance()
    candidate: Optional[CandidateProfile] = None

    if req.resume_data:
        if isinstance(req.resume_data, CandidateProfile):
            candidate = req.resume_data
        elif isinstance(req.resume_data, dict):
            candidate = CandidateProfile.model_validate(req.resume_data)
    elif req.resume_text:
        parsed = await ResumeParserService.parse_resume_text(req.resume_text)
        candidate = CandidateProfile(
            candidate_name=parsed.candidate_name,
            email=parsed.email,
            phone=parsed.phone,
            university_name=parsed.university_name,
            degree_major=parsed.degree_major,
            gpa=parsed.gpa,
            graduation_year=parsed.graduation_year,
            batch=parsed.batch,
            skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in parsed.skills],
            educations=[e.model_dump() for e in parsed.educations],
            projects=[p.model_dump() for p in parsed.projects],
            work_experiences=[w.model_dump() for w in parsed.work_experiences],
            certifications=parsed.certifications,
        )
    elif req.user_id:
        try:
            cand_uuid = uuid.UUID(str(req.user_id))
            cand_service = CandidateService(db)
            cand_record = await cand_service.get_candidate_by_user_id(cand_uuid)
            if cand_record:
                candidate = CandidateProfile(
                    candidate_name="Registered Candidate",
                    university_name=cand_record.university_name,
                    degree_major=cand_record.degree_major,
                    gpa=cand_record.gpa,
                    graduation_year=cand_record.graduation_year,
                    skills=[{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in cand_record.skills],
                    educations=[e.model_dump() for e in cand_record.educations],
                    projects=[p.model_dump() for p in cand_record.projects],
                    work_experiences=[w.model_dump() for w in cand_record.work_experiences],
                )
        except Exception:
            candidate = None
    elif req.session_id and req.session_id in assistant._sessions:
        candidate = assistant._sessions[req.session_id].get("candidate_profile")

    if not candidate:
        candidate = CandidateProfile(
            candidate_name="Aspiring Engineering Candidate",
            university_name="Engineering University",
            degree_major="Computer Science and Engineering",
            graduation_year=2026,
            skills=["Python", "FastAPI", "Docker", "PostgreSQL", "Linux", "Git"],
        )

    return assistant.chat(
        candidate=candidate,
        message=req.message,
        session_id=req.session_id,
        selected_job_id=req.selected_job_id,
        compare_job_ids=req.compare_job_ids,
        use_llm=req.use_llm,
    )

@router.get("/assistant/session/{session_id}", response_model=AssistantSessionHistoryResponse)
async def get_assistant_session_history(
    session_id: str,
):
    assistant = ConversationalCareerAssistant.get_instance()
    res = assistant.get_session_history(session_id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Assistant session '{session_id}' not found.",
        )
    return res

@router.delete("/assistant/session/{session_id}")
async def delete_assistant_session(
    session_id: str,
):
    assistant = ConversationalCareerAssistant.get_instance()
    success = assistant.delete_session(session_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Assistant session '{session_id}' not found.",
        )
    return {"status": "deleted", "session_id": session_id}
