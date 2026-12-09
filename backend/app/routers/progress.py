from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Attempt, Question, User
from ..schemas import ProgressOut, TopicProgress

router = APIRouter(prefix="/api", tags=["progress"])

# A topic counts as "weak" when the user has tried it at least twice and the
# average score is still below this bar.
WEAK_AVERAGE_THRESHOLD = 60
WEAK_MIN_ATTEMPTS = 2


@router.get("/progress", response_model=ProgressOut)
def get_progress(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Every topic in the bank appears, even with zero attempts.
    all_topics = [row[0] for row in db.query(Question.topic).distinct().order_by(Question.topic).all()]

    stats = {
        topic: (attempts, avg, best)
        for topic, attempts, avg, best in db.query(
            Question.topic,
            func.count(Attempt.id),
            func.avg(Attempt.score),
            func.max(Attempt.score),
        )
        .join(Attempt, Attempt.question_id == Question.id)
        .filter(Attempt.user_id == current_user.id)
        .group_by(Question.topic)
        .all()
    }

    topics: list[TopicProgress] = []
    total_attempts = 0
    total_score = 0
    for topic in all_topics:
        attempts, avg, best = stats.get(topic, (0, None, None))
        total_attempts += attempts
        if avg is not None:
            total_score += avg * attempts
        topics.append(
            TopicProgress(
                topic=topic,
                attempts=attempts,
                average_score=round(avg, 1) if avg is not None else None,
                best_score=best,
            )
        )

    weakest = [
        t.topic
        for t in sorted(
            (t for t in topics if t.attempts >= WEAK_MIN_ATTEMPTS and (t.average_score or 0) < WEAK_AVERAGE_THRESHOLD),
            key=lambda t: t.average_score or 0,
        )
    ]

    return ProgressOut(
        topics=topics,
        weakest_topics=weakest,
        total_attempts=total_attempts,
        overall_average=round(total_score / total_attempts, 1) if total_attempts else None,
    )
