import io
import os
import re
import zipfile
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import urlparse

import requests


SUPPORTED_EXTS = {"py", "js", "ts", "tsx", "jsx", "java", "go", "php"}

_WARNED_NO_TOKEN = False


def _github_headers() -> dict:
    """Return headers for GitHub requests.

    If GITHUB_TOKEN is set, use it as a Bearer token for all GitHub API requests.
    If not set, proceed unauthenticated but warn once.
    """
    global _WARNED_NO_TOKEN
    token = (os.getenv("GITHUB_TOKEN") or "").strip()
    if not token:
        if not _WARNED_NO_TOKEN:
            print("Warning: GITHUB_TOKEN not set; GitHub scanning may be rate-limited.")
            _WARNED_NO_TOKEN = True
        return {}
    return {"Authorization": f"Bearer {token}"}


@dataclass
class GitHubFile:
    path: str
    content: str


def fetch_github_sources(url: str, *, max_files: int, max_bytes: int) -> list[GitHubFile]:
    """Fetch code files from a GitHub URL.

    Supports:
      - Repo URL: https://github.com/{owner}/{repo}
      - File URL: https://github.com/{owner}/{repo}/blob/{branch}/{path}

    Limits:
      - max_files: maximum number of files returned
      - max_bytes: maximum total decoded bytes returned
    """
    url = url.strip()
    if not url:
        raise ValueError("Empty GitHub URL")

    parsed = urlparse(url)
    if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        raise ValueError("Only github.com URLs are supported")

    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        raise ValueError("Invalid GitHub URL")

    owner, repo = parts[0], parts[1]

    # Sanitize — prevent path traversal in URL components
    _validate_github_component(owner, "owner")
    _validate_github_component(repo, "repo")

    # File URL: /{owner}/{repo}/blob/{branch}/{file...}
    if len(parts) >= 5 and parts[2] == "blob":
        branch = parts[3]
        _validate_github_component(branch, "branch")
        file_path = "/".join(parts[4:])
        if ".." in file_path:
            raise ValueError("Invalid file path in URL")
        return _fetch_single_file(owner, repo, branch, file_path, max_bytes=max_bytes)

    # Otherwise treat as repo URL
    return _fetch_repo_zip(owner, repo, max_files=max_files, max_bytes=max_bytes)


def _fetch_single_file(owner: str, repo: str, branch: str, file_path: str, *, max_bytes: int) -> list[GitHubFile]:
    ext = _ext(file_path)
    if ext not in SUPPORTED_EXTS:
        raise ValueError(f"Unsupported file type: .{ext}")

    raw = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{file_path}"
    resp = requests.get(raw, headers=_github_headers(), timeout=30)
    if resp.status_code != 200:
        raise ValueError(f"Failed to fetch file (HTTP {resp.status_code})")

    text = resp.text
    if len(text.encode("utf-8")) > max_bytes:
        raise ValueError("File too large")

    return [GitHubFile(path=file_path, content=text)]


def _fetch_repo_zip(owner: str, repo: str, *, max_files: int, max_bytes: int) -> list[GitHubFile]:
    default_branch = _get_default_branch(owner, repo)
    zip_url = f"https://codeload.github.com/{owner}/{repo}/zip/refs/heads/{default_branch}"

    resp = requests.get(zip_url, headers=_github_headers(), timeout=60)
    if resp.status_code != 200:
        raise ValueError(f"Failed to download repo zip (HTTP {resp.status_code})")

    z = zipfile.ZipFile(io.BytesIO(resp.content))
    files: list[GitHubFile] = []
    total_bytes = 0

    for info in z.infolist():
        if info.is_dir():
            continue
        # Avoid massive binaries
        if info.file_size > max_bytes:
            continue

        path = _strip_repo_prefix(info.filename)
        ext = _ext(path)
        if ext not in SUPPORTED_EXTS:
            continue

        # Skip common vendor/build dirs
        if _is_ignored_path(path):
            continue

        raw = z.read(info)
        # best-effort UTF-8
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue

        total_bytes += len(raw)
        if total_bytes > max_bytes:
            break

        files.append(GitHubFile(path=path, content=text))
        if len(files) >= max_files:
            break

    if not files:
        raise ValueError("No supported source files found in repo")

    return files


def _get_default_branch(owner: str, repo: str) -> str:
    api = f"https://api.github.com/repos/{owner}/{repo}"
    resp = requests.get(api, headers=_github_headers(), timeout=30)
    if resp.status_code != 200:
        # fall back to common branches
        return "main"
    data = resp.json()
    return data.get("default_branch") or "main"



def _validate_github_component(value: str, name: str) -> None:
    """Validate a GitHub URL component (owner, repo, branch) for safety."""
    if not value or ".." in value or "\\" in value or value.startswith("/"):
        raise ValueError(f"Invalid GitHub {name}: {value!r}")
    # GitHub usernames/repos only allow alphanumeric, hyphens, underscores, dots
    if not re.match(r'^[\w.\-]+$', value):
        raise ValueError(f"Invalid characters in GitHub {name}: {value!r}")


def _strip_repo_prefix(path: str) -> str:
    # Zip paths are like: repo-branch/some/path/file.py
    parts = path.split("/", 1)
    return parts[1] if len(parts) == 2 else path


def _ext(path: str) -> str:
    if "." not in path:
        return ""
    return path.rsplit(".", 1)[-1].lower()


def _is_ignored_path(path: str) -> bool:
    lowered = path.lower()
    ignore_markers = [
        "node_modules/",
        "dist/",
        "build/",
        ".venv/",
        "venv/",
        "__pycache__/",
        ".git/",
        ".next/",
        "coverage/",
    ]
    return any(m in lowered for m in ignore_markers)
