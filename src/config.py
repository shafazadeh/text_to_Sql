from pathlib import Path
from pydantic import SecretStr, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal

class Settings(BaseSettings):
    api_key: SecretStr

    llm_model: str = "openai/gpt-4o"
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_structured_output_method: Literal[
        "json_schema",
        "function_calling",
        "json_mode",
        "prompt_parser",
    ] = "json_schema"
    db_path: Path = Path("database/sample.db")

    max_query_rows: int = Field(default=100, ge=1, le=1000)

    enable_llm_analysis: bool = True

    max_analysis_rows: int = Field(
        default=30,
        ge=1,
        le=100
    )

    max_analysis_chars: int = Field(
        default=12000,
        ge=100,
        le=50000
    )

    query_timeout_seconds: float = Field(default=5, gt=0, le=30)
    max_question_length: int = Field(default=1000, ge=1)

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )
    viewer_token: SecretStr
    analyst_token: SecretStr
    approver_token: SecretStr

settings = Settings()
