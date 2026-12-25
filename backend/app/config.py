from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_JWT_SECRET = "dev-only-change-me"


class Settings(BaseSettings):
    """Application settings, all overridable by environment variables."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database: PostgreSQL in production (docker-compose / Render / Neon),
    # SQLite is used automatically by the test-suite.
    database_url: str = "postgresql+psycopg2://interview_coach:interview_coach@localhost:5432/interview_coach"

    # Auth
    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 12  # half a day

    # Optional LLM scoring. When llm_api_key is empty, scoring falls back to
    # the deterministic rubric key-point matcher (see app/scoring/).
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = "https://api.openai.com/v1"
    # A slow provider holds a request open, so give up and use the rubric.
    llm_timeout_seconds: float = 20.0

    # Seeded demo account (throwaway demo credentials, also in the README).
    demo_email: str = "demo@interviewcoach.demo"
    demo_password: str = "InterviewCoach@2026"
    demo_name: str = "Demo User"


settings = Settings()
