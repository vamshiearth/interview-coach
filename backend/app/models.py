from datetime import datetime, timezone

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from .database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    attempts = relationship("Attempt", back_populates="user", cascade="all, delete-orphan")
    interviews = relationship("InterviewSession", back_populates="user", cascade="all, delete-orphan")
    resume = relationship("UserResume", back_populates="user", cascade="all, delete-orphan", uselist=False)
    user_questions = relationship("UserQuestion", back_populates="user", cascade="all, delete-orphan")


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    topic = Column(String(60), index=True, nullable=False)
    difficulty = Column(String(10), index=True, nullable=False)  # easy | medium | hard
    prompt = Column(Text, nullable=False)
    # Rubric: [{"point": str, "keywords": [str, ...]}, ...]
    rubric = Column(JSON, nullable=False)
    model_answer = Column(Text, nullable=False)


class Attempt(Base):
    __tablename__ = "attempts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=False)
    answer_text = Column(Text, nullable=False)
    score = Column(Integer, nullable=False)  # 0-100
    hit_points = Column(JSON, nullable=False, default=list)
    missed_points = Column(JSON, nullable=False, default=list)
    feedback = Column(Text, nullable=False)
    scoring_mode = Column(String(10), nullable=False)  # "llm" | "rubric"
    time_taken_seconds = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, index=True, nullable=False)

    user = relationship("User", back_populates="attempts")
    question = relationship("Question")


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    mode = Column(String(10), nullable=False, default="full")  # "full" | "single"
    target_round = Column(Integer, nullable=True)  # set only for mode="single"
    status = Column(String(12), nullable=False, default="in_progress")  # in_progress | completed | abandoned
    current_round = Column(Integer, nullable=False, default=1)
    overall_score = Column(Integer, nullable=True)
    # {"1": [{"kind": "bank"|"personal", "id": int}, ...], ...} — the rounds
    # in play for this session. "bank" ids reference Question, "personal" ids
    # reference UserQuestion.
    question_plan = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="interviews")
    responses = relationship(
        "InterviewResponse",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="InterviewResponse.id",
    )


class InterviewResponse(Base):
    __tablename__ = "interview_responses"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("interview_sessions.id"), index=True, nullable=False)
    round_number = Column(Integer, nullable=False)
    # Exactly one of question_id (bank Question) / user_question_id
    # (personalized UserQuestion) is set on each response.
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=True)
    user_question_id = Column(Integer, ForeignKey("user_questions.id"), nullable=True)
    answer_text = Column(Text, nullable=False)
    score = Column(Integer, nullable=False)
    hit_points = Column(JSON, nullable=False, default=list)
    missed_points = Column(JSON, nullable=False, default=list)
    feedback = Column(Text, nullable=False)
    scoring_mode = Column(String(10), nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    session = relationship("InterviewSession", back_populates="responses")
    question = relationship("Question")
    user_question = relationship("UserQuestion")


class UserResume(Base):
    __tablename__ = "user_resumes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True, nullable=False)
    filename = Column(String(255), nullable=False)
    uploaded_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    # The extracted text is private: it is stored for snapshot/debugging use
    # and is never returned by any endpoint.
    extracted_text = Column(Text, nullable=False)
    # {"skills": [{"skill": str, "topic": str | None}, ...],
    #  "experience_years": float | None, "roles": [...], "projects": [...],
    #  "employers": [...]}
    snapshot = Column(JSON, nullable=False)

    user = relationship("User", back_populates="resume")


class UserQuestion(Base):
    """A personalized interview question generated from a user's resume."""

    __tablename__ = "user_questions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    kind = Column(String(10), nullable=False)  # "skill" | "project"
    topic = Column(String(60), nullable=False)
    difficulty = Column(String(10), nullable=False)
    prompt = Column(Text, nullable=False)
    # Same rubric shape as Question: [{"point": str, "keywords": [str, ...]}]
    rubric = Column(JSON, nullable=False)
    model_answer = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user = relationship("User", back_populates="user_questions")
