from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"


class Settings(BaseSettings):
    """Environment-driven configuration. Values come from env vars or a local .env file."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://sentinel:sentinel@localhost:5432/sentinel_ops"

    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: SecretStr | None = None
    qdrant_collection: str = "playbooks"
    embedding_provider: str = "fastembed"
    # exact: metric/instance match. qdrant: a Qdrant index ranks candidates first (signature check unchanged).
    retriever: Literal["exact", "qdrant"] = "exact"

    llm_provider: Literal["mock", "gemini", "anthropic", "openai", "ollama"] = "mock"
    llm_model: str = ""
    llm_api_key: SecretStr | None = None
    llm_temperature: float = 0.0

    langfuse_host: str = "https://cloud.langfuse.com"
    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None
    tracing: Literal["off", "langfuse"] = "off"

    jwt_secret: SecretStr | None = None

    # sim: in-memory lab (benchmark, tests). docker: real containers + Prometheus for the Postgres disk path.
    lab_backend: Literal["sim", "docker"] = "sim"
    prometheus_url: str = "http://127.0.0.1:9090"
    # Shared secret Alertmanager sends as a Bearer token; the webhook is disabled while it is unset.
    lab_webhook_token: SecretStr | None = None
    # Audit heads recorded outside the database (L9 tail-truncation check). Copy it off this machine too.
    audit_anchor_file: Path = PROJECT_ROOT / "audit_anchors.jsonl"
    # anvil: risky fixes need 2 of 3 operators on a local blockchain, and audit heads are anchored there too.
    ledger: Literal["off", "anvil"] = "off"
    ledger_url: str = "http://127.0.0.1:8545"
    ledger_address_file: Path = PROJECT_ROOT / "ledger_contract.txt"


@lru_cache
def get_settings() -> Settings:
    return Settings()
