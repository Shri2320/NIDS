from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://security_user:security_pass@localhost:5432/security_analytics"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = "your-super-secret-key-change-this-in-production-min-32-chars"
    debug: bool = True
    # An alert counts as "active" while it is unresolved and newer than this
    active_window_minutes: int = 60
    # Raw packet rows older than this are pruned (running totals live in Redis)
    packet_retention_hours: int = 6
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ]

    class Config:
        env_file = (".env", "../.env")
        case_sensitive = False
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()