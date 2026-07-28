-- Sample data for local development / the dashboard portfolio demo.
-- Safe to re-run: resets the demo tables to a known state each time.
TRUNCATE TABLE eval_cases, eval_runs, findings, reviews, repositories RESTART IDENTITY CASCADE;

INSERT INTO repositories (github_id, owner, name, full_name, default_branch)
VALUES
    (123456, 'acme', 'widgets', 'acme/widgets', 'main'),
    (789012, 'acme', 'payments-service', 'acme/payments-service', 'main');

-- acme/widgets #42: completed, one of each severity
INSERT INTO reviews (repo_id, pr_number, commit_sha, status, triggered_by, model, summary, total_tokens, latency_ms, started_at, completed_at, created_at)
SELECT r.id, 42, 'deadbeef1234', 'completed', 'webhook', 'gpt-4',
       'Sentinel found 4 issue(s): 1 critical, 1 high, 1 medium, 1 low.',
       15420, 9480,
       now() - interval '2 days' - interval '5 minutes', now() - interval '2 days', now() - interval '2 days'
FROM repositories r WHERE r.full_name = 'acme/widgets';

INSERT INTO findings (review_id, file_path, diff_position, line_start, line_end, severity, category, title, description, suggestion, confidence)
SELECT v.id, 'src/db/orders.go', 22, 21, 24, 'critical', 'security',
       'SQL injection via string-concatenated query',
       'The order lookup query is built with fmt.Sprintf and untrusted input instead of a parameterized query, allowing SQL injection.',
       'Use a parameterized query (db.Query with placeholders) instead of concatenating customerID into the SQL string.', 0.93
FROM reviews v JOIN repositories r ON r.id = v.repo_id
WHERE r.full_name = 'acme/widgets' AND v.pr_number = 42;

INSERT INTO findings (review_id, file_path, diff_position, line_start, line_end, severity, category, title, description, suggestion, confidence)
SELECT v.id, 'src/handlers/shipping.go', 47, 45, 48, 'high', 'correctness',
       'Missing nil check before dereferencing shipping address',
       'order.Shipping can be nil for pre-paid pickup orders; dereferencing it here will panic.',
       'Return an error or fall back to a default address when order.Shipping is nil.', 0.81
FROM reviews v JOIN repositories r ON r.id = v.repo_id
WHERE r.full_name = 'acme/widgets' AND v.pr_number = 42;

INSERT INTO findings (review_id, file_path, diff_position, line_start, line_end, severity, category, title, description, suggestion, confidence)
SELECT v.id, 'src/main.go', 12, 10, 14, 'medium', 'error-handling',
       'Unchecked error return', 'The return value of os.Open is not checked.',
       'Check the error and return early.', 0.82
FROM reviews v JOIN repositories r ON r.id = v.repo_id
WHERE r.full_name = 'acme/widgets' AND v.pr_number = 42;

INSERT INTO findings (review_id, file_path, diff_position, line_start, line_end, severity, category, title, description, suggestion, confidence)
SELECT v.id, 'src/handler.py', 55, 55, 55, 'low', 'style',
       'Line exceeds 100 characters', 'Long line reduces readability.',
       'Wrap the expression across multiple lines.', 0.60
FROM reviews v JOIN repositories r ON r.id = v.repo_id
WHERE r.full_name = 'acme/widgets' AND v.pr_number = 42;

-- acme/widgets #57: completed, minor findings only
INSERT INTO reviews (repo_id, pr_number, commit_sha, status, triggered_by, model, summary, total_tokens, latency_ms, started_at, completed_at, created_at)
SELECT r.id, 57, 'f00dcafe5678', 'completed', 'webhook', 'gpt-4',
       'Sentinel found 2 issue(s): 1 low, 1 info.',
       6210, 4120,
       now() - interval '6 hours' - interval '4 minutes', now() - interval '6 hours', now() - interval '6 hours'
FROM repositories r WHERE r.full_name = 'acme/widgets';

INSERT INTO findings (review_id, file_path, diff_position, line_start, line_end, severity, category, title, description, suggestion, confidence)
SELECT v.id, 'src/utils/pagination.ts', 9, 8, 10, 'low', 'correctness',
       'Off-by-one in page slice bounds', 'end + 1 includes one extra item beyond the intended page boundary.',
       'Use items.slice(start, end) without the extra +1.', 0.71
FROM reviews v JOIN repositories r ON r.id = v.repo_id
WHERE r.full_name = 'acme/widgets' AND v.pr_number = 57;

INSERT INTO findings (review_id, file_path, diff_position, line_start, line_end, severity, category, title, description, suggestion, confidence)
SELECT v.id, 'src/utils/pagination.ts', 3, 3, 3, 'info', 'maintainability',
       'Exported function lacks a doc comment', 'totalPages has no comment explaining its rounding behavior.',
       'Add a short comment noting it rounds up to include a partial final page.', 0.45
FROM reviews v JOIN repositories r ON r.id = v.repo_id
WHERE r.full_name = 'acme/widgets' AND v.pr_number = 57;

-- acme/widgets #61: still running (no findings yet)
INSERT INTO reviews (repo_id, pr_number, commit_sha, status, triggered_by, model, started_at, created_at)
SELECT r.id, 61, '1234abcd5678', 'running', 'webhook', 'gpt-4',
       now() - interval '2 minutes', now() - interval '2 minutes'
FROM repositories r WHERE r.full_name = 'acme/widgets';

-- acme/payments-service #12: failed before any findings were produced
INSERT INTO reviews (repo_id, pr_number, commit_sha, status, triggered_by, model, summary, latency_ms, started_at, completed_at, created_at)
SELECT r.id, 12, 'badc0ffee123', 'failed', 'webhook', 'gpt-4',
       'Review failed: GitHub API returned 404 for pull request diff.',
       860,
       now() - interval '1 day' - interval '1 minute', now() - interval '1 day', now() - interval '1 day'
FROM repositories r WHERE r.full_name = 'acme/payments-service';

-- acme/payments-service #15: completed, a critical + a medium finding
INSERT INTO reviews (repo_id, pr_number, commit_sha, status, triggered_by, model, summary, total_tokens, latency_ms, started_at, completed_at, created_at)
SELECT r.id, 15, '9988776655aa', 'completed', 'webhook', 'gpt-4',
       'Sentinel found 2 issue(s): 1 critical, 1 medium.',
       11230, 6940,
       now() - interval '30 minutes' - interval '5 minutes', now() - interval '30 minutes', now() - interval '30 minutes'
FROM repositories r WHERE r.full_name = 'acme/payments-service';

INSERT INTO findings (review_id, file_path, diff_position, line_start, line_end, severity, category, title, description, suggestion, confidence)
SELECT v.id, 'src/config/secrets.py', 4, 4, 4, 'critical', 'security',
       'Hardcoded default database password',
       'DEFAULT_DB_PASSWORD is a hardcoded fallback used whenever DB_PASSWORD is unset, and it looks like a real credential.',
       'Remove the hardcoded fallback and fail startup if DB_PASSWORD is not set.', 0.88
FROM reviews v JOIN repositories r ON r.id = v.repo_id
WHERE r.full_name = 'acme/payments-service' AND v.pr_number = 15;

INSERT INTO findings (review_id, file_path, diff_position, line_start, line_end, severity, category, title, description, suggestion, confidence)
SELECT v.id, 'src/billing/session_store.py', 16, 15, 17, 'medium', 'concurrency',
       'Unsynchronized read-modify-write on shared session hit counter',
       'record_hit reads and writes session["hits"] without a lock, so concurrent requests for the same token can lose increments.',
       'Guard the increment with a lock, or use an atomic counter.', 0.68
FROM reviews v JOIN repositories r ON r.id = v.repo_id
WHERE r.full_name = 'acme/payments-service' AND v.pr_number = 15;

-- Eval harness runs over time (services/agent/eval), improving as the prompts
-- and retrieval context were tuned.
INSERT INTO eval_runs (name, model, git_sha, status, notes, precision, recall, f1, avg_cost_usd, avg_latency_ms, total_tokens, started_at, completed_at, created_at)
VALUES
    ('fixture-eval-20260721T090000Z', 'gpt-4', 'a1b2c3d', 'completed',
     'Fixture eval over 10 fixtures using gpt-4: precision=0.62 recall=0.71 f1=0.66, avg cost=$0.0421/fixture, avg latency=8200ms.',
     0.62, 0.71, 0.66, 0.0421, 8200, 48000,
     now() - interval '6 days' - interval '4 minutes', now() - interval '6 days', now() - interval '6 days'),
    ('fixture-eval-20260722T090000Z', 'gpt-4', 'b7c9e1f', 'completed',
     'Fixture eval over 10 fixtures using gpt-4: precision=0.68 recall=0.74 f1=0.71, avg cost=$0.0455/fixture, avg latency=7900ms.',
     0.68, 0.74, 0.71, 0.0455, 7900, 51000,
     now() - interval '5 days' - interval '4 minutes', now() - interval '5 days', now() - interval '5 days'),
    ('fixture-eval-20260724T090000Z', 'gpt-4', 'c4d8a02', 'completed',
     'Fixture eval over 10 fixtures using gpt-4: precision=0.71 recall=0.79 f1=0.75, avg cost=$0.0480/fixture, avg latency=7600ms.',
     0.71, 0.79, 0.75, 0.0480, 7600, 53500,
     now() - interval '3 days' - interval '4 minutes', now() - interval '3 days', now() - interval '3 days'),
    ('fixture-eval-20260726T090000Z', 'gpt-4', 'd9f3b56', 'completed',
     'Fixture eval over 10 fixtures using gpt-4: precision=0.75 recall=0.82 f1=0.78, avg cost=$0.0512/fixture, avg latency=7300ms.',
     0.75, 0.82, 0.78, 0.0512, 7300, 55800,
     now() - interval '1 day' - interval '4 minutes', now() - interval '1 day', now() - interval '1 day'),
    ('fixture-eval-20260727T070000Z', 'gpt-4', 'e2a7c19', 'completed',
     'Fixture eval over 10 fixtures using gpt-4: precision=0.80 recall=0.85 f1=0.82, avg cost=$0.0498/fixture, avg latency=7100ms.',
     0.80, 0.85, 0.82, 0.0498, 7100, 56200,
     now() - interval '2 hours' - interval '4 minutes', now() - interval '2 hours', now() - interval '2 hours');

-- Per-fixture cases for the latest run only (representative sample).
INSERT INTO eval_cases (eval_run_id, name, input, expected_output, actual_output, passed, score, latency_ms)
SELECT e.id, fixture.name,
       jsonb_build_object('file', fixture.file, 'planted_bug_count', fixture.bug_count),
       jsonb_build_object('bugs', fixture.bugs),
       jsonb_build_object('true_positives', fixture.tp, 'false_positives', fixture.fp, 'false_negatives', fixture.fn),
       fixture.f1 >= 0.5,
       fixture.f1,
       fixture.latency_ms
FROM eval_runs e
CROSS JOIN (VALUES
    ('01_user_lookup', 'sample.py', 2, '[{"type":"sql_injection","line":6},{"type":"missing_null_check","line":13}]'::jsonb, 2, 0, 0, 1.0, 6800),
    ('02_auth_config', 'auth.js', 2, '[{"type":"hardcoded_secret","line":1},{"type":"off_by_one","line":5}]'::jsonb, 2, 0, 0, 1.0, 6500),
    ('03_cache', 'sample.py', 2, '[{"type":"race_condition","line":8},{"type":"missing_null_check","line":16}]'::jsonb, 1, 1, 1, 0.5, 7100),
    ('04_pagination', 'pagination.js', 2, '[{"type":"off_by_one","line":4},{"type":"off_by_one","line":8}]'::jsonb, 2, 0, 0, 1.0, 6200),
    ('05_config', 'sample.py', 2, '[{"type":"hardcoded_secret","line":4},{"type":"hardcoded_secret","line":14}]'::jsonb, 2, 0, 0, 1.0, 6100),
    ('06_order_processor', 'orderProcessor.js', 1, '[{"type":"race_condition","line":6}]'::jsonb, 1, 0, 0, 1.0, 6900),
    ('07_inventory', 'sample.py', 2, '[{"type":"off_by_one","line":4},{"type":"off_by_one","line":12}]'::jsonb, 1, 0, 1, 0.67, 6400),
    ('08_db_query', 'db.js', 2, '[{"type":"sql_injection","line":2},{"type":"missing_null_check","line":7}]'::jsonb, 2, 1, 0, 0.8, 7300),
    ('09_session_store', 'sample.py', 2, '[{"type":"hardcoded_secret","line":3},{"type":"race_condition","line":16}]'::jsonb, 2, 0, 0, 1.0, 7500),
    ('10_validator', 'validator.js', 2, '[{"type":"missing_null_check","line":2},{"type":"off_by_one","line":9}]'::jsonb, 1, 0, 1, 0.67, 6100)
) AS fixture(name, file, bug_count, bugs, tp, fp, fn, f1, latency_ms)
WHERE e.name = 'fixture-eval-20260727T070000Z';
