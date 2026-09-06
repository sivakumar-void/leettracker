"""Smoke tests locking core LeetTracker behavior."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from auth import hash_password, verify_password
from extract import _parse_stats
from utils import sanitize_class_id, validate_leetcode_username, validate_roll_number, validate_upload


def test_password_roundtrip() -> None:
    h = hash_password("test123")
    assert verify_password("test123", h)
    assert not verify_password("wrong", h)


def test_parse_stats_skips_all_bucket() -> None:
    matched = {
        "submitStatsGlobal": {
            "acSubmissionNum": [
                {"difficulty": "All", "count": 100},
                {"difficulty": "Easy", "count": 40},
                {"difficulty": "Medium", "count": 50},
                {"difficulty": "Hard", "count": 10},
            ]
        },
        "profile": {"ranking": 12345},
    }
    stats = _parse_stats(matched)
    assert stats["total_solved"] == 100
    assert stats["easy_solved"] == 40
    assert stats["global_ranking"] == 12345


def test_validation() -> None:
    assert validate_roll_number("23CS001")
    assert not validate_roll_number("bad roll!")
    assert validate_leetcode_username("alice_lc-123")
    assert not validate_leetcode_username("")
    assert sanitize_class_id("../../etc") == "etc"
    ok, _ = validate_upload(100, "data.xlsx")
    assert ok
    ok, _ = validate_upload(100, "data.exe")
    assert not ok
