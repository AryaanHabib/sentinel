import { Pool, types } from "pg";
import type { EvalRun } from "./types";

// pg returns NUMERIC columns (avg_cost_usd is NUMERIC(10,6)) as strings by
// default, since NUMERIC can exceed JS float precision. This app only stores
// small USD amounts in that column, well within float precision, so parse it
// as a number rather than making every caller coerce it.
types.setTypeParser(types.builtins.NUMERIC, (value: string) => parseFloat(value));

declare global {
  // eslint-disable-next-line no-var
  var __sentinelPgPool: Pool | undefined;
}

function getPool(): Pool {
  if (!global.__sentinelPgPool) {
    global.__sentinelPgPool = new Pool({
      connectionString: process.env.DATABASE_URL,
      max: 5,
    });
  }
  return global.__sentinelPgPool;
}

export class DbError extends Error {
  constructor(message: string, readonly cause?: unknown) {
    super(message);
    this.name = "DbError";
  }
}

/** All eval runs, oldest first (chronological order for trend charts). */
export async function getEvalRuns(): Promise<EvalRun[]> {
  try {
    const { rows } = await getPool().query<EvalRun>(
      `SELECT id, name, model, git_sha, status, notes,
              precision, recall, f1, avg_cost_usd, avg_latency_ms, total_tokens,
              started_at, completed_at, created_at
       FROM eval_runs
       ORDER BY created_at ASC`
    );
    return rows;
  } catch (err) {
    throw new DbError("Could not query eval_runs from Postgres", err);
  }
}

/** Most recent completed run with scored metrics, for the headline stat cards. */
export async function getLatestEvalRun(): Promise<EvalRun | null> {
  try {
    const { rows } = await getPool().query<EvalRun>(
      `SELECT id, name, model, git_sha, status, notes,
              precision, recall, f1, avg_cost_usd, avg_latency_ms, total_tokens,
              started_at, completed_at, created_at
       FROM eval_runs
       WHERE status = 'completed' AND f1 IS NOT NULL
       ORDER BY created_at DESC
       LIMIT 1`
    );
    return rows[0] ?? null;
  } catch (err) {
    throw new DbError("Could not query eval_runs from Postgres", err);
  }
}
