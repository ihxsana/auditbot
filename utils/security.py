"""
AuditBot — Security & Access-Mitigation Helpers (C1 Host Allowlist + C2 Demo Mode).
"""

from __future__ import annotations

import os
import re
from sqlalchemy.engine.url import make_url
from sqlalchemy.exc import ArgumentError


def redact_uri_secrets(text_val: str) -> str:
    """Mask database credentials in exception/log strings."""
    return re.sub(r'(://[^:@/\s]+:)[^@/\s]+(@)', r'\1***\2', str(text_val))


def get_allowed_db_hosts() -> list[str]:
    """Return normalized list of allowed database hosts from DATABASE_URL_ALLOWED_HOSTS."""
    raw = os.getenv("DATABASE_URL_ALLOWED_HOSTS", "localhost,127.0.0.1")
    hosts: list[str] = []
    for item in raw.split(","):
        cleaned = item.strip().lower().strip("[]")
        if cleaned:
            hosts.append(cleaned)
    return hosts or ["localhost", "127.0.0.1"]


def validate_db_uri(uri: str, *, allow_sqlite_override: bool | None = None) -> tuple[bool, str]:
    """Validate database URI against SQLite restriction and DATABASE_URL_ALLOWED_HOSTS."""
    if not uri or not uri.strip():
        return False, "Please enter a Database URL first."

    stripped = uri.strip()
    try:
        parsed = make_url(stripped)
    except (ArgumentError, Exception):
        return False, "Invalid database URI format."

    driver = (parsed.drivername or "").lower()
    if driver.startswith("sqlite"):
        allow_sqlite = (
            allow_sqlite_override
            if allow_sqlite_override is not None
            else os.getenv("ALLOW_SQLITE_URI", "false").strip().lower() == "true"
        )
        if not allow_sqlite:
            return (
                False,
                "SQLite file URIs are disabled in web UI (set ALLOW_SQLITE_URI=true to allow).",
            )
        return True, ""

    host = (parsed.host or "localhost").strip().lower().strip("[]")
    allowed = get_allowed_db_hosts()
    if "*" not in allowed and host not in allowed:
        return (
            False,
            f"Database host '{host}' is not allowed. "
            f"Active DATABASE_URL_ALLOWED_HOSTS: {', '.join(allowed)}. "
            f"Add '{host}' to DATABASE_URL_ALLOWED_HOSTS to allow it.",
        )

    # Reject libpq query-param host / hostaddr / service / options overrides outside allowlist (SSRF defense)
    if "*" not in allowed and parsed.query:
        for raw_key, raw_val in parsed.query.items():
            key_low = str(raw_key).strip().lower()
            if not raw_val:
                continue
            vals = raw_val if isinstance(raw_val, (list, tuple)) else [raw_val]
            if key_low in ("service", "passfile", "pgpassfile"):
                return (
                    False,
                    f"Database query parameter '{raw_key}' is not allowed when host allowlist is enforced.",
                )
            if key_low in ("host", "hostaddr"):
                for v in vals:
                    for segment in str(v).split(","):
                        override_host = segment.strip().lower().strip("[]")
                        if override_host and override_host not in allowed:
                            return (
                                False,
                                f"Database query parameter '{raw_key}={override_host}' is not allowed. "
                                f"Active DATABASE_URL_ALLOWED_HOSTS: {', '.join(allowed)}.",
                            )
            elif key_low == "options":
                for v in vals:
                    if re.search(r'\b(?:host|hostaddr|service)\s*=', str(v), re.IGNORECASE):
                        return (
                            False,
                            "Database query parameter 'options' cannot specify host/hostaddr/service.",
                        )

    return True, ""


def is_public_demo_mode() -> bool:
    """Return True when PUBLIC_DEMO_MODE is enabled (read-only public demo)."""
    return os.getenv("PUBLIC_DEMO_MODE", "false").strip().lower() in ("1", "true", "yes", "on")


def require_write_access(operation: str) -> None:
    """Raise PermissionError when a mutating operation is attempted in PUBLIC_DEMO_MODE."""
    if is_public_demo_mode():
        raise PermissionError(
            f"Operation '{operation}' is disabled in PUBLIC_DEMO_MODE (read-only demo)."
        )
