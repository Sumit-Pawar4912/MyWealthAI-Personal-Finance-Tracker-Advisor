"""
FinSage AI — Structured Application Logging
Redacts sensitive credentials and avoids logging private financial records.
"""

from __future__ import annotations

import logging
import re
import sys


_SENSITIVE_PATTERN = re.compile(
    r"(Bearer\s+[A-Za-z0-9\-_\.]+|gsk_[A-Za-z0-9]+|password['\"]?\s*[:=]\s*['\"]?[^'\"\s,}]+)",
    re.IGNORECASE,
)


class RedactingFilter(logging.Filter):
    """Mask tokens, API keys, and password fields if accidentally formatted."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _SENSITIVE_PATTERN.sub("[REDACTED]", record.msg)
        if record.args:
            sanitized = []
            for arg in record.args:
                if isinstance(arg, str):
                    sanitized.append(_SENSITIVE_PATTERN.sub("[REDACTED]", arg))
                else:
                    sanitized.append(arg)
            record.args = tuple(sanitized)
        return True


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure root FinSage AI logger."""
    root_logger = logging.getLogger("finsage")
    if not root_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        handler.addFilter(RedactingFilter())
        root_logger.addHandler(handler)
    root_logger.setLevel(level)
    root_logger.propagate = False
    return root_logger


logger = configure_logging()
