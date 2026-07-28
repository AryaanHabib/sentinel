-- Sentinel initial schema
-- Assumption: no schema was supplied in the request, so tables below are a
-- reasonable default for a GitHub-integrated AI review pipeline (ingestion
-- pulls repos/PRs, agent produces reviews/findings, eval_runs/eval_cases
-- track offline evaluation of the agent). Adjust as needed.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE repositories (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    github_id        BIGINT NOT NULL UNIQUE,
    owner            TEXT NOT NULL,
    name             TEXT NOT NULL,
    full_name        TEXT NOT NULL UNIQUE,
    default_branch   TEXT NOT NULL DEFAULT 'main',
    installation_id  BIGINT,
    is_active        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE reviews (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    repo_id        UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    pr_number      INTEGER NOT NULL,
    commit_sha     TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'pending'
                   CHECK (status IN ('pending', 'running', 'completed', 'failed')),
    triggered_by   TEXT,
    summary        TEXT,
    started_at     TIMESTAMPTZ,
    completed_at   TIMESTAMPTZ,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE findings (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    review_id     UUID NOT NULL REFERENCES reviews(id) ON DELETE CASCADE,
    file_path     TEXT NOT NULL,
    line_start    INTEGER,
    line_end      INTEGER,
    severity      TEXT NOT NULL
                  CHECK (severity IN ('info', 'low', 'medium', 'high', 'critical')),
    category      TEXT,
    title         TEXT NOT NULL,
    description   TEXT,
    suggestion    TEXT,
    confidence    REAL,
    is_resolved   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE eval_runs (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name          TEXT NOT NULL,
    model         TEXT NOT NULL,
    git_sha       TEXT,
    status        TEXT NOT NULL DEFAULT 'pending'
                  CHECK (status IN ('pending', 'running', 'completed', 'failed')),
    notes         TEXT,
    started_at    TIMESTAMPTZ,
    completed_at  TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE eval_cases (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    eval_run_id     UUID NOT NULL REFERENCES eval_runs(id) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    input           JSONB NOT NULL,
    expected_output JSONB,
    actual_output   JSONB,
    passed          BOOLEAN,
    score           REAL,
    latency_ms      INTEGER,
    error           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Required composite indexes
CREATE INDEX idx_findings_review_severity ON findings (review_id, severity);
CREATE INDEX idx_reviews_repo_created_desc ON reviews (repo_id, created_at DESC);

-- Supporting indexes
CREATE INDEX idx_reviews_repo_id ON reviews (repo_id);
CREATE INDEX idx_eval_cases_eval_run_id ON eval_cases (eval_run_id);
CREATE UNIQUE INDEX idx_reviews_repo_pr_sha ON reviews (repo_id, pr_number, commit_sha);
