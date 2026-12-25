"""LLM scoring adapter.

Provider-agnostic: talks to any OpenAI-compatible chat-completions endpoint,
configured purely through environment variables (LLM_API_KEY, LLM_MODEL,
LLM_BASE_URL). Returns the same result shape as the rubric scorer, or None
when the provider is unreachable or returns unusable output — the caller
then falls back to deterministic rubric scoring.
"""

from __future__ import annotations

import json
import logging

import httpx

from ..config import settings

_log = logging.getLogger("interview_coach.scoring")

_SYSTEM_PROMPT = (
    "You are a strict but fair technical interviewer. You score a candidate's "
    "answer against a rubric of key points. Respond with JSON only."
)


def _user_prompt(question_prompt: str, rubric: list[dict], answer_text: str) -> str:
    points = "\n".join(f"{i}. {item['point']}" for i, item in enumerate(rubric))
    return (
        f"Interview question:\n{question_prompt}\n\n"
        f"Rubric key points (indexed):\n{points}\n\n"
        f"Candidate's answer:\n{answer_text}\n\n"
        "Decide, for each rubric point, whether the candidate's answer "
        "substantively covers it (paraphrases count; keyword stuffing without "
        "meaning does not). Respond with exactly this JSON shape:\n"
        '{"hit_indices": [0, 2], "feedback": "2-4 sentences of specific, '
        'actionable feedback"}\n'
        "hit_indices lists the indexes of the rubric points the answer covers."
    )


def score_with_llm(question_prompt: str, answer_text: str, rubric: list[dict]) -> dict | None:
    if not settings.llm_api_key:
        return None

    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": settings.llm_model,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": _user_prompt(question_prompt, rubric, answer_text)},
        ],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"}

    try:
        with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
            response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        hit_indices = {int(i) for i in parsed["hit_indices"]}
        feedback = str(parsed["feedback"]).strip()
    except httpx.HTTPStatusError as exc:
        # Never log the response body, the prompt or the key.
        _log.warning("llm_scoring_failed reason=http_error status=%s", exc.response.status_code)
        return None
    except httpx.HTTPError as exc:
        _log.warning("llm_scoring_failed reason=transport_error kind=%s", type(exc).__name__)
        return None
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        _log.warning("llm_scoring_failed reason=invalid_response kind=%s", type(exc).__name__)
        return None

    hit = [item["point"] for i, item in enumerate(rubric) if i in hit_indices]
    missed = [item["point"] for i, item in enumerate(rubric) if i not in hit_indices]
    score = round(100 * len(hit) / len(rubric)) if rubric else 0
    return {
        "score": score,
        "hit_points": hit,
        "missed_points": missed,
        "feedback": feedback or "Scored by the configured AI model.",
        "mode": "llm",
    }
