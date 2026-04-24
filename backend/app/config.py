from pathlib import Path

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ENV = REPO_ROOT / "backend" / ".env"
LLM_YAML = REPO_ROOT / "llm.yaml"

DEFAULT_MODEL = "gemini-2.5-flash"


def _yaml_defaults() -> dict[str, str]:
    if not LLM_YAML.exists():
        return {}
    try:
        data = yaml.safe_load(LLM_YAML.read_text()) or {}
    except yaml.YAMLError:
        return {}
    return {
        "LLM_BASE_URL": str(data.get("endpoint") or ""),
        "LLM_API_KEY": str(data.get("api_key") or ""),
        "LLM_MODEL": str(data.get("model") or ""),
    }


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ENV), extra="ignore"
    )

    LLM_BASE_URL: str = ""
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""
    VECTOR_DB_PATH: str = "./backend/data/chroma_db"
    PDF_STORAGE_PATH: str = "./backend/data/pdfs"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    PORT: int = 8001
    FRONTEND_URL: str = "http://localhost:5173"
    JWT_SECRET: str = ""


def _build() -> Settings:
    s = Settings()
    for key, value in _yaml_defaults().items():
        if value and not getattr(s, key, ""):
            object.__setattr__(s, key, value)
    # Final default if neither env nor llm.yaml set a model
    if not s.LLM_MODEL:
        object.__setattr__(s, "LLM_MODEL", DEFAULT_MODEL)
    return s


settings = _build()
