def _register(client, email):
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123", "name": "Progress User"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_progress_starts_empty(client):
    headers = _register(client, "fresh@example.com")
    resp = client.get("/api/progress", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_attempts"] == 0
    assert body["overall_average"] is None
    assert body["weakest_topics"] == []
    assert all(t["attempts"] == 0 for t in body["topics"])


def test_history_and_progress_aggregation(client):
    headers = _register(client, "progress@example.com")
    questions = client.get("/api/questions", params={"topic": "Redis"}, headers=headers).json()
    assert questions

    scores = []
    for q in questions[:2]:
        resp = client.post(
            "/api/attempts",
            json={"question_id": q["id"], "answer_text": "cache aside ttl eviction redis"},
            headers=headers,
        )
        assert resp.status_code == 201
        scores.append(resp.json()["score"])

    history = client.get("/api/attempts", headers=headers)
    assert history.status_code == 200
    items = history.json()
    assert len(items) == 2
    assert all(i["topic"] == "Redis" for i in items)
    # Newest first.
    assert items[0]["id"] > items[1]["id"]

    detail = client.get(f"/api/attempts/{items[0]['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["answer_text"] == "cache aside ttl eviction redis"
    assert detail.json()["model_answer"]

    progress = client.get("/api/progress", headers=headers).json()
    assert progress["total_attempts"] == 2
    redis = next(t for t in progress["topics"] if t["topic"] == "Redis")
    assert redis["attempts"] == 2
    assert redis["average_score"] == round(sum(scores) / len(scores), 1)
    assert redis["best_score"] == max(scores)
    assert progress["overall_average"] == redis["average_score"]


def test_attempts_are_private_to_their_owner(client):
    owner = _register(client, "owner@example.com")
    other = _register(client, "other@example.com")
    q = client.get("/api/questions", headers=owner).json()[0]
    attempt_id = client.post(
        "/api/attempts",
        json={"question_id": q["id"], "answer_text": "mine"},
        headers=owner,
    ).json()["id"]

    assert client.get(f"/api/attempts/{attempt_id}", headers=other).status_code == 404
    assert client.get("/api/attempts", headers=other).json() == []
