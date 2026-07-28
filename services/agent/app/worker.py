from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass

import redis.asyncio as redis_asyncio
from openai import AsyncOpenAI
from psycopg_pool import AsyncConnectionPool

from . import db, diffing, embeddings, llm
from .config import Settings
from .github_client import GitHubClient
from .logging_config import MergingLoggerAdapter
from .models import CandidateFinding
from .usage import Usage
from .vectorstore import ChunkMeta, VectorStore

logger = logging.getLogger("agent.worker")


@dataclass
class WorkerContext:
    pool: AsyncConnectionPool
    github: GitHubClient
    openai: AsyncOpenAI
    settings: Settings


async def run(ctx: WorkerContext) -> None:
    r = redis_asyncio.from_url(ctx.settings.redis_url)
    logger.info("worker loop starting", extra={"queue": ctx.settings.review_jobs_key})
    try:
        while True:
            try:
                item = await r.brpop(ctx.settings.review_jobs_key, timeout=5)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("redis brpop failed; retrying shortly")
                await asyncio.sleep(1)
                continue

            if item is None:
                continue

            _, raw = item
            try:
                job = json.loads(raw)
            except json.JSONDecodeError:
                logger.error("dropping unparseable review job", extra={"raw": raw[:500]})
                continue

            try:
                await process_job(job, ctx)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("unhandled error processing review job", extra={"job": job})
    finally:
        await r.aclose()


async def process_job(job: dict, ctx: WorkerContext) -> None:
    started = time.monotonic()
    owner = job["repo_owner"]
    repo = job["repo_name"]
    pr_number = job["pr_number"]
    commit_sha = job["commit_sha"]

    log = MergingLoggerAdapter(logger, {"owner": owner, "repo": repo, "pr_number": pr_number})
    log.info("processing review job")

    repo_id = await db.get_or_create_repository(ctx.pool, ctx.github, owner, repo)
    review_id = await db.create_review(
        ctx.pool, repo_id, pr_number, commit_sha, triggered_by="webhook", model=ctx.settings.chat_model
    )

    try:
        diff_text = await ctx.github.get_pr_diff(owner, repo, pr_number)
        file_diffs = diffing.parse_diff(diff_text)
        chunks = diffing.chunk_file_diffs(file_diffs, ctx.settings.chunk_max_lines)

        if not chunks:
            latency_ms = int((time.monotonic() - started) * 1000)
            await db.complete_review(
                ctx.pool, review_id, summary="No reviewable changes found.", total_tokens=0, latency_ms=latency_ms
            )
            log.info("no reviewable changes; review closed with no findings")
            return

        total_usage = Usage()

        embed_batch = await embeddings.embed_texts(
            ctx.openai, ctx.settings.embedding_model, [c.text for c in chunks]
        )
        total_usage += embed_batch.usage
        store = VectorStore(
            embed_batch.vectors, [ChunkMeta(file_path=c.file_path, text=c.text) for c in chunks]
        )

        candidates: list[CandidateFinding] = []
        for i, chunk in enumerate(chunks):
            related = store.top_k(embed_batch.vectors[i], ctx.settings.top_k, exclude_index=i)
            found, usage = await llm.run_pass1(ctx.openai, ctx.settings.chat_model, chunk, related)
            total_usage += usage
            candidates.extend(found)

        log.info("pass 1 complete", extra={"candidate_count": len(candidates)})

        survivors: list[CandidateFinding] = []
        if candidates:
            cand_batch = await embeddings.embed_texts(
                ctx.openai, ctx.settings.embedding_model, [c.description for c in candidates]
            )
            total_usage += cand_batch.usage

            for candidate, vec in zip(candidates, cand_batch.vectors):
                related = store.top_k(vec, ctx.settings.top_k)
                verdict, usage = await llm.run_pass2(ctx.openai, ctx.settings.chat_model, candidate, related)
                total_usage += usage
                if verdict.verdict == "keep":
                    survivors.append(candidate)

        log.info("pass 2 complete", extra={"survivor_count": len(survivors)})

        summary = _build_summary(survivors)

        if survivors:
            positions = diffing.valid_positions(file_diffs)
            mode = await ctx.github.post_review(
                owner, repo, pr_number, commit_sha, survivors, summary, positions
            )
            log.info("posted github review", extra={"mode": mode, "finding_count": len(survivors)})
        else:
            log.info("no surviving findings; skipping github review post")

        latency_ms = int((time.monotonic() - started) * 1000)
        await db.complete_review(
            ctx.pool, review_id, summary=summary, total_tokens=total_usage.total_tokens, latency_ms=latency_ms
        )
        await db.insert_findings(ctx.pool, review_id, survivors)
        log.info("review complete", extra={"total_tokens": total_usage.total_tokens, "latency_ms": latency_ms})

    except Exception as exc:
        latency_ms = int((time.monotonic() - started) * 1000)
        log.exception("review failed")
        await db.fail_review(ctx.pool, review_id, summary=f"Review failed: {exc}", latency_ms=latency_ms)


def _build_summary(findings: list[CandidateFinding]) -> str:
    if not findings:
        return "No issues found."
    counts: dict[str, int] = {}
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1
    parts = ", ".join(f"{n} {sev}" for sev, n in sorted(counts.items()))
    return f"Sentinel found {len(findings)} issue(s): {parts}."
