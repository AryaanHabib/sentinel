-- Aggregate metrics for the fixture-based eval harness (services/agent/eval),
-- computed across all fixtures in a single run.

ALTER TABLE eval_runs
    ADD COLUMN precision      REAL,
    ADD COLUMN recall         REAL,
    ADD COLUMN f1             REAL,
    ADD COLUMN avg_cost_usd   NUMERIC(10, 6),
    ADD COLUMN avg_latency_ms INTEGER,
    ADD COLUMN total_tokens   INTEGER;
