"""Resilient LeetCode GraphQL fetcher with caching, rate limiting, and batch progress."""

import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import requests
import streamlit as st

from config import (
    API_CACHE_TTL_SECONDS,
    API_MAX_RETRIES,
    API_RETRY_BASE_SECONDS,
    API_TIMEOUT_SECONDS,
    LEETCODE_GRAPHQL_URL,
    LEETCODE_USER_QUERY,
)
from logging_config import get_logger
from utils import update_student_stats

logger = get_logger(__name__)


@dataclass
class FetchResult:
    """Result of a LeetCode profile fetch."""

    success: bool
    username: str
    data: dict[str, Any] = field(default_factory=dict)
    error: str = ""
    from_cache: bool = False
    offline_mode: bool = False


@dataclass
class BatchReport:
    """Summary of a batch sync operation."""

    successful: list[str] = field(default_factory=list)
    invalid: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def _parse_stats(matched_user: dict[str, Any]) -> dict[str, Any]:
    """Extract solved counts and ranking from GraphQL response."""
    stats = {"easy_solved": 0, "medium_solved": 0, "hard_solved": 0, "total_solved": 0}
    submit_stats = matched_user.get("submitStatsGlobal") or {}
    for entry in submit_stats.get("acSubmissionNum") or []:
        diff = (entry.get("difficulty") or "").lower()
        count = int(entry.get("count") or 0)
        if diff == "easy":
            stats["easy_solved"] = count
            stats["total_solved"] += count
        elif diff == "medium":
            stats["medium_solved"] = count
            stats["total_solved"] += count
        elif diff == "hard":
            stats["hard_solved"] = count
            stats["total_solved"] += count
        # Skip "All" entry — it duplicates the sum above

    profile = matched_user.get("profile") or {}
    stats["global_ranking"] = int(profile.get("ranking") or 0)
    stats["contest_rating"] = 0
    return stats


@st.cache_data(ttl=API_CACHE_TTL_SECONDS, show_spinner=False)
def _cached_fetch(username: str) -> dict[str, Any]:
    """Cached wrapper around the raw API call."""
    return _fetch_raw(username)


def _fetch_raw(username: str) -> dict[str, Any]:
    """Perform HTTP GraphQL request with retries."""
    headers = {
        "Content-Type": "application/json",
        "Referer": f"https://leetcode.com/{username}/",
        "User-Agent": "LeetTracker/1.0",
    }
    payload = {
        "query": LEETCODE_USER_QUERY,
        "variables": {"username": username},
    }

    last_error = ""
    for attempt in range(API_MAX_RETRIES + 1):
        try:
            response = requests.post(
                LEETCODE_GRAPHQL_URL,
                json=payload,
                headers=headers,
                timeout=API_TIMEOUT_SECONDS,
            )
            if response.status_code == 429 or response.status_code >= 500:
                wait = API_RETRY_BASE_SECONDS * (2 ** attempt)
                logger.warning(
                    "HTTP %s for %s, retry %d in %ds",
                    response.status_code, username, attempt + 1, wait,
                )
                time.sleep(wait)
                last_error = f"HTTP {response.status_code}"
                continue

            response.raise_for_status()
            body = response.json()

            if "errors" in body and body["errors"]:
                err_msg = body["errors"][0].get("message", "GraphQL error")
                return {"success": False, "error": err_msg}

            matched = (body.get("data") or {}).get("matchedUser")
            if not matched:
                return {"success": False, "error": "User not found or invalid username."}

            stats = _parse_stats(matched)
            return {"success": True, "data": stats}

        except requests.Timeout:
            last_error = "Request timed out"
            wait = API_RETRY_BASE_SECONDS * (2 ** attempt)
            time.sleep(wait)
        except requests.RequestException as exc:
            last_error = str(exc)
            wait = API_RETRY_BASE_SECONDS * (2 ** attempt)
            time.sleep(wait)
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            return {"success": False, "error": f"Malformed response: {exc}"}

    return {"success": False, "error": last_error or "Max retries exceeded"}


def fetch_leetcode_profile(
    username: str,
    use_cache: bool = True,
    local_fallback: Optional[dict[str, Any]] = None,
) -> FetchResult:
    """Fetch LeetCode profile with cache and offline fallback.

    Args:
        username: LeetCode handle.
        use_cache: Whether to use Streamlit cache.
        local_fallback: Last synced local data for offline mode.

    Returns:
        FetchResult with stats or error details.
    """
    username = username.strip()
    if not username:
        return FetchResult(success=False, username=username, error="Empty username")

    try:
        if use_cache:
            raw = _cached_fetch(username)
        else:
            raw = _fetch_raw(username)
    except Exception as exc:
        logger.error("Fetch exception for %s: %s", username, exc)
        raw = {"success": False, "error": str(exc)}

    if raw.get("success"):
        return FetchResult(
            success=True,
            username=username,
            data=raw["data"],
            from_cache=use_cache,
        )

    if local_fallback:
        return FetchResult(
            success=True,
            username=username,
            data={
                "easy_solved": int(local_fallback.get("easy_solved") or 0),
                "medium_solved": int(local_fallback.get("medium_solved") or 0),
                "hard_solved": int(local_fallback.get("hard_solved") or 0),
                "total_solved": int(local_fallback.get("total_solved") or 0),
                "contest_rating": int(local_fallback.get("contest_rating") or 0),
                "global_ranking": int(local_fallback.get("global_ranking") or 0),
            },
            offline_mode=True,
            error=raw.get("error", "API unavailable"),
        )

    return FetchResult(
        success=False,
        username=username,
        error=raw.get("error", "Unknown error"),
    )


def validate_username_live(username: str) -> tuple[bool, str]:
    """Validate a LeetCode username against the live API."""
    result = fetch_leetcode_profile(username, use_cache=False)
    if result.success and not result.offline_mode:
        return True, "Valid LeetCode username."
    if result.offline_mode:
        return False, "Cannot validate: API offline."
    return False, result.error or "Invalid username."


def sync_student(
    class_id: str,
    student_id: str,
    username: str,
    local_data: Optional[dict[str, Any]] = None,
) -> FetchResult:
    """Sync a single student and persist stats."""
    result = fetch_leetcode_profile(username, local_fallback=local_data)
    if result.success and not result.offline_mode:
        update_student_stats(class_id, student_id, result.data)
    return result


def batch_sync_students(
    students: list[dict[str, Any]],
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
    pause_check: Optional[Callable[[], bool]] = None,
) -> BatchReport:
    """Sync multiple students with progress and cancel/pause support."""
    report = BatchReport()
    total = len(students)

    for i, student in enumerate(students):
        if cancel_check and cancel_check():
            report.skipped.extend(
                s["leetcode_username"] for s in students[i:]
            )
            break

        while pause_check and pause_check():
            time.sleep(0.5)
            if cancel_check and cancel_check():
                report.skipped.extend(
                    s["leetcode_username"] for s in students[i:]
                )
                return report

        username = student.get("leetcode_username", "")
        class_id = student.get("class_id", "")
        student_id = student.get("student_id", "")

        if progress_callback:
            progress_callback(i + 1, total, f"Syncing {username}...")

        local = {
            "easy_solved": student.get("easy_solved"),
            "medium_solved": student.get("medium_solved"),
            "hard_solved": student.get("hard_solved"),
            "total_solved": student.get("total_solved"),
            "contest_rating": student.get("contest_rating"),
            "global_ranking": student.get("global_ranking"),
        }

        result = sync_student(class_id, student_id, username, local_data=local)

        if result.success and not result.offline_mode:
            report.successful.append(username)
        elif result.offline_mode:
            report.failed.append(f"{username} (offline fallback)")
        elif "not found" in (result.error or "").lower() or "invalid" in (result.error or "").lower():
            report.invalid.append(username)
        else:
            report.failed.append(f"{username}: {result.error}")

        time.sleep(0.3)

    if progress_callback:
        progress_callback(total, total, "Complete")

    return report


def clear_api_cache() -> None:
    """Clear Streamlit cached API responses."""
    _cached_fetch.clear()
    logger.info("API cache cleared")
