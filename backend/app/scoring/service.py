from __future__ import annotations

from dataclasses import dataclass

from ..config import settings
from .fallback import score_with_rubric
from .llm import score_with_llm


@dataclass
class ScoreResult:
    score: int
    hit_points: list[str]
    missed_points: list[str]
    feedback: str
    mode: str  # "llm" | "rubric"


def score_answer(question_prompt: str, answer_text: str, rubric: list[dict]) -> ScoreResult:
    """Score an answer. Uses the LLM adapter when a key is configured and the
    provider returns a usable verdict; otherwise uses the deterministic
    rubric matcher. The returned `mode` says which one actually ran."""
    if settings.llm_api_key:
        result = score_with_llm(question_prompt, answer_text, rubric)
        if result is not None:
            return ScoreResult(**result)
    return ScoreResult(**score_with_rubric(answer_text, rubric))
