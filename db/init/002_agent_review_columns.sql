-- Adds columns needed by the review agent: the diff position for a finding
-- (GitHub's line-index-into-the-diff addressing scheme for review
-- comments, distinct from line_start/line_end which remain for display),
-- and per-review token/latency accounting.

ALTER TABLE findings
    ADD COLUMN diff_position INTEGER;

ALTER TABLE reviews
    ADD COLUMN model         TEXT,
    ADD COLUMN total_tokens  INTEGER,
    ADD COLUMN latency_ms    INTEGER;
