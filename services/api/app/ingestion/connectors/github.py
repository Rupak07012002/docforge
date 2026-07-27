from __future__ import annotations

import pathlib
import subprocess
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass

from app.ingestion.chunking.code import LANGUAGE_BY_EXTENSION, language_for_path

MARKDOWN_EXTENSIONS = {".md", ".mdx"}
IGNORED_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv",
    "dist", "build", ".next", ".turbo", ".mypy_cache", ".ruff_cache",
}
MAX_FILE_BYTES = 1_000_000


@dataclass(frozen=True)
class RepoFile:
    path: str
    doc_type: str  # "code" | "markdown"
    language: str | None
    content: str


class GitHubConnector:
    """Pulls a repo via a shallow git clone and walks it for ingestable files.

    Uses `git clone` rather than the GitHub API so it works uniformly for
    public/private repos and for local `file://` fixtures in tests.
    """

    def __init__(self, github_token: str | None = None) -> None:
        self.github_token = github_token

    def clone(self, repo_url: str, ref: str = "HEAD", dest: pathlib.Path | None = None) -> pathlib.Path:
        dest = dest or pathlib.Path(tempfile.mkdtemp(prefix="docforge-repo-"))
        clone_url = self._authenticated_url(repo_url)

        subprocess.run(
            ["git", "clone", "--depth", "1", "--quiet", clone_url, str(dest)],
            check=True,
            capture_output=True,
            text=True,
        )

        if ref and ref != "HEAD":
            subprocess.run(
                ["git", "-C", str(dest), "fetch", "--depth", "1", "--quiet", "origin", ref],
                check=True,
                capture_output=True,
                text=True,
            )
            subprocess.run(
                ["git", "-C", str(dest), "checkout", "--quiet", ref],
                check=True,
                capture_output=True,
                text=True,
            )

        return dest

    def _authenticated_url(self, repo_url: str) -> str:
        if self.github_token and repo_url.startswith("https://github.com/"):
            return repo_url.replace(
                "https://github.com/", f"https://x-access-token:{self.github_token}@github.com/"
            )
        return repo_url

    def iter_files(self, repo_dir: pathlib.Path) -> Iterator[RepoFile]:
        for path in sorted(repo_dir.rglob("*")):
            if not path.is_file():
                continue
            if any(part in IGNORED_DIRS for part in path.parts):
                continue

            ext = path.suffix.lower()
            if ext in LANGUAGE_BY_EXTENSION:
                doc_type, language = "code", language_for_path(str(path))
            elif ext in MARKDOWN_EXTENSIONS:
                doc_type, language = "markdown", None
            else:
                continue

            try:
                if path.stat().st_size > MAX_FILE_BYTES:
                    continue
                content = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue

            yield RepoFile(
                path=path.relative_to(repo_dir).as_posix(),
                doc_type=doc_type,
                language=language,
                content=content,
            )
