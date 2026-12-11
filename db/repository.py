"""
DB-Doctor — Repository Pattern
Abstraction layer for all metadata operations.
All agents and UI interact with the metadata database through this class.
"""

import json
import hashlib
import uuid
import logging
from datetime import datetime, timedelta, timezone
from auditbot.db.meta_db import get_meta_connection

try:
    from auditbot.utils.security import require_write_access
except ImportError:
    from utils.security import require_write_access

logger = logging.getLogger("auditbot.db.repository")


def _now_iso() -> str:
    """Return current UTC time as ISO 8601 string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _hash_uri(uri: str) -> str:
    """Hash the DB URI for safe storage (no credentials in DB)."""
    return hashlib.sha256(uri.encode()).hexdigest()[:16]


def _make_fingerprint(
    issue_type: str,
    table: str,
    column: str = None,
    db_uri_hash: str = "",
    schema_name: str = "",
) -> str:
    """Create a unique fingerprint for deduplication/recurrence tracking."""
    parts = [(issue_type or "unknown").lower(), (table or "unknown").lower()]
    if column:
        parts.append(str(column).lower())
    if db_uri_hash:
        parts.append(str(db_uri_hash))
    if schema_name:
        parts.append(str(schema_name).lower())
    return hashlib.md5("|".join(parts).encode()).hexdigest()


class MetaRepository:
    """
    Repository Pattern for DB-Doctor metadata operations.
    Thread-safe: creates new connection per operation.
    """

    # ═══════════════════════════════════════════════════════
    # SESSION MANAGEMENT
    # ═══════════════════════════════════════════════════════

    def create_session(self, db_uri: str, schema_name: str, db_display: str = "",
                       session_name: str | None = None) -> str:
        """
        Create a new scan session. Returns session_uid.
        session_name is the human-readable label shown in History (db + model).
        """
        session_uid = str(uuid.uuid4())[:8]
        uri_hash = _hash_uri(db_uri)
        now = _now_iso()

        conn = get_meta_connection()
        try:
            conn.execute(
                """INSERT INTO scan_sessions 
                   (session_uid, session_name, db_uri_hash, db_display, schema_name, started_at, status)
                   VALUES (?, ?, ?, ?, ?, ?, 'running')""",
                (session_uid, session_name, uri_hash, db_display, schema_name, now)
            )
            conn.commit()
            logger.info(f"Session created: {session_uid} name={session_name!r}")
            return session_uid
        finally:
            conn.close()

    def complete_session(self, session_uid: str, status: str = "completed",
                         stop_reason: str = None, report_data: dict = None,
                         total_issues: int = 0, total_actions: int = 0):
        """Mark a session as completed."""
        now = _now_iso()
        report_json = json.dumps(report_data, ensure_ascii=False) if report_data else None

        conn = get_meta_connection()
        try:
            conn.execute(
                """UPDATE scan_sessions 
                   SET completed_at=?, status=?, stop_reason=?, report_json=?,
                       total_issues=?, total_actions=?
                   WHERE session_uid=?""",
                (now, status, stop_reason, report_json, total_issues, total_actions, session_uid)
            )
            conn.commit()
            logger.info(f"Session completed: {session_uid} ({status})")
        finally:
            conn.close()

    def get_session_id(self, session_uid: str) -> int:
        """Get internal session ID from UID."""
        conn = get_meta_connection()
        try:
            row = conn.execute(
                "SELECT id FROM scan_sessions WHERE session_uid=?", (session_uid,)
            ).fetchone()
            return row["id"] if row else None
        finally:
            conn.close()

    def get_session_history(self, limit: int = 20) -> list:
        """Get recent scan sessions, newest first."""
        conn = get_meta_connection()
        try:
            rows = conn.execute(
                """SELECT session_uid, session_name, db_display, schema_name, started_at, completed_at,
                          status, total_issues, total_actions, stop_reason
                   FROM scan_sessions 
                   ORDER BY started_at DESC 
                   LIMIT ?""",
                (limit,)
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_session_detail(self, session_uid: str) -> dict:
        """Get full session detail including report JSON."""
        conn = get_meta_connection()
        try:
            row = conn.execute(
                "SELECT * FROM scan_sessions WHERE session_uid=?", (session_uid,)
            ).fetchone()
            if row:
                result = dict(row)
                if result.get("report_json"):
                    try:
                        result["report_data"] = json.loads(result["report_json"])
                    except json.JSONDecodeError:
                        result["report_data"] = None
                return result
            return None
        finally:
            conn.close()

    def rename_session(self, session_uid: str, new_name: str):
        """Rename a scan session."""
        require_write_access("rename_session")
        conn = get_meta_connection()
        try:
            conn.execute(
                "UPDATE scan_sessions SET session_name=? WHERE session_uid=?",
                (new_name, session_uid)
            )
            conn.commit()
            logger.info(f"Session {session_uid} renamed to {new_name}")
        finally:
            conn.close()

    def delete_session(self, session_uid: str):
        """Delete a scan session and all related data (issues, actions, audit_log)."""
        require_write_access("delete_session")
        session_id = self.get_session_id(session_uid)
        if not session_id:
            return

        conn = get_meta_connection()
        try:
            # Delete dependent records first (no ON DELETE CASCADE in current schema)
            conn.execute("DELETE FROM issues WHERE session_id=?", (session_id,))
            conn.execute("DELETE FROM actions WHERE session_id=?", (session_id,))
            conn.execute("DELETE FROM audit_log WHERE session_id=?", (session_id,))
            # Delete the session itself
            conn.execute("DELETE FROM scan_sessions WHERE id=?", (session_id,))
            conn.commit()
            logger.info(f"Session {session_uid} and all related data deleted.")
        finally:
            conn.close()

    def reconcile_stale_running_sessions(self, max_age_minutes: int = 30) -> int:
        """Mark stale 'running' sessions older than max_age_minutes as 'failed'."""
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=max_age_minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
        now = _now_iso()
        conn = get_meta_connection()
        try:
            cur = conn.execute(
                """UPDATE scan_sessions
                   SET status='failed', stop_reason='interrupted_or_timeout', completed_at=?
                   WHERE status='running' AND started_at < ?""",
                (now, cutoff),
            )
            conn.commit()
            if cur.rowcount:
                logger.info(f"Reconciled {cur.rowcount} stale running session(s)")
            return cur.rowcount
        finally:
            conn.close()

    # ═══════════════════════════════════════════════════════
    # ISSUE MANAGEMENT (per-session persistence + recurrence)
    # ═══════════════════════════════════════════════════════

    def save_issues(self, session_uid: str, issues_list: list):
        """
        Save all issues belonging to a session without overwriting older sessions.
        Each session retains its own isolated issue rows while occurrence_count
        tracks historical appearances of the same scoped fingerprint.
        """
        now = _now_iso()
        conn = get_meta_connection()
        try:
            sess_row = conn.execute(
                "SELECT id, db_uri_hash, schema_name FROM scan_sessions WHERE session_uid=?",
                (session_uid,),
            ).fetchone()
            if sess_row is None:
                logger.error(f"Session not found: {session_uid}")
                return
            session_id = sess_row["id"]
            db_uri_hash = sess_row["db_uri_hash"] or ""
            schema_name = sess_row["schema_name"] or ""

            for issue in issues_list:
                issue_type = issue.get("type") or "unknown"
                table = issue.get("table") or "unknown"
                column = issue.get("column") or ""
                fingerprint = _make_fingerprint(
                    issue_type, table, column,
                    db_uri_hash=db_uri_hash, schema_name=schema_name,
                )

                agg = conn.execute(
                    "SELECT COUNT(*) AS cnt, MIN(first_seen) AS first_ts FROM issues WHERE fingerprint=?",
                    (fingerprint,),
                ).fetchone()
                prior_count = agg["cnt"] if agg else 0
                first_seen = (agg["first_ts"] if agg and agg["first_ts"] else now)

                conn.execute(
                    """INSERT INTO issues
                       (session_id, issue_id, fingerprint, type, table_name, column_name,
                        severity, confidence, reason, impact, suggested_fix,
                        status, first_seen, last_seen, occurrence_count)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?)""",
                    (session_id, issue.get("id", ""), fingerprint, issue_type, table,
                     column, issue.get("severity", "low"), issue.get("confidence", 0.0),
                     issue.get("reason", ""), issue.get("impact", ""),
                     issue.get("suggested_fix", ""), first_seen, now, prior_count + 1)
                )

            conn.commit()
            logger.info(f"Saved {len(issues_list)} issues for session {session_uid}")
        finally:
            conn.close()

    def get_session_issues(self, session_uid: str) -> list:
        """Get all issues for a session ordered by semantic severity."""
        session_id = self.get_session_id(session_uid)
        if session_id is None:
            return []

        conn = get_meta_connection()
        try:
            rows = conn.execute(
                """SELECT * FROM issues WHERE session_id=?
                   ORDER BY CASE LOWER(severity)
                       WHEN 'high' THEN 3
                       WHEN 'medium' THEN 2
                       WHEN 'low' THEN 1
                       ELSE 0
                   END DESC, confidence DESC""",
                (session_id,)
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_recurring_issues(self, min_occurrences: int = 2) -> list:
        """Get issues that have appeared multiple times across sessions."""
        conn = get_meta_connection()
        try:
            rows = conn.execute(
                """SELECT fingerprint, type, table_name, column_name, severity,
                          COUNT(*) AS occurrence_count,
                          MIN(first_seen) AS first_seen,
                          MAX(last_seen) AS last_seen,
                          MAX(status) AS status
                   FROM issues
                   GROUP BY fingerprint
                   HAVING COUNT(*) >= ?
                   ORDER BY occurrence_count DESC""",
                (min_occurrences,)
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_issue_timeline(self, fingerprint: str = None) -> list:
        """
        Get timeline of issues. If fingerprint given, for specific issue.
        Otherwise, get all issues sorted by time.
        """
        conn = get_meta_connection()
        try:
            if fingerprint:
                rows = conn.execute(
                    """SELECT i.*, s.session_uid, s.db_display, s.schema_name
                       FROM issues i
                       JOIN scan_sessions s ON i.session_id = s.id
                       WHERE i.fingerprint=?
                       ORDER BY i.last_seen DESC""",
                    (fingerprint,)
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT i.*, s.session_uid, s.db_display, s.schema_name
                       FROM issues i
                       JOIN scan_sessions s ON i.session_id = s.id
                       ORDER BY i.last_seen DESC
                       LIMIT 100"""
                ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def mark_issue_fixed(self, fingerprint: str):
        """Mark an issue as fixed."""
        now = _now_iso()
        conn = get_meta_connection()
        try:
            conn.execute(
                "UPDATE issues SET status='fixed', last_seen=? WHERE fingerprint=?",
                (now, fingerprint)
            )
            conn.commit()
        finally:
            conn.close()

    # ═══════════════════════════════════════════════════════
    # ACTION MANAGEMENT
    # ═══════════════════════════════════════════════════════

    def save_actions(self, session_uid: str, actions_list: list,
                     execution_results: list = None):
        """Save actions and optionally their dry-run results."""
        session_id = self.get_session_id(session_uid)
        if session_id is None:
            logger.error(f"Session not found: {session_uid}")
            return

        # Build result lookup
        result_map = {}
        if execution_results:
            for r in execution_results:
                result_map[r.get("action_id", "")] = r

        conn = get_meta_connection()
        try:
            for action in actions_list:
                action_id = action.get("action_id", "")
                result = result_map.get(action_id, {})

                conn.execute(
                    """INSERT INTO actions
                       (session_id, action_id, resolves_issue, sql_text, risk,
                        rollback_sql, why_this_matters, dry_run_status, dry_run_message)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (session_id, action_id, action.get("resolves", ""),
                     action.get("sql", ""), action.get("risk", "low"),
                     action.get("rollback", ""), action.get("why_this_matters", ""),
                     result.get("status", ""), result.get("message", ""))
                )

            conn.commit()
            logger.info(f"Saved {len(actions_list)} actions for session {session_uid}")
        finally:
            conn.close()

    def update_action_real_exec(self, session_uid: str, action_id: str,
                                status: str, message: str):
        """Update an action with real execution results."""
        session_id = self.get_session_id(session_uid)
        if session_id is None:
            return

        now = _now_iso()
        conn = get_meta_connection()
        try:
            conn.execute(
                """UPDATE actions 
                   SET real_exec_status=?, real_exec_message=?, executed_at=?
                   WHERE session_id=? AND action_id=?""",
                (status, message, now, session_id, action_id)
            )
            conn.commit()
        finally:
            conn.close()

    def get_session_actions(self, session_uid: str) -> list:
        """Get all actions for a session."""
        session_id = self.get_session_id(session_uid)
        if session_id is None:
            return []

        conn = get_meta_connection()
        try:
            rows = conn.execute(
                "SELECT * FROM actions WHERE session_id=? ORDER BY id",
                (session_id,)
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    # ═══════════════════════════════════════════════════════
    # AUDIT TRAIL
    # ═══════════════════════════════════════════════════════

    def log_audit_event(self, session_uid: str = None, event_type: str = "",
                        actor: str = "session", action_id: str = None,
                        sql_executed: str = None, before_snapshot: str = None,
                        after_snapshot: str = None, details: str = None):
        """Log an audit trail event."""
        session_id = None
        if session_uid:
            session_id = self.get_session_id(session_uid)

        now = _now_iso()
        conn = get_meta_connection()
        try:
            conn.execute(
                """INSERT INTO audit_log
                   (session_id, timestamp, actor, event_type, action_id,
                    sql_executed, before_snapshot, after_snapshot, details)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (session_id, now, actor, event_type, action_id,
                 sql_executed, before_snapshot, after_snapshot, details)
            )
            conn.commit()
            logger.debug(f"Audit event logged: {event_type} ({action_id})")
        finally:
            conn.close()

    def get_audit_log(self, session_uid: str = None, event_type: str = None,
                      limit: int = 100) -> list:
        """Get audit log entries, optionally filtered."""
        conn = get_meta_connection()
        try:
            query = """SELECT a.*, s.session_uid, s.db_display
                       FROM audit_log a
                       LEFT JOIN scan_sessions s ON a.session_id = s.id
                       WHERE 1=1"""
            params = []

            if session_uid:
                session_id = self.get_session_id(session_uid)
                if session_id is None:
                    return []
                query += " AND a.session_id=?"
                params.append(session_id)

            if event_type:
                query += " AND a.event_type=?"
                params.append(event_type)

            query += " ORDER BY a.timestamp DESC LIMIT ?"
            params.append(limit)

            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    # ═══════════════════════════════════════════════════════
    # CUSTOM RULES
    # ═══════════════════════════════════════════════════════

    def save_custom_rule(self, name: str, description: str,
                         rule_text: str, severity: str = "medium") -> int:
        """Save a new custom rule. Returns the rule ID."""
        require_write_access("save_custom_rule")
        now = _now_iso()
        conn = get_meta_connection()
        try:
            cursor = conn.execute(
                """INSERT INTO custom_rules
                   (name, description, rule_text, severity, enabled, created_at)
                   VALUES (?, ?, ?, ?, 1, ?)""",
                (name, description, rule_text, severity, now)
            )
            conn.commit()
            rule_id = cursor.lastrowid
            logger.info(f"Custom rule created: {name} (id={rule_id})")
            return rule_id
        finally:
            conn.close()

    def get_custom_rules(self, enabled_only: bool = False) -> list:
        """Get custom rules."""
        conn = get_meta_connection()
        try:
            if enabled_only:
                rows = conn.execute(
                    "SELECT * FROM custom_rules WHERE enabled=1 ORDER BY created_at DESC"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM custom_rules ORDER BY created_at DESC"
                ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def toggle_custom_rule(self, rule_id: int, enabled: bool):
        """Enable or disable a custom rule."""
        require_write_access("toggle_custom_rule")
        conn = get_meta_connection()
        try:
            now = _now_iso()
            conn.execute(
                "UPDATE custom_rules SET enabled=?, updated_at=? WHERE id=?",
                (1 if enabled else 0, now, rule_id)
            )
            conn.commit()
        finally:
            conn.close()

    def delete_custom_rule(self, rule_id: int):
        """Delete a custom rule."""
        require_write_access("delete_custom_rule")
        conn = get_meta_connection()
        try:
            conn.execute("DELETE FROM custom_rules WHERE id=?", (rule_id,))
            conn.commit()
            logger.info(f"Custom rule deleted: id={rule_id}")
        finally:
            conn.close()

    # ═══════════════════════════════════════════════════════
    # SETTINGS
    # ═══════════════════════════════════════════════════════

    def get_setting(self, key: str, default: str = None) -> str:
        """Get a setting value."""
        conn = get_meta_connection()
        try:
            row = conn.execute(
                "SELECT value FROM settings WHERE key=?", (key,)
            ).fetchone()
            return row["value"] if row else default
        finally:
            conn.close()

    def set_setting(self, key: str, value: str):
        """Set a setting value (upsert)."""
        now = _now_iso()
        conn = get_meta_connection()
        try:
            conn.execute(
                """INSERT INTO settings (key, value, updated_at)
                   VALUES (?, ?, ?)
                   ON CONFLICT(key) DO UPDATE SET value=?, updated_at=?""",
                (key, value, now, value, now)
            )
            conn.commit()
        finally:
            conn.close()
