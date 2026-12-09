from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Attempt, Question, User
from ..schemas import AttemptCreate, AttemptDetail, AttemptListItem, AttemptResult
from ..scoring import score_answer

router = APIRouter(prefix="/api/attempts", tags=["attempts"])


@router.post("", response_model=AttemptResult, status_code=status.HTTP_201_CREATED)
def submit_attempt(
    payload: AttemptCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    question = db.query(Question).filter(Question.id == payload.question_id).first()
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")

    result = score_answer(question.prompt, payload.answer_text, question.rubric)

    attempt = Attempt(
        user_id=current_user.id,
        question_id=question.id,
        answer_text=payload.answer_text,
        score=result.score,
        hit_points=result.hit_points,
        missed_points=result.missed_points,
        feedback=result.feedback,
        scoring_mode=result.mode,
        time_taken_seconds=payload.time_taken_seconds,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return AttemptResult(
        id=attempt.id,
        question_id=question.id,
        score=attempt.score,
        hit_points=attempt.hit_points,
        missed_points=attempt.missed_points,
        feedback=attempt.feedback,
        model_answer=question.model_answer,
        scoring_mode=attempt.scoring_mode,
        created_at=attempt.created_at,
    )


@router.get("", response_model=list[AttemptListItem])
def list_attempts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    attempts = (
        db.query(Attempt)
        .filter(Attempt.user_id == current_user.id)
        .order_by(Attempt.created_at.desc(), Attempt.id.desc())
        .all()
    )
    return [
        AttemptListItem(
            id=a.id,
            question_id=a.question_id,
            question_prompt=a.question.prompt,
            topic=a.question.topic,
            difficulty=a.question.difficulty,
            score=a.score,
            scoring_mode=a.scoring_mode,
            created_at=a.created_at,
        )
        for a in attempts
    ]


@router.get("/{attempt_id}", response_model=AttemptDetail)
def get_attempt(
    attempt_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    attempt = (
        db.query(Attempt)
        .filter(Attempt.id == attempt_id, Attempt.user_id == current_user.id)
        .first()
    )
    if attempt is None:
        raise HTTPException(status_code=404, detail="Attempt not found")
    q = attempt.question
    return AttemptDetail(
        id=attempt.id,
        question_id=q.id,
        score=attempt.score,
        hit_points=attempt.hit_points,
        missed_points=attempt.missed_points,
        feedback=attempt.feedback,
        model_answer=q.model_answer,
        scoring_mode=attempt.scoring_mode,
        created_at=attempt.created_at,
        answer_text=attempt.answer_text,
        question_prompt=q.prompt,
        topic=q.topic,
        difficulty=q.difficulty,
        time_taken_seconds=attempt.time_taken_seconds,
    )
