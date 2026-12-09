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
