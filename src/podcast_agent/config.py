from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PODCAST_", env_file=".env", extra="ignore")
    data_dir: Path = Path("data")
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4.1-mini"
    tts_base_url: str = "https://api.openai.com/v1"
    tts_api_key: str = ""
    tts_model: str = "gpt-4o-mini-tts"
    search_backend: Literal["tavily", "searxng"] = "tavily"
    tavily_api_key: str = ""
    searxng_url: str = "http://localhost:8080"
    ffmpeg: str = "ffmpeg"
    pause_ms: int = Field(default=500, ge=0, le=5000)
    max_duration_corrections: int = Field(default=2, ge=0, le=5)
