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

export interface InterviewQuestion extends Question {
  round_number: number;
  question_index: number;
  question_count: number;
  personalized: boolean;
}

export interface RoundInfo {
  round_number: number;
  name: string;
  question_count: number;
  answered: number;
  score: number | null;
}

export interface InterviewState {
  id: number;
  mode: "full" | "single";
  target_round: number | null;
  status: string;
  current_round: number;
  overall_score: number | null;
  rounds: RoundInfo[];
  next_question: InterviewQuestion | null;
  created_at: string;
  completed_at: string | null;
}

export interface StrongestAnswer {
  question_prompt: string;
  score: number;
}

export interface RoundSummary {
  round_number: number;
  round_name: string;
  questions_answered: number;
  score: number;
  strongest_answer: StrongestAnswer | null;
  weakest_point: string | null;
  mistakes: string[];
  improvements: string[];
  verdict: string;
}

export interface FinalReport {
  session_id: number;
  mode: string;
  overall_score: number;
  verdict: string;
  rounds: RoundSummary[];
}

export interface InterviewAnswerResult {
  response_id: number;
  question_id: number;
  score: number;
  hit_points: string[];
  missed_points: string[];
  feedback: string;
  model_answer: string;
  scoring_mode: ScoringMode;
  round_complete: boolean;
  interview_complete: boolean;
  round_summary: RoundSummary | null;
  next_question: InterviewQuestion | null;
  final_report: FinalReport | null;
}

export interface InterviewListItem {
  id: number;
  mode: string;
  target_round: number | null;
  status: string;
  overall_score: number | null;
  round_scores: Record<string, number>;
  created_at: string;
  completed_at: string | null;
}

export interface ProfileRound {
  round_number: number;
  name: string;
  runs: number;
  average_score: number | null;
  best_score: number | null;
  last_score: number | null;
  label: string;
}

export interface SkillHit {
  skill: string;
  topic: string | null;
}

export interface ResumeSnapshot {
  skills: SkillHit[];
  experience_years: number | null;
  roles: string[];
  projects: string[];
  employers: string[];
}

export interface ResumeStatus {
  has_resume: boolean;
  filename: string | null;
  uploaded_at: string | null;
  snapshot: ResumeSnapshot | null;
  personalized_question_count: number;
}

export interface ProfileSummary {
  user: User & { created_at: string; is_demo: boolean };
  has_resume: boolean;
  personalized_question_count: number;
  rounds: ProfileRound[];
  readiness_score: number | null;
  readiness_complete: boolean;
  rounds_attempted: number;
  practice: {
    total_attempts: number;
    overall_average: number | null;
    strongest_topic: string | null;
    weakest_topic: string | null;
  };
  recent_interviews: InterviewListItem[];
}
