"""
AuditBot — Database Connector
Supports PostgreSQL (psycopg2) and MySQL (pymysql).
SQLite juga support tapi tanpa connect_args khusus.
"""

import logging
import re
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

logger = logging.getLogger("auditbot.db.connector")


def _redact_uri_secrets(text_val: str) -> str:
    """Mask database credentials in exception/log strings."""
    return re.sub(r'(://[^:@/\s]+:)[^@/\s]+(@)', r'\1***\2', str(text_val))


def get_engine(uri: str) -> Engine:
    """
    Buat engine. Test koneksi. Return engine.
    Raise ConnectionError dengan pesan jelas jika gagal.
    """
    if not uri or not uri.strip():
        raise ConnectionError("Database URI is empty! Please provide a valid URI.")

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
