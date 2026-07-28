from __future__ import annotations

import re
from dataclasses import dataclass, field

_FILE_HEADER_RE = re.compile(r"^diff --git a/(?P<a>.*) b/(?P<b>.*)$")


@dataclass
class DiffLine:
    position: int
    text: str


@dataclass
class FileDiff:
    path: str
    lines: list[DiffLine] = field(default_factory=list)


@dataclass
class Chunk:
    file_path: str
    lines: list[DiffLine]

    @property
    def text(self) -> str:
        header = f"File: {self.file_path}\n"
        body = "\n".join(f"{line.position:>5} | {line.text}" for line in self.lines)
        return header + body


def parse_diff(diff_text: str) -> list[FileDiff]:
    """Splits a unified `git diff` (as returned by GitHub's
    application/vnd.github.v3.diff media type) into per-file sections and
    computes each line's GitHub review "position": the number of lines below
    the *first* `@@` hunk header of that file, counting every line
    (including subsequent hunk headers) from there on. Files with no hunks
    (pure renames, binary diffs) are skipped since there is nothing to
    comment on.
    """
    lines = diff_text.splitlines()
    file_start_indices = [i for i, line in enumerate(lines) if line.startswith("diff --git ")]
    file_start_indices.append(len(lines))

    file_diffs: list[FileDiff] = []
    for start, end in zip(file_start_indices, file_start_indices[1:]):
        section = lines[start:end]
        file_diff = _parse_file_section(section)
        if file_diff is not None and file_diff.lines:
            file_diffs.append(file_diff)
    return file_diffs


def _parse_file_section(section: list[str]) -> FileDiff | None:
    path = _extract_path(section)
    if path is None:
        return None

    diff_lines: list[DiffLine] = []
    position = 0
    started = False
    for line in section:
        if not started:
            if line.startswith("@@"):
                started = True
            continue
        position += 1
        diff_lines.append(DiffLine(position=position, text=line))

    return FileDiff(path=path, lines=diff_lines)


def _extract_path(section: list[str]) -> str | None:
    a_path: str | None = None
    b_path: str | None = None

    for line in section:
        if line.startswith("diff --git a/"):
            m = _FILE_HEADER_RE.match(line)
            if m:
                a_path, b_path = m.group("a"), m.group("b")
        elif line.startswith("+++ "):
            raw = line[4:].strip()
            b_path = None if raw == "/dev/null" else _strip_prefix(raw, "b/")
        elif line.startswith("--- "):
            raw = line[4:].strip()
            a_path = None if raw == "/dev/null" else _strip_prefix(raw, "a/")

    return b_path or a_path


def _strip_prefix(path: str, prefix: str) -> str:
    return path[len(prefix):] if path.startswith(prefix) else path


def chunk_file_diffs(file_diffs: list[FileDiff], max_lines: int) -> list[Chunk]:
    chunks: list[Chunk] = []
    for file_diff in file_diffs:
        for i in range(0, len(file_diff.lines), max_lines):
            chunks.append(Chunk(file_path=file_diff.path, lines=file_diff.lines[i : i + max_lines]))
    return chunks


def valid_positions(file_diffs: list[FileDiff]) -> dict[str, set[int]]:
    return {file_diff.path: {line.position for line in file_diff.lines} for file_diff in file_diffs}
