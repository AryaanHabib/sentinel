from __future__ import annotations

from typing import Any, Optional

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool


async def create_eval_run(pool: AsyncConnectionPool, name: str, model: str, git_sha: Optional[str]) -> str:
    async with pool.connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                INSERT INTO eval_runs (name, model, git_sha, status, started_at)
                VALUES (%s, %s, %s, 'running', now())
                RETURNING id
                """,
                (name, model, git_sha),
            )
            row = await cur.fetchone()
            return str(row["id"])


async def complete_eval_run(
    pool: AsyncConnectionPool,
    eval_run_id: str,
    notes: str,
    precision: float,
    recall: float,
    f1: float,
    avg_cost_usd: float,
    avg_latency_ms: int,
    total_tokens: int,
) -> None:
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE eval_runs
                SET status = 'completed', notes = %s,
                    precision = %s, recall = %s, f1 = %s,
                    avg_cost_usd = %s, avg_latency_ms = %s, total_tokens = %s,
                    completed_at = now()
                WHERE id = %s
                """,
                (notes, precision, recall, f1, avg_cost_usd, avg_latency_ms, total_tokens, eval_run_id),
            )


async def fail_eval_run(pool: AsyncConnectionPool, eval_run_id: str, notes: str) -> None:
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "UPDATE eval_runs SET status = 'failed', notes = %s, completed_at = now() WHERE id = %s",
                (notes, eval_run_id),
            )


async def insert_eval_case(
    pool: AsyncConnectionPool,
    eval_run_id: str,
    name: str,
    input_: dict[str, Any],
    expected_output: dict[str, Any],
    actual_output: dict[str, Any],
    passed: Optional[bool],
    score: Optional[float],
    latency_ms: Optional[int],
    error: Optional[str],
) -> None:
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO eval_cases
                    (eval_run_id, name, input, expected_output, actual_output, passed, score, latency_ms, error)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    eval_run_id,
                    name,
                    Jsonb(input_),
                    Jsonb(expected_output),
                    Jsonb(actual_output),
                    passed,
                    score,
                    latency_ms,
                    error,
                ),
            )
