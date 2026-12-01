import {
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
  ParsedCandidateProfile,
  RefineApplicationMaterialRequest,
  RefineApplicationMaterialResponse,
  SkillGapAnalysisRequest,
  SkillGapAnalysisResponse,
} from "./m3-types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export class M3ApiClientError extends Error {
  constructor(
    public status: number,
    public message: string,
    public data?: any
  ) {
    super(message);
    this.name = "M3ApiClientError";
  }
}

export class M3ApiClient {
  private getAuthHeader(): Record<string, string> {
    if (typeof window === "undefined") return {};
    const token = localStorage.getItem("auth_token");
    return token ? { Authorization: `Bearer ${token}` } : {};
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const url = `${API_BASE_URL}${endpoint}`;
    const headers = {
      "Content-Type": "application/json",
      ...this.getAuthHeader(),
      ...(options.headers as Record<string, string>),
    };

    try {
      const response = await fetch(url, {
        ...options,
        headers,
      });

      if (!response.ok) {
        let errMessage = `HTTP ${response.status}: ${response.statusText}`;
        let errData = null;
        try {
          errData = await response.json();
          errMessage = errData.detail || errData.message || errMessage;
        } catch (_) {}
        throw new M3ApiClientError(response.status, errMessage, errData);
      }

      return (await response.json()) as T;
    } catch (err: any) {
      if (err instanceof M3ApiClientError) throw err;
      throw new M3ApiClientError(0, err.message || "Network request failed");
    }
  }

  private async requestFormData<T>(
    endpoint: string,
    formData: FormData
  ): Promise<T> {
    const url = `${API_BASE_URL}${endpoint}`;
    const headers = {
      ...this.getAuthHeader(),
    };

    try {
      const response = await fetch(url, {
        method: "POST",
        headers,
        body: formData,
      });

      if (!response.ok) {
        let errMessage = `HTTP ${response.status}: ${response.statusText}`;
        let errData = null;
        try {
          errData = await response.json();
          errMessage = errData.detail || errData.message || errMessage;
        } catch (_) {}
        throw new M3ApiClientError(response.status, errMessage, errData);
      }

      return (await response.json()) as T;
    } catch (err: any) {
      if (err instanceof M3ApiClientError) throw err;
      throw new M3ApiClientError(0, err.message || "Upload request failed");
    }
  }

  async analyzeSkillGap(
    req: SkillGapAnalysisRequest
  ): Promise<SkillGapAnalysisResponse> {
    return this.request<SkillGapAnalysisResponse>("/agents/skill-gap", {
      method: "POST",
      body: JSON.stringify(req),
    });
  }

  async analyzeSkillGapFromResume(
    file: File,
    jobId: string,
    useLlm: boolean = false
  ): Promise<SkillGapAnalysisResponse> {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("job_id", jobId);
    formData.append("use_llm", String(useLlm));
    return this.requestFormData<SkillGapAnalysisResponse>(
      "/agents/skill-gap/from-resume",
      formData
    );
  }

  async parseResume(file: File): Promise<ParsedCandidateProfile> {
    const formData = new FormData();
    formData.append("file", file);
    return this.requestFormData<ParsedCandidateProfile>(
      "/agents/parse-resume",
      formData
    );
  }

  async customizeApplication(
    req: ApplicationCustomizationRequest
  ): Promise<ApplicationCustomizationResponse> {
    return this.request<ApplicationCustomizationResponse>(
      "/agents/customize-application",
      {
        method: "POST",
        body: JSON.stringify(req),
      }
    );
  }

  async customizeApplicationFromResume(
    file: File,
    jobId: string,
    tone: string = "professional",
    customInstructions?: string,
    useLlm: boolean = false
  ): Promise<ApplicationCustomizationResponse> {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("job_id", jobId);
    formData.append("tone", tone);
    if (customInstructions) {
      formData.append("custom_instructions", customInstructions);
    }
    formData.append("use_llm", String(useLlm));
    return this.requestFormData<ApplicationCustomizationResponse>(
      "/agents/customize-application/from-resume",
      formData
    );
  }

  async refineApplicationMaterial(
    req: RefineApplicationMaterialRequest
  ): Promise<RefineApplicationMaterialResponse> {
    return this.request<RefineApplicationMaterialResponse>(
      "/agents/customize-application/refine",
      {
        method: "POST",
        body: JSON.stringify(req),
      }
    );
  }

  async generateInterviewPrep(
    req: InterviewPrepRequest
  ): Promise<InterviewPrepResponse> {
    return this.request<InterviewPrepResponse>("/agents/interview-prep", {
      method: "POST",
      body: JSON.stringify(req),
    });
  }

  async generateInterviewPrepFromResume(
    file: File,
    jobId: string,
    questionsPerCategory: number = 2,
    useLlm: boolean = false
  ): Promise<InterviewPrepResponse> {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("job_id", jobId);
    formData.append("questions_per_category", String(questionsPerCategory));
    formData.append("use_llm", String(useLlm));
    return this.requestFormData<InterviewPrepResponse>(
      "/agents/interview-prep/from-resume",
      formData
    );
  }

  async startMockInterview(
    req: MockInterviewStartRequest
  ): Promise<MockInterviewStartResponse> {
    return this.request<MockInterviewStartResponse>(
      "/agents/interview-prep/mock/start",
      {
        method: "POST",
        body: JSON.stringify(req),
      }
    );
  }

  async evaluateMockInterviewAnswer(
    req: MockInterviewAnswerRequest
  ): Promise<MockInterviewAnswerResponse> {
    return this.request<MockInterviewAnswerResponse>(
      "/agents/interview-prep/mock/evaluate",
      {
        method: "POST",
        body: JSON.stringify(req),
      }
    );
  }

  async chatWithCareerAssistant(
    req: CareerAssistantChatRequest
  ): Promise<CareerAssistantChatResponse> {
    return this.request<CareerAssistantChatResponse>("/agents/assistant/chat", {
      method: "POST",
      body: JSON.stringify(req),
    });
  }

  async getAssistantSessionHistory(
    sessionId: string
  ): Promise<AssistantSessionHistoryResponse> {
    return this.request<AssistantSessionHistoryResponse>(
      `/agents/assistant/session/${sessionId}`
    );
  }

  async deleteAssistantSession(
    sessionId: string
  ): Promise<{ status: string; message: string }> {
    return this.request<{ status: string; message: string }>(
      `/agents/assistant/session/${sessionId}`,
      {
        method: "DELETE",
      }
    );
  }
}

export const m3ApiClient = new M3ApiClient();
