from statistics import mean

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Attempt, InterviewSession, Question, User, UserQuestion, UserResume
from ..resume import extract_snapshot, extract_text_from_pdf, generate_personalized_questions
from ..schemas import (
    ProfilePractice,
    ProfileRound,
    ProfileSummaryOut,
    ProfileUser,
    ResumeStatusOut,
)
from .interviews import ROUND_NAMES, build_list_item

router = APIRouter(prefix="/api/profile", tags=["profile"])

MAX_RESUME_BYTES = 5 * 1024 * 1024


def _resume_status(db: Session, user_id: int) -> ResumeStatusOut:
    resume = db.query(UserResume).filter(UserResume.user_id == user_id).first()
    count = (
        db.query(func.count(UserQuestion.id))
        .filter(UserQuestion.user_id == user_id)
        .scalar()
        or 0
    )
    if resume is None:
        return ResumeStatusOut(
            has_resume=False,
            filename=None,
            uploaded_at=None,
            snapshot=None,
            personalized_question_count=count,
        )
    return ResumeStatusOut(
        has_resume=True,
        filename=resume.filename,
        uploaded_at=resume.uploaded_at,
        snapshot=resume.snapshot,
        personalized_question_count=count,
    )


@router.post("/resume", response_model=ResumeStatusOut)
async def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Resume must be a PDF file",
        )
    data = await file.read()
    if len(data) > MAX_RESUME_BYTES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Resume PDF must be at most 5 MB",
        )
    try:
        text = extract_text_from_pdf(data)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Could not extract text from that PDF — is it a scanned image?",
        )
    if not text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Could not extract text from that PDF — is it a scanned image?",
        )

    snapshot = extract_snapshot(text)

    # Replace any existing resume for this user.
    db.query(UserResume).filter(UserResume.user_id == current_user.id).delete()
    db.flush()
    db.add(
        UserResume(
            user_id=current_user.id,
            filename=file.filename,
            extracted_text=text,
            snapshot=snapshot,
        )
    )
    db.flush()
    generate_personalized_questions(db, current_user.id, snapshot)
    db.commit()
    return _resume_status(db, current_user.id)


@router.get("/resume", response_model=ResumeStatusOut)
def get_resume(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _resume_status(db, current_user.id)


@router.delete("/resume", response_model=ResumeStatusOut)
def delete_resume(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db.query(UserResume).filter(UserResume.user_id == current_user.id).delete()
    db.query(UserQuestion).filter(UserQuestion.user_id == current_user.id).delete()
    db.commit()
    return ResumeStatusOut(
        has_resume=False,
        filename=None,
        uploaded_at=None,
        snapshot=None,
        personalized_question_count=0,
    )


@router.get("/summary", response_model=ProfileSummaryOut)
def get_profile_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    completed_sessions = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.user_id == current_user.id,
            InterviewSession.status == "completed",
        )
        .order_by(InterviewSession.created_at.desc(), InterviewSession.id.desc())
        .all()
    )

    # Per round: one (score, completed_at, created_at, id) entry per completed
    # session that has at least one response in that round, where score is the
    # session's round score — the same rounded mean the round summary and the
    # interview list report. A full session contributes to every round it
    # played; a single session only to its target round (its responses only
    # exist there anyway).
    round_runs: dict[int, list[tuple[int, object, object, int]]] = {r: [] for r in ROUND_NAMES}
    for session in completed_sessions:
        for round_number in ROUND_NAMES:
            scores = [r.score for r in session.responses if r.round_number == round_number]
            if scores:
                round_runs[round_number].append(
                    (round(mean(scores)), session.completed_at, session.created_at, session.id)
                )

    rounds: list[ProfileRound] = []
    attempted_averages: list[float] = []
    for round_number in sorted(ROUND_NAMES):
        entries = round_runs[round_number]
        runs = len(entries)
        if runs:
            average = round(mean([e[0] for e in entries]), 1)
            best = max(e[0] for e in entries)
            last_entry = max(entries, key=lambda e: (e[1] or e[2], e[2], e[3]))
            last = last_entry[0]
            if average >= 75:
                label = "Clearing it"
            elif average >= 55:
                label = "Getting there"
            else:
                label = "Needs work"
            attempted_averages.append(average)
        else:
            average = None
            best = None
            last = None
            label = "Not attempted yet"
        rounds.append(
            ProfileRound(
                round_number=round_number,
                name=ROUND_NAMES[round_number],
                runs=runs,
                average_score=average,
                best_score=best,
                last_score=last,
                label=label,
            )
        )

    readiness_score = round(mean(attempted_averages), 1) if attempted_averages else None

    # Practice-mode stats, aggregated the same way as the progress router.
    topic_rows = (
        db.query(Question.topic, func.count(Attempt.id), func.avg(Attempt.score))
        .join(Attempt, Attempt.question_id == Question.id)
        .filter(Attempt.user_id == current_user.id)
        .group_by(Question.topic)
        .order_by(Question.topic)
        .all()
    )
    total_attempts = 0
    total_score = 0.0
    strongest_topic = None
    weakest_topic = None
    strongest_avg = None
    weakest_avg = None
    for topic, attempts, avg in topic_rows:
        avg = float(avg)  # Postgres avg() returns Decimal; SQLite returns float
        total_attempts += attempts
        total_score += avg * attempts
        # Rows arrive alphabetically, so strict comparisons keep the first
        # topic on ties.
        if strongest_avg is None or avg > strongest_avg:
            strongest_avg = avg
            strongest_topic = topic
        if weakest_avg is None or avg < weakest_avg:
            weakest_avg = avg
            weakest_topic = topic

    practice = ProfilePractice(
        total_attempts=total_attempts,
        overall_average=round(total_score / total_attempts, 1) if total_attempts else None,
        strongest_topic=strongest_topic,
        weakest_topic=weakest_topic,
    )

    resume_status = _resume_status(db, current_user.id)

    return ProfileSummaryOut(
        has_resume=resume_status.has_resume,
        personalized_question_count=resume_status.personalized_question_count,
        user=ProfileUser(
            id=current_user.id,
            email=current_user.email,
            name=current_user.name,
            created_at=current_user.created_at,
            is_demo=current_user.email == settings.demo_email,
        ),
        rounds=rounds,
        readiness_score=readiness_score,
        readiness_complete=len(attempted_averages) == len(ROUND_NAMES),
        rounds_attempted=len(attempted_averages),
        practice=practice,
        recent_interviews=[build_list_item(s) for s in completed_sessions[:10]],
    )
