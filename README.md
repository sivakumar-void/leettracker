# LeetTracker

Enterprise Streamlit platform for tracking, analyzing, and reporting student LeetCode coding progress across classes and departments.

## Features

- **RBAC Authentication** — Admin/Faculty (full CRUD) and Guest (read-only) with PBKDF2-SHA256 password hashing
- **Self Sign-Up** — Sidebar Sign Up tab; first account on a fresh setup becomes admin, later ones become students
- **Partitioned Excel Database** — Per-class student files for O(N_class) reads
- **LeetCode GraphQL Sync** — Rate limiting, exponential backoff, caching, offline fallback
- **Analytics & Leaderboards** — Plotly charts with dark theme, percentiles, exports
- **PDF Reports** — Student scorecards and class summaries with QR codes
- **Backup & Restore** — Timestamped ZIP snapshots with retention policy

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

```bash
copy .env.example .env
python scripts/generate_env_hashes.py
```

Copy the generated hashes into your `.env` file.

Default passwords (after running hash generator):
- **admin** / `admin123`
- **faculty** / `faculty123`
- **guest** / `guest123`

### 3. Run the application

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

## Project Structure

```
LeetTracker/
├── app.py                  # Main bootstrap & sidebar routing
├── config.py               # Configuration & GraphQL queries
├── utils.py                # Excel CRUD, validation, backup
├── extract.py              # LeetCode API fetcher
├── auth.py                 # Authentication & RBAC
├── charts.py               # Plotly visualizations
├── pdf_export.py           # ReportLab PDF engine
├── logging_config.py       # File logging setup
├── pages/                  # Streamlit multi-page UI
├── excel_database/         # Partitioned Excel storage
├── logs/                   # Application logs
└── tests/                  # pytest suite
```

## Testing

```bash
pytest tests/ -v
python -m py_compile app.py utils.py extract.py auth.py charts.py pdf_export.py logging_config.py
```

## Manual Verification Checklist

1. Launch `streamlit run app.py` and verify dark theme + sidebar navigation
2. Login as admin and confirm write access; login as guest and confirm read-only
3. Create class `CSE-A` and student `23CS001` — verify `excel_database/students/CSE-A.xlsx`
4. Sync a valid LeetCode username and observe progress bar
5. Generate PDF scorecard in Reports page
6. Create backup, delete student, restore backup

## Security Notes

- Passwords are never stored in plain text
- Class file paths are sanitized against traversal
- User inputs are HTML-escaped on display
- Upload size limited to 10MB (.xlsx/.csv only)
- Session idle timeout: 30 minutes

## License

MIT
