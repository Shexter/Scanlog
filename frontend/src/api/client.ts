/**
 * Typed ScanLog API client backed by OpenAPI-generated `schema.d.ts` (ADR-0001, ADR-0002).
 *
 * Uses native `fetch` with `credentials: "include"` and automatic Django CSRF
 * cookie/header synchronization (`csrftoken` -> `X-CSRFToken`).
 */

import type { components } from "./schema";

export type UserMe = components["schemas"]["UserMe"];
export type UserRole = components["schemas"]["RoleEnum"];
export type Clip = components["schemas"]["Clip"];
export type PaginatedClipList = components["schemas"]["PaginatedClipList"];
export type ClipStreamUrls = components["schemas"]["ClipStreamUrls"];
export type RedactionBox = components["schemas"]["RedactionBox"];
export type ReviewSummary = components["schemas"]["ReviewSummary"];
export type ReviewSubmission = components["schemas"]["ReviewSubmission"];
export type FeedbackNote = components["schemas"]["FeedbackNote"];
export type ScanType = components["schemas"]["ScanType"];
export type RubricCriterion = components["schemas"]["RubricCriterion"];
export type PaginatedScanTypeList = components["schemas"]["PaginatedScanTypeList"];
export type CredentialingProgressItem = components["schemas"]["CredentialingProgressItem"];
export type AuditEvent = components["schemas"]["AuditEvent"];
export type PaginatedAuditEventList = components["schemas"]["PaginatedAuditEventList"];
export type Cohort = components["schemas"]["Cohort"];

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS", "TRACE"]);

export class ApiError extends Error {
  readonly status: number;
  readonly payload: unknown;

  constructor(status: number, message: string, payload?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.payload = payload;
  }
}

export function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const prefix = `${encodeURIComponent(name)}=`;
  const parts = document.cookie.split(";");
  for (const raw of parts) {
    const trimmed = raw.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return null;
}

export async function ensureCsrfToken(): Promise<string | null> {
  const existing = readCookie("csrftoken");
  if (existing) return existing;
  const res = await fetch(`${API_BASE}/auth/csrf/`, {
    method: "GET",
    credentials: "include",
  });
  if (!res.ok) return null;
  const data = (await res.json()) as components["schemas"]["CsrfTokenResponse"];
  return data.csrfToken ?? readCookie("csrftoken");
}

export async function apiRequest<T = unknown>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);

  if (!SAFE_METHODS.has(method) && !headers.has("X-CSRFToken")) {
    const token = await ensureCsrfToken();
    if (token) {
      headers.set("X-CSRFToken", token);
    }
  }

  if (
    init.body &&
    typeof init.body === "string" &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    method,
    headers,
    credentials: "include",
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("Content-Type") ?? "";
  const isJson = contentType.includes("application/json");
  const payload: unknown = isJson ? await response.json() : await response.text();

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    if (payload && typeof payload === "object" && "detail" in payload) {
      detail = String((payload as { detail: unknown }).detail);
    }
    throw new ApiError(response.status, detail, payload);
  }

  return payload as T;
}

export const api = {
  fetchCsrf(): Promise<components["schemas"]["CsrfTokenResponse"]> {
    return apiRequest("/auth/csrf/");
  },
  async login(username: string, password: string): Promise<UserMe> {
    await ensureCsrfToken();
    const user = await apiRequest<UserMe>("/auth/login/", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    // LEARN: Django rotates the CSRF secret on login(); refresh cookie immediately.
    await apiRequest("/auth/csrf/");
    return user;
  },
  logout(): Promise<void> {
    return apiRequest("/auth/logout/", { method: "POST" });
  },
  fetchMe(): Promise<UserMe> {
    return apiRequest("/auth/me/");
  },
  listClips(params = ""): Promise<PaginatedClipList> {
    const qs = params ? `?${params}` : "";
    return apiRequest(`/clips/${qs}`);
  },
  getClip(id: string): Promise<Clip> {
    return apiRequest(`/clips/${id}/`);
  },
  uploadClip(formData: FormData): Promise<Clip> {
    return apiRequest("/clips/", {
      method: "POST",
      body: formData,
    });
  },
  getClipStream(id: string): Promise<ClipStreamUrls> {
    return apiRequest(`/clips/${id}/stream/`);
  },
  updateRedactions(
    id: string,
    boxes: Array<Pick<RedactionBox, "x" | "y" | "width" | "height"> & { source?: "ocr" | "manual" }>,
  ): Promise<Clip> {
    return apiRequest(`/clips/${id}/redactions/`, {
      method: "PUT",
      body: JSON.stringify({ boxes }),
    });
  },
  confirmRedaction(id: string): Promise<Clip> {
    return apiRequest(`/clips/${id}/confirm-redaction/`, { method: "POST" });
  },
  submitReview(id: string, body: ReviewSubmission): Promise<ReviewSummary> {
    return apiRequest(`/clips/${id}/review/`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
  listFeedbackNotes(id: string): Promise<FeedbackNote[]> {
    return apiRequest(`/clips/${id}/feedback-notes/`);
  },
  createFeedbackNote(
    id: string,
    payload: { timestamp_ms: number; body: string; parent?: string | null },
  ): Promise<FeedbackNote> {
    return apiRequest(`/clips/${id}/feedback-notes/`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  reassignClip(id: string, reviewerId: string): Promise<Clip> {
    return apiRequest(`/clips/${id}/reassign/`, {
      method: "POST",
      body: JSON.stringify({ reviewer_id: reviewerId }),
    });
  },
  listScanTypes(): Promise<PaginatedScanTypeList> {
    return apiRequest("/scan-types/");
  },
  updateScanType(id: string, payload: Record<string, unknown>): Promise<ScanType> {
    return apiRequest(`/scan-types/${id}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  getCredentialingProgress(learnerId?: string): Promise<CredentialingProgressItem[]> {
    const qs = learnerId ? `?learner=${encodeURIComponent(learnerId)}` : "";
    return apiRequest(`/credentialing/progress/${qs}`);
  },
  listUsers(role?: UserRole): Promise<components["schemas"]["PaginatedUserMeList"]> {
    const qs = role ? `?role=${encodeURIComponent(role)}` : "";
    return apiRequest(`/users/${qs}`);
  },
  listCohorts(): Promise<components["schemas"]["PaginatedCohortList"]> {
    return apiRequest("/cohorts/");
  },
  listAuditEvents(params = ""): Promise<PaginatedAuditEventList> {
    const qs = params ? `?${params}` : "";
    return apiRequest(`/audit-events/${qs}`);
  },
  logbookPdfUrl(learnerId?: string): string {
    const qs = learnerId ? `?learner=${encodeURIComponent(learnerId)}` : "";
    return `${API_BASE}/credentialing/logbook.pdf${qs}`;
  },
};
