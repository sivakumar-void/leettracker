"""Application logging setup with file handlers."""

import logging
from logging.handlers import RotatingFileHandler

from config import LOGS_DIR

APPLICATION_LOG = LOGS_DIR / "application.log"
ERROR_LOG = LOGS_DIR / "error.log"

_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logging(level: int = logging.INFO) -> None:
    """Configure root logger with rotating file handlers."""
    root = logging.getLogger()
    if root.handlers:
        return

    root.setLevel(level)
    formatter = logging.Formatter(_FORMAT, datefmt=_DATE_FORMAT)

    app_handler = RotatingFileHandler(
        APPLICATION_LOG, maxBytes=5_000_000, backupCount=5, encoding="utf-8"
    )
    app_handler.setLevel(logging.INFO)
    app_handler.setFormatter(formatter)

    error_handler = RotatingFileHandler(
        ERROR_LOG, maxBytes=5_000_000, backupCount=5, encoding="utf-8"
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)

    console = logging.StreamHandler()
    console.setLevel(logging.WARNING)
    console.setFormatter(formatter)

    root.addHandler(app_handler)
    root.addHandler(error_handler)
    root.addHandler(console)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger, ensuring setup has run."""
    setup_logging()
    return logging.getLogger(name)
