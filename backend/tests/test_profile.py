"""Tests for the profile summary API (/api/profile/summary).

Round aggregation counts COMPLETED interview sessions only, mixing full
interviews (per-round scores) with single-round runs. The database is
shared across the whole suite, so every test that asserts counts or
aggregates registers a fresh user first.
"""

import uuid

from app.seed import load_questions

_BANK = {(q["topic"], q["prompt"]): q for q in load_questions()}


def _register(client):
    email = f"profile-{uuid.uuid4().hex[:12]}@example.com"
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123", "name": "Profile User"},
    )
    assert resp.status_code == 201, resp.text
    return email, {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _model_answer(next_question):
    entry = _BANK[(next_question["topic"], next_question["prompt"])]
    return entry["model_answer"]


def _play(client, headers, payload):
    """Start a session and answer every question with its model answer.

    Returns (session_id, final answer response body).
    """
    resp = client.post("/api/interviews", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    session_id = resp.json()["id"]

    final = None
    for _ in range(20):
        state = client.get(f"/api/interviews/{session_id}", headers=headers)
        assert state.status_code == 200, state.text
        next_question = state.json()["next_question"]
        assert next_question is not None, "session ended before completion"
        resp = client.post(
            f"/api/interviews/{session_id}/answer",
            json={
                "question_id": next_question["id"],
                "answer_text": _model_answer(next_question),
            },
            headers=headers,
        )
        assert resp.status_code == 200, resp.text
        final = resp.json()
        if final["interview_complete"]:
            return session_id, final
    raise AssertionError(f"session {session_id} not complete after 20 answers")


def _profile(client, headers):
    resp = client.get("/api/profile/summary", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_fresh_user_profile_is_empty(client):
    email, headers = _register(client)
    body = _profile(client, headers)

    assert body["user"]["email"] == email
    assert body["user"]["is_demo"] is False

    assert len(body["rounds"]) == 4
    assert [r["round_number"] for r in body["rounds"]] == [1, 2, 3, 4]
    for round_ in body["rounds"]:
        assert round_["runs"] == 0
        assert round_["label"] == "Not attempted yet"

    assert body["readiness_score"] is None
    assert body["readiness_complete"] is False
    assert body["rounds_attempted"] == 0

    assert body["practice"]["total_attempts"] == 0
    assert body["recent_interviews"] == []


def test_demo_user_profile_is_flagged_demo(client, demo_headers):
    body = _profile(client, demo_headers)
    assert body["user"]["is_demo"] is True


def test_profile_mixes_full_and_single_round_runs(client):
    _, headers = _register(client)

    # (a) A standalone round-1 run, completed first.
    _, single_final = _play(client, headers, {"mode": "single", "target_round": 1})
    single_round1_score = single_final["round_summary"]["score"]

    # (b) A full interview, completed second.
    full_id, full_final = _play(client, headers, {"mode": "full"})
    full_round_scores = {
        r["round_number"]: r["score"] for r in full_final["final_report"]["rounds"]
    }

    body = _profile(client, headers)
    rounds = {r["round_number"]: r for r in body["rounds"]}

    round1 = rounds[1]
    assert round1["runs"] == 2
    expected_average = round((single_round1_score + full_round_scores[1]) / 2, 1)
    assert round1["average_score"] == expected_average
    assert round1["best_score"] == max(single_round1_score, full_round_scores[1])
    # The full interview finished last, so its round-1 score is the latest.
    assert round1["last_score"] == full_round_scores[1]

    for round_number in (2, 3, 4):
        assert rounds[round_number]["runs"] == 1
        assert rounds[round_number]["average_score"] == round(
            float(full_round_scores[round_number]), 1
        )
        assert rounds[round_number]["last_score"] == full_round_scores[round_number]

    assert body["rounds_attempted"] == 4
    assert body["readiness_complete"] is True
    expected_readiness = round(
        sum(r["average_score"] for r in body["rounds"]) / 4, 1
    )
    assert body["readiness_score"] == expected_readiness

    recent = body["recent_interviews"]
    assert len(recent) == 2
    # Newest first: the full interview was completed after the single run.
    assert recent[0]["id"] == full_id
    assert recent[0]["mode"] == "full"
    assert recent[1]["mode"] == "single"


def test_profile_practice_stats_from_attempts(client):
    _, headers = _register(client)
    question = load_questions()[0]
    topic = question["topic"]

    listed = client.get(
        "/api/questions", params={"topic": topic}, headers=headers
    ).json()
    match = next(q for q in listed if q["prompt"] == question["prompt"])

    scores = []
    for _ in range(2):
        resp = client.post(
            "/api/attempts",
            json={"question_id": match["id"], "answer_text": question["model_answer"]},
            headers=headers,
        )
        assert resp.status_code == 201, resp.text
        scores.append(resp.json()["score"])
    assert all(s >= 80 for s in scores)

    practice = _profile(client, headers)["practice"]
    assert practice["total_attempts"] == 2
    assert practice["overall_average"] == round(sum(scores) / len(scores), 1)
    assert practice["strongest_topic"] == topic
