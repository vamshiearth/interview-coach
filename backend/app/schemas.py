from datetime import datetime

from pydantic import BaseModel, Field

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

    class Config:
        from_attributes = True


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class QuestionSummary(BaseModel):
    id: int
    topic: str
    difficulty: str
    prompt: str

    class Config:
        from_attributes = True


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

    class Config:
        from_attributes = True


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
