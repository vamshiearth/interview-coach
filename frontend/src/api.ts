import type {
  AttemptDetail,
  AttemptListItem,
  AttemptResult,
  AuthResponse,
  Progress,
  Question,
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
