import type { components } from "../types/api";
import { validatePublicResponse } from "./response-validation";

export type Schema = components["schemas"];
const MAX_RESPONSE_BYTES = 1_048_576;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const messages: Record<string, string> = {
  invalid_credentials: "The email or password is incorrect.",
  email_already_registered:
    "An account with this email already exists. Try signing in.",
  unauthorized: "Your session has ended. Please sign in again.",
  forbidden: "This action is not available to your account.",
  session_not_found: "This learning session is unavailable.",
  not_found: "The requested resource is unavailable.",
  profile_not_found: "Your learning profile is unavailable.",
  subject_not_found: "This subject is unavailable.",
  topic_not_found: "This topic is unavailable.",
  assessment_not_found: "This assessment is unavailable.",
  stale_version:
    "This session changed. Reload it before sending a new submission.",
  stale_learning_context:
    "Your learning context changed. Reload it before trying again.",
  submission_conflict:
    "This submission was already used for different content. Reload the session.",
  session_closed: "This session is closed. Start a new session to continue.",
  assignment_active: "Complete the current exercise before assigning another.",
  assignment_changed: "The active exercise changed. Reload the session.",
  assignment_mismatch:
    "This answer does not match the active exercise. Reload the session.",
  exercise_topic_mismatch: "Choose an exercise from this session’s topic.",
  request_too_large: "This request is too large. Shorten it and try again.",
  invalid_request: "Check your information and try again.",
  rate_limited: "Too many requests. Please wait before trying again.",
  ai_invalid_response:
    "The teaching response could not be verified. Your turn was not saved.",
  ai_unavailable:
    "Teaching is temporarily unavailable. Your turn was not saved.",
  ai_not_configured: "Teaching is not available in this environment yet.",
  ai_busy: "Teaching is busy. Please try again shortly.",
  ai_timeout:
    "Teaching took too long. Your turn was not saved. You can try again.",
  database_unavailable: "Your learning records are temporarily unavailable.",
  internal_error: "Something went wrong. Please try again shortly.",
  invalid_response:
    "The server returned an unexpected response. Please try again.",
  network_error: "We could not reach MentorOS. Check your connection.",
  request_timeout:
    "The request timed out. Its outcome is uncertain; retry the same submission.",
};

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    public readonly requestId: string | null = null,
    public readonly retryAfter: number | null = null,
    public readonly outcomeUnknown = false,
  ) {
    super(messages[code] ?? messages.internal_error);
    this.name = "ApiError";
  }
}

function safeCode(code: unknown, status: number): string {
  if (typeof code === "string" && Object.hasOwn(messages, code)) return code;
  return (
    (
      {
        401: "unauthorized",
        403: "forbidden",
        404: "not_found",
        409: "stale_version",
        413: "request_too_large",
        422: "invalid_request",
        429: "rate_limited",
        502: "ai_invalid_response",
        503: "ai_unavailable",
        504: "ai_timeout",
      } as Record<number, string>
    )[status] ?? "internal_error"
  );
}

/** Java public API only. The opaque student token lives exclusively in this instance. */
export class ApiClient {
  #token: string | null = null;
  #authGeneration = 0;
  readonly #baseUrl: string;
  readonly #fetch: typeof fetch;
  readonly #deadlineMs: number;
  onUnauthorized?: () => void;

  constructor(
    baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000",
    fetcher: typeof fetch = fetch,
    deadlineMs = 20_000,
  ) {
    const origin = new URL(baseUrl);
    if (
      !["http:", "https:"].includes(origin.protocol) ||
      origin.username ||
      origin.password ||
      origin.search ||
      origin.hash ||
      (origin.pathname !== "/" && origin.pathname !== "")
    ) {
      throw new Error(
        "Configure a public Java API origin without credentials or a path.",
      );
    }
    if (
      !Number.isFinite(deadlineMs) ||
      deadlineMs <= 0 ||
      deadlineMs > 60_000
    ) {
      throw new Error(
        "The frontend request deadline must be between 1 and 60,000 milliseconds.",
      );
    }
    this.#baseUrl = origin.origin;
    // Call as a function: native browser fetch rejects an ApiClient receiver.
    this.#fetch = (...args) => fetcher(...args);
    this.#deadlineMs = deadlineMs;
  }

  get isAuthenticated(): boolean {
    return this.#token !== null;
  }
  setUnauthorizedHandler(handler: () => void): void {
    this.onUnauthorized = handler;
  }
  setToken(token: string | null): void {
    if (token !== null && !/^[A-Za-z0-9_-]{43}$/.test(token)) {
      throw new ApiError(502, "invalid_response");
    }
    this.#token = token;
    if (token === null) this.#authGeneration++;
  }

  private async request<T>(
    path: string,
    method: "GET" | "POST" | "PATCH" = "GET",
    body?: unknown,
    protectedRequest = true,
  ): Promise<T> {
    if (protectedRequest && !this.#token)
      throw new ApiError(401, "unauthorized");
    const requestToken = this.#token;
    const requestGeneration = this.#authGeneration;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.#deadlineMs);
    const headers: Record<string, string> = { Accept: "application/json" };
    if (protectedRequest && this.#token)
      headers.Authorization = `Bearer ${this.#token}`;
    if (body !== undefined) headers["Content-Type"] = "application/json";
    let requestId: string | null = null;
    try {
      const response = await this.#fetch(this.#baseUrl + path, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: controller.signal,
        credentials: "omit",
        cache: "no-store",
        redirect: "error",
      });
      const trace = response.headers.get("X-Request-ID");
      requestId = trace && UUID.test(trace) ? trace : null;
      if (
        response.status === 401 &&
        protectedRequest &&
        requestToken === this.#token &&
        requestGeneration === this.#authGeneration
      ) {
        this.setToken(null);
        this.onUnauthorized?.();
      }
      if (response.status === 204 && response.ok) {
        if (!validatePublicResponse(path, method, 204, undefined))
          throw new ApiError(
            502,
            "invalid_response",
            requestId,
            null,
            method !== "GET",
          );
        return undefined as T;
      }
      const contentType = response.headers.get("Content-Type") ?? "";
      if (!contentType.toLowerCase().startsWith("application/json")) {
        throw new ApiError(
          response.ok ? 502 : response.status,
          response.ok ? "invalid_response" : safeCode(null, response.status),
          requestId,
          null,
          response.ok && method !== "GET",
        );
      }
      const advertisedLength = Number(response.headers.get("Content-Length"));
      if (
        Number.isFinite(advertisedLength) &&
        advertisedLength > MAX_RESPONSE_BYTES
      ) {
        await response.body?.cancel();
        throw new ApiError(
          502,
          "invalid_response",
          requestId,
          null,
          method !== "GET",
        );
      }
      let raw = "";
      if (response.body) {
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let size = 0;
        try {
          for (;;) {
            const chunk = await reader.read();
            if (chunk.done) break;
            size += chunk.value.byteLength;
            if (size > MAX_RESPONSE_BYTES) {
              await reader.cancel();
              throw new ApiError(
                502,
                "invalid_response",
                requestId,
                null,
                method !== "GET",
              );
            }
            raw += decoder.decode(chunk.value, { stream: true });
          }
          raw += decoder.decode();
        } finally {
          reader.releaseLock();
        }
      }
      let data: unknown;
      try {
        data = JSON.parse(raw);
      } catch {
        throw new ApiError(
          502,
          "invalid_response",
          requestId,
          null,
          method !== "GET",
        );
      }
      if (!response.ok) {
        const envelope = data as {
          error?: { code?: unknown; requestId?: unknown };
        } | null;
        const detail =
          envelope && typeof envelope === "object" ? envelope.error : undefined;
        const trace = detail?.requestId;
        if (!requestId && typeof trace === "string" && UUID.test(trace))
          requestId = trace;
        const retry = response.headers.get("Retry-After");
        const seconds = retry && /^\d{1,6}$/.test(retry) ? Number(retry) : null;
        throw new ApiError(
          response.status,
          safeCode(detail?.code, response.status),
          requestId,
          seconds,
        );
      }
      if (
        protectedRequest &&
        path !== "/api/v1/auth/logout" &&
        (requestToken !== this.#token ||
          requestGeneration !== this.#authGeneration)
      ) {
        throw new ApiError(401, "unauthorized");
      }
      if (!validatePublicResponse(path, method, response.status, data)) {
        throw new ApiError(
          502,
          "invalid_response",
          requestId,
          null,
          method !== "GET",
        );
      }
      return data as T;
    } catch (error) {
      if (error instanceof ApiError) throw error;
      throw new ApiError(
        0,
        controller.signal.aborted ? "request_timeout" : "network_error",
        requestId,
        null,
        method !== "GET",
      );
    } finally {
      clearTimeout(timer);
    }
  }

  async login(
    credentials: Schema["CredentialsRequest"],
  ): Promise<Schema["AuthResult"]> {
    const generation = ++this.#authGeneration;
    const result = await this.request<Schema["AuthResult"]>(
      "/api/v1/auth/login",
      "POST",
      credentials,
      false,
    );
    if (generation !== this.#authGeneration)
      throw new ApiError(401, "unauthorized");
    this.setToken(result?.accessToken);
    return result;
  }
  async register(
    credentials: Schema["CredentialsRequest"],
  ): Promise<Schema["AuthResult"]> {
    const generation = ++this.#authGeneration;
    const result = await this.request<Schema["AuthResult"]>(
      "/api/v1/auth/register",
      "POST",
      credentials,
      false,
    );
    if (generation !== this.#authGeneration)
      throw new ApiError(401, "unauthorized");
    this.setToken(result?.accessToken);
    return result;
  }
  async logout(): Promise<void> {
    const request = this.request<void>("/api/v1/auth/logout", "POST");
    this.setToken(null);
    await request;
  }
  me = () => this.request<Schema["UserView"]>("/api/v1/auth/me");
  profile = () => this.request<Schema["ProfileView"]>("/api/v1/students/me");
  updateProfile = (patch: Schema["ProfilePatch"]) =>
    this.request<Schema["ProfileView"]>("/api/v1/students/me", "PATCH", patch);
  subjects = () => this.request<Schema["SubjectView"][]>("/api/v1/subjects");
  topics = (subjectId: string) =>
    this.request<Schema["TopicView"][]>(
      `/api/v1/subjects/${encodeURIComponent(subjectId)}/topics`,
    );
  assessments = (topicId?: string) =>
    this.request<Schema["AssessmentView"][]>(
      `/api/v1/assessments${topicId ? `?topicId=${encodeURIComponent(topicId)}` : ""}`,
    );
  assessment = (id: string) =>
    this.request<Schema["AssessmentView"]>(
      `/api/v1/assessments/${encodeURIComponent(id)}`,
    );
  createSession = (body: Schema["CreateSession"]) =>
    this.request<Schema["SessionView"]>(
      "/api/v1/teaching/sessions",
      "POST",
      body,
    );
  session = (id: string) =>
    this.request<Schema["SessionView"]>(
      `/api/v1/teaching/sessions/${encodeURIComponent(id)}`,
    );
  sessions = (after = 0, limit = 20) =>
    this.request<Schema["PageSessionView"]>(
      `/api/v1/teaching/sessions?after=${after}&limit=${limit}`,
    );
  messages = (id: string, after = 0, limit = 20) =>
    this.request<Schema["PageMessageView"]>(
      `/api/v1/teaching/sessions/${encodeURIComponent(id)}/messages?after=${after}&limit=${limit}`,
    );
  sendMessage = (id: string, body: Schema["SendMessage"]) =>
    this.request<Schema["TurnResult"]>(
      `/api/v1/teaching/sessions/${encodeURIComponent(id)}/messages`,
      "POST",
      body,
    );
  assign = (id: string, body: Schema["Assign"]) =>
    this.request<Schema["SessionView"]>(
      `/api/v1/teaching/sessions/${encodeURIComponent(id)}/assignments`,
      "POST",
      body,
    );
  answer = (exerciseId: string, body: Schema["Answer"]) =>
    this.request<Schema["TurnResult"]>(
      `/api/v1/assessments/${encodeURIComponent(exerciseId)}/attempts`,
      "POST",
      body,
    );
  close = (id: string, body: Schema["Close"]) =>
    this.request<Schema["SessionView"]>(
      `/api/v1/teaching/sessions/${encodeURIComponent(id)}/close`,
      "POST",
      body,
    );
  progress = () => this.request<Schema["ProgressView"]>("/api/v1/progress/me");
  dashboard = () =>
    this.request<Schema["DashboardView"]>("/api/v1/dashboard/me");
}
