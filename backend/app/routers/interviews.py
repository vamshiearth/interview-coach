import random
from statistics import mean

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import (
    InterviewResponse,
    InterviewSession,
    Question,
    User,
    UserQuestion,
    UserResume,
    _utcnow,
)
from ..schemas import (
    FinalReportOut,
    InterviewAnswerOut,
    InterviewAnswerRequest,
    InterviewListItem,
    InterviewQuestionOut,
    InterviewStartRequest,
    InterviewStateOut,
    RoundInfo,
    RoundSummaryOut,
    StrongestAnswer,
)
from ..scoring import score_answer

router = APIRouter(prefix="/api/interviews", tags=["interviews"])

TECH_TOPICS = ["Java", "DSA", "SQL", "Spring Boot", "Kafka", "Redis", "System Design"]
ROUND_NAMES = {
    1: "HR & Introduction",
    2: "Technical Core",
    3: "Technical Deep Dive",
    4: "Closing & Offer",
}
ROUND_COUNTS = {1: 4, 2: 4, 3: 3, 4: 3}


# --- Verdicts and round summaries (shared with the profile router) ---------


def verdict_for(score: int) -> str:
    if score >= 75:
        return "Would advance"
    if score >= 55:
        return "Borderline — close to advancing"
    if score >= 40:
        return "Not yet — significant gaps to close"
    return "Not yet — keep building the fundamentals"


def _response_prompt(response: InterviewResponse) -> str:
    """The prompt a response was answered against — bank or personalized."""
    if response.question is not None:
        return response.question.prompt
    if response.user_question is not None:
        return response.user_question.prompt
    return ""


def summarize_round(round_number: int, responses: list[InterviewResponse]) -> RoundSummaryOut:
    """Build the end-of-round summary from that round's responses."""
    score = round(mean([r.score for r in responses])) if responses else 0

    mistakes: list[str] = []
    for response in responses:
        for point in response.missed_points or []:
            if point not in mistakes:
                mistakes.append(point)

    if mistakes:
        improvements = [
            f"Work on: {point} — re-read the model answer, then say it out loud "
            "in your own words until it comes naturally."
            for point in mistakes[:6]
        ]
    else:
        improvements = [
            "No missed key points this round — keep the same structure and depth in the next one."
        ]

    strongest_answer = None
    weakest_point = None
    if responses:
        best = max(responses, key=lambda r: r.score)
        strongest_answer = StrongestAnswer(question_prompt=_response_prompt(best), score=best.score)
        worst = min(responses, key=lambda r: r.score)
        if worst.missed_points:
            weakest_point = worst.missed_points[0]

    return RoundSummaryOut(
        round_number=round_number,
        round_name=ROUND_NAMES[round_number],
        questions_answered=len(responses),
        score=score,
        strongest_answer=strongest_answer,
        weakest_point=weakest_point,
        mistakes=mistakes,
        improvements=improvements,
        verdict=verdict_for(score),
    )


def round_summaries_for_session(db: Session, session: InterviewSession) -> list[RoundSummaryOut]:
    responses = (
        db.query(InterviewResponse)
        .filter(InterviewResponse.session_id == session.id)
        .order_by(InterviewResponse.id)
        .all()
    )
    return [
        summarize_round(r, [resp for resp in responses if resp.round_number == r])
        for r in _plan_rounds(session)
    ]


def final_report_for_session(db: Session, session: InterviewSession) -> FinalReportOut:
    responses = list(session.responses)
    overall = session.overall_score
    if overall is None:
        overall = round(mean([r.score for r in responses])) if responses else 0
    return FinalReportOut(
        session_id=session.id,
        mode=session.mode,
        overall_score=overall,
        verdict=verdict_for(overall),
        rounds=round_summaries_for_session(db, session),
    )


# --- Question plan building -------------------------------------------------


def _pool_for_round(db: Session, round_number: int) -> list[Question]:
    if round_number == 1:
        return db.query(Question).filter(Question.topic == "HR Introduction").all()
    if round_number == 2:
        return (
            db.query(Question)
            .filter(Question.topic.in_(TECH_TOPICS), Question.difficulty == "medium")
            .all()
        )
    if round_number == 3:
        return (
            db.query(Question)
            .filter(Question.topic.in_(TECH_TOPICS), Question.difficulty == "hard")
            .all()
        )
    return db.query(Question).filter(Question.topic == "Closing").all()


def _pick_questions(
    pool: list[Question],
    count: int,
    rotate_topics: bool,
    preferred_topics: list[str] | None = None,
) -> list[Question]:
    pool = list(pool)
    random.shuffle(pool)
    if not rotate_topics:
        return pool[:count]

    # Rotate topics: shuffle the topic order, then round-robin one unused
    # question per topic in turn so the round spans topics evenly. Topics in
    # preferred_topics (e.g. skills detected on the user's resume) keep their
    # shuffled relative order but rotate ahead of the rest.
    by_topic: dict[str, list[Question]] = {}
    for question in pool:
        by_topic.setdefault(question.topic, []).append(question)
    topics = list(by_topic)
    random.shuffle(topics)
    if preferred_topics:
        preferred = set(preferred_topics)
        topics.sort(key=lambda t: 0 if t in preferred else 1)

    picked: list[Question] = []
    used_ids: set[int] = set()
    while len(picked) < count:
        progressed = False
        for topic in topics:
            if len(picked) >= count:
                break
            for question in by_topic[topic]:
                if question.id not in used_ids:
                    picked.append(question)
                    used_ids.add(question.id)
                    progressed = True
                    break
        if not progressed:
            break
    if len(picked) < count:
        for question in pool:
            if len(picked) >= count:
                break
            if question.id not in used_ids:
                picked.append(question)
                used_ids.add(question.id)
    return picked


def _bank_entry(question: Question) -> dict:
    return {"kind": "bank", "id": question.id}


def _personal_entry(question: UserQuestion) -> dict:
    return {"kind": "personal", "id": question.id}


def _build_plan(db: Session, rounds: list[int], user_id: int) -> dict[str, list[dict]]:
    personal = (
        db.query(UserQuestion).filter(UserQuestion.user_id == user_id).all()
    )
    if not personal:
        # No resume personalization — the original bank-only planning.
        plan: dict[str, list[dict]] = {}
        for round_number in rounds:
            picked = _pick_questions(
                _pool_for_round(db, round_number),
                ROUND_COUNTS[round_number],
                rotate_topics=round_number in (2, 3),
            )
            plan[str(round_number)] = [_bank_entry(q) for q in picked]
        return plan

    # Personalized planning: the user's own questions lead the rounds they
    # fit, bank questions fill the rest. A personal question is never placed
    # twice in one session.
    project_questions = [q for q in personal if q.kind == "project"]
    skill_questions = [q for q in personal if q.kind == "skill"]
    random.shuffle(project_questions)
    random.shuffle(skill_questions)

    resume = db.query(UserResume).filter(UserResume.user_id == user_id).first()
    skill_topics: list[str] = []
    if resume is not None:
        for hit in (resume.snapshot or {}).get("skills", []):
            topic = hit.get("topic")
            if topic and topic not in skill_topics:
                skill_topics.append(topic)

    used_personal_ids: set[int] = set()

    def take_personal(candidates: list[UserQuestion], count: int) -> list[dict]:
        entries = []
        for question in candidates:
            if len(entries) >= count:
                break
            if question.id not in used_personal_ids:
                used_personal_ids.add(question.id)
                entries.append(_personal_entry(question))
        return entries

    def fill_bank(round_number: int, count: int) -> list[dict]:
        if count <= 0:
            return []
        picked = _pick_questions(
            _pool_for_round(db, round_number),
            count,
            rotate_topics=round_number in (2, 3),
            preferred_topics=skill_topics if round_number in (2, 3) else None,
        )
        return [_bank_entry(q) for q in picked]

    plan = {}
    for round_number in rounds:
        count = ROUND_COUNTS[round_number]
        if round_number == 1:
            entries = take_personal(project_questions, count)
            entries += fill_bank(round_number, count - len(entries))
        elif round_number == 2:
            entries = take_personal(skill_questions, 2)
            entries += fill_bank(round_number, count - len(entries))
        elif round_number == 3:
            entries = take_personal(skill_questions, 2)
            entries += fill_bank(round_number, count - len(entries))
        else:
            entries = fill_bank(round_number, count)
        plan[str(round_number)] = entries
    return plan


# --- State builders ----------------------------------------------------------


def _plan_rounds(session: InterviewSession) -> list[int]:
    return sorted(int(r) for r in session.question_plan.keys())


def _entry_key(entry: dict) -> tuple[str, int]:
    return (entry["kind"], entry["id"])


def _response_key(response: InterviewResponse) -> tuple[str, int]:
    if response.user_question_id is not None:
        return ("personal", response.user_question_id)
    return ("bank", response.question_id)


def _load_entry_question(db: Session, entry: dict):
    """Resolve a plan entry to its Question or UserQuestion row."""
    if entry["kind"] == "personal":
        return db.query(UserQuestion).filter(UserQuestion.id == entry["id"]).first()
    return db.query(Question).filter(Question.id == entry["id"]).first()


def _next_entry(
    db: Session, session: InterviewSession, responses: list[InterviewResponse]
) -> tuple[int, int, dict, object] | None:
    """The next unanswered plan entry as (round_number, index, entry, question)."""
    if session.status != "in_progress":
        return None
    answered_keys = {_response_key(r) for r in responses}
    for round_number in _plan_rounds(session):
        entries = session.question_plan[str(round_number)]
        for index, entry in enumerate(entries):
            if _entry_key(entry) not in answered_keys:
                question = _load_entry_question(db, entry)
                if question is None:
                    continue
                return round_number, index, entry, question
    return None


def _next_question_out(
    db: Session, session: InterviewSession, responses: list[InterviewResponse]
) -> InterviewQuestionOut | None:
    found = _next_entry(db, session, responses)
    if found is None:
        return None
    round_number, index, entry, question = found
    entries = session.question_plan[str(round_number)]
    return InterviewQuestionOut(
        id=question.id,
        topic=question.topic,
        difficulty=question.difficulty,
        prompt=question.prompt,
        personalized=entry["kind"] == "personal",
        round_number=round_number,
        question_index=index + 1,
        question_count=len(entries),
    )


def build_state(db: Session, session: InterviewSession) -> InterviewStateOut:
    responses = list(session.responses)
    rounds: list[RoundInfo] = []
    for round_number in _plan_rounds(session):
        question_ids = session.question_plan[str(round_number)]
        round_responses = [r for r in responses if r.round_number == round_number]
        answered = len(round_responses)
        score = None
        if question_ids and answered == len(question_ids):
            score = round(mean([r.score for r in round_responses]))
        rounds.append(
            RoundInfo(
                round_number=round_number,
                name=ROUND_NAMES[round_number],
                question_count=len(question_ids),
                answered=answered,
                score=score,
            )
        )
    return InterviewStateOut(
        id=session.id,
        mode=session.mode,
        target_round=session.target_round,
        status=session.status,
        current_round=session.current_round,
        overall_score=session.overall_score,
        rounds=rounds,
        next_question=_next_question_out(db, session, responses),
        created_at=session.created_at,
        completed_at=session.completed_at,
    )


def build_list_item(session: InterviewSession) -> InterviewListItem:
    round_scores: dict[str, int] = {}
    for round_number in _plan_rounds(session):
        scores = [r.score for r in session.responses if r.round_number == round_number]
        if scores:
            round_scores[str(round_number)] = round(mean(scores))
    return InterviewListItem(
        id=session.id,
        mode=session.mode,
        target_round=session.target_round,
        status=session.status,
        overall_score=session.overall_score,
        round_scores=round_scores,
        created_at=session.created_at,
        completed_at=session.completed_at,
    )


def _get_owned_session(db: Session, session_id: int, user_id: int) -> InterviewSession:
    session = (
        db.query(InterviewSession)
        .filter(InterviewSession.id == session_id, InterviewSession.user_id == user_id)
        .first()
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Interview not found")
    return session


# --- Endpoints ---------------------------------------------------------------


@router.post("", response_model=InterviewStateOut, status_code=status.HTTP_201_CREATED)
def start_interview(
    payload: InterviewStartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.mode not in ("full", "single"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="mode must be 'full' or 'single'",
        )
    if payload.mode == "single":
        if payload.target_round is None or not 1 <= payload.target_round <= 4:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="target_round must be between 1 and 4",
            )
        rounds = [payload.target_round]
        target_round = payload.target_round
    else:
        rounds = [1, 2, 3, 4]
        target_round = None

    session = InterviewSession(
        user_id=current_user.id,
        mode=payload.mode,
        target_round=target_round,
        status="in_progress",
        current_round=rounds[0],
        question_plan=_build_plan(db, rounds, current_user.id),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return build_state(db, session)


@router.get("", response_model=list[InterviewListItem])
def list_interviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.created_at.desc(), InterviewSession.id.desc())
        .all()
    )
    return [build_list_item(s) for s in sessions]


@router.get("/{session_id}", response_model=InterviewStateOut)
def get_interview(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned_session(db, session_id, current_user.id)
    return build_state(db, session)


@router.post("/{session_id}/answer", response_model=InterviewAnswerOut)
def answer_question(
    session_id: int,
    payload: InterviewAnswerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned_session(db, session_id, current_user.id)
    if session.status != "in_progress":
        raise HTTPException(status_code=400, detail="Interview is not in progress")

    found = _next_entry(db, session, list(session.responses))
    if found is None:
        raise HTTPException(status_code=400, detail="That is not the current question")
    expected_round, _index, entry, question = found
    # The payload carries only an id; the server knows which kind the
    # expected plan entry is, so bank/personal id collisions cannot confuse it.
    if payload.question_id != entry["id"]:
        raise HTTPException(status_code=400, detail="That is not the current question")

    result = score_answer(question.prompt, payload.answer_text, question.rubric)

    response = InterviewResponse(
        session_id=session.id,
        round_number=expected_round,
        question_id=question.id if entry["kind"] == "bank" else None,
        user_question_id=question.id if entry["kind"] == "personal" else None,
        answer_text=payload.answer_text,
        score=result.score,
        hit_points=result.hit_points,
        missed_points=result.missed_points,
        feedback=result.feedback,
        scoring_mode=result.mode,
    )
    db.add(response)
    db.flush()

    responses = (
        db.query(InterviewResponse)
        .filter(InterviewResponse.session_id == session.id)
        .order_by(InterviewResponse.id)
        .all()
    )
    answered_keys = {_response_key(r) for r in responses}
    rounds_in_plan = _plan_rounds(session)

    def _round_has_unanswered(round_number: int) -> bool:
        return any(
            _entry_key(entry) not in answered_keys
            for entry in session.question_plan[str(round_number)]
        )

    round_number = expected_round
    round_complete = not _round_has_unanswered(round_number)
    interview_complete = round_complete and not any(
        _round_has_unanswered(r) for r in rounds_in_plan
    )

    round_summary = None
    if round_complete:
        round_summary = summarize_round(
            round_number, [r for r in responses if r.round_number == round_number]
        )
        if interview_complete:
            session.status = "completed"
            session.completed_at = _utcnow()
            session.overall_score = round(mean([r.score for r in responses]))
        else:
            for later_round in rounds_in_plan:
                if later_round > round_number and _round_has_unanswered(later_round):
                    session.current_round = later_round
                    break

    db.commit()
    db.refresh(session)

    return InterviewAnswerOut(
        response_id=response.id,
        question_id=question.id,
        score=response.score,
        hit_points=response.hit_points,
        missed_points=response.missed_points,
        feedback=response.feedback,
        model_answer=question.model_answer,
        scoring_mode=response.scoring_mode,
        round_complete=round_complete,
        interview_complete=interview_complete,
        round_summary=round_summary,
        next_question=None
        if interview_complete
        else _next_question_out(db, session, responses),
        final_report=final_report_for_session(db, session) if interview_complete else None,
    )


@router.post("/{session_id}/abandon", response_model=InterviewStateOut)
def abandon_interview(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned_session(db, session_id, current_user.id)
    if session.status == "in_progress":
        session.status = "abandoned"
        db.commit()
        db.refresh(session)
    return build_state(db, session)
