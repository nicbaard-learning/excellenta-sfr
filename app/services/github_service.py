"""GitHub update checker – monitors the official SCF repository for new releases.

Target repository: https://github.com/securecontrolsframework/securecontrolsframework

Uses the GitHub REST API to check for latest releases and commits.
Results are cached in memory and persisted to the latest ImportRun record.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Callable, TypeVar

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models.import_run import ImportRun

logger = logging.getLogger(__name__)

# ── Constants ───────────────────────────────────────────────────────────
GITHUB_API_URL = "https://api.github.com/repos/securecontrolsframework/securecontrolsframework"
RELEASES_URL = f"{GITHUB_API_URL}/releases/latest"
COMMITS_URL = f"{GITHUB_API_URL}/commits?per_page=1"
DEFAULT_TIMEOUT = 15.0  # seconds

# In-memory cache of the last check result
_last_check: dict[str, Any] | None = None
_last_check_time: datetime | None = None

T = TypeVar("T")


class GitHubRateLimited(Exception):
    """GitHub refused the request because the API rate limit was hit."""


def _github_headers() -> dict[str, str]:
    """Request headers, with an Authorization header when GITHUB_TOKEN is set.

    Unauthenticated calls share a 60-requests-per-hour limit per IP address;
    a token raises that to 5,000 per hour for the token's owner.
    """
    headers = {"Accept": "application/vnd.github.v3+json"}
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"
    return headers


def _github_get(url: str) -> httpx.Response:
    """GET a GitHub API URL, raising GitHubRateLimited on a rate-limit refusal."""
    response = httpx.get(url, timeout=DEFAULT_TIMEOUT, headers=_github_headers())
    if response.status_code in (403, 429) and (
        response.headers.get("x-ratelimit-remaining") == "0"
        or "rate limit" in response.text.lower()
    ):
        raise GitHubRateLimited(response.headers.get("x-ratelimit-reset"))
    response.raise_for_status()
    return response


def _log_rate_limited(exc: GitHubRateLimited) -> None:
    reset = exc.args[0] if exc.args else None
    when = ""
    if reset and str(reset).isdigit():
        when = " until " + datetime.fromtimestamp(int(reset), timezone.utc).strftime("%H:%M UTC")
    logger.info(
        "GitHub update check skipped: API rate limit reached%s%s",
        when,
        "" if settings.github_token else " (set GITHUB_TOKEN to raise the limit)",
    )


class GitHubCheckResult:
    """Result of a GitHub update check."""

    def __init__(
        self,
        update_available: bool = False,
        current_tag: str | None = None,
        latest_tag: str | None = None,
        latest_commit: str | None = None,
        latest_release_url: str | None = None,
        release_notes: str | None = None,
        error: str | None = None,
        checked_at: str | None = None,
    ):
        self.update_available = update_available
        self.current_tag = current_tag
        self.latest_tag = latest_tag
        self.latest_commit = latest_commit
        self.latest_release_url = latest_release_url
        self.release_notes = release_notes
        self.error = error
        self.checked_at = checked_at or datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict[str, Any]:
        return {
            "update_available": self.update_available,
            "current_tag": self.current_tag,
            "latest_tag": self.latest_tag,
            "latest_commit": self.latest_commit,
            "latest_release_url": self.latest_release_url,
            "release_notes": self.release_notes,
            "error": self.error,
            "checked_at": self.checked_at,
        }


def _release_key(tag: str | None) -> tuple[int, int] | None:
    """(year, release) from a tag such as "2026.4", "v2026.4" or "2026.4.1"."""
    m = re.match(r"^\s*v?(\d{4})\.(\d+)", tag or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def is_newer_release(latest_tag: str | None, loaded: str | None) -> bool:
    """True when GitHub's latest tag is a later SCF release than the loaded one.

    Patch tags (2026.4.1) count as the same release as 2026.4. Nothing loaded
    yet means any tag is news; tags that don't parse fall back to "differs".
    """
    if not latest_tag:
        return False
    if not loaded:
        return True
    latest_key, loaded_key = _release_key(latest_tag), _release_key(loaded)
    if latest_key and loaded_key:
        return latest_key > loaded_key
    return latest_tag.strip() != loaded.strip()


def _fetch_or_none(fetch: Callable[[], T], what: str) -> T | None:
    """Run a GitHub fetch, logging and swallowing every error except rate limits."""
    try:
        return fetch()
    except GitHubRateLimited:
        raise
    except httpx.TimeoutException:
        logger.warning("Timed out fetching %s from GitHub", what)
    except httpx.HTTPStatusError as exc:
        logger.warning("GitHub API error fetching %s: %s", what, exc)
    except Exception as exc:
        logger.warning("Unexpected error fetching %s: %s", what, exc)
    return None


def _fetch_latest_release() -> dict[str, Any]:
    data = _github_get(RELEASES_URL).json()
    return {
        "tag_name": data.get("tag_name"),
        "html_url": data.get("html_url"),
        "body": data.get("body", ""),
        "published_at": data.get("published_at"),
    }


def _fetch_latest_commit() -> str | None:
    data = _github_get(COMMITS_URL).json()
    if data and len(data) > 0:
        return data[0].get("sha")
    return None


def get_latest_github_release() -> dict[str, Any] | None:
    """Fetch the latest release from the SCF GitHub repository.

    Returns:
        Dict with tag_name, html_url, body, published_at if successful.
        None if the request fails.
    """
    try:
        return _fetch_or_none(_fetch_latest_release, "latest release")
    except GitHubRateLimited as exc:
        _log_rate_limited(exc)
        return None


def get_latest_github_commit() -> str | None:
    """Fetch the latest commit SHA from the SCF GitHub repository's default branch.

    Returns:
        The full commit SHA string if successful, None otherwise.
    """
    try:
        return _fetch_or_none(_fetch_latest_commit, "latest commit")
    except GitHubRateLimited as exc:
        _log_rate_limited(exc)
        return None


def check_for_updates(session: Session | None = None) -> GitHubCheckResult:
    """Check the official SCF GitHub repository for new releases.

    Compares the latest GitHub release tag against what's stored in our
    database to determine if an update is available.

    Args:
        session: Optional DB session. If None, creates one.

    Returns:
        GitHubCheckResult with update status and metadata.
    """
    global _last_check, _last_check_time

    own_session = False
    if session is None:
        session = SessionLocal()
        own_session = True

    try:
        # Get the latest stored tag from the most recent ImportRun
        latest_import = (
            session.query(ImportRun)
            .filter(ImportRun.latest_github_tag.isnot(None))
            .order_by(ImportRun.started_at.desc())
            .first()
        )
        current_tag = latest_import.latest_github_tag if latest_import else None

        # Fetch latest from GitHub. If the first call is rate-limited, skip
        # the second (it would be refused too) and log one INFO line.
        release_data, latest_commit, rate_limited = None, None, False
        try:
            release_data = _fetch_or_none(_fetch_latest_release, "latest release")
            latest_commit = _fetch_or_none(_fetch_latest_commit, "latest commit")
        except GitHubRateLimited as exc:
            _log_rate_limited(exc)
            rate_limited = True

        if not release_data and not latest_commit:
            result = GitHubCheckResult(
                error=(
                    "GitHub API rate limit reached; try again later"
                    if rate_limited
                    else "Could not reach GitHub API"
                ),
                current_tag=current_tag,
            )
        else:
            latest_tag = release_data.get("tag_name") if release_data else None
            latest_release_url = release_data.get("html_url") if release_data else None
            release_notes = release_data.get("body") if release_data else None

            # An update is available when GitHub is ahead of the SCF release
            # loaded in the database (not of the tag the last check saw).
            from app.importers.frameworks import current_scf_version

            loaded = current_scf_version(session)
            update_available = is_newer_release(latest_tag, loaded)
            if loaded:
                current_tag = loaded

            # Persist the latest tag and commit to the ImportRun table
            if latest_tag or latest_commit:
                # Update the most recent ImportRun or create a tracking record
                tracking = latest_import
                if tracking:
                    if latest_tag:
                        tracking.latest_github_tag = latest_tag
                    if latest_commit:
                        tracking.last_checked_github_commit = latest_commit
                else:
                    tracking = ImportRun(
                        filename="github-check",
                        status="completed",
                        latest_github_tag=latest_tag or "",
                        last_checked_github_commit=latest_commit or "",
                        sheets_processed="[]",
                        rows_loaded=0,
                    )
                    session.add(tracking)
                session.commit()

            result = GitHubCheckResult(
                update_available=update_available,
                current_tag=current_tag,
                latest_tag=latest_tag,
                latest_commit=latest_commit,
                latest_release_url=latest_release_url,
                release_notes=release_notes,
            )

        # Update cache
        _last_check = result.to_dict()
        _last_check_time = datetime.now(timezone.utc)

        return result

    except Exception as exc:
        logger.exception("GitHub update check failed: %s", exc)
        return GitHubCheckResult(error=str(exc))
    finally:
        if own_session:
            session.close()


def get_cached_check() -> dict[str, Any] | None:
    """Get the last cached GitHub check result, if any."""
    global _last_check
    return _last_check
