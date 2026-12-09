import {
  ApplicationListQueryParams,
  ApplicationRecord,
  TrackedApplicationCreate,
  TrackedApplicationListResponse,
  TrackedApplicationMaterialsRequest,
  TrackedApplicationStatusUpdate,
  TrackedApplicationUpdate,
  TrackerDashboardResponse,
  TrackerRemindersResponse,
} from "./m4-types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export class M4ApiClientError extends Error {
  constructor(
    public status: number,
    public message: string,
    public data?: unknown
  ) {
    super(message);
    this.name = "M4ApiClientError";
  }
}

export class M4ApiClient {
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
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...this.getAuthHeader(),
      ...((options.headers as Record<string, string>) || {}),
    };

    try {
      const response = await fetch(url, {
        ...options,
        headers,
      });

      if (!response.ok) {
        let errMessage = `HTTP ${response.status}: ${response.statusText}`;
        let errData: unknown = null;
        try {
          errData = await response.json();
          const parsed = errData as { detail?: string; message?: string };
          errMessage = parsed.detail || parsed.message || errMessage;
        } catch (_) {}
        throw new M4ApiClientError(response.status, errMessage, errData);
      }

      return (await response.json()) as T;
    } catch (err: unknown) {
      if (err instanceof M4ApiClientError) throw err;
      const msg =
        err instanceof Error ? err.message : "Backend tracker service unavailable.";
      throw new M4ApiClientError(0, msg);
    }
  }

  async createApplication(
    payload: TrackedApplicationCreate
  ): Promise<ApplicationRecord> {
    return this.request<ApplicationRecord>("/tracker/applications", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async listApplications(
    params: ApplicationListQueryParams = {}
  ): Promise<TrackedApplicationListResponse> {
    const qs = new URLSearchParams();
    if (params.search && params.search.trim()) {
      qs.set("search", params.search.trim());
    }
    if (params.status) {
      qs.set("status", params.status);
    }
    if (params.lifecycle && params.lifecycle !== "all") {
      qs.set("lifecycle", params.lifecycle);
    }
    if (params.deadline_before) {
      qs.set("deadline_before", params.deadline_before);
    }
    if (params.deadline_after) {
      qs.set("deadline_after", params.deadline_after);
    }
    if (params.applied_after) {
      qs.set("applied_after", params.applied_after);
    }
    if (params.applied_before) {
      qs.set("applied_before", params.applied_before);
    }
    if (params.sort_by) {
      qs.set("sort_by", params.sort_by);
    }
    if (params.sort_order) {
      qs.set("sort_order", params.sort_order);
    }

    const queryString = qs.toString();
    const path = queryString
      ? `/tracker/applications?${queryString}`
      : "/tracker/applications";
    return this.request<TrackedApplicationListResponse>(path);
  }

  async getApplication(appId: string): Promise<ApplicationRecord> {
    return this.request<ApplicationRecord>(`/tracker/applications/${appId}`);
  }

  async updateApplication(
    appId: string,
    payload: TrackedApplicationUpdate
  ): Promise<ApplicationRecord> {
    return this.request<ApplicationRecord>(`/tracker/applications/${appId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  async updateApplicationStatus(
    appId: string,
    payload: TrackedApplicationStatusUpdate
  ): Promise<ApplicationRecord> {
    return this.request<ApplicationRecord>(
      `/tracker/applications/${appId}/status`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      }
    );
  }

  async attachApplicationMaterials(
    appId: string,
    payload: TrackedApplicationMaterialsRequest
  ): Promise<ApplicationRecord> {
    return this.request<ApplicationRecord>(
      `/tracker/applications/${appId}/materials`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  }

  async deleteApplication(
    appId: string
  ): Promise<{ status: string; id: string }> {
    return this.request<{ status: string; id: string }>(
      `/tracker/applications/${appId}`,
      {
        method: "DELETE",
      }
    );
  }

  async getTrackerDashboard(): Promise<TrackerDashboardResponse> {
    return this.request<TrackerDashboardResponse>("/tracker/dashboard");
  }

  async getTrackerReminders(
    windowDays: number = 7
  ): Promise<TrackerRemindersResponse> {
    return this.request<TrackerRemindersResponse>(
      `/tracker/reminders?window_days=${windowDays}`
    );
  }
}

export const m4ApiClient = new M4ApiClient();
