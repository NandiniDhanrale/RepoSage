"""Application configuration, loaded from environment variables / .env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Core
    environment: str = "development"
    secret_key: str = "change-me-in-production"

    # Database / queue
    database_url: str = "postgresql+psycopg2://reposage:reposage@localhost:5432/reposage"
    redis_url: str = "redis://localhost:6379/0"

    # GitHub App / OAuth
    github_client_id: str = ""
    github_client_secret: str = ""
    github_app_id: str = ""
    github_app_private_key: str = ""
    github_webhook_secret: str = ""
    github_token: str = ""  # personal/installation token for REST fallback

    # LLM (OpenRouter or local Ollama)
    llm_provider: str = "openrouter"  # "openrouter" | "ollama"
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    ollama_base_url: str = "http://localhost:11434"
    llm_model: str = "openai/gpt-4o-mini"
    llm_temperature: float = 0.2
    llm_max_tokens: int = 4096

    # Demo mode: no paid API credentials required — deterministic hashing
    # embeddings and heuristic agents. Clearly labeled, never for real
    # retrieval-quality measurements.
    demo_mode: bool = False

    # Embeddings / retrieval
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384
    retrieval_top_k: int = 8
    duplicate_threshold: float = 0.85  # cosine similarity

    # Agent execution budgets
    agent_max_retries: int = 2
    agent_token_budget: int = 100_000
    # USD per 1M tokens, used for cost estimation (input/output blended)
    llm_cost_per_million_tokens: float = 0.30

    # Sandbox
    sandbox_enabled: bool = False
    sandbox_image: str = "python:3.11-slim"
    sandbox_timeout_seconds: int = 120
    sandbox_memory_limit: str = "512m"
    sandbox_cpu_limit: float = 1.0

    # Observability
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"
    otel_endpoint: str = ""

    # Frontend
    frontend_url: str = "http://localhost:5173"
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
