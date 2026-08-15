"""Excel database manager: partitioned CRUD, validation, audit logging, backup/restore."""

import html
import re
import shutil
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from config import (
    ACTIVITY_LOG_COLUMNS,
    ACTIVITY_LOGS_FILE,
    BACKUP_RETENTION_COUNT,
    BACKUPS_DIR,
    CLASS_COLUMNS,
    CLASSES_FILE,
    LEETCODE_PROFILE_URL,
    MAX_UPLOAD_SIZE_MB,
    ROLL_NUMBER_PATTERN,
    STUDENT_COLUMNS,
    STUDENTS_DIR,
)
from logging_config import get_logger

logger = get_logger(__name__)


def sanitize_class_id(class_id: str) -> str:
    """Sanitize class_id to prevent path traversal."""
    return re.sub(r"[^a-zA-Z0-9_-]", "", class_id.strip())


def escape_display(value: Any) -> str:
    """HTML-escape user-supplied values for safe display."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return html.escape(str(value))


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _empty_df(columns: list[str]) -> pd.DataFrame:
    return pd.DataFrame(columns=columns)


def _read_excel(path: Path, columns: list[str]) -> pd.DataFrame:
    if not path.exists():
        return _empty_df(columns)
    try:
        df = pd.read_excel(path, engine="openpyxl")
        for col in columns:
            if col not in df.columns:
                df[col] = None
        return df[columns]
    except Exception as exc:
        logger.error("Failed to read %s: %s", path, exc)
        return _empty_df(columns)


def _write_excel(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_excel(path, index=False, engine="openpyxl")


def _student_file(class_id: str) -> Path:
    safe_id = sanitize_class_id(class_id)
    return STUDENTS_DIR / f"{safe_id}.xlsx"


def validate_roll_number(roll_number: str) -> bool:
    """Validate roll number format."""
    return bool(re.match(ROLL_NUMBER_PATTERN, roll_number.strip()))


def validate_leetcode_username(username: str) -> bool:
    """Basic LeetCode username format validation."""
    username = username.strip()
    if not username or len(username) > 30:
        return False
    return bool(re.match(r"^[a-zA-Z0-9_-]+$", username))


def init_database() -> None:
    """Initialize empty Excel database files if missing."""
    if not CLASSES_FILE.exists():
        _write_excel(CLASSES_FILE, _empty_df(CLASS_COLUMNS))
    if not ACTIVITY_LOGS_FILE.exists():
        _write_excel(ACTIVITY_LOGS_FILE, _empty_df(ACTIVITY_LOG_COLUMNS))
    STUDENTS_DIR.mkdir(parents=True, exist_ok=True)
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)


# --- Audit Logging ---


def log_activity(
    username: str,
    role: str,
    action: str,
    details: str = "",
) -> None:
    """Append an audit log entry."""
    init_database()
    df = _read_excel(ACTIVITY_LOGS_FILE, ACTIVITY_LOG_COLUMNS)
    entry = {
        "log_id": str(uuid.uuid4()),
        "timestamp": _now_iso(),
        "username": username,
        "role": role,
        "action": action,
        "details": details,
    }
    df = pd.concat([df, pd.DataFrame([entry])], ignore_index=True)
    _write_excel(ACTIVITY_LOGS_FILE, df)


def get_activity_logs(limit: int = 50) -> pd.DataFrame:
    """Return recent activity logs."""
    df = _read_excel(ACTIVITY_LOGS_FILE, ACTIVITY_LOG_COLUMNS)
    if df.empty:
        return df
    return df.sort_values("timestamp", ascending=False).head(limit)


# --- Class CRUD ---


def get_all_classes() -> pd.DataFrame:
    """Load master class registry."""
    init_database()
    return _read_excel(CLASSES_FILE, CLASS_COLUMNS)


def get_class(class_id: str) -> Optional[dict[str, Any]]:
    """Return a single class record."""
    safe_id = sanitize_class_id(class_id)
    df = get_all_classes()
    match = df[df["class_id"] == safe_id]
    if match.empty:
        return None
    return match.iloc[0].to_dict()


def create_class(
    class_id: str,
    class_name: str,
    department: str,
    year: int,
    section: str,
) -> tuple[bool, str]:
    """Create a new class partition."""
    safe_id = sanitize_class_id(class_id)
    if not safe_id:
        return False, "Invalid class ID."

    df = get_all_classes()
    if safe_id in df["class_id"].values:
        return False, f"Class '{safe_id}' already exists."

    student_file = _student_file(safe_id)
    if not student_file.exists():
        _write_excel(student_file, _empty_df(STUDENT_COLUMNS))

    record = {
        "class_id": safe_id,
        "class_name": class_name.strip(),
        "department": department.strip().upper(),
        "year": int(year),
        "section": section.strip().upper(),
        "student_count": 0,
        "created_at": _now_iso(),
    }
    df = pd.concat([df, pd.DataFrame([record])], ignore_index=True)
    _write_excel(CLASSES_FILE, df)
    logger.info("Created class: %s", safe_id)
    return True, f"Class '{safe_id}' created."


def update_class(class_id: str, **kwargs: Any) -> tuple[bool, str]:
    """Update class metadata."""
    safe_id = sanitize_class_id(class_id)
    df = get_all_classes()
    idx = df.index[df["class_id"] == safe_id]
    if idx.empty:
        return False, "Class not found."

    allowed = {"class_name", "department", "year", "section"}
    for key, val in kwargs.items():
        if key in allowed:
            df.at[idx[0], key] = val
    _write_excel(CLASSES_FILE, df)
    return True, "Class updated."


def delete_class(class_id: str, purge_students: bool = True) -> tuple[bool, str]:
    """Delete a class and optionally its student partition."""
    safe_id = sanitize_class_id(class_id)
    df = get_all_classes()
    if safe_id not in df["class_id"].values:
        return False, "Class not found."

    df = df[df["class_id"] != safe_id]
    _write_excel(CLASSES_FILE, df)

    student_file = _student_file(safe_id)
    if purge_students and student_file.exists():
        student_file.unlink()
        logger.info("Purged student partition for class %s", safe_id)
    elif purge_students and not student_file.exists():
        logger.warning("Student partition already missing for class %s", safe_id)
    return True, f"Class '{safe_id}' deleted."


def _update_class_student_count(class_id: str) -> None:
    """Refresh student_count on class registry."""
    safe_id = sanitize_class_id(class_id)
    students = get_students_by_class(safe_id, include_inactive=False)
    df = get_all_classes()
    idx = df.index[df["class_id"] == safe_id]
    if not idx.empty:
        df.at[idx[0], "student_count"] = len(students)
        _write_excel(CLASSES_FILE, df)


# --- Student CRUD (Partitioned) ---


def get_students_by_class(
    class_id: str,
    include_inactive: bool = True,
) -> pd.DataFrame:
    """Load students for a single class partition."""
    safe_id = sanitize_class_id(class_id)
    df = _read_excel(_student_file(safe_id), STUDENT_COLUMNS)
    if not include_inactive and not df.empty:
        df = df[df["status"] == "Active"]
    return df


def get_all_students(include_inactive: bool = False) -> pd.DataFrame:
    """Aggregate students across all class partitions."""
    init_database()
    classes = get_all_classes()
    frames = []
    for _, row in classes.iterrows():
        cid = row["class_id"]
        sdf = get_students_by_class(cid, include_inactive=include_inactive)
        if not sdf.empty:
            frames.append(sdf)
    if not frames:
        return _empty_df(STUDENT_COLUMNS)
    return pd.concat(frames, ignore_index=True)


def _check_duplicate_roll(
    roll_number: str,
    department: str,
    exclude_student_id: Optional[str] = None,
) -> bool:
    """Return True if duplicate roll exists in department."""
    all_students = get_all_students(include_inactive=True)
    if all_students.empty:
        return False
    mask = (
        (all_students["roll_number"] == roll_number.strip())
        & (all_students["department"] == department.strip().upper())
        & (all_students["status"] == "Active")
    )
    if exclude_student_id:
        mask &= all_students["student_id"] != exclude_student_id
    return mask.any()


def _check_duplicate_leetcode(
    leetcode_username: str,
    exclude_student_id: Optional[str] = None,
) -> bool:
    """Return True if duplicate LeetCode username exists platform-wide."""
    all_students = get_all_students(include_inactive=True)
    if all_students.empty:
        return False
    mask = (
        (all_students["leetcode_username"].str.lower() == leetcode_username.strip().lower())
        & (all_students["status"] == "Active")
    )
    if exclude_student_id:
        mask &= all_students["student_id"] != exclude_student_id
    return mask.any()


def create_student(
    roll_number: str,
    student_name: str,
    department: str,
    year: int,
    section: str,
    class_id: str,
    leetcode_username: str,
) -> tuple[bool, str, Optional[str]]:
    """Create a student in the class partition."""
    if not validate_roll_number(roll_number):
        return False, "Invalid roll number format.", None
    if not validate_leetcode_username(leetcode_username):
        return False, "Invalid LeetCode username format.", None

    safe_id = sanitize_class_id(class_id)
    if get_class(safe_id) is None:
        return False, "Class not found.", None

    dept = department.strip().upper()
    if _check_duplicate_roll(roll_number, dept):
        return False, "Duplicate roll number in department.", None
    if _check_duplicate_leetcode(leetcode_username):
        return False, "Duplicate LeetCode username on platform.", None

    username = leetcode_username.strip()
    record = {
        "student_id": str(uuid.uuid4()),
        "roll_number": roll_number.strip(),
        "student_name": student_name.strip(),
        "department": dept,
        "year": int(year),
        "section": section.strip().upper(),
        "class_id": safe_id,
        "leetcode_username": username,
        "easy_solved": 0,
        "medium_solved": 0,
        "hard_solved": 0,
        "total_solved": 0,
        "contest_rating": 0,
        "global_ranking": 0,
        "profile_url": LEETCODE_PROFILE_URL.format(username=username),
        "last_sync": "",
        "status": "Active",
        "created_at": _now_iso(),
    }

    df = get_students_by_class(safe_id)
    df = pd.concat([df, pd.DataFrame([record])], ignore_index=True)
    _write_excel(_student_file(safe_id), df)
    _update_class_student_count(safe_id)
    logger.info("Created student %s in class %s", record["student_id"], safe_id)
    return True, "Student created.", record["student_id"]


def update_student(
    class_id: str,
    student_id: str,
    **kwargs: Any,
) -> tuple[bool, str]:
    """Update student fields."""
    safe_id = sanitize_class_id(class_id)
    df = get_students_by_class(safe_id)
    idx = df.index[df["student_id"] == student_id]
    if idx.empty:
        return False, "Student not found."

    if "roll_number" in kwargs:
        if not validate_roll_number(kwargs["roll_number"]):
            return False, "Invalid roll number."
        dept = kwargs.get("department", df.at[idx[0], "department"])
        if _check_duplicate_roll(kwargs["roll_number"], dept, exclude_student_id=student_id):
            return False, "Duplicate roll number."

    if "leetcode_username" in kwargs:
        if not validate_leetcode_username(kwargs["leetcode_username"]):
            return False, "Invalid LeetCode username."
        if _check_duplicate_leetcode(kwargs["leetcode_username"], exclude_student_id=student_id):
            return False, "Duplicate LeetCode username."
        username = kwargs["leetcode_username"].strip()
        kwargs["profile_url"] = LEETCODE_PROFILE_URL.format(username=username)

    allowed = {
        "roll_number", "student_name", "department", "year", "section",
        "leetcode_username", "easy_solved", "medium_solved", "hard_solved",
        "total_solved", "contest_rating", "global_ranking", "profile_url",
        "last_sync", "status",
    }
    for key, val in kwargs.items():
        if key in allowed:
            df.at[idx[0], key] = val

    _write_excel(_student_file(safe_id), df)
    _update_class_student_count(safe_id)
    return True, "Student updated."


def soft_delete_student(class_id: str, student_id: str) -> tuple[bool, str]:
    """Soft-delete a student (status=Inactive)."""
    return update_student(class_id, student_id, status="Inactive")


def restore_student(class_id: str, student_id: str) -> tuple[bool, str]:
    """Restore a soft-deleted student."""
    return update_student(class_id, student_id, status="Active")


def purge_student(class_id: str, student_id: str) -> tuple[bool, str]:
    """Permanently remove a student record."""
    safe_id = sanitize_class_id(class_id)
    df = get_students_by_class(safe_id)
    before = len(df)
    df = df[df["student_id"] != student_id]
    if len(df) == before:
        return False, "Student not found."
    _write_excel(_student_file(safe_id), df)
    _update_class_student_count(safe_id)
    return True, "Student permanently deleted."


def get_student_by_id(student_id: str) -> Optional[dict[str, Any]]:
    """Find a student across all partitions."""
    all_students = get_all_students(include_inactive=True)
    match = all_students[all_students["student_id"] == student_id]
    if match.empty:
        return None
    return match.iloc[0].to_dict()


def update_student_stats(
    class_id: str,
    student_id: str,
    stats: dict[str, Any],
) -> tuple[bool, str]:
    """Update LeetCode sync stats for a student."""
    stats["last_sync"] = _now_iso()
    return update_student(class_id, student_id, **stats)


def import_students_from_df(class_id: str, import_df: pd.DataFrame) -> tuple[int, list[str]]:
    """Bulk import students from a DataFrame."""
    success_count = 0
    errors: list[str] = []
    for _, row in import_df.iterrows():
        ok, msg, _ = create_student(
            roll_number=str(row.get("roll_number", "")),
            student_name=str(row.get("student_name", "")),
            department=str(row.get("department", "")),
            year=int(row.get("year", 1)),
            section=str(row.get("section", "A")),
            class_id=class_id,
            leetcode_username=str(row.get("leetcode_username", "")),
        )
        if ok:
            success_count += 1
        else:
            errors.append(f"{row.get('roll_number', '?')}: {msg}")
    return success_count, errors


def validate_upload(file_size_bytes: int, filename: str) -> tuple[bool, str]:
    """Validate uploaded file size and extension."""
    max_bytes = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if file_size_bytes > max_bytes:
        return False, f"File exceeds {MAX_UPLOAD_SIZE_MB}MB limit."
    ext = Path(filename).suffix.lower()
    if ext not in (".xlsx", ".csv"):
        return False, "Only .xlsx and .csv files are allowed."
    return True, "OK"


# --- Backup & Restore ---


def create_backup(label: str = "") -> tuple[bool, str, Optional[Path]]:
    """Create a timestamped ZIP backup of the excel_database."""
    init_database()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = f"_{label}" if label else ""
    backup_name = f"backup_{timestamp}{suffix}.zip"
    backup_path = BACKUPS_DIR / backup_name

    try:
        with zipfile.ZipFile(backup_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path in CLASSES_FILE.parent.rglob("*"):
                if file_path.is_file() and "backups" not in file_path.parts:
                    arcname = file_path.relative_to(CLASSES_FILE.parent)
                    zf.write(file_path, arcname)
        _enforce_backup_retention()
        logger.info("Backup created: %s", backup_path)
        return True, f"Backup created: {backup_name}", backup_path
    except Exception as exc:
        logger.error("Backup failed: %s", exc)
        return False, f"Backup failed: {exc}", None


def _enforce_backup_retention() -> None:
    """Keep only the most recent N backups."""
    backups = sorted(BACKUPS_DIR.glob("backup_*.zip"), key=lambda p: p.stat().st_mtime)
    while len(backups) > BACKUP_RETENTION_COUNT:
        oldest = backups.pop(0)
        oldest.unlink()
        logger.info("Removed old backup: %s", oldest.name)


def list_backups() -> list[dict[str, Any]]:
    """List available backup files."""
    backups = sorted(BACKUPS_DIR.glob("backup_*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    result = []
    for bp in backups:
        with zipfile.ZipFile(bp, "r") as zf:
            contents = zf.namelist()
        result.append({
            "filename": bp.name,
            "path": bp,
            "size_mb": round(bp.stat().st_size / (1024 * 1024), 2),
            "created": datetime.fromtimestamp(bp.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            "file_count": len(contents),
            "preview": contents[:10],
        })
    return result


def preview_backup(backup_path: Path) -> list[str]:
    """Return contents list of a backup ZIP."""
    with zipfile.ZipFile(backup_path, "r") as zf:
        return zf.namelist()


def restore_backup(backup_path: Path) -> tuple[bool, str]:
    """Restore database from a backup ZIP."""
    if not backup_path.exists():
        return False, "Backup file not found."

    try:
        temp_dir = BACKUPS_DIR / "_restore_temp"
        if temp_dir.exists():
            shutil.rmtree(temp_dir)
        temp_dir.mkdir()

        with zipfile.ZipFile(backup_path, "r") as zf:
            zf.extractall(temp_dir)

        for item in temp_dir.rglob("*"):
            if item.is_file():
                rel = item.relative_to(temp_dir)
                dest = CLASSES_FILE.parent / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, dest)

        shutil.rmtree(temp_dir)
        logger.info("Restored from backup: %s", backup_path.name)
        return True, f"Restored from {backup_path.name}."
    except Exception as exc:
        logger.error("Restore failed: %s", exc)
        return False, f"Restore failed: {exc}"


def generate_demo_data() -> tuple[bool, str]:
    """Populate sample classes and students for testing."""
    demo_classes = [
        ("CSE-A", "CSE Section A", "CSE", 3, "A"),
        ("CSE-B", "CSE Section B", "CSE", 3, "B"),
        ("AI-A", "AI Section A", "AI", 2, "A"),
    ]
    created = 0
    for cid, cname, dept, year, sec in demo_classes:
        ok, _ = create_class(cid, cname, dept, year, sec)
        if ok:
            created += 1

    demo_students = [
        ("23CS001", "Alice Kumar", "CSE", 3, "A", "CSE-A", "alice_lc"),
        ("23CS002", "Bob Sharma", "CSE", 3, "A", "CSE-A", "bob_lc"),
        ("23CS003", "Carol Reddy", "CSE", 3, "B", "CSE-B", "carol_lc"),
        ("22AI001", "David Nair", "AI", 2, "A", "AI-A", "david_lc"),
        ("23CS004", "Eva Patel", "CSE", 3, "A", "CSE-A", "eva_lc"),
    ]
    for roll, name, dept, year, sec, cid, lc in demo_students:
        ok, _, sid = create_student(roll, name, dept, year, sec, cid, lc)
        if ok and sid:
            update_student(cid, sid, easy_solved=10, medium_solved=5, hard_solved=2, total_solved=17)

    return True, f"Demo data generated: {created} classes, {len(demo_students)} students."
