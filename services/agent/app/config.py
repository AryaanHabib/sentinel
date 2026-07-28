from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class Settings:
    port: int
    database_url: str
    redis_url: str
    openai_api_key: str
    github_token: str
    chat_model: str
    embedding_model: str
    top_k: int
    chunk_max_lines: int
    review_jobs_key: str
    github_api_base: str


def load_settings() -> Settings:
    """Reads configuration from the environment. Raises KeyError at process
    startup if a required secret is missing, rather than failing later mid-job.
    """
    return Settings(
        port=int(os.getenv("PORT", "8000")),
        database_url=os.environ["DATABASE_URL"],
        redis_url=os.getenv("REDIS_URL", "redis://redis:6379/0"),
        openai_api_key=os.environ["OPENAI_API_KEY"],
        github_token=os.environ["GITHUB_TOKEN"],
        chat_model=os.getenv("AGENT_CHAT_MODEL", "gpt-4"),
        embedding_model=os.getenv("AGENT_EMBEDDING_MODEL", "text-embedding-3-small"),
        top_k=int(os.getenv("AGENT_TOP_K", "5")),
        chunk_max_lines=int(os.getenv("AGENT_CHUNK_MAX_LINES", "150")),
        review_jobs_key=os.getenv("REVIEW_JOBS_KEY", "review_jobs"),
        github_api_base=os.getenv("GITHUB_API_BASE", "https://api.github.com"),
    )
