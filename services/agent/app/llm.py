from __future__ import annotations

import logging

from openai import AsyncOpenAI

from .diffing import Chunk
from .models import CandidateFinding, Pass1Response, VerificationResult
from .usage import Usage
from .vectorstore import ChunkMeta


import os

# Older models accept temperature=0 for consistent output; newer ones
# (e.g. gpt-6-luna) only allow their default. Only send it if configured.
_TEMPERATURE = os.getenv("AGENT_TEMPERATURE")


def _sampling_kwargs() -> dict:
    return {"temperature": float(_TEMPERATURE)} if _TEMPERATURE else {}


logger = logging.getLogger("agent.llm")

PASS1_SYSTEM_PROMPT = (
    "You are a senior software engineer performing a code review on a single "
    "chunk of a pull request diff. Identify concrete, high-signal issues: "
    "bugs, security vulnerabilities, correctness problems, and significant "
    "maintainability concerns. Do not comment on formatting or style nits. "
    "Each finding must reference an exact diff_position number copied from "
    "the left-hand column of the annotated diff you are given - never invent "
    "a position that is not shown there. Respond with a JSON object of the "
    'form {"findings": [{"file_path": string, "diff_position": integer, '
    '"severity": "info"|"low"|"medium"|"high"|"critical", "category": string, '
    '"description": string, "confidence": number between 0 and 1}]}. Return '
    "an empty findings list if there is nothing worth flagging."
)

PASS2_SYSTEM_PROMPT = (
    "You are verifying a candidate code review finding against related "
    "context gathered from elsewhere in the same pull request. Decide "
    "whether the finding is a real, actionable issue or a likely false "
    "positive (for example: contradicted by the related context, already "
    "handled elsewhere, or a misreading of the diff). Respond with a JSON "
    'object: {"verdict": "keep"|"drop", "reason": string}.'
)


def _format_related(related: list[tuple[float, ChunkMeta]]) -> str:
    if not related:
        return "(no related context found)"
    parts = []
    for score, meta in related:
        parts.append(f"--- related chunk from {meta.file_path} (similarity {score:.2f}) ---\n{meta.text}")
    return "\n\n".join(parts)


async def run_pass1(
    client: AsyncOpenAI,
    model: str,
    chunk: Chunk,
    related: list[tuple[float, ChunkMeta]],
) -> tuple[list[CandidateFinding], Usage]:
    user_prompt = (
        f"File under review: {chunk.file_path}\n\n"
        f"Annotated diff chunk (format: `<diff_position> | <diff line>`):\n{chunk.text}\n\n"
        f"Related context from elsewhere in this pull request:\n{_format_related(related)}"
    )

    resp = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": PASS1_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        **_sampling_kwargs(),
        )
    usage = Usage.from_openai(resp.usage)
    raw = resp.choices[0].message.content or "{}"

    try:
        parsed = Pass1Response.model_validate_json(raw)
    except Exception:
        logger.warning(
            "pass1 returned unparseable JSON; skipping chunk", extra={"file_path": chunk.file_path}
        )
        return [], usage

    findings = [
        f if f.file_path == chunk.file_path else f.model_copy(update={"file_path": chunk.file_path})
        for f in parsed.findings
    ]
    return findings, usage


async def run_pass2(
    client: AsyncOpenAI,
    model: str,
    candidate: CandidateFinding,
    related: list[tuple[float, ChunkMeta]],
) -> tuple[VerificationResult, Usage]:
    user_prompt = (
        "Candidate finding:\n"
        f"- file: {candidate.file_path}\n"
        f"- diff_position: {candidate.diff_position}\n"
        f"- severity: {candidate.severity}\n"
        f"- category: {candidate.category}\n"
        f"- description: {candidate.description}\n"
        f"- confidence: {candidate.confidence}\n\n"
        f"Related context from this pull request:\n{_format_related(related)}"
    )

    resp = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": PASS2_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        **_sampling_kwargs(),
    )
    usage = Usage.from_openai(resp.usage)
    raw = resp.choices[0].message.content or ""

    try:
        result = VerificationResult.model_validate_json(raw)
    except Exception:
        logger.warning(
            "pass2 returned unparseable JSON; defaulting to keep",
            extra={"file_path": candidate.file_path},
        )
        result = VerificationResult(verdict="keep", reason="unparseable pass2 response")

    return result, usage
