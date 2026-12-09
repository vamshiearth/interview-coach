"""Seed data: loads the question bank and the demo account on first run.

Runs at application startup; every step is idempotent — existing questions
(matched by topic + prompt) and the demo user are left untouched.
"""

import json
from pathlib import Path

from sqlalchemy.orm import Session

from .config import settings
from .models import Question, User
from .security import hash_password

_SEED_FILE = Path(__file__).parent / "seed_data" / "questions.json"


def load_questions() -> list[dict]:
    with _SEED_FILE.open(encoding="utf-8") as f:
        return json.load(f)


def seed_database(db: Session) -> None:
    # Questions
    existing = {
        (q.topic, q.prompt) for q in db.query(Question.topic, Question.prompt).all()
    }
    added = 0
    for item in load_questions():
        if (item["topic"], item["prompt"]) in existing:
            continue
        db.add(
            Question(
                topic=item["topic"],
                difficulty=item["difficulty"],
                prompt=item["prompt"],
                rubric=item["rubric"],
                model_answer=item["model_answer"],
            )
        )
        added += 1
    if added:
        db.commit()

    # Demo account
    demo = db.query(User).filter(User.email == settings.demo_email).first()
    if demo is None:
        db.add(
            User(
                email=settings.demo_email,
                name=settings.demo_name,
                password_hash=hash_password(settings.demo_password),
            )
        )
        db.commit()
