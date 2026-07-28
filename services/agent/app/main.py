from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query
from openai import AsyncOpenAI
from psycopg_pool import AsyncConnectionPool

from . import db, worker
from .config import load_settings
from .github_client import GitHubClient
from .logging_config import configure_logging
from .models import ReviewDetail, ReviewSummary

configure_logging()
logger = logging.getLogger("agent")

settings = load_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = AsyncConnectionPool(
        conninfo=settings.database_url,
        min_size=1,
        max_size=5,
        kwargs={"autocommit": True},
        open=False,
    )
    await pool.open()

    github = GitHubClient(token=settings.github_token, base_url=settings.github_api_base)
    openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
    ctx = worker.WorkerContext(pool=pool, github=github, openai=openai_client, settings=settings)

    app.state.pool = pool
    worker_task = asyncio.create_task(worker.run(ctx))
    logger.info("agent service started", extra={"port": settings.port})

    try:
        yield
    finally:
        worker_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await worker_task
        await github.aclose()
        await openai_client.close()
        await pool.close()
        logger.info("agent service stopped")


app = FastAPI(title="sentinel-agent", lifespan=lifespan)


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@app.get("/config-check")
def config_check() -> dict:
    return {
        "openai_api_key_set": bool(settings.openai_api_key),
        "github_token_set": bool(settings.github_token),
        "database_url_set": bool(settings.database_url),
        "redis_url_set": bool(settings.redis_url),
    }


@app.get("/reviews", response_model=list[ReviewSummary])
async def list_reviews(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> list[dict]:
    return await db.list_reviews(app.state.pool, limit=limit, offset=offset)


@app.get("/reviews/{review_id}", response_model=ReviewDetail)
async def get_review(review_id: UUID) -> dict:
    row = await db.get_review(app.state.pool, str(review_id))
    if row is None:
        raise HTTPException(status_code=404, detail="review not found")
    return row
