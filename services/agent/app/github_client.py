from __future__ import annotations

import logging
from typing import Any

import httpx

from .models import CandidateFinding

logger = logging.getLogger("agent.github")


class GitHubAPIError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(f"github api error {status_code}: {message}")
        self.status_code = status_code


class GitHubClient:
    def __init__(self, token: str, base_url: str = "https://api.github.com", timeout: float = 30.0):
        self._client = httpx.AsyncClient(
            base_url=base_url,
            headers={
                "Authorization": f"Bearer {token}",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=timeout,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        resp = await self._client.request(method, url, **kwargs)
        if resp.status_code >= 400:
            raise GitHubAPIError(resp.status_code, resp.text)
        return resp

    async def get_repository(self, owner: str, repo: str) -> dict[str, Any]:
        resp = await self._request(
            "GET",
            f"/repos/{owner}/{repo}",
            headers={"Accept": "application/vnd.github+json"},
        )
        return resp.json()

    async def get_pr_diff(self, owner: str, repo: str, pr_number: int) -> str:
        resp = await self._request(
            "GET",
            f"/repos/{owner}/{repo}/pulls/{pr_number}",
            headers={"Accept": "application/vnd.github.v3.diff"},
        )
        return resp.text

    async def post_review(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        commit_sha: str,
        findings: list[CandidateFinding],
        summary_body: str,
        valid_positions: dict[str, set[int]],
    ) -> str:
        """Posts a single PR review. Returns "inline" if comments were
        attached at their diff positions, or "summary" if we fell back to a
        single summary-body comment (either because none of the findings had
        a position GitHub would accept, or because GitHub rejected the
        inline attempt with a 422).
        """
        url = f"/repos/{owner}/{repo}/pulls/{pr_number}/reviews"
        inline = [f for f in findings if f.diff_position in valid_positions.get(f.file_path, set())]
        skipped = [f for f in findings if f not in inline]

        if inline:
            body = summary_body
            if skipped:
                body += "\n\n" + _format_findings_note(
                    skipped, note="not attached inline - position fell outside the diff range"
                )
            payload = {
                "commit_id": commit_sha,
                "body": body,
                "event": "COMMENT",
                "comments": [
                    {"path": f.file_path, "position": f.diff_position, "body": _format_comment_body(f)}
                    for f in inline
                ],
            }
            try:
                await self._request(
                    "POST", url, headers={"Accept": "application/vnd.github+json"}, json=payload
                )
                return "inline"
            except GitHubAPIError as exc:
                if exc.status_code != 422:
                    raise
                logger.warning(
                    "github rejected review with inline comments (422); "
                    "falling back to a summary-only review",
                    extra={"owner": owner, "repo": repo, "pr_number": pr_number},
                )

        fallback_body = summary_body + "\n\n" + _format_findings_note(findings, note=None)
        await self._request(
            "POST",
            url,
            headers={"Accept": "application/vnd.github+json"},
            json={"commit_id": commit_sha, "body": fallback_body, "event": "COMMENT"},
        )
        return "summary"


def _format_comment_body(finding: CandidateFinding) -> str:
    return (
        f"**[{finding.severity.upper()}] {finding.category}** "
        f"(confidence {finding.confidence:.2f})\n\n{finding.description}"
    )


def _format_findings_note(findings: list[CandidateFinding], note: str | None) -> str:
    header = "### Findings" + (f" ({note})" if note else "")
    lines = [header]
    for f in findings:
        lines.append(
            f"- **[{f.severity.upper()}]** `{f.file_path}` (position {f.diff_position}, "
            f"{f.category}, confidence {f.confidence:.2f}): {f.description}"
        )
    return "\n".join(lines)
