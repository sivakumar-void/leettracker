"""Smoke tests locking core LeetTracker behavior."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import auth
from auth import (
    authenticate,
    create_user,
    hash_password,
    user_exists,
    validate_username,
    verify_password,
)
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


def _fresh_user_store(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(auth, "USERS_FILE", tmp_path / "users.xlsx")
    monkeypatch.setattr(auth, "_credential_map", lambda: {})


def test_signup_first_user_becomes_admin(monkeypatch, tmp_path) -> None:
    _fresh_user_store(monkeypatch, tmp_path)
    ok, _msg, user = create_user("alice", "secret123")
    assert ok
    assert user is not None and user["role"] == "admin"
    assert authenticate("alice", "secret123") == {"username": "alice", "role": "admin"}
    assert authenticate("alice", "wrongpass") is None


def test_signup_validation_and_duplicates(monkeypatch, tmp_path) -> None:
    _fresh_user_store(monkeypatch, tmp_path)
    ok, _msg, _ = create_user("alice", "secret123")
    assert ok
    ok, _msg, user = create_user("bob", "secret123")
    assert ok and user is not None and user["role"] == "student"
    ok, _msg, _ = create_user("ALICE", "otherpass")
    assert not ok
    assert user_exists("alice") and user_exists("BOB")
    assert not validate_username("ab")
    ok, _msg, _ = create_user("ab", "secret123")
    assert not ok
    ok, _msg, _ = create_user("charlie", "123")
    assert not ok


def test_verify_password_rejects_malformed() -> None:
    assert not verify_password("anything", "")
    assert not verify_password("anything", "no-separator-here")
    assert not verify_password("anything", "zzzz$zzzz")
