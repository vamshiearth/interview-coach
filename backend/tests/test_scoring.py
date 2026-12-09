from app.scoring.fallback import keyword_coverage, score_with_rubric

RUBRIC = [
    {"point": "Backed by a hash function and buckets", "keywords": ["hash function", "bucket|buckets", "hash code|hashcode"]},
    {"point": "Collisions resolved by chaining or a tree", "keywords": ["collision|collisions", "linked list|chaining", "red-black tree|treeify"]},
    {"point": "Load factor triggers resize and rehashing", "keywords": ["load factor", "resize|resizing", "rehash|rehashing"]},
    {"point": "Average O(1) lookup, O(n) worst case", "keywords": ["o(1)", "constant time", "worst case"]},
]

STRONG_ANSWER = (
    "A HashMap uses a hash function on the key's hash code to pick a bucket in an array. "
    "When two keys land in the same bucket there is a collision, resolved first by chaining "
    "with a linked list and later by converting to a red-black tree. When the load factor "
    "passes the threshold the map will resize and rehash all entries. Lookup is O(1) constant "
    "time on average, degrading to O(n) in the worst case."
)


def test_strong_answer_scores_high():
    result = score_with_rubric(STRONG_ANSWER, RUBRIC)
    assert result["mode"] == "rubric"
    assert result["score"] == 100
    assert result["missed_points"] == []
    assert len(result["hit_points"]) == 4


def test_empty_answer_scores_zero():
    result = score_with_rubric("I don't know.", RUBRIC)
    assert result["score"] == 0
    assert result["hit_points"] == []
    assert len(result["missed_points"]) == 4


def test_scoring_is_deterministic():
    first = score_with_rubric(STRONG_ANSWER, RUBRIC)
    second = score_with_rubric(STRONG_ANSWER, RUBRIC)
    assert first == second


def test_partial_answer_scores_between():
    result = score_with_rubric("It uses a hash function and buckets.", RUBRIC)
    assert 0 < result["score"] < 100


def test_keyword_coverage_alternatives_and_case():
    # Case-insensitive and |-alternatives both match.
    assert keyword_coverage("The entries TREEIFY when the bin grows", ["red-black tree|treeify"]) == 1.0
    assert keyword_coverage("nothing relevant here", ["load factor"]) == 0.0


def test_attempt_submission_uses_rubric_mode_and_is_deterministic(client, auth_headers):
    question = client.get("/api/questions", headers=auth_headers).json()[0]
    payload = {"question_id": question["id"], "answer_text": "A short answer.", "time_taken_seconds": 42}

    first = client.post("/api/attempts", json=payload, headers=auth_headers)
    assert first.status_code == 201, first.text
    body = first.json()
    assert body["scoring_mode"] == "rubric"
    assert 0 <= body["score"] <= 100
    assert body["model_answer"]  # model answer revealed after the attempt
    assert set(body["hit_points"]) | set(body["missed_points"])

    second = client.post("/api/attempts", json=payload, headers=auth_headers)
    assert second.status_code == 201
    assert second.json()["score"] == body["score"]
    assert second.json()["hit_points"] == body["hit_points"]
    assert second.json()["missed_points"] == body["missed_points"]


def test_attempt_unknown_question_404(client, auth_headers):
    resp = client.post(
        "/api/attempts",
        json={"question_id": 999999, "answer_text": "answer"},
        headers=auth_headers,
    )
    assert resp.status_code == 404
