"""Authentication engine with PBKDF2 hashing, session timeout, and RBAC."""

import hashlib
import hmac
import secrets
import time
from typing import Any, Optional

import streamlit as st

from config import (
    ADMIN_PASSWORD_HASH,
    ADMIN_USERNAME,
    FACULTY_PASSWORD_HASH,
    FACULTY_USERNAME,
    GUEST_PASSWORD_HASH,
    GUEST_USERNAME,
    PBKDF2_ITERATIONS,
    ROLES,
    SESSION_IDLE_TIMEOUT_MINUTES,
)
from logging_config import get_logger

logger = get_logger(__name__)

SESSION_KEYS = (
    "authenticated",
    "username",
    "role",
    "last_activity",
    "session_token",
)


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256.

    Args:
        password: Plain-text password.
        salt: Optional salt bytes; generated if not provided.

    Returns:
        Stored hash string in format ``salt_hex$hash_hex``.
    """
    if salt is None:
        salt = secrets.token_bytes(32)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"{salt.hex()}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored PBKDF2 hash."""
    try:
        salt_hex, hash_hex = stored_hash.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        derived = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            PBKDF2_ITERATIONS,
        )
        return hmac.compare_digest(derived, expected)
    except (ValueError, AttributeError):
        return False


def _credential_map() -> dict[str, tuple[str, str]]:
    """Build username -> (password_hash, role) mapping from config."""
    mapping: dict[str, tuple[str, str]] = {}
    entries = [
        (ADMIN_USERNAME, ADMIN_PASSWORD_HASH, "admin"),
        (FACULTY_USERNAME, FACULTY_PASSWORD_HASH, "faculty"),
        (GUEST_USERNAME, GUEST_PASSWORD_HASH, "guest"),
    ]
    for username, pwd_hash, role in entries:
        if username and pwd_hash:
            mapping[username.lower()] = (pwd_hash, role)
    return mapping


def authenticate(username: str, password: str) -> Optional[dict[str, Any]]:
    """Authenticate user credentials.

    Returns:
        Dict with username and role on success, else None.
    """
    creds = _credential_map()
    key = username.strip().lower()
    if key not in creds:
        logger.warning("Failed login attempt for unknown user: %s", username)
        return None

    stored_hash, role = creds[key]
    if not verify_password(password, stored_hash):
        logger.warning("Failed login attempt for user: %s", username)
        return None

    logger.info("User authenticated: %s (%s)", username, role)
    return {"username": username.strip(), "role": role}


def init_session_state() -> None:
    """Initialize authentication-related session state keys."""
    defaults = {
        "authenticated": False,
        "username": "",
        "role": "guest",
        "last_activity": 0.0,
        "session_token": "",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def login(user_data: dict[str, Any]) -> None:
    """Establish an authenticated session."""
    init_session_state()
    st.session_state.authenticated = True
    st.session_state.username = user_data["username"]
    st.session_state.role = user_data["role"]
    st.session_state.last_activity = time.time()
    st.session_state.session_token = secrets.token_hex(32)


def logout() -> None:
    """Clear authentication session."""
    for key in SESSION_KEYS:
        if key in st.session_state:
            if key == "role":
                st.session_state[key] = "guest"
            elif key == "authenticated":
                st.session_state[key] = False
            elif key == "last_activity":
                st.session_state[key] = 0.0
            else:
                st.session_state[key] = ""


def is_session_valid() -> bool:
    """Check idle timeout and token presence."""
    if not st.session_state.get("authenticated"):
        return False
    if not st.session_state.get("session_token"):
        return False
    idle_limit = SESSION_IDLE_TIMEOUT_MINUTES * 60
    last = st.session_state.get("last_activity", 0.0)
    if time.time() - last > idle_limit:
        logger.info("Session expired for user: %s", st.session_state.get("username"))
        logout()
        return False
    return True


def touch_session() -> None:
    """Refresh last activity timestamp."""
    if st.session_state.get("authenticated"):
        st.session_state.last_activity = time.time()


def require_auth() -> bool:
    """Ensure user is authenticated; returns True if valid."""
    init_session_state()
    if not is_session_valid():
        return False
    touch_session()
    return True


def get_role() -> str:
    """Return current user role."""
    return st.session_state.get("role", "guest")


def can_write() -> bool:
    """Return True if current role has write privileges."""
    role = get_role()
    return ROLES.get(role, {}).get("can_write", False)


def can_backup() -> bool:
    """Return True if current role can backup/restore."""
    role = get_role()
    return ROLES.get(role, {}).get("can_backup", False)


def render_login_form() -> bool:
    """Render login UI. Returns True on successful login."""
    st.subheader("Sign In")
    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login", use_container_width=True)
        if submitted:
            user = authenticate(username, password)
            if user:
                login(user)
                st.success(f"Welcome, {user['username']}!")
                st.rerun()
            else:
                st.error("Invalid username or password.")
    return False
