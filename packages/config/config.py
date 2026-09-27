from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "AssetOps-SLM"
    VERSION: str = "1.0.0"
    ENVIRONMENT: str = Field(default="development", json_schema_extra={"env": "ENVIRONMENT"})
    DEBUG: bool = Field(default=True, json_schema_extra={"env": "DEBUG"})

    # Security & Auth
    SECRET_KEY: str = Field(
        default="dev-secret-key-change-in-production-assetops-slm-2026", json_schema_extra={"env": "SECRET_KEY"}
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    # Database
    DATABASE_URL: str = Field(
        default="sqlite+aiosqlite:///./assetops_slm.db", json_schema_extra={"env": "DATABASE_URL"}
    )

    # MQTT Settings
    MQTT_BROKER_HOST: str = Field(default="localhost", json_schema_extra={"env": "MQTT_BROKER_HOST"})
    MQTT_BROKER_PORT: int = Field(default=1883, json_schema_extra={"env": "MQTT_BROKER_PORT"})
    MQTT_TOPIC_PREFIX: str = "industrial/telemetry"

    # SLM Engine Settings
    SLM_PROVIDER: Literal["mock", "ollama", "openai"] = Field(default="mock", json_schema_extra={"env": "SLM_PROVIDER"})
    SLM_BASE_URL: str = Field(default="http://localhost:11434", json_schema_extra={"env": "SLM_BASE_URL"})
    SLM_MODEL_NAME: str = Field(default="qwen2.5-coder:1.5b", json_schema_extra={"env": "SLM_MODEL_NAME"})
    SLM_API_KEY: str = Field(default="", json_schema_extra={"env": "SLM_API_KEY"})

    # Strict Fail-Closed Safety Limits
    MAX_TOOL_CALLS_PER_REQUEST: int = Field(default=3, description="Hard limit on tool calls per user query")
    MAX_RESULT_ROWS_PER_TOOL: int = Field(default=50, description="Hard cap on rows returned by tools")
    MAX_ARGUMENT_LENGTH: int = Field(default=256, description="Max string length for tool arguments")
    MAX_HISTORY_WINDOW: int = Field(default=10, description="Max conversation turns preserved")
    MAX_SLM_GENERATION_TOKENS: int = Field(default=512, description="Max output tokens for SLM")
    SLM_TIMEOUT_SECONDS: float = Field(default=10.0, description="Timeout for SLM generation calls")
    BACKEND_REQUEST_TIMEOUT_SECONDS: float = Field(default=15.0, description="Overall request timeout")
    TOOL_EXECUTION_TIMEOUT_SECONDS: float = Field(default=5.0, description="Max execution time per tool")

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
