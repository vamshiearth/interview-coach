"""Tests for the multi-round interview sessions API (/api/interviews).

The suite runs against a shared, session-scoped database, so every test
registers a fresh user whenever it asserts anything user-specific.
Scoring is the deterministic rubric matcher (LLM disabled in conftest):
submitting a question's own model answer scores high, junk scores 0.
"""

import uuid

from app.seed import load_questions

_BANK = {(q["topic"], q["prompt"]): q for q in load_questions()}
JUNK_ANSWER = "I don't know, I would have to look that up."


def _register(client):
    email = f"interviews-{uuid.uuid4().hex[:12]}@example.com"
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123", "name": "Interview User"},
    )
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _model_answer(next_question):
    entry = _BANK[(next_question["topic"], next_question["prompt"])]
    return entry["model_answer"]


def _start(client, headers, payload):
    resp = client.post("/api/interviews", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _answer(client, headers, session_id, question_id, answer_text):
    return client.post(
        f"/api/interviews/{session_id}/answer",
        json={"question_id": question_id, "answer_text": answer_text},
        headers=headers,
    )


def _play(client, headers, session_id, answer_for=None, cap=20):
    """Play a session to completion; returns the list of answer responses.

    answer_for(next_question, index) -> answer_text; defaults to always
    submitting the current question's model answer.
    """
    responses = []
    for i in range(cap):
        state = client.get(f"/api/interviews/{session_id}", headers=headers)
        assert state.status_code == 200, state.text
        next_question = state.json()["next_question"]
        assert next_question is not None, "session ended before completion"
        text = answer_for(next_question, i) if answer_for else _model_answer(next_question)
        resp = _answer(client, headers, session_id, next_question["id"], text)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        responses.append(body)
        if body["interview_complete"]:
            return responses
    raise AssertionError(f"session {session_id} not complete after {cap} answers")


def test_start_full_interview(client):
    headers = _register(client)
    body = _start(client, headers, {"mode": "full"})

    assert body["mode"] == "full"
    assert body["status"] == "in_progress"
    assert body["current_round"] == 1
    assert len(body["rounds"]) == 4
    assert [r["round_number"] for r in body["rounds"]] == [1, 2, 3, 4]
    assert [r["question_count"] for r in body["rounds"]] == [4, 4, 3, 3]

    next_question = body["next_question"]
    assert next_question is not None
    assert next_question["round_number"] == 1
    assert next_question["topic"] == "HR Introduction"
    assert next_question["question_index"] == 1
    assert next_question["question_count"] == 4
    # The live question must never leak its grading material.
    assert "rubric" not in next_question
    assert "model_answer" not in next_question


def test_start_validation_errors(client):
    headers = _register(client)

    resp = client.post("/api/interviews", json={"mode": "bogus"}, headers=headers)
    assert resp.status_code == 422

    resp = client.post("/api/interviews", json={"mode": "single"}, headers=headers)
    assert resp.status_code == 422

    resp = client.post(
        "/api/interviews",
        json={"mode": "single", "target_round": 5},
        headers=headers,
    )
    assert resp.status_code == 422


def test_start_single_round_two(client):
    headers = _register(client)
    body = _start(client, headers, {"mode": "single", "target_round": 2})

    assert body["mode"] == "single"
    assert body["target_round"] == 2
    assert len(body["rounds"]) == 1
    assert body["rounds"][0]["round_number"] == 2
    assert body["rounds"][0]["question_count"] == 4

    next_question = body["next_question"]
    assert next_question is not None
    assert next_question["round_number"] == 2
    assert next_question["difficulty"] == "medium"


def test_answer_flow_is_deterministic_rubric(client):
    headers = _register(client)
    session = _start(client, headers, {"mode": "full"})
    next_question = session["next_question"]

    resp = _answer(
        client, headers, session["id"], next_question["id"], _model_answer(next_question)
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["question_id"] == next_question["id"]
    assert body["score"] >= 80
    assert body["scoring_mode"] == "rubric"
    assert body["model_answer"]  # revealed after answering
    assert body["round_complete"] is False
    assert body["interview_complete"] is False
    assert body["round_summary"] is None
    assert body["final_report"] is None
    assert body["next_question"] is not None
    assert body["next_question"]["question_index"] == 2
    assert "rubric" not in body["next_question"]
    assert "model_answer" not in body["next_question"]


def test_answer_with_wrong_question_id_is_400(client):
    headers = _register(client)
    session = _start(client, headers, {"mode": "full"})

    resp = _answer(client, headers, session["id"], 999999, "some answer")
    assert resp.status_code == 400


def test_single_round_progression_and_summary(client):
    headers = _register(client)
    session = _start(client, headers, {"mode": "single", "target_round": 1})

    def answer_for(next_question, index):
        # Three strong answers, then one junk answer to generate mistakes.
        return _model_answer(next_question) if index < 3 else JUNK_ANSWER

    responses = _play(client, headers, session["id"], answer_for=answer_for)
    assert len(responses) == 4
    scores = [r["score"] for r in responses]
    assert scores[3] == 0

    final = responses[-1]
    assert final["round_complete"] is True
    assert final["interview_complete"] is True
    assert final["next_question"] is None

    summary = final["round_summary"]
    assert summary is not None
    assert summary["round_number"] == 1
    assert summary["questions_answered"] == 4
    assert summary["score"] == round(sum(scores) / len(scores))
    assert summary["strongest_answer"]["score"] == max(scores)
    assert summary["verdict"]

    mistakes = summary["mistakes"]
    improvements = summary["improvements"]
    assert mistakes  # the junk answer missed every rubric point
    assert len(improvements) >= 1
    # The backend generates one improvement per mistake.
    assert mistakes[0][:20] in improvements[0]


def test_full_interview_completion_and_report(client):
    headers = _register(client)
    session = _start(client, headers, {"mode": "full"})

    responses = _play(client, headers, session["id"])
    assert len(responses) == 14
    scores = [r["score"] for r in responses]

    final = responses[-1]
    assert final["interview_complete"] is True
    report = final["final_report"]
    assert report is not None
    assert report["session_id"] == session["id"]
    assert report["mode"] == "full"
    assert report["overall_score"] == round(sum(scores) / len(scores))
    assert report["verdict"]
    assert len(report["rounds"]) == 4
    for round_summary in report["rounds"]:
        assert "mistakes" in round_summary
        assert "improvements" in round_summary

    listing = client.get("/api/interviews", headers=headers)
    assert listing.status_code == 200
    item = next(i for i in listing.json() if i["id"] == session["id"])
    assert item["status"] == "completed"
    assert set(item["round_scores"].keys()) == {"1", "2", "3", "4"}

    state = client.get(f"/api/interviews/{session['id']}", headers=headers)
    assert state.status_code == 200
    state = state.json()
    assert state["status"] == "completed"
    assert state["overall_score"] == report["overall_score"]
    assert state["next_question"] is None


def test_answer_after_completion_is_400(client):
    headers = _register(client)
    session = _start(client, headers, {"mode": "single", "target_round": 1})
    responses = _play(client, headers, session["id"])
    last_question_id = responses[-1]["question_id"]

    resp = _answer(client, headers, session["id"], last_question_id, "too late")
    assert resp.status_code == 400


def test_abandon_then_answer_is_400(client):
    headers = _register(client)
    session = _start(client, headers, {"mode": "full"})
    next_question = session["next_question"]

    resp = client.post(f"/api/interviews/{session['id']}/abandon", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "abandoned"

    resp = _answer(
        client, headers, session["id"], next_question["id"], _model_answer(next_question)
    )
    assert resp.status_code == 400


def test_sessions_are_private_to_their_owner(client):
    owner = _register(client)
    other = _register(client)
    session = _start(client, owner, {"mode": "full"})
    session_id = session["id"]
    next_question = session["next_question"]

    assert client.get(f"/api/interviews/{session_id}", headers=other).status_code == 404
    resp = _answer(
        client, other, session_id, next_question["id"], _model_answer(next_question)
    )
    assert resp.status_code == 404
    resp = client.post(f"/api/interviews/{session_id}/abandon", headers=other)
    assert resp.status_code == 404

    # The owner's session is untouched by the other user's attempts.
    state = client.get(f"/api/interviews/{session_id}", headers=owner)
    assert state.status_code == 200
    assert state.json()["status"] == "in_progress"


def test_interviews_require_authentication(client):
    resp = client.post("/api/interviews", json={"mode": "full"})
    assert resp.status_code == 401
    assert client.get("/api/interviews").status_code == 401
