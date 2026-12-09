"""Resume parsing and personalized-question generation.

Everything here is fully local and rules-based — no LLM, no network. A PDF
upload is reduced to a small snapshot (skills, experience years, roles,
projects, employers) and that snapshot drives a set of personalized
UserQuestion rows that the interview planner mixes into mock interviews.
"""

from __future__ import annotations

import re
from datetime import date
from io import BytesIO

from pypdf import PdfReader
from sqlalchemy.orm import Session

from .models import Question, UserQuestion


# --- PDF text extraction -----------------------------------------------------


def extract_text_from_pdf(data: bytes) -> str:
    """Extract the text of a PDF. Raises whatever pypdf raises on bad input."""
    reader = PdfReader(BytesIO(data))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return "\n".join(pages)


# --- Skill vocabulary ---------------------------------------------------------
#
# (skill name, aliases, bank topic or None). Detection is a case-insensitive
# word-boundary phrase search; the first phrase that matches (the skill name
# itself, then its aliases) marks the skill as present. Snapshot skills are
# reported in this vocabulary's order.

SKILL_VOCABULARY: list[tuple[str, list[str], str | None]] = [
    ("Java", [], "Java"),
    ("Spring Boot", ["Spring"], "Spring Boot"),
    ("Kafka", [], "Kafka"),
    ("Redis", [], "Redis"),
    ("SQL", [], "SQL"),
    ("PostgreSQL", ["Postgres"], "SQL"),
    ("MySQL", [], "SQL"),
    ("System Design", [], "System Design"),
    ("Microservices", [], "System Design"),
    ("DSA", ["Data Structures and Algorithms", "Data Structures & Algorithms"], "DSA"),
    ("Python", [], None),
    ("FastAPI", [], None),
    ("React", [], None),
    ("TypeScript", [], None),
    ("JavaScript", [], None),
    ("Docker", [], None),
    ("Kubernetes", [], None),
    ("AWS", ["Amazon Web Services"], None),
    ("Terraform", [], None),
    ("REST", ["RESTful", "REST API", "REST APIs"], None),
    ("JWT", [], None),
    ("GitHub Actions", [], None),
    ("CI/CD", ["CI CD", "Continuous Integration"], None),
    ("Prometheus", [], None),
    ("Grafana", [], None),
    ("pgvector", [], None),
    ("Hibernate", [], None),
    ("Maven", [], None),
    ("Git", [], None),
]


def _phrase_re(phrase: str) -> re.Pattern:
    # Word-boundary phrase match that tolerates punctuation inside the phrase
    # (e.g. "CI/CD") and at its edges.
    return re.compile(
        r"(?<![A-Za-z0-9])" + re.escape(phrase) + r"(?![A-Za-z0-9])",
        re.IGNORECASE,
    )


def _detect_skills(text: str) -> list[dict]:
    skills = []
    for name, aliases, topic in SKILL_VOCABULARY:
        for phrase in [name, *aliases]:
            if _phrase_re(phrase).search(text):
                skills.append({"skill": name, "topic": topic})
                break
    return skills


# --- Experience / date ranges --------------------------------------------------

_MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}
_MONTH_PATTERN = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|"
    r"Dec(?:ember)?)"
)
_DATE_PATTERN = rf"(?:{_MONTH_PATTERN}\s+)?\d{{4}}"
_RANGE_RE = re.compile(
    rf"(?P<start>{_DATE_PATTERN})\s*(?:-|–|—|to)\s*"
    rf"(?P<end>{_DATE_PATTERN}|Present|Current)",
    re.IGNORECASE,
)
_YEAR_RE = re.compile(r"\d{4}")
_MONTH_NAME_RE = re.compile(r"[A-Za-z]+")


def _parse_date_token(token: str, is_end: bool) -> tuple[int, int]:
    """Parse 'Jan 2020' / '2020' / 'Present' into a (year, month) pair.
    Bare years resolve to January for a start and December for an end."""
    token = token.strip()
    if token.lower() in ("present", "current"):
        today = date.today()
        return today.year, today.month
    year = int(_YEAR_RE.search(token).group())
    month_match = _MONTH_NAME_RE.search(token)
    if month_match:
        month = _MONTHS.get(month_match.group().lower())
        if month:
            return year, month
    return year, 12 if is_end else 1


def _experience_years(text: str) -> float | None:
    spans: set[tuple[int, int, int, int]] = set()
    total_months = 0
    for match in _RANGE_RE.finditer(text):
        start = _parse_date_token(match.group("start"), is_end=False)
        end = _parse_date_token(match.group("end"), is_end=True)
        key = (start[0], start[1], end[0], end[1])
        if key in spans:
            continue  # identical range repeated (e.g. header + body) — count once
        spans.add(key)
        months = (end[0] - start[0]) * 12 + (end[1] - start[1])
        if months > 0:
            total_months += months
    if not spans:
        return None
    return round(total_months / 12, 1)


# --- Roles ---------------------------------------------------------------------

_ROLE_TITLES = [
    "Software Engineer",
    "Back End Developer",
    "Backend Developer",
    "Full Stack Developer",
    "Full-Stack Developer",
    "Data Engineer",
    "Java Developer",
    "Senior Software Engineer",
    "Software Developer",
    "Platform Engineer",
    "DevOps Engineer",
]


def _extract_roles(lines: list[str]) -> list[str]:
    roles: list[str] = []
    # Longest titles first so "Senior Software Engineer" wins over the
    # "Software Engineer" substring inside it.
    titles = sorted(_ROLE_TITLES, key=len, reverse=True)
    for line in lines:
        lowered = line.lower()
        for title in titles:
            if title.lower() in lowered:
                if title not in roles:
                    roles.append(title)
                break
        if len(roles) >= 5:
            break
    return roles[:5]


# --- Employers -----------------------------------------------------------------

_BULLET_CHARS = " \t•·-*–—|,"


def _employer_candidate_ok(candidate: str) -> bool:
    if not 2 <= len(candidate) <= 60:
        return False
    if not any(ch.isupper() for ch in candidate):
        return False
    lowered = candidate.lower()
    if "http" in lowered or "@" in candidate:
        return False
    if any(title.lower() in lowered for title in _ROLE_TITLES):
        return False
    for name, aliases, _topic in SKILL_VOCABULARY:
        for phrase in [name, *aliases]:
            if _phrase_re(phrase).search(candidate):
                return False
    return True


def _employer_from_text(text: str) -> str | None:
    """Try each comma/pipe-separated segment of `text` as an employer name."""
    for segment in re.split(r"[,|]", text):
        candidate = segment.strip(_BULLET_CHARS).strip()
        if _employer_candidate_ok(candidate):
            return candidate
    return None


def _extract_employers(lines: list[str]) -> list[str]:
    employers: list[str] = []
    previous_nonempty = ""
    for line in lines:
        match = _RANGE_RE.search(line)
        if match:
            # (a) the text on the same line before the range, then
            # (b) the previous non-empty line.
            candidate = _employer_from_text(line[: match.start()])
            if candidate is None and previous_nonempty:
                candidate = _employer_from_text(previous_nonempty)
            if candidate is not None and candidate not in employers:
                employers.append(candidate)
            if len(employers) >= 5:
                break
        if line.strip():
            previous_nonempty = line
    return employers[:5]


# --- Projects ------------------------------------------------------------------

_SECTION_WORDS = ["experience", "education", "skills", "summary", "certifications"]
_PROJECT_SEPARATORS = ["—", "–", "|", ":", " - "]


def _is_section_line(stripped: str) -> bool:
    lowered = stripped.rstrip(":").strip().lower()
    return any(
        lowered == word or lowered.startswith(word + " ") or lowered.startswith(word + ":")
        for word in _SECTION_WORDS
    )


def _looks_like_heading(stripped: str) -> bool:
    if _is_section_line(stripped):
        return True
    if stripped.endswith(":"):
        return True
    return len(stripped) <= 40 and (stripped.istitle() or stripped.isupper())


def _extract_projects(lines: list[str]) -> list[str]:
    start = None
    for index, line in enumerate(lines):
        if line.strip().lower() in ("project", "projects", "project:", "projects:"):
            start = index
            break
    if start is None:
        return []

    projects: list[str] = []
    seen_blank = False
    for line in lines[start + 1 :]:
        stripped = line.strip()
        if not stripped:
            seen_blank = True
            continue
        if _is_section_line(stripped):
            break
        if seen_blank and _looks_like_heading(stripped):
            break
        seen_blank = False
        name = stripped.lstrip("•·-* ").strip()
        for separator in _PROJECT_SEPARATORS:
            if separator in name:
                name = name.split(separator)[0].strip()
        if 2 <= len(name) <= 60 and name not in projects:
            projects.append(name)
        if len(projects) >= 5:
            break
    return projects[:5]


# --- Snapshot --------------------------------------------------------------------


def extract_snapshot(text: str) -> dict:
    lines = text.splitlines()
    return {
        "skills": _detect_skills(text),
        "experience_years": _experience_years(text),
        "roles": _extract_roles(lines),
        "projects": _extract_projects(lines),
        "employers": _extract_employers(lines),
    }


# --- Personalized questions ------------------------------------------------------

GENERIC_SKILL_RUBRIC = [
    {
        "point": "Names the project and the context they used it in",
        "keywords": ["project", "worked on|built"],
    },
    {
        "point": "Explains what they actually built with it",
        "keywords": ["built|developed|implemented"],
    },
    {
        "point": "Describes a hard problem it helped solve",
        "keywords": ["problem|challenge", "solved|debugged|fixed"],
    },
    {
        "point": "Names a trade-off they weighed",
        "keywords": ["trade-off|tradeoff|considered|chose"],
    },
    {
        "point": "Closes with a concrete outcome",
        "keywords": ["result|outcome|improved|reduced|shipped"],
    },
]

PROJECT_RUBRIC = [
    {
        "point": "Sets the context and their own role",
        "keywords": ["my role|responsible for|owned"],
    },
    {
        "point": "Explains what made the problem hard",
        "keywords": ["hard|difficult|complex|challenging"],
    },
    {
        "point": "Walks through the technical approach in depth",
        "keywords": ["approach|design|architecture|implemented"],
    },
    {
        "point": "Names the trade-offs that were considered",
        "keywords": ["trade-off|tradeoff|alternative|considered"],
    },
    {
        "point": "Closes with the outcome and its impact",
        "keywords": ["outcome|result|impact|improved"],
    },
]

MAX_SKILL_QUESTIONS = 6
MAX_PROJECT_QUESTIONS = 3


def _borrow_rubric(db: Session, topic: str) -> list[dict]:
    """Borrow up to 5 rubric points from a bank topic's questions (medium
    difficulty first), topping up with the generic skill rubric when the
    topic yields fewer than 3 points."""
    questions = db.query(Question).filter(Question.topic == topic).all()
    questions.sort(key=lambda q: 0 if q.difficulty == "medium" else 1)

    borrowed: list[dict] = []
    seen_points: set[str] = set()
    for question in questions:
        for item in question.rubric or []:
            if item["point"] in seen_points:
                continue
            seen_points.add(item["point"])
            borrowed.append({"point": item["point"], "keywords": list(item["keywords"])})
            if len(borrowed) >= 5:
                break
        if len(borrowed) >= 5:
            break

    if len(borrowed) < 3:
        for item in GENERIC_SKILL_RUBRIC:
            if len(borrowed) >= 5:
                break
            if item["point"] not in seen_points:
                seen_points.add(item["point"])
                borrowed.append({"point": item["point"], "keywords": list(item["keywords"])})
    return borrowed


def _skill_model_answer(skill: str) -> str:
    return (
        f"Use this as a framework, in your own words and from your own experience: "
        f"name the project and your role in it, say what you built with {skill} and "
        f"why it was the right tool, describe the hardest problem it helped you "
        f"solve, name one trade-off you weighed, and close with the outcome. "
        f"A strong answer sounds like: 'On a project where I owned a core service, "
        f"we used {skill} to handle a central part of the system. The hard part was "
        f"a problem that only showed up under real load; I worked through it step "
        f"by step until it held up, and the result was a system the team could rely "
        f"on.' Replace every detail with your own — interviewers can tell a lived "
        f"story from a borrowed one."
    )


_PROJECT_MODEL_ANSWER = (
    "Use this as a framework, in your own words and from your own experience: "
    "start with the context — what the project was and what your role was. Then "
    "explain what made the problem genuinely hard: a scale limit, a subtle bug, "
    "a tight constraint. Walk through your technical approach step by step, name "
    "the trade-offs you considered and why you chose the path you did, and close "
    "with the outcome — what shipped and what measurably improved. Specifics from "
    "your own work matter more than polish."
)


def generate_personalized_questions(db: Session, user_id: int, snapshot: dict) -> int:
    """Regenerate the user's personalized questions from a resume snapshot.

    Deletes the user's existing UserQuestion rows first. Adds (but does not
    commit) the new rows and returns how many were created.
    """
    db.query(UserQuestion).filter(UserQuestion.user_id == user_id).delete()
    db.flush()

    created = 0

    skills = snapshot.get("skills", [])
    # Skills backed by a bank topic first, then the rest — snapshot order
    # (vocabulary order) is preserved within each group.
    ordered_skills = [s for s in skills if s.get("topic")] + [
        s for s in skills if not s.get("topic")
    ]
    for entry in ordered_skills[:MAX_SKILL_QUESTIONS]:
        skill = entry["skill"]
        topic = entry.get("topic")
        if topic:
            rubric = _borrow_rubric(db, topic)
        else:
            rubric = [
                {"point": item["point"], "keywords": list(item["keywords"])}
                for item in GENERIC_SKILL_RUBRIC
            ]
        db.add(
            UserQuestion(
                user_id=user_id,
                kind="skill",
                topic=topic or "Personalized",
                difficulty="medium",
                prompt=(
                    f"Your resume lists {skill}. Walk me through how you have used "
                    f"{skill} in a real project — what did you build with it, and "
                    f"what problems did it solve?"
                ),
                rubric=rubric,
                model_answer=_skill_model_answer(skill),
            )
        )
        created += 1

    names: list[str] = []
    for name in snapshot.get("projects", []) + snapshot.get("employers", []):
        if name not in names:
            names.append(name)
    for name in names[:MAX_PROJECT_QUESTIONS]:
        db.add(
            UserQuestion(
                user_id=user_id,
                kind="project",
                topic="Personalized",
                difficulty="medium",
                prompt=(
                    f"Your resume mentions {name}. What was the hardest technical "
                    f"problem you faced there, and how did you solve it?"
                ),
                rubric=[
                    {"point": item["point"], "keywords": list(item["keywords"])}
                    for item in PROJECT_RUBRIC
                ],
                model_answer=_PROJECT_MODEL_ANSWER,
            )
        )
        created += 1

    db.flush()
    return created
