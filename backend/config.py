import os
import secrets
from pydantic_settings import BaseSettings
from pydantic import field_validator

class Settings(BaseSettings):
    PROJECT_NAME: str = "Twiggy Genie+ - The Foodverse"
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./twiggy_genie.db")
    # Production deployments must provide a persistent secret. The random local
    # fallback avoids shipping a publicly known signing key into development.
    JWT_SECRET: str = os.getenv("JWT_SECRET") or secrets.token_urlsafe(48)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # LLM settings
    AGENT_MODE: str = os.getenv("AGENT_MODE", "llm") # llm or deterministic
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "gemini") # groq, gemini, openrouter
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1")
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "google/gemini-2.5-flash")
    LLM_MAX_TOKENS: int = int(os.getenv("LLM_MAX_TOKENS", "2048"))
    MCP_SERVER_URL: str = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp/")

    @field_validator("JWT_SECRET")
    @classmethod
    def require_strong_jwt_secret(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 characters.")
        return value

    # Speed & Haversine assumptions
    AVERAGE_TRAVEL_SPEED_KMH: float = 20.0
    BASE_USER_LAT: float = 12.9716  # Bengaluru center default
    BASE_USER_LNG: float = 77.5946

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
