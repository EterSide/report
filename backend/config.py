from pydantic_settings import BaseSettings
from functools import lru_cache
from pathlib import Path

# .env 파일은 프로젝트 루트(backend의 상위)에 위치
_ROOT = Path(__file__).parent.parent
_ENV_FILE = _ROOT / ".env"


class Settings(BaseSettings):
    # ZAI API (OpenAI-compatible)
    zai_api_key: str = "placeholder"
    zai_base_url: str = "https://api.z.ai/api/coding/paas/v4"
    zai_model: str = "glm-4.7"

    # Search
    tavily_api_key: str = "tvly-placeholder"

    # Database
    database_url: str = "sqlite+aiosqlite:///./research.db"

    # Agent settings
    max_search_results: int = 5
    max_sub_queries: int = 4

    class Config:
        env_file = str(_ENV_FILE)
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
