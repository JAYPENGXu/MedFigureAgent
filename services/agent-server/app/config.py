from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "MedFigure Agent Server"
    database_path: Path = Path("data/medfigure.db")
    projects_dir: Path = Path("data/projects")
    openai_base_url: str = "https://api.openai.com/v1"
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    biorender_mcp_url: str = "https://mcp.services.biorender.com/mcp"
    biorender_oauth_storage_path: Path = Path("data/biorender_oauth.json")
    biorender_oauth_redirect_uri: str = (
        "http://127.0.0.1:8000/api/integrations/biorender/callback"
    )

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
