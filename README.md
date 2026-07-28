# Sentinel

Sentinel is an AI code-review agent that watches pull requests on your GitHub
repositories and automatically posts a review. A lightweight Go service
verifies and queues incoming webhooks, a Python agent fetches the PR diff,
retrieves related context from the rest of the changed files, runs it through
a two-pass LLM pipeline that checks its own findings before posting them, and
publishes a single review with inline comments anchored to the exact diff
position. Every review and finding is persisted to Postgres, surfaced on a
Next.js dashboard, and scored against a seeded-bug benchmark so the agent's
precision, recall, cost, and latency are measurable rather than anecdotal.

## Project layout

```
services/
  ingestion/   Go webhook receiver — verify, dedupe, enqueue
  agent/       Python/FastAPI review agent + worker
    eval/      Seeded-bug evaluation harness
  dashboard/   Next.js dashboard (reviews, findings, eval metrics)
db/
  init/        Postgres schema migrations
  seed/        Sample data for local development
demo-repo/     A deliberately buggy target repo to open a real PR against
docker-compose.yml
Makefile
```

## Architecture

```
GitHub (pull_request webhook)
        |
        |  HMAC-signed POST /webhook
        v
+------------------------------+
| ingestion (Go)               |
+------------------------------+
  verify signature -> dedupe (Redis SET+TTL) -> LPUSH job
               |
               v
+------------------------------+
| Redis                        |
+------------------------------+
  "review_jobs" list
               |  BRPOP
               v
+----------------------------------------------------------------+
| agent (Python / FastAPI)                                       |
|                                                                |
| 1. fetch PR diff  --------------------------> GitHub REST API  |
| 2. chunk the diff, embed each chunk, build an                  |
|    in-memory vector store over this PR                         |
| 3. pass 1 - retrieve related context, analyze,                 |
|    flag candidate findings                                     |
| 4. pass 2 - retrieve context per candidate,                    |
|    verify, drop likely false positives                         |
| 5. post one review (path + diff position)  --> GitHub REST API |
+----------------------------------------------------------------+
                    |  persist review + findings
                    v
+----------------------------------+
| PostgreSQL                       |
| repositories, reviews, findings, |
| eval_runs, eval_cases            |
+----------------------------------+
                    |                    |
                    v                    v
+------------------------------+   +------------------------------------+
| dashboard (Next.js)          |   | eval harness (services/agent/eval) |
| reviews feed, review detail, |   | 10 seeded-bug fixtures through the |
| evaluations page             |   | same pipeline, no GitHub calls     |
+------------------------------+   +------------------------------------+
```

## The multi-pass agent

A review is more than "send the diff to GPT-4 and post whatever comes back."
Each job runs through five stages:

1. **Fetch.** The agent pulls the PR diff straight from GitHub's REST API
   (`Accept: application/vnd.github.v3.diff`) rather than reconstructing it
   from a local clone.
2. **Chunk.** The diff is parsed per file and annotated with GitHub's own
   review-comment addressing scheme (`diff_position`, not the file's line
   number — see [Engineering notes](#engineering-notes)), then split into
   bounded chunks so each LLM call sees a manageable slice of the change.
3. **Retrieve → analyze (pass 1).** Every chunk is embedded and used to pull
   the top-k most similar chunks from an in-memory cosine-similarity vector
   store built from the same pull request's changed files. The model sees
   the chunk under review plus that related context and flags candidate
   findings as structured JSON (`file_path`, `diff_position`, `severity`,
   `category`, `description`, `confidence`).
4. **Retrieve → verify (pass 2).** Each candidate is re-embedded and given a
   second, targeted retrieval pass, then the model is asked to argue against
   its own finding — keep or drop. This is what catches the common failure
   mode where an issue looks real in isolation but is already handled
   elsewhere in the same PR.
5. **Post.** Surviving findings are posted as a **single** PR review with
   inline comments anchored to `path` + `diff_position`. If GitHub rejects a
   position (422), the agent falls back to one summary-body comment instead
   of failing the review outright.

## Setup

**Prerequisites:** Docker and Docker Compose, a GitHub personal access token
with repo access, a GitHub webhook secret of your choosing, and an OpenAI API
key. If you want a real GitHub webhook to reach your local machine, tunnel
the ingestion service's port with something like `ngrok`.

Copy the example env file and fill in real values (do not commit `.env`):

```bash
cp .env.example .env
```

See [`.env.example`](.env.example) for the full list of variables — secrets
(`OPENAI_API_KEY`, `GITHUB_TOKEN`, `GITHUB_WEBHOOK_SECRET`), Postgres and
Redis connection settings, and service ports.

Then bring everything up:

```bash
make up     # docker compose up --build -d — starts postgres, redis, ingestion, agent, dashboard
make seed   # loads db/seed/seed.sql — sample repos, reviews, findings, and eval runs
make eval   # runs the fixture-based eval harness (services/agent/eval) inside the agent container
make down   # stop everything
```

Once it's up: the dashboard is at `http://localhost:3000`, the agent API at
`http://localhost:8000`, and the ingestion webhook endpoint at
`http://localhost:8080/webhook`. Point a GitHub repository's webhook at the
latter (see [`demo-repo/`](demo-repo/) for a ready-made target repo — push
its `main` and `feature/*` branches to a GitHub repo of your own and open a
PR between them) to watch the whole pipeline run.

## Evaluation

Sentinel's review quality is measured, not assumed. [`services/agent/eval`](services/agent/eval)
contains 10 small fixtures (5 Python, 5 JavaScript) with a realistic mix of
planted bugs — SQL injection, hardcoded secrets, off-by-one errors, missing
null checks, and race conditions — each paired with a manifest of exactly
what was seeded and where.

The harness (`make eval`) feeds every fixture through the *identical* agent
pipeline described above — chunk, embed, retrieve, analyze, verify — without
posting anything to GitHub, matches the surviving findings back to the
planted bugs, and computes:

- **Precision / recall / F1** against the seeded bugs
- **Cost per fixture**, from priced prompt + completion + embedding tokens
- **Latency per fixture**, wall-clock

Each run writes one `eval_runs` row (aggregate metrics) and one `eval_cases`
row per fixture to Postgres, which is what the dashboard's **Evaluations**
page charts over time.

| Metric | Value |
|---|---|
| Precision | _results pending final run_ |
| Recall | _results pending final run_ |
| F1 | _results pending final run_ |
| Avg. cost / fixture | _results pending final run_ |
| Avg. latency / fixture | _results pending final run_ |

## Engineering notes

A few problems here were harder than they first looked:

- **GitHub's diff-position addressing.** Review comments aren't placed by
  file line number — they're placed by `position`, an index into the raw
  diff text that starts at 1 on the line *below* a file's first `@@` hunk
  header and keeps incrementing through every subsequent line, including
  later hunk headers in the same file, until the next file begins. Get this
  wrong and comments land on the wrong line, or GitHub rejects the whole
  review with a 422. The diff parser (`services/agent/app/diffing.py`)
  computes this position while parsing, and the eval harness reuses that
  exact parser against synthetic "new file" diffs — which makes the
  position arithmetic independently verifiable, without depending on any
  LLM behavior to test it.
- **Two-pass false-positive reduction.** Pass 1 is deliberately generous —
  flag anything plausible. Pass 2 re-retrieves context *per candidate* and
  asks the model to verify or drop its own finding against that context.
  Splitting "notice" from "confirm" into two separate calls, each with its
  own retrieval, catches issues that look real in a single chunk but are
  contradicted a few lines — or a few files — away.
- **The polyglot service split.** `ingestion` is a dependency-free Go binary
  because it sits directly in the webhook path and has exactly one job:
  verify, dedupe, enqueue, fast. `agent` is Python because that's where the
  actual complexity lives — LLM orchestration, embeddings, retrieval — and
  it's the ecosystem that tooling is native to. `dashboard` is Next.js
  because it's the recruiter-facing surface and benefits from server-side
  rendering against both the agent's API and Postgres directly. Redis sits
  between ingestion and the agent purely as a thin, fast decoupling layer,
  so a slow review never blocks webhook ingestion.
