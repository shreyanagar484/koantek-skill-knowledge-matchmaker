import type {
  ConsultantDetail,
  ConsultantListItem,
  DiscoveryResult,
  KnowledgeRequest,
  KnowledgeRequestInput,
  ProfileUpdate,
  Project,
  ProjectInput,
  RequestAction,
  RequestCounts,
  Skill,
} from "./types";

/** Error raised for any non-2xx response, carrying the backend's error envelope. */
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }

  /** Human-friendly message including field-level validation errors. */
  get friendly(): string {
    if (this.code === "validation_error" && Array.isArray(this.details)) {
      return this.details
        .map((d: { field?: string; message?: string }) => (d.field ? `${d.field}: ${d.message}` : d.message))
        .join("; ");
    }
    return this.message;
  }
}

// Local development only: impersonate a user (the Databricks Apps proxy sets this header in production).
export const DEV_USER_KEY = "matchmaker.devUser";

function devHeaders(): Record<string, string> {
  if (!import.meta.env.DEV) return {};
  try {
    const user = window.localStorage.getItem(DEV_USER_KEY);
    return user ? { "X-Forwarded-Email": user } : {};
  } catch {
    return {};
  }
}

type Query = Record<string, string | number | boolean | string[] | undefined | null>;

function buildUrl(path: string, query?: Query): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) value.forEach((v) => params.append(key, v));
    else params.append(key, String(value));
  }
  const qs = params.toString();
  return qs ? `${path}?${qs}` : path;
}

export async function request<T>(method: string, path: string, body?: unknown, query?: Query): Promise<T> {
  let res: Response;
  try {
    res = await fetch(buildUrl(path, query), {
      method,
      credentials: "same-origin",
      headers: { Accept: "application/json", ...(body !== undefined ? { "Content-Type": "application/json" } : {}), ...devHeaders() },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, "network_error", "Cannot reach the server. Check your connection.");
  }
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  let data: unknown = undefined;
  try {
    data = text ? JSON.parse(text) : undefined;
  } catch {
    data = undefined;
  }
  if (!res.ok) {
    const err = (data as { error?: { code?: string; message?: string; details?: unknown } })?.error;
    throw new ApiError(res.status, err?.code ?? "http_error", err?.message ?? `Request failed (${res.status})`, err?.details);
  }
  return data as T;
}

export const api = {
  me: () => request<ConsultantDetail>("GET", "/api/me"),
  updateMe: (body: ProfileUpdate) => request<ConsultantDetail>("PUT", "/api/me", body),
  setMySkill: (skillId: string, proficiency: number, years_experience: number) =>
    request<ConsultantDetail>("PUT", `/api/me/skills/${skillId}`, { proficiency, years_experience }),
  removeMySkill: (skillId: string) => request<void>("DELETE", `/api/me/skills/${skillId}`),

  consultants: (q?: string) => request<ConsultantListItem[]>("GET", "/api/consultants", undefined, { q }),
  consultant: (id: string) => request<ConsultantDetail>("GET", `/api/consultants/${id}`),

  skills: () => request<Skill[]>("GET", "/api/skills"),
  createSkill: (name: string, category: string) => request<Skill>("POST", "/api/skills", { name, category }),

  projects: (query?: { q?: string; status?: string; mine?: boolean }) =>
    request<Project[]>("GET", "/api/projects", undefined, query),
  project: (id: string) => request<Project>("GET", `/api/projects/${id}`),
  createProject: (body: ProjectInput) => request<Project>("POST", "/api/projects", body),
  updateProject: (id: string, body: Partial<ProjectInput>) => request<Project>("PATCH", `/api/projects/${id}`, body),
  deleteProject: (id: string) => request<void>("DELETE", `/api/projects/${id}`),
  addMember: (id: string, consultant_id: string, role: string | null) =>
    request<Project>("POST", `/api/projects/${id}/members`, { consultant_id, role }),
  removeMember: (id: string, consultantId: string) =>
    request<Project>("DELETE", `/api/projects/${id}/members/${consultantId}`),
  setProjectSkills: (id: string, skill_ids: string[]) =>
    request<Project>("PUT", `/api/projects/${id}/skills`, { skill_ids }),

  discover: (query: { skill_ids: string[]; min_proficiency?: number; match_all?: boolean; timezone?: string; region?: string }) =>
    request<DiscoveryResult[]>("GET", "/api/discover", undefined, query),

  requests: (box: "inbox" | "outbox" | "all", status?: string) =>
    request<KnowledgeRequest[]>("GET", "/api/requests", undefined, { box, status }),
  requestCounts: () => request<RequestCounts>("GET", "/api/requests/counts"),
  createRequest: (body: KnowledgeRequestInput) => request<KnowledgeRequest>("POST", "/api/requests", body),
  updateRequest: (id: string, status: RequestAction, response_note?: string) =>
    request<KnowledgeRequest>("PATCH", `/api/requests/${id}`, { status, response_note: response_note || null }),
};
