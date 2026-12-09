"""Deterministic rubric scorer.

Used when no LLM API key is configured. It measures how much of each rubric
key point's vocabulary the candidate's answer actually covers:

- Text is normalized (lowercased, punctuation stripped, whitespace collapsed).
- Each rubric point carries a list of keyword phrases. A phrase may contain
  "|" separated alternatives (e.g. "treeify|red-black tree") — any one
  alternative counts as a match.
- A point counts as HIT when at least half of its keyword phrases are found
  in the answer (and at least one is found).
- Score = round(100 * hits / total points). Same input always produces the
  same output — the scorer is pure and deterministic.

This is keyword coverage, not understanding: it is intentionally simple and
transparent, and the UI labels results produced this way as rubric-scored.
"""

from __future__ import annotations

import re

_WORD_RE = re.compile(r"[^a-z0-9\s]")
_SPACE_RE = re.compile(r"\s+")


def normalize(text: str) -> str:
    text = text.lower()
    text = _WORD_RE.sub(" ", text)
    return _SPACE_RE.sub(" ", text).strip()


def _phrase_present(normalized_answer: str, phrase: str) -> bool:
    """True when the phrase (or any of its |-alternatives) appears as a
    contiguous sequence in the normalized answer."""
    for alternative in phrase.lower().split("|"):
        alternative = normalize(alternative)
        if not alternative:
            continue
        if f" {alternative} " in f" {normalized_answer} ":
            return True
    return False


def keyword_coverage(answer_text: str, keywords: list[str]) -> float:
    """Fraction of a rubric point's keyword phrases found in the answer."""
    if not keywords:
        return 0.0
    normalized = normalize(answer_text)
    found = sum(1 for kw in keywords if _phrase_present(normalized, kw))
    return found / len(keywords)


def _feedback(score: int, hit: list[str], missed: list[str]) -> str:
    if score >= 85:
        band = "Excellent — that answer covers nearly everything an interviewer is listening for."
    elif score >= 65:
        band = "Solid answer. A few key points would make it complete."
    elif score >= 40:
        band = "Partial answer — the shape is there, but important points are missing."
    elif score > 0:
        band = "A start, but most of the key points an interviewer expects are missing."
    else:
        band = "This answer didn't land on the rubric points yet — study the model answer and try again."

    parts = [band]
    if missed:
        parts.append("Focus next on: " + "; ".join(missed[:3]) + ".")
    if hit and missed:
        parts.append("You did cover: " + "; ".join(hit[:2]) + ".")
    return " ".join(parts)


def score_with_rubric(answer_text: str, rubric: list[dict]) -> dict:
    """Score an answer against a rubric. Returns the shared result shape:
    {score, hit_points, missed_points, feedback, mode}."""
    hit: list[str] = []
    missed: list[str] = []
    for item in rubric:
        coverage = keyword_coverage(answer_text, item.get("keywords", []))
        if coverage >= 0.5 and coverage > 0:
            hit.append(item["point"])
        else:
            missed.append(item["point"])

    score = round(100 * len(hit) / len(rubric)) if rubric else 0
    return {
        "score": score,
        "hit_points": hit,
        "missed_points": missed,
        "feedback": _feedback(score, hit, missed),
        "mode": "rubric",
    }
