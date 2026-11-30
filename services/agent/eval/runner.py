from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import statistics
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from openai import AsyncOpenAI
from psycopg_pool import AsyncConnectionPool

from app import diffing, embeddings, llm
from app.config import Settings
from app.logging_config import configure_logging
from app.models import CandidateFinding
from app.usage import Usage
from app.vectorstore import ChunkMeta, VectorStore

from . import db as eval_db
from .matching import PlantedBug, match_findings
from .pricing import price_usage
from .synth_diff import build_new_file_diff

configure_logging()
logger = logging.getLogger("agent.eval")

FIXTURES_DIR = Path(__file__).parent / "fixtures"
PASS_THRESHOLD = 0.5  # a case "passes" once its F1 clears this bar


@dataclass
class FixtureCase:
    name: str
    file_path: str
    source: str
    bugs: list[PlantedBug]


@dataclass
class CaseResult:
    fixture: FixtureCase
    findings: list[CandidateFinding]
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float
    f1: float
    total_tokens: int
    cost_usd: float
    latency_ms: int
    error: Optional[str] = None


def load_fixtures() -> list[FixtureCase]:
    cases = []
    for manifest_path in sorted(FIXTURES_DIR.glob("*/manifest.json")):
        manifest = json.loads(manifest_path.read_text())
        fixture_dir = manifest_path.parent
        source_path = fixture_dir / manifest["file"]
        bugs = [
            PlantedBug(type=b["type"], category=b["category"], line=b["line"], alt_lines=b.get("alt_lines", []))
            for b in manifest["bugs"]
        ]
        cases.append(
            FixtureCase(
                name=fixture_dir.name,
                file_path=manifest["file"],
                source=source_path.read_text(),
                bugs=bugs,
            )
        )
    return cases


def load_eval_settings() -> Settings:
    """Builds the same Settings shape the production worker uses, but reads
    only what the eval pipeline actually needs (no GitHub calls happen here,
    so GITHUB_TOKEN is optional).
    """
    return Settings(
        port=0,
        database_url=os.environ["DATABASE_URL"],
        redis_url=os.getenv("REDIS_URL", ""),
        openai_api_key=os.environ["OPENAI_API_KEY"],
        github_token=os.getenv("GITHUB_TOKEN", ""),
        chat_model=os.getenv("AGENT_CHAT_MODEL", "gpt-4"),
        embedding_model=os.getenv("AGENT_EMBEDDING_MODEL", "text-embedding-3-small"),
        top_k=int(os.getenv("AGENT_TOP_K", "5")),
        chunk_max_lines=int(os.getenv("AGENT_CHUNK_MAX_LINES", "150")),
        review_jobs_key="unused",
        github_api_base="unused",
    )


def _git_sha() -> Optional[str]:
    for env_var in ("GIT_SHA", "SOURCE_VERSION", "GITHUB_SHA"):
        if os.getenv(env_var):
            return os.environ[env_var]
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        return out.stdout.strip() or None
    except Exception:
        return None


async def run_fixture(
    client: AsyncOpenAI, settings: Settings, fixture: FixtureCase, skip_verify: bool = False
) -> CaseResult:
    started = time.monotonic()
    try:
        diff_text = build_new_file_diff(fixture.file_path, fixture.source)
        file_diffs = diffing.parse_diff(diff_text)
        chunks = diffing.chunk_file_diffs(file_diffs, settings.chunk_max_lines)

        chat_usage = Usage()
        embedding_usage = Usage()
        findings: list[CandidateFinding] = []

        if chunks:
            embed_batch = await embeddings.embed_texts(
                client, settings.embedding_model, [c.text for c in chunks]
            )
            embedding_usage += embed_batch.usage
            store = VectorStore(
                embed_batch.vectors, [ChunkMeta(file_path=c.file_path, text=c.text) for c in chunks]
            )

            candidates: list[CandidateFinding] = []
            for i, chunk in enumerate(chunks):
                related = store.top_k(embed_batch.vectors[i], settings.top_k, exclude_index=i)
                found, usage = await llm.run_pass1(client, settings.chat_model, chunk, related)
                chat_usage += usage
                candidates.extend(found)

            if skip_verify:
                findings = candidates          # ablation: keep every pass-1 finding, unverified
            elif candidates:
                cand_batch = await embeddings.embed_texts(
                    client, settings.embedding_model, [c.description for c in candidates]
                )
                embedding_usage += cand_batch.usage

                for candidate, vec in zip(candidates, cand_batch.vectors):
                    related = store.top_k(vec, settings.top_k)
                    verdict, usage = await llm.run_pass2(client, settings.chat_model, candidate, related)
                    chat_usage += usage
                    if verdict.verdict == "keep":
                        findings.append(candidate)

        match = match_findings(fixture.bugs, findings, fixture.file_path)
        cost_usd = price_usage(
            settings.chat_model, chat_usage.prompt_tokens, chat_usage.completion_tokens
        ) + price_usage(settings.embedding_model, embedding_usage.prompt_tokens, embedding_usage.completion_tokens)
        latency_ms = int((time.monotonic() - started) * 1000)

        return CaseResult(
            fixture=fixture,
            findings=findings,
            true_positives=match.true_positives,
            false_positives=match.false_positives,
            false_negatives=match.false_negatives,
            precision=match.precision,
            recall=match.recall,
            f1=match.f1,
            total_tokens=chat_usage.total_tokens + embedding_usage.total_tokens,
            cost_usd=cost_usd,
            latency_ms=latency_ms,
        )
    except Exception as exc:
        logger.exception("fixture failed", extra={"fixture": fixture.name})
        latency_ms = int((time.monotonic() - started) * 1000)
        return CaseResult(
            fixture=fixture,
            findings=[],
            true_positives=0,
            false_positives=0,
            false_negatives=len(fixture.bugs),
            precision=0.0,
            recall=0.0,
            f1=0.0,
            total_tokens=0,
            cost_usd=0.0,
            latency_ms=latency_ms,
            error=str(exc),
        )


def _finding_to_dict(f: CandidateFinding) -> dict:
    return {
        "file_path": f.file_path,
        "diff_position": f.diff_position,
        "severity": f.severity,
        "category": f.category,
        "description": f.description,
        "confidence": f.confidence,
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description="Run the fixture-based agent review eval harness.")
    parser.add_argument("--only", help="Only run the fixture with this directory name (e.g. 01_user_lookup)")
    parser.add_argument(
        "--skip-verify", action="store_true", help="Ablation: skip pass 2 and keep every pass-1 finding"
    )
    args = parser.parse_args()

    settings = load_eval_settings()
    fixtures = load_fixtures()
    if args.only:
        fixtures = [f for f in fixtures if f.name == args.only]
        if not fixtures:
            raise SystemExit(f"no fixture named {args.only!r} under {FIXTURES_DIR}")

    client = AsyncOpenAI(api_key=settings.openai_api_key)
    pool = AsyncConnectionPool(
        conninfo=settings.database_url, min_size=1, max_size=5, kwargs={"autocommit": True}, open=False
    )
    await pool.open()

    mode = "no-verify" if args.skip_verify else "full"
    run_name = f"fixture-eval-{mode}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    eval_run_id = await eval_db.create_eval_run(pool, run_name, settings.chat_model, _git_sha())
    logger.info("eval run started", extra={"eval_run_id": eval_run_id, "fixture_count": len(fixtures)})

    try:
        results: list[CaseResult] = []
        for fixture in fixtures:
            result = await run_fixture(client, settings, fixture, skip_verify=args.skip_verify)
            results.append(result)

            await eval_db.insert_eval_case(
                pool,
                eval_run_id,
                name=fixture.name,
                input_={"file": fixture.file_path, "planted_bug_count": len(fixture.bugs)},
                expected_output={"bugs": [b.__dict__ for b in fixture.bugs]},
                actual_output={
                    "findings": [_finding_to_dict(f) for f in result.findings],
                    "true_positives": result.true_positives,
                    "false_positives": result.false_positives,
                    "false_negatives": result.false_negatives,
                },
                passed=(result.f1 >= PASS_THRESHOLD) if result.error is None else False,
                score=result.f1,
                latency_ms=result.latency_ms,
                error=result.error,
            )

            status = "ERROR" if result.error else f"P={result.precision:.2f} R={result.recall:.2f} F1={result.f1:.2f}"
            logger.info(
                "fixture complete",
                extra={"fixture": fixture.name, "status": status, "latency_ms": result.latency_ms},
            )
        errored = [r.fixture.name for r in results if r.error]
        if errored:
            notes = (
                f"{len(errored)} of {len(results)} fixtures errored ({', '.join(errored)}); "
                "no scores recorded because an error is not the same as a wrong answer."
            )
            await eval_db.fail_eval_run(pool, eval_run_id, notes=notes)
            for r in results:
                if r.error:
                    print(f"{r.fixture.name:<22} ERROR: {r.error}")
            raise SystemExit(f"Eval run marked as failed: {notes}")
        total_tp = sum(r.true_positives for r in results)
        total_fp = sum(r.false_positives for r in results)
        total_fn = sum(r.false_negatives for r in results)
        precision = total_tp / (total_tp + total_fp) if (total_tp + total_fp) else 0.0
        recall = total_tp / (total_tp + total_fn) if (total_tp + total_fn) else 1.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

        avg_cost = statistics.mean(r.cost_usd for r in results) if results else 0.0
        avg_latency_ms = int(statistics.mean(r.latency_ms for r in results)) if results else 0
        total_tokens = sum(r.total_tokens for r in results)

        notes = (
            f"Fixture eval over {len(results)} fixtures using {settings.chat_model}: "
            f"precision={precision:.2f} recall={recall:.2f} f1={f1:.2f}, "
            f"avg cost=${avg_cost:.4f}/fixture, avg latency={avg_latency_ms}ms."
        )
        await eval_db.complete_eval_run(
            pool,
            eval_run_id,
            notes=notes,
            precision=precision,
            recall=recall,
            f1=f1,
            avg_cost_usd=avg_cost,
            avg_latency_ms=avg_latency_ms,
            total_tokens=total_tokens,
        )

        _print_summary(results, precision, recall, f1, avg_cost, avg_latency_ms, total_tokens)

    except Exception as exc:
        await eval_db.fail_eval_run(pool, eval_run_id, notes=f"Eval run failed: {exc}")
        raise
    finally:
        await client.close()
        await pool.close()


def _print_summary(
    results: list[CaseResult],
    precision: float,
    recall: float,
    f1: float,
    avg_cost: float,
    avg_latency_ms: int,
    total_tokens: int,
) -> None:
    print()
    print(f"{'fixture':<22} {'P':>6} {'R':>6} {'F1':>6} {'tokens':>8} {'cost($)':>9} {'latency(ms)':>12}")
    for r in results:
        if r.error:
            print(f"{r.fixture.name:<22} ERROR: {r.error}")
            continue
        print(
            f"{r.fixture.name:<22} {r.precision:>6.2f} {r.recall:>6.2f} {r.f1:>6.2f} "
            f"{r.total_tokens:>8} {r.cost_usd:>9.4f} {r.latency_ms:>12}"
        )
    print("-" * 80)
    print(
        f"{'OVERALL (micro-avg)':<22} {precision:>6.2f} {recall:>6.2f} {f1:>6.2f} "
        f"{total_tokens:>8} {avg_cost:>9.4f} {avg_latency_ms:>12}  (cost/latency are per-fixture averages)"
    )
    print()


if __name__ == "__main__":
    asyncio.run(main())
