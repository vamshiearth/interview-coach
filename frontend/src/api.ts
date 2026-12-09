import type {
  AttemptDetail,
  AttemptListItem,
  AttemptResult,
  AuthResponse,
  InterviewAnswerResult,
  InterviewListItem,
  InterviewState,
  ProfileSummary,
  Progress,
  Question,
  ResumeStatus,
  TopicSummary,
  User,
} from "./types";

const TOKEN_KEY = "ic_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(path, { ...options, headers });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = (await res.json()) as { detail?: unknown };
      if (typeof data.detail === "string" && data.detail) {
        message = data.detail;
      } else if (Array.isArray(data.detail) && data.detail.length > 0) {
        const first = data.detail[0] as { msg?: string };
        if (first?.msg) message = first.msg;
      }
    } catch {
      // keep the generic message
    }
    throw new ApiError(res.status, message);
  }

  return (await res.json()) as T;
}

export function register(email: string, password: string, name: string): Promise<AuthResponse> {
  return request<AuthResponse>("/api/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password, name }),
  });
}

export function login(email: string, password: string): Promise<AuthResponse> {
  return request<AuthResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function getMe(): Promise<User> {
  return request<User>("/api/auth/me");
}

export function getTopics(): Promise<TopicSummary[]> {
  return request<TopicSummary[]>("/api/topics");
}

export function getQuestions(topic?: string, difficulty?: string): Promise<Question[]> {
  const params = new URLSearchParams();
  if (topic) params.set("topic", topic);
  if (difficulty) params.set("difficulty", difficulty);
  const qs = params.toString();
  return request<Question[]>(`/api/questions${qs ? `?${qs}` : ""}`);
}

export function getQuestion(id: number): Promise<Question> {
  return request<Question>(`/api/questions/${id}`);
}

export function submitAttempt(
  questionId: number,
  answerText: string,
  timeTakenSeconds: number,
): Promise<AttemptResult> {
  return request<AttemptResult>("/api/attempts", {
    method: "POST",
    body: JSON.stringify({
      question_id: questionId,
      answer_text: answerText,
      time_taken_seconds: timeTakenSeconds,
    }),
  });
}

export function getAttempts(): Promise<AttemptListItem[]> {
  return request<AttemptListItem[]>("/api/attempts");
}

export function getAttempt(id: number): Promise<AttemptDetail> {
  return request<AttemptDetail>(`/api/attempts/${id}`);
}

export function getProgress(): Promise<Progress> {
  return request<Progress>("/api/progress");
}

export function startInterview(
  mode: "full" | "single",
  targetRound?: number,
): Promise<InterviewState> {
  return request<InterviewState>("/api/interviews", {
    method: "POST",
    body: JSON.stringify({ mode, target_round: targetRound ?? null }),
  });
}

export function getInterview(id: number): Promise<InterviewState> {
  return request<InterviewState>(`/api/interviews/${id}`);
}

export function answerInterview(
  id: number,
  questionId: number,
  answerText: string,
): Promise<InterviewAnswerResult> {
  return request<InterviewAnswerResult>(`/api/interviews/${id}/answer`, {
    method: "POST",
    body: JSON.stringify({ question_id: questionId, answer_text: answerText }),
  });
}

export function abandonInterview(id: number): Promise<InterviewState> {
  return request<InterviewState>(`/api/interviews/${id}/abandon`, {
    method: "POST",
  });
}

export function listInterviews(): Promise<InterviewListItem[]> {
  return request<InterviewListItem[]>("/api/interviews");
}

export function getProfileSummary(): Promise<ProfileSummary> {
  return request<ProfileSummary>("/api/profile/summary");
}

async function parseErrorMessage(res: Response): Promise<string> {
  let message = `Request failed (${res.status})`;
  try {
    const data = (await res.json()) as { detail?: unknown };
    if (typeof data.detail === "string" && data.detail) {
      message = data.detail;
    } else if (Array.isArray(data.detail) && data.detail.length > 0) {
      const first = data.detail[0] as { msg?: string };
      if (first?.msg) message = first.msg;
    }
  } catch {
    // keep the generic message
  }
  return message;
}

async function formDataRequest<T>(
  path: string,
  method: string,
  formData: FormData,
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  // NOTE: do NOT set Content-Type here — the browser must set the
  // multipart/form-data boundary itself for FormData uploads.
  const res = await fetch(path, { method, headers, body: formData });

  if (!res.ok) {
    throw new ApiError(res.status, await parseErrorMessage(res));
  }

  return (await res.json()) as T;
}

export function getResumeStatus(): Promise<ResumeStatus> {
  return request<ResumeStatus>("/api/profile/resume");
}

export function uploadResume(file: File): Promise<ResumeStatus> {
  const formData = new FormData();
  formData.append("file", file);
  return formDataRequest<ResumeStatus>("/api/profile/resume", "POST", formData);
}

export function deleteResume(): Promise<ResumeStatus> {
  return request<ResumeStatus>("/api/profile/resume", {
    method: "DELETE",
  });
}
