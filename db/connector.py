"""
AuditBot — Database Connector
Supports PostgreSQL (psycopg2) and MySQL (pymysql).
SQLite juga support tapi tanpa connect_args khusus.
"""

import logging
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from auditbot.utils.security import redact_uri_secrets, validate_db_uri

logger = logging.getLogger("auditbot.db.connector")

# Backward-compatible alias
_redact_uri_secrets = redact_uri_secrets


def get_engine(uri: str) -> Engine:
    """
    Validate URI against host allowlist, create engine, test connection, and return it.
    Raise ConnectionError dengan pesan jelas jika gagal.
    """
    ok, err_msg = validate_db_uri(uri)
    if not ok:
        logger.warning(f"Database connection rejected: {err_msg}")
        raise ConnectionError(err_msg)

    logger.info(f"Connecting to database (dialect: {uri.split(':')[0] if ':' in uri else 'unknown'})...")

    try:
        # Detect dialect untuk connect_args yang sesuai
        uri_lower = uri.lower()
        kwargs = {"pool_pre_ping": True}

        if "sqlite" in uri_lower:
            # SQLite tidak butuh connect_timeout atau pool_pre_ping
            kwargs = {}
        elif "postgresql" in uri_lower or "psycopg2" in uri_lower:
            kwargs["connect_args"] = {"connect_timeout": 10}
        elif "mysql" in uri_lower or "pymysql" in uri_lower:
            kwargs["connect_args"] = {"connect_timeout": 10}

        engine = create_engine(uri, **kwargs)

        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))

        logger.info("Database connection successful.")
        return engine

    except Exception as e:
        error_msg = f"Failed to connect to database: {_redact_uri_secrets(str(e))}"
        logger.error(error_msg)
        raise ConnectionError(error_msg)
