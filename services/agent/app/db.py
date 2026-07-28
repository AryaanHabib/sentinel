from __future__ import annotations

from typing import Any, Optional

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from .github_client import GitHubClient
from .models import CandidateFinding


async def get_or_create_repository(
    pool: AsyncConnectionPool, github: GitHubClient, owner: str, name: str
) -> str:
    full_name = f"{owner}/{name}"

    async with pool.connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute("SELECT id FROM repositories WHERE full_name = %s", (full_name,))
            row = await cur.fetchone()
            if row:
                return str(row["id"])

    meta = await github.get_repository(owner, name)

    async with pool.connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                INSERT INTO repositories (github_id, owner, name, full_name, default_branch)
                VALUES (%(github_id)s, %(owner)s, %(name)s, %(full_name)s, %(default_branch)s)
                ON CONFLICT (github_id) DO UPDATE
                    SET full_name = EXCLUDED.full_name,
                        default_branch = EXCLUDED.default_branch,
                        updated_at = now()
                RETURNING id
                """,
                {
                    "github_id": meta["id"],
                    "owner": owner,
                    "name": name,
                    "full_name": full_name,
                    "default_branch": meta.get("default_branch") or "main",
                },
            )
            row = await cur.fetchone()
            return str(row["id"])


async def create_review(
    pool: AsyncConnectionPool, repo_id: str, pr_number: int, commit_sha: str, triggered_by: str, model: str
) -> str:
    async with pool.connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                INSERT INTO reviews (repo_id, pr_number, commit_sha, status, triggered_by, model, started_at)
                VALUES (%s, %s, %s, 'running', %s, %s, now())
                ON CONFLICT (repo_id, pr_number, commit_sha) DO UPDATE
                    SET status = 'running', triggered_by = EXCLUDED.triggered_by, model = EXCLUDED.model,
                        started_at = now(), updated_at = now()
                RETURNING id
                """,
                (repo_id, pr_number, commit_sha, triggered_by, model),
            )
            row = await cur.fetchone()
            return str(row["id"])


async def complete_review(
    pool: AsyncConnectionPool, review_id: str, summary: str, total_tokens: int, latency_ms: int
) -> None:
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE reviews
                SET status = 'completed', summary = %s, total_tokens = %s, latency_ms = %s,
                    completed_at = now(), updated_at = now()
                WHERE id = %s
                """,
                (summary, total_tokens, latency_ms, review_id),
            )


async def fail_review(pool: AsyncConnectionPool, review_id: str, summary: str, latency_ms: int) -> None:
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE reviews
                SET status = 'failed', summary = %s, latency_ms = %s,
                    completed_at = now(), updated_at = now()
                WHERE id = %s
                """,
                (summary, latency_ms, review_id),
            )


def _make_title(description: str, max_len: int = 120) -> str:
    text = " ".join(description.split())
    if not text:
        return "Finding"
    return text if len(text) <= max_len else text[: max_len - 1].rstrip() + "…"


async def insert_findings(
    pool: AsyncConnectionPool, review_id: str, findings: list[CandidateFinding]
) -> None:
    if not findings:
        return
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.executemany(
                """
                INSERT INTO findings
                    (review_id, file_path, diff_position, severity, category, title, description, confidence)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    (
                        review_id,
                        f.file_path,
                        f.diff_position,
                        f.severity,
                        f.category,
                        _make_title(f.description),
                        f.description,
                        f.confidence,
                    )
                    for f in findings
                ],
            )


_REVIEW_SELECT = """
    SELECT r.id, rep.owner AS repo_owner, rep.name AS repo_name, r.pr_number, r.commit_sha,
           r.status, r.model, r.summary, r.total_tokens, r.latency_ms,
           r.started_at, r.completed_at, r.created_at
    FROM reviews r
    JOIN repositories rep ON rep.id = r.repo_id
"""


async def list_reviews(pool: AsyncConnectionPool, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    async with pool.connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                SELECT r.id, rep.owner AS repo_owner, rep.name AS repo_name, r.pr_number, r.commit_sha,
                       r.status, r.model, r.summary, r.total_tokens, r.latency_ms,
                       r.started_at, r.completed_at, r.created_at,
                       COUNT(f.id) AS finding_count
                FROM reviews r
                JOIN repositories rep ON rep.id = r.repo_id
                LEFT JOIN findings f ON f.review_id = r.id
                GROUP BY r.id, rep.owner, rep.name
                ORDER BY r.created_at DESC
                LIMIT %s OFFSET %s
                """,
                (limit, offset),
            )
            return await cur.fetchall()


async def get_review(pool: AsyncConnectionPool, review_id: str) -> Optional[dict[str, Any]]:
    async with pool.connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(_REVIEW_SELECT + " WHERE r.id = %s", (review_id,))
            review = await cur.fetchone()
            if not review:
                return None

            await cur.execute(
                """
                SELECT id, file_path, diff_position, line_start, line_end, severity, category,
                       title, description, suggestion, confidence, is_resolved, created_at
                FROM findings
                WHERE review_id = %s
                ORDER BY created_at
                """,
                (review_id,),
            )
            review["findings"] = await cur.fetchall()
            review["finding_count"] = len(review["findings"])
            return review
