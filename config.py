"""System configuration, paths, environment variables, and GraphQL queries."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Base paths
BASE_DIR = Path(__file__).resolve().parent
EXCEL_DB_DIR = BASE_DIR / "excel_database"
STUDENTS_DIR = EXCEL_DB_DIR / "students"
BACKUPS_DIR = EXCEL_DB_DIR / "backups"
PDF_DIR = BASE_DIR / "pdf"
LOGS_DIR = BASE_DIR / "logs"

CLASSES_FILE = EXCEL_DB_DIR / "classes.xlsx"
ACTIVITY_LOGS_FILE = EXCEL_DB_DIR / "activity_logs.xlsx"
USERS_FILE = EXCEL_DB_DIR / "users.xlsx"

# Ensure directories exist
for _dir in (EXCEL_DB_DIR, STUDENTS_DIR, BACKUPS_DIR, PDF_DIR, LOGS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# Authentication
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH", "")
FACULTY_USERNAME = os.getenv("FACULTY_USERNAME", "faculty")
FACULTY_PASSWORD_HASH = os.getenv("FACULTY_PASSWORD_HASH", "")
GUEST_USERNAME = os.getenv("GUEST_USERNAME", "guest")
GUEST_PASSWORD_HASH = os.getenv("GUEST_PASSWORD_HASH", "")

SESSION_IDLE_TIMEOUT_MINUTES = int(os.getenv("SESSION_IDLE_TIMEOUT_MINUTES", "30"))
PBKDF2_ITERATIONS = int(os.getenv("PBKDF2_ITERATIONS", "260000"))

# LeetCode API
LEETCODE_GRAPHQL_URL = "https://leetcode.com/graphql"
LEETCODE_PROFILE_URL = "https://leetcode.com/u/{username}/"
API_TIMEOUT_SECONDS = int(os.getenv("API_TIMEOUT_SECONDS", "10"))
API_CACHE_TTL_SECONDS = int(os.getenv("API_CACHE_TTL_SECONDS", "3600"))
API_MAX_RETRIES = int(os.getenv("API_MAX_RETRIES", "3"))
API_RETRY_BASE_SECONDS = int(os.getenv("API_RETRY_BASE_SECONDS", "2"))

# Backup
BACKUP_RETENTION_COUNT = int(os.getenv("BACKUP_RETENTION_COUNT", "10"))
MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10"))

# Pagination
TABLE_PAGE_SIZE = int(os.getenv("TABLE_PAGE_SIZE", "100"))

# College branding (PDF)
COLLEGE_NAME = os.getenv("COLLEGE_NAME", "LeetTracker College")
COLLEGE_LOGO_PATH = os.getenv("COLLEGE_LOGO_PATH", "")

# GraphQL query for user profile stats
LEETCODE_USER_QUERY = """
query userPublicProfile($username: String!) {
  matchedUser(username: $username) {
    username
    profile {
      ranking
      userSlug
    }
    submitStatsGlobal {
      acSubmissionNum {
        difficulty
        count
      }
    }
    contestBadge {
      name
    }
  }
}
"""

# Data schemas
CLASS_COLUMNS = [
    "class_id",
    "class_name",
    "department",
    "year",
    "section",
    "student_count",
    "created_at",
]

STUDENT_COLUMNS = [
    "student_id",
    "roll_number",
    "student_name",
    "department",
    "year",
    "section",
    "class_id",
    "leetcode_username",
    "easy_solved",
    "medium_solved",
    "hard_solved",
    "total_solved",
    "contest_rating",
    "global_ranking",
    "profile_url",
    "last_sync",
    "status",
    "created_at",
]

ACTIVITY_LOG_COLUMNS = [
    "log_id",
    "timestamp",
    "username",
    "role",
    "action",
    "details",
]

USER_COLUMNS = [
    "username",
    "password_hash",
    "role",
    "created_at",
]

USERNAME_PATTERN = r"^[a-zA-Z0-9_-]{3,30}$"

ROLL_NUMBER_PATTERN = r"^[A-Za-z0-9-]+$"
LEETCODE_USERNAME_PATTERN = r"^[a-zA-Z0-9_-]+$"

ROLES = {
    "admin": {"label": "Admin", "can_write": True, "can_backup": True},
    "faculty": {"label": "Faculty", "can_write": True, "can_backup": True},
    "student": {"label": "Student", "can_write": False, "can_backup": False},
    "guest": {"label": "Guest", "can_write": False, "can_backup": False},
}
