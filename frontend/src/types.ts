export interface User {
  id: number;
  email: string;
  name: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface TopicSummary {
  topic: string;
  question_count: number;
  attempts: number;
  average_score: number | null;
}

export type Difficulty = "easy" | "medium" | "hard";

export interface Question {
  id: number;
  topic: string;
  difficulty: Difficulty;
  prompt: string;
}

export type ScoringMode = "llm" | "rubric";

export interface AttemptResult {
  id: number;
  question_id: number;
  score: number;
  hit_points: string[];
  missed_points: string[];
  feedback: string;
  model_answer: string;
  scoring_mode: ScoringMode;
  created_at: string;
}

export interface AttemptListItem {
  id: number;
  question_id: number;
  question_prompt: string;
  topic: string;
  difficulty: Difficulty;
  score: number;
  scoring_mode: ScoringMode;
  created_at: string;
}

export interface AttemptDetail extends AttemptResult {
  answer_text: string;
  question_prompt?: string;
  topic?: string;
  difficulty?: Difficulty;
}

export interface ProgressTopic {
  topic: string;
  attempts: number;
  average_score: number | null;
  best_score: number | null;
}

export interface Progress {
  topics: ProgressTopic[];
  weakest_topics: string[];
  total_attempts: number;
  overall_average: number | null;
}
