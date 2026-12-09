# Interview Coach

**Practice technical interviews out loud — get scored against the rubric an interviewer is actually listening for.**

Interview Coach is a full-stack web app for software engineers preparing for technical interviews. Pick a topic, get a question, answer it by voice or by typing, and immediately see a score broken down by key point: what you covered, what you missed, and a model answer to learn from. Attempts are saved, and a progress view tracks your average per topic and flags the areas that need work.

> Reading about HashMaps isn't practice. Answering "how does a HashMap work internally?" out loud, against a timer, and finding out you never mentioned the load factor — that's practice.

## The problem

Interview preparation is usually passive: videos, articles, flashcards. The failure mode in real interviews is different — candidates *know* the material but don't say the specific points interviewers score against, and they find out only after the interview. Interview Coach closes that loop: every question carries an explicit rubric of key points, every answer is scored against it, and weak topics surface over time instead of staying invisible.

## Features

- **Question bank** — 35 questions across 7 topics (Java, DSA, SQL, Spring Boot, Kafka, Redis, System Design), each with a difficulty level, a rubric of 4–7 key points, and a model answer. Project questions are drawn from real systems (a CPQ approval platform, a multi-tenant SaaS) rather than invented scenarios.
- **Voice or typed answers** — answer by speaking (browser Web Speech API, no paid speech service) or by typing. A session timer keeps the pressure realistic.
- **Rubric scoring with a full breakdown** — an overall score, the key points you hit, the ones you missed, short feedback, and the model answer revealed after each attempt.
- **Two scoring modes, honestly labelled** — see "How scoring works" below. The app always tells you which mode scored your answer.
- **History** — every attempt is saved with its score and breakdown; revisit any past attempt in full.
- **Progress tracking** — per-topic attempts, average and best scores, and automatic flagging of weak topics (topics you've tried at least twice that still average under 60).
- **Accounts** — JWT authentication with bcrypt password hashing, plus a seeded demo account (below).

## How scoring works

Interview Coach has two scoring engines behind one adapter, and the result of every attempt records which one ran (`scoring_mode`):

1. **AI scoring (`llm`)** — when an LLM API key is configured (`LLM_API_KEY`), answers are sent to any OpenAI-compatible chat endpoint (`LLM_MODEL`, `LLM_BASE_URL`) with the question's rubric. The model judges which rubric points the answer substantively covers and writes specific feedback. If the provider is unreachable or returns unusable output, the attempt transparently falls back to mode 2.
2. **Rubric scoring (`rubric`)** — the default when no key is configured. A deterministic matcher normalizes the answer and checks coverage of each rubric point's key phrases (with synonym alternatives, e.g. `treeify|red-black tree`). A point counts as covered when at least half of its key phrases appear. Same answer + same question always produces the same score.

Rubric mode measures keyword coverage, not understanding — it is simple on purpose, it is deterministic and testable, and the UI labels its results as rubric-scored rather than pretending an AI graded them.

## Architecture

```text
React / TypeScript (Vite)          FastAPI (Python)                PostgreSQL
┌───────────────────────┐         ┌──────────────────────┐         ┌──────────────┐
│ Practice UI           │  /api   │ Auth (JWT + bcrypt)  │  SQL-   │ users        │
│ Web Speech API input  │ ──────► │ Questions / Attempts │ Alchemy │ questions    │
│ History & Progress    │         │ Progress aggregation │ ──────► │ attempts     │
└───────────────────────┘         │ Scoring adapter:     │         └──────────────┘
                                  │   LLM (if key set)   │
                                  │   rubric (fallback)  │
                                  └──────────────────────┘
```

- Seed data (question bank + demo account) loads automatically on first startup; seeding is idempotent.
- The frontend is a static SPA; in production it is hosted separately and its `_redirects` file proxies `/api/*` to the backend.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | React, TypeScript, Vite, React Router, Web Speech API |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic, PyJWT, bcrypt, httpx |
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
| `LLM_API_KEY` | Enables AI scoring when set | empty (rubric scoring) |
| `LLM_MODEL` | Model name for the chat endpoint | `gpt-4o-mini` |
| `LLM_BASE_URL` | OpenAI-compatible API base URL | `https://api.openai.com/v1` |

## Tests

```bash
cd backend
pip install -r requirements.txt
python -m pytest tests -q
```

The suite covers the auth flow (register/login/me, duplicate and wrong-password rejection, token enforcement), question listing and filters, attempt submission with deterministic rubric scoring, per-user attempt privacy, and history/progress aggregation. Tests run against SQLite with the LLM disabled, so scoring assertions are fully deterministic.

## Deployment notes

- **Backend** — the `backend/Dockerfile` builds a Render-ready image; the start command honours `$PORT`. Set `DATABASE_URL` (e.g. a Neon PostgreSQL URL, using the `postgresql+psycopg2://` scheme), a real `JWT_SECRET`, and optionally the `LLM_*` variables.
- **Frontend** — `npm run build` produces a static `dist/`; host it on any static host (Netlify works out of the box). `public/_redirects` proxies `/api/*` to the backend URL — update the placeholder host in that file to your deployed backend before going live.
- Voice input requires a browser with Web Speech API support (Chrome/Edge); the app detects support and falls back to typing-only with a clear note when it is unavailable.

## Project structure

```text
interview-coach/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app, lifespan seeding
│   │   ├── config.py          # env-driven settings
│   │   ├── models.py          # User, Question, Attempt
│   │   ├── security.py        # bcrypt + JWT
│   │   ├── seed.py            # idempotent seed loader
│   │   ├── seed_data/         # questions.json (the bank)
│   │   ├── scoring/           # llm.py adapter, fallback.py rubric scorer
│   │   └── routers/           # auth, questions, attempts, progress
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
