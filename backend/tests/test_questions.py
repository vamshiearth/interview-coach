EXPECTED_TOPICS = {
    "Java",
    "DSA",
    "SQL",
    "Spring Boot",
    "Kafka",
    "Redis",
    "System Design",
    "HR Introduction",
    "Closing",
}


def test_question_bank_is_seeded(client, auth_headers):
    resp = client.get("/api/questions", headers=auth_headers)
    assert resp.status_code == 200
    questions = resp.json()
    assert len(questions) >= 30
    topics = {q["topic"] for q in questions}
    assert topics == EXPECTED_TOPICS
    # List view must not leak rubric or model answers.
    for q in questions:
        assert set(q.keys()) == {"id", "topic", "difficulty", "prompt"}
        assert q["difficulty"] in {"easy", "medium", "hard"}


def test_question_filters(client, auth_headers):
    resp = client.get("/api/questions", params={"topic": "Kafka"}, headers=auth_headers)
    assert resp.status_code == 200
    kafka = resp.json()
    assert len(kafka) >= 4
    assert all(q["topic"] == "Kafka" for q in kafka)

    resp = client.get("/api/questions", params={"difficulty": "hard"}, headers=auth_headers)
    assert resp.status_code == 200
    assert all(q["difficulty"] == "hard" for q in resp.json())

    resp = client.get("/api/questions", params={"difficulty": "extreme"}, headers=auth_headers)
    assert resp.status_code == 422


def test_get_single_question(client, auth_headers):
    questions = client.get("/api/questions", headers=auth_headers).json()
    qid = questions[0]["id"]
    resp = client.get(f"/api/questions/{qid}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["id"] == qid
    assert client.get("/api/questions/999999", headers=auth_headers).status_code == 404


def test_topics_endpoint_reports_counts(client, auth_headers):
    resp = client.get("/api/topics", headers=auth_headers)
    assert resp.status_code == 200
    topics = {t["topic"]: t for t in resp.json()}
    assert set(topics.keys()) == EXPECTED_TOPICS
    assert all(t["question_count"] >= 4 for t in topics.values())
