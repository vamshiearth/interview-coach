"""The AI scoring path, using a fake provider. No network calls are made."""

import json
import logging

import httpx
import pytest

from app.config import settings
from app.scoring import llm
from app.scoring.service import score_answer

RUBRIC = [
    {"point": "Uses buckets", "keywords": ["bucket|buckets"]},
    {"point": "Handles collisions", "keywords": ["collision|collisions"]},
]
ANSWER = "It uses buckets."
FAKE_KEY = "fake-key-for-tests"


@pytest.fixture
def provider(monkeypatch):
    """Route the adapter's HTTP client to a handler chosen by the test."""
    monkeypatch.setattr(settings, "llm_api_key", FAKE_KEY)
    real_client = httpx.Client

    def use(handler):
        monkeypatch.setattr(
            llm.httpx,
            "Client",
            lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
        )

    return use


def _reply(content: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def test_valid_model_reply_is_used(provider):
    provider(lambda request: _reply(json.dumps({"hit_indices": [0], "feedback": "Good start."})))

    result = score_answer("How does a HashMap work?", ANSWER, RUBRIC)

    assert result.mode == "llm"
    assert result.score == 50
    assert result.hit_points == ["Uses buckets"]
    assert result.missed_points == ["Handles collisions"]


def test_index_outside_the_rubric_is_ignored(provider):
    provider(lambda request: _reply(json.dumps({"hit_indices": [0, 99], "feedback": "ok"})))

    assert score_answer("q", ANSWER, RUBRIC).score == 50


def _timeout(request):
    raise httpx.ReadTimeout("too slow", request=request)


@pytest.mark.parametrize(
    ("handler", "reason"),
    [
        (lambda request: httpx.Response(429, text="slow down"), "reason=http_error status=429"),
        (_timeout, "reason=transport_error kind=ReadTimeout"),
        (lambda request: _reply("not json"), "reason=invalid_response"),
        (lambda request: _reply(json.dumps({"feedback": "no indices"})), "reason=invalid_response"),
        (lambda request: httpx.Response(200, json={"choices": []}), "reason=invalid_response"),
    ],
)
def test_failure_falls_back_to_the_rubric_and_is_logged(provider, caplog, handler, reason):
    provider(handler)

    with caplog.at_level(logging.WARNING, logger="interview_coach.scoring"):
        result = score_answer("q", ANSWER, RUBRIC)

    assert result.mode == "rubric"
    assert result.score == 50
    assert reason in caplog.text
    # Logs must not leak the key or what the user said.
    assert FAKE_KEY not in caplog.text
    assert ANSWER not in caplog.text
