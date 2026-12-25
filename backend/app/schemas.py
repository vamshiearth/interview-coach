from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

# Email is kept as a plain `str` (with a light format check in the auth
# router) to avoid pulling in the email-validator dependency.


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=120)


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    name: str

    model_config = ConfigDict(from_attributes=True)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class QuestionSummary(BaseModel):
    id: int
    topic: str
    difficulty: str
    prompt: str

    model_config = ConfigDict(from_attributes=True)


class TopicOut(BaseModel):
    topic: str
    question_count: int
    attempts: int
    average_score: float | None


class AttemptCreate(BaseModel):
    question_id: int
    answer_text: str = Field(min_length=1)
    time_taken_seconds: int | None = None


class AttemptResult(BaseModel):
    id: int
    question_id: int
    score: int
    hit_points: list[str]
    missed_points: list[str]
    feedback: str
    model_answer: str
    scoring_mode: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AttemptListItem(BaseModel):
    id: int
    question_id: int
    question_prompt: str
    topic: str
    difficulty: str
    score: int
    scoring_mode: str
    created_at: datetime


class AttemptDetail(AttemptResult):
    answer_text: str
    question_prompt: str
    topic: str
    difficulty: str
    time_taken_seconds: int | None


class TopicProgress(BaseModel):
    topic: str
    attempts: int
    average_score: float | None
    best_score: int | None


class ProgressOut(BaseModel):
    topics: list[TopicProgress]
    weakest_topics: list[str]
    total_attempts: int
    overall_average: float | None


# --- Mock interviews -------------------------------------------------------


class InterviewStartRequest(BaseModel):
    mode: str = "full"
    target_round: int | None = None


class InterviewQuestionOut(BaseModel):
    id: int
    topic: str
    difficulty: str
    prompt: str
    personalized: bool = False  # True when generated from the user's resume
    round_number: int
    question_index: int  # 1-based within the round
    question_count: int  # questions in this round


class RoundInfo(BaseModel):
    round_number: int
    name: str
    question_count: int
    answered: int
    score: int | None  # set once the round is finished


class InterviewStateOut(BaseModel):
    id: int
    mode: str
    target_round: int | None
    status: str
    current_round: int
    overall_score: int | None
    rounds: list[RoundInfo]
    next_question: InterviewQuestionOut | None
    created_at: datetime
    completed_at: datetime | None


class InterviewAnswerRequest(BaseModel):
    question_id: int
    answer_text: str = Field(min_length=1)


class StrongestAnswer(BaseModel):
    question_prompt: str
    score: int


class RoundSummaryOut(BaseModel):
    round_number: int
    round_name: str
    questions_answered: int
    score: int
    strongest_answer: StrongestAnswer | None
    weakest_point: str | None
    mistakes: list[str]
    improvements: list[str]
    verdict: str


class FinalReportOut(BaseModel):
    session_id: int
    mode: str
    overall_score: int
    verdict: str
    rounds: list[RoundSummaryOut]


class InterviewAnswerOut(BaseModel):
    response_id: int
    question_id: int
    score: int
    hit_points: list[str]
    missed_points: list[str]
    feedback: str
    model_answer: str
    scoring_mode: str
    round_complete: bool
    interview_complete: bool
    round_summary: RoundSummaryOut | None
    next_question: InterviewQuestionOut | None
    final_report: FinalReportOut | None


class InterviewListItem(BaseModel):
    id: int
    mode: str
    target_round: int | None
    status: str
    overall_score: int | None
    round_scores: dict[str, int]
    created_at: datetime
    completed_at: datetime | None


# --- Profile ---------------------------------------------------------------


class ProfileUser(BaseModel):
    id: int
    email: str
    name: str
    created_at: datetime
    is_demo: bool


class ProfileRound(BaseModel):
    round_number: int
    name: str
    runs: int
    average_score: float | None
    best_score: int | None
    last_score: int | None
    label: str


class ProfilePractice(BaseModel):
    total_attempts: int
    overall_average: float | None
    strongest_topic: str | None
    weakest_topic: str | None


class ProfileSummaryOut(BaseModel):
    user: ProfileUser
    rounds: list[ProfileRound]
    readiness_score: float | None
    readiness_complete: bool
    rounds_attempted: int
    practice: ProfilePractice
    recent_interviews: list[InterviewListItem]
    has_resume: bool
    personalized_question_count: int


# --- Resume ----------------------------------------------------------------


class SkillHit(BaseModel):
    skill: str
    topic: str | None


class ResumeSnapshot(BaseModel):
    skills: list[SkillHit]
    experience_years: float | None
    roles: list[str]
    projects: list[str]
    employers: list[str]


class ResumeStatusOut(BaseModel):
    has_resume: bool
    filename: str | None
    uploaded_at: datetime | None
    snapshot: ResumeSnapshot | None
    personalized_question_count: int
