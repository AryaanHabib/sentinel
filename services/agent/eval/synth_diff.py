from __future__ import annotations


def build_new_file_diff(path: str, content: str) -> str:
    """Synthesizes a unified diff that adds `content` as a brand-new file at
    `path`, in the same format GitHub's application/vnd.github.v3.diff media
    type returns. This lets a fixture be run through the exact same
    app.diffing.parse_diff()/chunk_file_diffs() code path production uses,
    rather than a separate eval-only parser.

    Because this is a single hunk with every line added, GitHub's diff
    position numbering (position 1 = the line right after the first `@@`
    header, incrementing once per line) lines up exactly with the source
    file's own 1-indexed line numbers - which is what lets fixture manifests
    describe planted bugs by plain line number.
    """
    lines = content.splitlines() or [""]
    hunk_header = f"@@ -0,0 +1,{len(lines)} @@"
    body = "\n".join(f"+{line}" for line in lines)
    return (
        f"diff --git a/{path} b/{path}\n"
        "new file mode 100644\n"
        "index 0000000..0000000\n"
        "--- /dev/null\n"
        f"+++ b/{path}\n"
        f"{hunk_header}\n"
        f"{body}\n"
    )
