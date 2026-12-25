import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import DEFAULT_JWT_SECRET, settings
from .database import Base, SessionLocal, engine
from .routers import attempts, auth, interviews, profile, progress, questions
from .seed import seed_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.jwt_secret == DEFAULT_JWT_SECRET:
        logging.getLogger("interview_coach").warning(
            "JWT_SECRET is the public default. Set a private value before deploying."
        )
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(title="Interview Coach API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(questions.router)
app.include_router(attempts.router)
app.include_router(progress.router)
app.include_router(interviews.router)
app.include_router(profile.router)


@app.get("/health")
def health():
    return {"status": "ok"}
