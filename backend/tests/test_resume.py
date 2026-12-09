"""Tests for the resume-personalization API (/api/profile/resume).

Uploading a PDF resume produces a snapshot (skills, experience, roles,
projects, employers) and generates personalized interview questions that
then surface inside interview sessions. The extracted text itself must
never be returned by the API.

The database is shared across the whole suite, so every test registers a
fresh user. The fixture PDFs are minimal one-page documents built by hand
below — just enough structure (with correct xref offsets) for pypdf to
extract the text stream.
"""

import uuid

JUNK_ANSWER = "I don't know, I would have to look that up."

RESUME_LINES = [
    "Alex Carter",
    "Software Engineer",
    "Experience",
    "Back End Developer, Acme Corp, Jan 2021 - Mar 2023",
    "Built REST APIs with Java, Spring Boot and PostgreSQL. Used Kafka for events.",
    "Projects",
    "ShopStack - a storefront platform built with React and TypeScript",
    "Skills: Java, Spring Boot, Kafka, Redis, PostgreSQL, React, TypeScript, Docker",
]

SECOND_RESUME_LINES = [
    "Sam Lee",
    "Software Engineer",
    "Skills: Python, FastAPI",
]


def _register(client):
    email = f"resume-{uuid.uuid4().hex[:12]}@example.com"
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123", "name": "Resume User"},
    )
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _escape_pdf_text(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _make_pdf(lines):
    """Build a minimal valid one-page PDF whose text pypdf can extract."""
    stream_lines = ["BT /F1 11 Tf 50 750 Td 14 TL"]
    for i, line in enumerate(lines):
        stream_lines.append(f"({_escape_pdf_text(line)}) Tj")
        if i < len(lines) - 1:
            stream_lines.append("T*")
    stream_lines.append("ET")
    stream = "\n".join(stream_lines).encode("latin-1")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode("ascii") + obj + b"\nendobj\n"
    xref_pos = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode("ascii")
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode("ascii")
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n"
    ).encode("ascii")
    return bytes(out)


def _upload(client, headers, pdf_bytes, filename="resume.pdf"):
    return client.post(
        "/api/profile/resume",
        files={"file": (filename, pdf_bytes, "application/pdf")},
        headers=headers,
    )


def _upload_fixture(client, headers):
    resp = _upload(client, headers, _make_pdf(RESUME_LINES))
    assert resp.status_code == 200, resp.text
    return resp.json()


def _assert_no_extracted_text(payload):
    """Recursively assert the extracted resume text is never exposed."""
    if isinstance(payload, dict):
        assert "extracted_text" not in payload
        for value in payload.values():
            _assert_no_extracted_text(value)
    elif isinstance(payload, list):
        for item in payload:
            _assert_no_extracted_text(item)


def _start_full(client, headers):
    resp = client.post("/api/interviews", json={"mode": "full"}, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_upload_requires_auth(client):
    pdf_bytes = _make_pdf(RESUME_LINES)
    resp = client.post(
        "/api/profile/resume",
        files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert resp.status_code == 401
    assert client.get("/api/profile/resume").status_code == 401
    assert client.delete("/api/profile/resume").status_code == 401


def test_upload_rejects_non_pdf_and_oversize(client):
    headers = _register(client)

    resp = _upload(client, headers, b"just some plain text", filename="resume.txt")
    assert resp.status_code == 422, resp.text

    oversize = b"%PDF-1.4\n" + b"x" * (5 * 1024 * 1024 + 1)
    resp = _upload(client, headers, oversize)
    assert resp.status_code == 422, resp.text

    # Neither rejected upload left a resume behind.
    resp = client.get("/api/profile/resume", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["has_resume"] is False


def test_upload_fixture_pdf_builds_snapshot_and_questions(client):
    headers = _register(client)
    body = _upload_fixture(client, headers)

    assert body["has_resume"] is True
    assert body["filename"] == "resume.pdf"
    assert body["uploaded_at"]

    snapshot = body["snapshot"]
    skill_names = {entry["skill"] for entry in snapshot["skills"]}
    assert {"Java", "Spring Boot", "Kafka"} <= skill_names
    assert snapshot["experience_years"] is not None
    assert snapshot["experience_years"] >= 2
    assert "Back End Developer" in snapshot["roles"] or (
        "Software Engineer" in snapshot["roles"]
    )
    # At least one named project/employer detection must have landed.
    assert "ShopStack" in snapshot["projects"] or "Acme Corp" in snapshot["employers"]

    assert body["personalized_question_count"] >= 2
    _assert_no_extracted_text(body)


def test_get_resume_after_upload_matches(client):
    headers = _register(client)
    uploaded = _upload_fixture(client, headers)

    resp = client.get("/api/profile/resume", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["has_resume"] is True
    assert body["filename"] == uploaded["filename"]
    assert body["personalized_question_count"] == uploaded["personalized_question_count"]
    _assert_no_extracted_text(body)

    summary = client.get("/api/profile/summary", headers=headers)
    assert summary.status_code == 200, summary.text
    summary = summary.json()
    assert summary["has_resume"] is True
    assert summary["personalized_question_count"] == uploaded["personalized_question_count"]


def test_personalized_questions_reach_the_interview(client):
    headers = _register(client)
    _upload_fixture(client, headers)

    session = _start_full(client, headers)
    first = session["next_question"]
    assert first is not None
    # A project/employer was detected, so a personalized project question
    # opens Round 1 of a full interview.
    assert first["personalized"] is True
    assert "Your resume mentions" in first["prompt"]

    # Play through Round 1 (4 questions) with junk answers, collecting
    # every Round 2 question as it becomes current.
    round2_personalized = []
    for _ in range(20):
        state = client.get(f"/api/interviews/{session['id']}", headers=headers)
        assert state.status_code == 200, state.text
        next_question = state.json()["next_question"]
        assert next_question is not None, "session ended before Round 3"
        if next_question["round_number"] == 3:
            break
        if next_question["round_number"] == 2:
            round2_personalized.append(next_question["personalized"])
        resp = client.post(
            f"/api/interviews/{session['id']}/answer",
            json={"question_id": next_question["id"], "answer_text": JUNK_ANSWER},
            headers=headers,
        )
        assert resp.status_code == 200, resp.text
    else:
        raise AssertionError("never reached Round 3")

    assert len(round2_personalized) == 4
    assert any(round2_personalized), "no personalized question appeared in Round 2"


def test_other_users_see_no_resume_or_personalized_questions(client):
    headers_a = _register(client)
    _upload_fixture(client, headers_a)

    headers_b = _register(client)
    resp = client.get("/api/profile/resume", headers=headers_b)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["has_resume"] is False
    assert body["personalized_question_count"] == 0
    _assert_no_extracted_text(body)

    session = _start_full(client, headers_b)
    assert session["next_question"] is not None
    assert session["next_question"]["personalized"] is False


def test_reupload_replaces_resume_and_questions(client):
    headers = _register(client)
    first = _upload_fixture(client, headers)
    assert first["personalized_question_count"] >= 2

    resp = _upload(client, headers, _make_pdf(SECOND_RESUME_LINES))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["has_resume"] is True
    assert body["personalized_question_count"] >= 1

    resp = client.get("/api/profile/resume", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["has_resume"] is True
    assert resp.json()["personalized_question_count"] == body["personalized_question_count"]


def test_delete_removes_resume_and_personalized_questions(client):
    headers = _register(client)
    _upload_fixture(client, headers)

    resp = client.delete("/api/profile/resume", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["has_resume"] is False

    resp = client.get("/api/profile/resume", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["has_resume"] is False
    assert body["personalized_question_count"] == 0

    summary = client.get("/api/profile/summary", headers=headers)
    assert summary.status_code == 200, summary.text
    assert summary.json()["has_resume"] is False
    assert summary.json()["personalized_question_count"] == 0

    session = _start_full(client, headers)
    assert session["next_question"] is not None
    assert session["next_question"]["personalized"] is False
