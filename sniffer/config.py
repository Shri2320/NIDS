from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    redis_url: str = "redis://localhost:6379/0"
    interface: str = "any"
    simulation_mode: str = "auto"
    packet_batch_size: int = 100
    packet_batch_timeout: float = 0.1
    # Safety cap for the Redis hand-off queues (oldest entries are dropped beyond this)
    max_queue_length: int = 200000

    model_config = {
        "env_file": (".env", "../.env"),
        "case_sensitive": False,
        "extra": "ignore",
    }


@lru_cache
def get_settings() -> Settings:
    return Settings()