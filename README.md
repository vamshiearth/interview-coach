# Interview Coach

**Practice technical interviews out loud — get scored against the rubric an interviewer is actually listening for.**

Interview Coach is a full-stack web app for software engineers preparing for technical interviews. Pick a topic, get a question, answer it by voice or by typing, and immediately see a score broken down by key point: what you covered, what you missed, and a model answer to learn from. Attempts are saved, and a progress view tracks your average per topic and flags the areas that need work.

When you're ready for the real thing, **Real Interview** mode runs a simulated live interview: the app speaks each question aloud, listens to your spoken answer, and walks you through four rounds of rising difficulty — HR & Introduction, Technical Core, Technical Deep Dive, and Closing & Offer. Every round ends with your score, the mistakes you made, and concrete improvements to work on. Your **Profile** tracks mastery round by round, across full interviews and standalone round practice, and rolls it into one Interview Readiness score. Upload your resume and the app generates personalized questions from your own experience and deals them into your interview rounds first.

> Reading about HashMaps isn't practice. Answering "how does a HashMap work internally?" out loud, against a timer, and finding out you never mentioned the load factor — that's practice.

## The problem

Interview preparation is usually passive: videos, articles, flashcards. The failure mode in real interviews is different — candidates *know* the material but don't say the specific points interviewers score against, and they find out only after the interview. Interview Coach closes that loop: every question carries an explicit rubric of key points, every answer is scored against it, and weak topics surface over time instead of staying invisible.

## Features

- **Question bank** — 49 questions across 9 topics (Java, DSA, SQL, Spring Boot, Kafka, Redis, System Design, plus HR Introduction and Closing for the interview rounds), each with a difficulty level, a rubric of 4–7 key points, and a model answer. Project questions are drawn from real systems (a CPQ approval platform, a multi-tenant SaaS) rather than invented scenarios.
- **Voice or typed answers** — answer by speaking (browser Web Speech API, no paid speech service) or by typing. A session timer keeps the pressure realistic.
- **Rubric scoring with a full breakdown** — an overall score, the key points you hit, the ones you missed, short feedback, and the model answer revealed after each attempt.
- **Two scoring modes, honestly labelled** — see "How scoring works" below. The app always tells you which mode scored your answer.
- **History** — every attempt is saved with its score and breakdown; revisit any past attempt in full.
- **Progress tracking** — per-topic attempts, average and best scores, and automatic flagging of weak topics (topics you've tried at least twice that still average under 60).
- **Real Interview mode** — a simulated live interview in 4 rounds of rising difficulty (Round 1 HR & Introduction · Easy, Round 2 Technical Core · Medium, Round 3 Technical Deep Dive · Hard, Round 4 Closing & Offer · Easy–Medium). The app **speaks each question aloud** (browser speech synthesis) and listens to your spoken answer (speech recognition, with typing always available). After every round you get a round summary: your score, your strongest answer, **the mistakes you made** (the key points you missed, listed plainly), and **improvements to work on** — concrete next steps derived from those missed points. A full interview ends with a final report: per-round scores, an overall score, and a verdict.
- **Standalone round practice** — replay any single round on its own, as many times as you like, until the score climbs. Standalone runs are recorded against that round exactly like full-interview rounds.
- **Profile & Interview Readiness** — your profile shows per-round mastery (runs, average, best, most recent score, and a plain proficiency label from "Not attempted yet" to "Clearing it") aggregated across full interviews *and* standalone round practice, plus an overall Interview Readiness score — the average of your per-round averages, complete once you've attempted all four rounds.
- **Resume personalization** — upload your resume (PDF) and the app detects your skills, experience, roles, and projects, generates **personalized questions** from them ("Your resume lists Kafka — walk me through how you used it…"), and deals those questions into your Real Interview rounds first. Personalized questions are labelled "Personalized" wherever they appear. Parsing is fully local and rules-based (see "Resume parsing & privacy").
- **Public landing page** — signed-out visitors get a proper landing page explaining the rounds, the features, and the demo account; signed-in users go straight into the app.
- **Accounts** — JWT authentication with bcrypt password hashing, plus a seeded demo account (below).

## How scoring works

Interview Coach has two scoring engines behind one adapter, and the result of every attempt records which one ran (`scoring_mode`):

1. **AI scoring (`llm`)** — when an LLM API key is configured (`LLM_API_KEY`), answers are sent to any OpenAI-compatible chat endpoint (`LLM_MODEL`, `LLM_BASE_URL`) with the question's rubric. The model judges which rubric points the answer substantively covers and writes specific feedback. If the provider is unreachable or returns unusable output, the attempt transparently falls back to mode 2.
2. **Rubric scoring (`rubric`)** — the default when no key is configured. A deterministic matcher normalizes the answer and checks coverage of each rubric point's key phrases (with synonym alternatives, e.g. `treeify|red-black tree`). A point counts as covered when at least half of its key phrases appear. Same answer + same question always produces the same score.

Rubric mode measures keyword coverage, not understanding — it is simple on purpose, it is deterministic and testable, and the UI labels its results as rubric-scored rather than pretending an AI graded them.

## Real Interview: voice in, voice out

Real Interview speaks its questions with the browser's built-in **speech synthesis** (`speechSynthesis`, a natural en-US voice when one is available) and hears answers with the browser's built-in **speech recognition** — the same Web Speech API used for voice answers in Practice. No audio is sent to a paid speech service by this app; if your browser doesn't support speech recognition, typing works for every question. Answers in an interview are scored by exactly the same pipeline as Practice (LLM when configured, rubric otherwise, always labelled).

## Resume parsing & privacy

Resume parsing is **fully local and rules-based** — a PDF is read with `pypdf` and a snapshot is extracted with pattern matching (a skills vocabulary drawn from the question bank, date-range arithmetic for an experience estimate, and line heuristics for roles, employers, and projects, all labelled "detected" because they are best-effort). No LLM is involved, so personalization works with no AI key configured. The personalized questions are **template- and rules-generated** from that snapshot — skill rubrics are borrowed from the matching bank topic — and are labelled "Personalized" in the UI; they are not human-written. Your extracted resume text is stored against your account only, is never returned by any API endpoint (only the structured snapshot is), and is never visible to other users. Deleting your resume from your Profile also deletes every personalized question generated from it.

## Architecture

```text
React / TypeScript (Vite)          FastAPI (Python)                PostgreSQL
┌───────────────────────┐         ┌──────────────────────┐         ┌──────────────┐
│ Landing / Practice UI │  /api   │ Auth (JWT + bcrypt)  │  SQL-   │ users        │
│ Web Speech API in/out │ ──────► │ Questions / Attempts │ Alchemy │ questions    │
│ Real Interview rounds │         │ Interviews / Profile │ ──────► │ attempts     │
│ Profile & readiness   │         │ Resume parsing       │         │ interviews   │
└───────────────────────┘         │ Scoring adapter:     │         │ resumes      │
                                  │   LLM (if key set)   │         └──────────────┘
                                  │   rubric (fallback)  │
                                  └──────────────────────┘
```

- Seed data (question bank + demo account) loads automatically on first startup; seeding is idempotent.
- The frontend is a static SPA; in production it is hosted separately and its `_redirects` file proxies `/api/*` to the backend.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | React, TypeScript, Vite, React Router, Web Speech API |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic, PyJWT, bcrypt, httpx, pypdf |
| Database | PostgreSQL 16 (SQLite for tests) |
| Tests | pytest + FastAPI TestClient |
| Packaging | Docker, Docker Compose, Nginx |

## Run it locally

### With Docker Compose (everything)

```bash
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health

### Without Docker

Backend:

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
DATABASE_URL=sqlite:///./interview_coach.db uvicorn app.main:app --reload --port 8000
```

Frontend (proxies `/api` to `localhost:8000` in dev):

```bash
cd frontend
npm install
npm run dev
```

## Demo account

Seeded automatically on first run:

```text
Email:    demo@interviewcoach.demo
Password: InterviewCoach@2026
```

These are throwaway credentials for the demo deployment of this app only.

## Configuration

All configuration is via environment variables (see `.env.example`):

| Variable | Purpose | Default |
| --- | --- | --- |
| `DATABASE_URL` | SQLAlchemy database URL | local PostgreSQL (see docker-compose) |
| `JWT_SECRET` | Secret for signing JWTs | `dev-only-change-me` — always override outside local dev |
| `JWT_EXPIRE_MINUTES` | How long a login lasts | `720` (12 hours) |
| `LLM_API_KEY` | Enables AI scoring when set | empty (rubric scoring) |
| `LLM_MODEL` | Model name for the chat endpoint | `gpt-4o-mini` |
| `LLM_BASE_URL` | OpenAI-compatible API base URL | `https://api.openai.com/v1` |
| `LLM_TIMEOUT_SECONDS` | How long to wait for the model before using the rubric | `20` |

## Tests

```bash
cd backend
pip install -r requirements.txt
python -m pytest tests -q
```

The suite (49 tests) covers the auth flow (register/login/me, duplicate and wrong-password rejection, token enforcement), question listing and filters, attempt submission with deterministic rubric scoring, per-user attempt privacy, history/progress aggregation, the full interview flow (start/answer/round progression, round-summary mistakes & improvements math, standalone single-round sessions, session privacy, abandon), profile aggregation mixing full-interview and standalone round runs, and resume upload (validation, snapshot extraction from a fixture PDF, personalized question generation, cross-user privacy). It also covers the AI scoring path with a fake provider: valid replies, rate limits, timeouts and malformed replies, each falling back to the rubric and logging why. Tests run against SQLite and make no network calls.

## Deployment notes

- **Backend** — the `backend/Dockerfile` builds a Render-ready image; the start command honours `$PORT`. Set `DATABASE_URL` (e.g. a Neon PostgreSQL URL, using the `postgresql+psycopg2://` scheme), a real `JWT_SECRET`, and optionally the `LLM_*` variables.
- **Frontend** — `npm run build` produces a static `dist/`; host it on any static host (Netlify works out of the box). `public/_redirects` proxies `/api/*` to the backend URL — update the placeholder host in that file to your deployed backend before going live.
- Voice input and spoken questions require a browser with Web Speech API support (Chrome/Edge); the app detects support and falls back to typing-only with a clear note when it is unavailable.

## Project structure

```text
interview-coach/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app, lifespan seeding
│   │   ├── config.py          # env-driven settings
│   │   ├── models.py          # User, Question, Attempt, Interview*, UserResume, UserQuestion
│   │   ├── security.py        # bcrypt + JWT
│   │   ├── seed.py            # idempotent seed loader
│   │   ├── seed_data/         # questions.json (the bank, 49 questions)
│   │   ├── resume.py          # local PDF parsing, snapshot extraction, personalized questions
│   │   ├── scoring/           # llm.py adapter, fallback.py rubric scorer
│   │   └── routers/           # auth, questions, attempts, progress, interviews, profile
│   ├── tests/                 # pytest suite
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/                   # pages, api client, speech hook
│   ├── public/_redirects      # static-host API proxy + SPA fallback
│   ├── Dockerfile / nginx.conf# container option (compose)
│   └── package.json
└── docker-compose.yml         # db + backend + frontend
```
