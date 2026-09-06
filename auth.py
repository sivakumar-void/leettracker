"""Authentication engine with PBKDF2 hashing, session timeout, and RBAC."""

import hashlib
import hmac
import re
import secrets
import time
from datetime import datetime
from typing import Any, Optional

import pandas as pd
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
    USERS_FILE,
    USERNAME_PATTERN,
    USER_COLUMNS,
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
    except Exception:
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

    Checks built-in (.env) accounts first, then self-registered
    accounts in ``users.xlsx``.

    Returns:
        Dict with username and role on success, else None.
    """
    key = username.strip().lower()

    creds = _credential_map()
    if key in creds:
        stored_hash, role = creds[key]
        if verify_password(password, stored_hash):
            logger.info("User authenticated: %s (%s)", username, role)
            return {"username": username.strip(), "role": role}
        logger.warning("Failed login attempt for user: %s", username)
        return None

    for record in _read_users_df().to_dict(orient="records"):
        if str(record.get("username", "")).lower() == key:
            if verify_password(password, str(record.get("password_hash", ""))):
                logger.info("User authenticated: %s (%s)", username, record.get("role"))
                return {"username": str(record["username"]), "role": str(record["role"])}
            logger.warning("Failed login attempt for user: %s", username)
            return None

    logger.warning("Failed login attempt for unknown user: %s", username)
    return None


def _read_users_df() -> "pd.DataFrame":
    """Load registered users; returns empty frame if none yet."""
    if not USERS_FILE.exists():
        return pd.DataFrame(columns=USER_COLUMNS)
    try:
        df = pd.read_excel(USERS_FILE, engine="openpyxl")
        for col in USER_COLUMNS:
            if col not in df.columns:
                df[col] = None
        return df[USER_COLUMNS]
    except Exception as exc:
        logger.error("Failed to read %s: %s", USERS_FILE, exc)
        return pd.DataFrame(columns=USER_COLUMNS)


def _write_users_df(df: "pd.DataFrame") -> None:
    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_excel(USERS_FILE, index=False, engine="openpyxl")


def validate_username(username: str) -> bool:
    """Validate signup username format (3-30 chars, letters/digits/_/-)."""
    return bool(re.match(USERNAME_PATTERN, username.strip()))


def user_exists(username: str) -> bool:
    """Return True if username is taken (built-in or registered)."""
    key = username.strip().lower()
    if key in _credential_map():
        return True
    users = _read_users_df()
    if users.empty:
        return False
    return (users["username"].astype(str).str.lower() == key).any()


def count_all_users() -> int:
    """Count built-in (.env) plus self-registered users."""
    return len(_credential_map()) + len(_read_users_df())


def create_user(username: str, password: str) -> tuple[bool, str, Optional[dict[str, Any]]]:
    """Self-register a new user.

    The very first user on a fresh setup (no accounts anywhere yet)
    becomes ``admin``; everyone after that becomes ``student``
    (read-only until an admin promotes them).

    Returns:
        (ok, message, user_dict_or_None).
    """
    username = username.strip()
    if not validate_username(username):
        return False, "Username must be 3-30 chars: letters, digits, _ or -.", None
    if len(password) < 6:
        return False, "Password must be at least 6 characters.", None
    if user_exists(username):
        return False, f"Username '{username}' is already taken.", None

    role = "admin" if count_all_users() == 0 else "student"
    record = {
        "username": username,
        "password_hash": hash_password(password),
        "role": role,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    df = _read_users_df()
    df = pd.concat([df, pd.DataFrame([record])], ignore_index=True)
    try:
        _write_users_df(df)
    except Exception as exc:
        logger.error("Failed to register user %s: %s", username, exc)
        return False, f"Registration failed: {exc}", None
    logger.info("User registered: %s (%s)", username, role)
    return True, f"Account '{username}' created with role '{role}'.", {"username": username, "role": role}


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
    """Render login + signup UI. Returns True on successful login."""
    if count_all_users() == 0:
        st.info("No accounts exist yet — sign up below to create the first (admin) account.")
    tab_login, tab_signup = st.tabs(["Sign In", "Sign Up"])
    with tab_login:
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
    with tab_signup:
        render_signup_form()
    return False


def render_signup_form() -> bool:
    """Render self-registration UI. Returns True on successful signup."""
    first = count_all_users() == 0
    st.subheader("Create Account")
    st.caption(
        "First account becomes **admin**." if first else "New accounts get the **student** role."
    )
    with st.form("signup_form"):
        username = st.text_input("Choose a username")
        password = st.text_input("Choose a password", type="password")
        confirm = st.text_input("Confirm password", type="password")
        submitted = st.form_submit_button("Sign Up", use_container_width=True)
        if submitted:
            if password != confirm:
                st.error("Passwords do not match.")
            else:
                ok, msg, user = create_user(username, password)
                if ok and user:
                    login(user)
                    st.success(msg + f" Welcome, {user['username']}!")
                    st.rerun()
                else:
                    st.error(msg)
    return False
