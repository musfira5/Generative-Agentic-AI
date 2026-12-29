"""Small, unauthenticated GitHub REST API client for public repositories."""
import base64
import re
from urllib.parse import urlparse
import requests

API_ROOT = "https://api.github.com"
TIMEOUT = 20
HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "RepoPilot-AI"
}


class GitHubAPIError(RuntimeError):
    """Raised when GitHub returns an error or an unexpected response."""


def parse_repo_url(value: str) -> tuple[str, str]:
    """Accept https://github.com/owner/repo and common .git/trailing-slash forms."""
    value = (value or "").strip()
    if not value:
        raise ValueError("Enter a GitHub repository URL.")
    if "://" not in value:
        value = "https://" + value
    parsed = urlparse(value)
    if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        raise ValueError("Please enter a URL from github.com.")
    parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(parts) < 2:
        raise ValueError("Repository URL must include an owner and repository name.")
    owner = parts[0]
    repo = re.sub(r"\.git$", "", parts[1])
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]+", repo):
        raise ValueError("The repository URL contains an invalid owner or name.")
    return owner, repo


class GitHubClient:
    def __init__(self, timeout: int = TIMEOUT):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    def _get(self, path: str):
        response = self.session.get(f"{API_ROOT}{path}", timeout=self.timeout)
        if response.status_code == 404:
            raise GitHubAPIError("Repository or README not found. Check that the repository is public.")
        if response.status_code == 403:
            remaining = response.headers.get("X-RateLimit-Remaining", "?")
            raise GitHubAPIError(f"GitHub rate limit or access restriction (remaining: {remaining}). Try again later.")
        if not response.ok:
            raise GitHubAPIError(f"GitHub API returned HTTP {response.status_code}: {response.text[:250]}")
        try:
            return response.json()
        except ValueError as exc:
            raise GitHubAPIError("GitHub returned an invalid JSON response.") from exc

    def repository_info(self, owner: str, repo: str) -> dict:
        data = self._get(f"/repos/{owner}/{repo}")
        return {
            "name": data.get("full_name", f"{owner}/{repo}"),
            "description": data.get("description") or "No description provided.",
            "stars": data.get("stargazers_count", 0),
            "forks": data.get("forks_count", 0),
            "open_issues": data.get("open_issues_count", 0),
            "owner": (data.get("owner") or {}).get("login", owner),
            "html_url": data.get("html_url", f"https://github.com/{owner}/{repo}"),
            "default_branch": data.get("default_branch", "main"),
            "created_at": data.get("created_at", ""),
            "updated_at": data.get("updated_at", ""),
            "license": (data.get("license") or {}).get("spdx_id", "Not specified"),
            "topics": data.get("topics", []),
        }

    def languages(self, owner: str, repo: str) -> dict:
        data = self._get(f"/repos/{owner}/{repo}/languages")
        total = sum(data.values())
        return {
            "bytes": data,
            "total_bytes": total,
            "percentages": {
                name: round((count / total) * 100, 2) if total else 0
                for name, count in sorted(data.items(), key=lambda item: item[1], reverse=True)
            },
        }

    def readme(self, owner: str, repo: str) -> dict:
        data = self._get(f"/repos/{owner}/{repo}/readme")
        encoded = data.get("content", "")
        try:
            raw = base64.b64decode(encoded).decode("utf-8", errors="replace")
        except (ValueError, TypeError) as exc:
            raise GitHubAPIError("Could not decode the repository README.") from exc
        return {
            "name": data.get("name", "README"),
            "path": data.get("path", "README.md"),
            "html_url": data.get("html_url", ""),
            "text": raw[:45000],
        }
