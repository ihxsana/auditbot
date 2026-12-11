"""
AuditBot — Schema Extractor
Refactored dari app_starter.py yang sudah ada.
Extracts DDL, table names, and statistics for before/after comparison.
"""

import logging
from sqlalchemy.engine import Engine
from sqlalchemy import inspect
from langchain_community.utilities import SQLDatabase

logger = logging.getLogger("auditbot.db.extractor")


def list_schemas(engine: Engine) -> list[str]:
    """
    Return list of available schema names in the database.
    Filters out internal/system schemas.
    """
    try:
        inspector = inspect(engine)
        dialect_name = engine.dialect.name

        if dialect_name == "sqlite":
            return ["main"]

        all_schemas = inspector.get_schema_names()

        # Filter out internal PostgreSQL/MySQL schemas
        internal = {"information_schema", "pg_catalog", "pg_toast"}
        schemas = [s for s in all_schemas if s not in internal]

        logger.info(f"Available schemas: {schemas}")
        return schemas

    except Exception as e:
        logger.error(f"Failed to list schemas: {type(e).__name__}: {e}")
        return ["public"]  # Safe fallback


def extract_schema(engine: Engine, schema_name: str = None) -> dict:
    """
    Return dict:
    {
        "ddl": str,           # CREATE TABLE statements
        "tables": list[str],  # nama tabel
        "stats": {            # metadata untuk comparison
            "table_count": int,
            "index_count": int,
            "fk_count": int
        }
    }
    """
    logger.info(f"Extracting schema (schema_name={schema_name})...")

    try:
        inspector = inspect(engine)

        # Handle SQLite — no schema concept
        dialect_name = engine.dialect.name
        if dialect_name == "sqlite":
            schema_name = None
            logger.info("SQLite detected — ignoring schema_name parameter.")

        tables = inspector.get_table_names(schema=schema_name)
        logger.info(f"Found {len(tables)} tables: {tables}")

        if not tables:
            logger.warning("No tables found in schema. Check schema name.")
            return {
                "ddl": "-- No tables found",
                "tables": [],
                "stats": {"table_count": 0, "index_count": 0, "fk_count": 0}
            }

        db = SQLDatabase(engine, schema=schema_name, sample_rows_in_table_info=10)
        ddl = db.get_table_info()

        # ── ENRICH DDL WITH INDEX INFO ──
        # LangChain's get_table_info() does NOT include CREATE INDEX statements,
        # so we reconstruct them from the SQLAlchemy inspector for the LLM to see.
        index_lines = []
        index_lines.append("\n-- ══════════════════════════════════════════")
        index_lines.append("-- EXISTING INDEXES (extracted from database)")
        index_lines.append("-- ══════════════════════════════════════════")

        # Hitung stats untuk before/after comparison
        index_count = 0
        fk_count = 0
        for t in tables:
            try:
                indexes = inspector.get_indexes(t, schema=schema_name)
                index_count += len(indexes)
                for idx in indexes:
                    idx_name = idx.get("name", "unnamed")
                    raw_cols = idx.get("column_names") or []
                    clean_cols = [c for c in raw_cols if c]
                    if not clean_cols:
                        # Expression index (e.g. LOWER(email)) returns [None] in SQLAlchemy
                        continue
                    idx_cols = ", ".join(clean_cols)
                    unique = "UNIQUE " if idx.get("unique", False) else ""
                    schema_prefix = f"{schema_name}." if schema_name else ""
                    index_lines.append(
                        f"CREATE {unique}INDEX {idx_name} ON {schema_prefix}{t}({idx_cols});"
                    )
            except Exception as e:
                logger.warning(f"Could not get indexes for table '{t}': {e}")

            try:
                fks = inspector.get_foreign_keys(t, schema=schema_name)
                fk_count += len(fks)
            except Exception as e:
                logger.warning(f"Could not get foreign keys for table '{t}': {e}")

        # Append index info to DDL
        ddl += "\n".join(index_lines)

        stats = {
            "table_count": len(tables),
            "index_count": index_count,
            "fk_count": fk_count
        }
        logger.info(f"Schema stats: {stats}")

        return {
            "ddl": ddl,
            "tables": tables,
            "stats": stats
        }

    except Exception as e:
        logger.error(f"Schema extraction failed: {type(e).__name__}: {e}")
        raise RuntimeError(f"Gagal mengekstrak skema: {e}")
