from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Attempt, Question, User
from ..schemas import QuestionSummary, TopicOut

router = APIRouter(prefix="/api", tags=["questions"])

VALID_DIFFICULTIES = {"easy", "medium", "hard"}


@router.get("/topics", response_model=list[TopicOut])
def list_topics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    counts = (
        db.query(Question.topic, func.count(Question.id))
        .group_by(Question.topic)
        .order_by(Question.topic)
        .all()
    )
    attempt_stats = {
        topic: (attempts, avg)
        for topic, attempts, avg in db.query(
            Question.topic, func.count(Attempt.id), func.avg(Attempt.score)
        )
        .join(Attempt, Attempt.question_id == Question.id)
        .filter(Attempt.user_id == current_user.id)
        .group_by(Question.topic)
        .all()
    }
    return [
        TopicOut(
            topic=topic,
            question_count=count,
            attempts=attempt_stats.get(topic, (0, None))[0],
            average_score=(
                round(attempt_stats[topic][1], 1) if attempt_stats.get(topic, (0, None))[1] is not None else None
            ),
        )
        for topic, count in counts
    ]


@router.get("/questions", response_model=list[QuestionSummary])
def list_questions(
    topic: str | None = None,
    difficulty: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Question)
    if topic:
        query = query.filter(Question.topic == topic)
    if difficulty:
        if difficulty not in VALID_DIFFICULTIES:
            raise HTTPException(status_code=422, detail="difficulty must be easy, medium or hard")
        query = query.filter(Question.difficulty == difficulty)
    return query.order_by(Question.topic, Question.id).all()


@router.get("/questions/{question_id}", response_model=QuestionSummary)
def get_question(
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    question = db.query(Question).filter(Question.id == question_id).first()
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")
    return question
