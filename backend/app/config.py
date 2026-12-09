from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, all overridable by environment variables."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database: PostgreSQL in production (docker-compose / Render / Neon),
    # SQLite is used automatically by the test-suite.
    database_url: str = "postgresql+psycopg2://interview_coach:interview_coach@localhost:5432/interview_coach"

    # Auth
    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7  # one week

    # Optional LLM scoring. When llm_api_key is empty, scoring falls back to
    # the deterministic rubric key-point matcher (see app/scoring/).
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = "https://api.openai.com/v1"

    # Seeded demo account (throwaway demo credentials, also in the README).
    demo_email: str = "demo@interviewcoach.demo"
    demo_password: str = "InterviewCoach@2026"
    demo_name: str = "Demo User"


settings = Settings()
