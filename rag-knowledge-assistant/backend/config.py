from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


_REPO_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(_REPO_ROOT / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    postgres_host: str = Field(default="postgres", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
    postgres_db: str = Field(default="ragdb", alias="POSTGRES_DB")
    postgres_user: str = Field(default="rag", alias="POSTGRES_USER")
    postgres_password: str = Field(default="ragpassword", alias="POSTGRES_PASSWORD")

    ollama_base_url: str = Field(default="http://ollama:11434", alias="OLLAMA_BASE_URL")
    ollama_model: str = Field(default="llama3.1:8b", alias="OLLAMA_MODEL")
    ollama_timeout_sec: int = Field(default=300, alias="OLLAMA_TIMEOUT_SEC")

    # LLM provider selection
    llm_provider: str = Field(default="ollama", alias="LLM_PROVIDER")

    # OpenAI-compatible provider config (e.g., Groq)
    openai_base_url: str = Field(default="", alias="OPENAI_BASE_URL")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = Field(default="", alias="OPENAI_MODEL")

    # Ollama generation controls (smaller/faster defaults for local CPU inference)
    ollama_num_predict: int = Field(default=256, alias="OLLAMA_NUM_PREDICT")
    ollama_temperature: float = Field(default=0.2, alias="OLLAMA_TEMPERATURE")
    ollama_keep_alive: str = Field(default="10m", alias="OLLAMA_KEEP_ALIVE")

    # Prompt/context limits (prevents huge prompts that slow inference)
    max_context_chars: int = Field(default=12000, alias="MAX_CONTEXT_CHARS")
    max_question_chars: int = Field(default=2000, alias="MAX_QUESTION_CHARS")

    embedding_model: str = Field(default="all-MiniLM-L6-v2", alias="EMBEDDING_MODEL")
    top_k_default: int = Field(default=5, alias="TOP_K_DEFAULT")

    backend_host: str = Field(default="0.0.0.0", alias="BACKEND_HOST")
    backend_port: int = Field(default=8000, alias="BACKEND_PORT")

    def postgres_dsn(self) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()
