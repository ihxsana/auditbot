"""Comprehensive regression tests for the 2026-12-11 audit fixes."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine, text

from auditbot.agents.analyst import SchemaAnalystAgent
from auditbot.agents.executor import ExecutionAgent
from auditbot.agents.orchestrator import run_auditbot
from auditbot.agents.planner import OptimizationPlannerAgent
from auditbot.agents.rules.data_rules import check_dirty_data
from auditbot.agents.rules.filters import apply_committee_voting, apply_ddl_aware_validation
from auditbot.agents.rules.parser import get_defined_tables, parse_ddl_tables
from auditbot.agents.rules.schema_rules import check_missing_foreign_keys, check_missing_primary_keys
from auditbot.db.connector import _redact_uri_secrets
from auditbot.db.extractor import extract_schema
from auditbot.db.meta_db import _SCHEMA_SQL
from auditbot.db.repository import MetaRepository
from auditbot.ui.components import issue_card_html, schema_table_row_html
from auditbot.utils.parser import validate_action_plan, validate_issue_report
from auditbot.utils.rate_limiter import _get_limits, _wait_for_slot


class AuditFixesTests(unittest.TestCase):
    # CRIT-02: MySQL shadow_schema UPDATE/JOIN rewrite & static safety
    def test_executor_mysql_rewrites_update_and_join(self):
        eng = create_engine("sqlite:///:memory:")
        try:
            ex = ExecutionAgent(eng, "shop_db")
            ex.dialect = "mysql"
            ex.existing_tables = {"user", "users", "orders"}
            refs = ex._find_referenced_tables([{"sql": "UPDATE users SET status='ok' JOIN orders ON orders.user_id=users.id;"}])
            self.assertEqual(refs, {"users", "orders"})
            rewritten = ex._rewrite_sql_for_sandbox("UPDATE users SET status='ok' WHERE id=1;")
            self.assertIn("`_dbdoctor_sandbox`.`users`", rewritten)
            self.assertNotIn("`user`", rewritten)
            # Comment-only / placeholder / whitespace DROP TABLE blocked
            self.assertIsNotNone(ex._static_safety_check("-- No SQL", "a1"))
            self.assertIsNotNone(ex._static_safety_check("UPDATE t SET x = <default>;", "a2"))
            self.assertIsNotNone(ex._static_safety_check("DROP\nTABLE users;", "a3"))
        finally:
            eng.dispose()

    # CRIT-04: Non-FK *id substring columns must UPDATE, not DELETE
    def test_planner_notnull_non_fk_substring_uses_update(self):
        ddl = """
        CREATE TABLE dosen (
            id SERIAL PRIMARY KEY,
            nidn VARCHAR(20),
            paid BOOLEAN,
            is_valid BOOLEAN,
            middle_name VARCHAR(50),
            student_id INT
        );
        """
        issues = [
            {"id": f"i{k}", "type": "missing_not_null", "table": "dosen", "column": col, "severity": "medium",
             "suggested_fix": f"ALTER TABLE public.dosen ALTER COLUMN {col} SET NOT NULL;"}
            for k, col in enumerate(["nidn", "paid", "is_valid", "middle_name", "student_id"], 1)
        ]
        planner = OptimizationPlannerAgent()
        with patch.dict(os.environ, {"PLANNER_USE_LLM": "false"}):
            plan = planner.plan({"issues": issues}, schema_ddl=ddl, schema_name="public", dialect="postgresql")
        by_col = {issues[i]["column"]: a["sql"] for i, a in enumerate(plan["actions"])}
        for safe_col in ("nidn", "paid", "is_valid", "middle_name"):
            self.assertNotIn("DELETE FROM", by_col[safe_col], msg=f"{safe_col} triggered DELETE!")
            self.assertIn("UPDATE ", by_col[safe_col])
        self.assertIn("DELETE FROM", by_col["student_id"])

    # HIGH-01: ON DELETE RESTRICT must NOT block orphan cleanup
    def test_planner_fk_on_delete_restrict_gets_orphan_cleanup(self):
        ddl = """
        CREATE TABLE kelas (id SERIAL PRIMARY KEY);
        CREATE TABLE krs_detail (id SERIAL PRIMARY KEY, kelas_id INT);
        """
        issues = [{
            "id": "issue_010",
            "type": "missing_foreign_key",
            "table": "krs_detail",
            "column": "kelas_id",
            "severity": "medium",
            "suggested_fix": (
                "ALTER TABLE benchmark_siakad.krs_detail ADD CONSTRAINT krs_detail_kelas_id_fkey "
                "FOREIGN KEY (kelas_id) REFERENCES benchmark_siakad.kelas (id) ON DELETE RESTRICT ON UPDATE RESTRICT;"
            ),
        }]
        planner = OptimizationPlannerAgent()
        with patch.dict(os.environ, {"PLANNER_USE_LLM": "false"}):
            plan = planner.plan({"issues": issues}, schema_ddl=ddl, schema_name="benchmark_siakad", dialect="postgresql")
        sql = plan["actions"][0]["sql"]
        self.assertIn("NOT IN (SELECT", sql)
        self.assertIn("UPDATE ", sql)

    # HIGH-02: _single_analysis falls back to deterministic rules when LLM fails
    def test_analyst_single_mode_falls_back_to_rules_on_llm_error(self):
        ddl = "CREATE TABLE items (id INT, price VARCHAR(20));"
        agent = SchemaAnalystAgent()
        with patch.dict(os.environ, {"HYBRID_VOTE_MODE": "single", "LLM_BATCHING": "off"}):
            with patch("auditbot.agents.analyst.call_llm", side_effect=RuntimeError("empty")):
                with patch("auditbot.agents.analyst.time.sleep"):
                    res = agent.analyze(ddl, max_retries=2)
        self.assertGreater(res["summary"]["total"], 0)
        types = {i["type"] for i in res["issues"]}
        self.assertIn("missing_primary_key", types)
        self.assertIn("data_type_mismatch", types)

    # HIGH-03: Single-line INSERT & live scan dirty_data retention
    def test_dirty_data_single_line_insert_and_live_llm_retention(self):
        ddl = (
            "CREATE TABLE users (id INT PRIMARY KEY, email VARCHAR(100) NOT NULL);\n"
            "INSERT INTO users (id, email) VALUES (1, NULL);\n"
            "INSERT INTO users (id, email) VALUES (2, NULL);\n"
        )
        found = []
        check_dirty_data(ddl, lambda **kw: found.append(kw))
        self.assertEqual(len(found), 2)
        self.assertTrue(all("<default>" not in f["fix"] for f in found))

        # When has_insert_data=False (live DB scan), LLM dirty_data is kept
        llm_dirty = [{"id": "issue_001", "type": "dirty_data", "table": "krs_detail", "column": "kelas_id", "severity": "high"}]
        kept = apply_committee_voting(llm_dirty, set(), set(), llm_issue_count_for_voting=1, has_insert_data=False)
        self.assertEqual(len(kept), 1)

    # HIGH-04: Planner chunks > 12 issues through LLM and populates real rollbacks
    def test_planner_chunks_large_issue_lists_and_builds_rollbacks(self):
        ddl = "CREATE TABLE t (id SERIAL PRIMARY KEY, email VARCHAR(100), price VARCHAR(20));"
        issues = [
            {
                "id": f"issue_{k:03d}",
                "type": "missing_index" if k % 2 else "missing_not_null",
                "table": "t",
                "column": "email",
                "severity": "medium",
                "suggested_fix": (
                    f"CREATE INDEX idx_t_{k} ON public.t(email);" if k % 2
                    else "ALTER TABLE public.t ALTER COLUMN email SET NOT NULL;"
                ),
            }
            for k in range(1, 16)
        ]
        calls = []

        def fake_call_llm(system_prompt, user_content, **kwargs):
            import json
            payload = json.loads(user_content.split("Issues to fix:\n\n", 1)[1])
            calls.append(len(payload["issues"]))
            return json.dumps({
                "actions": [
                    {
                        "action_id": f"a_{idx+1}",
                        "resolves": iss["id"],
                        "sql": iss["suggested_fix"],
                        "why_this_matters": "ok",
                        "risk": "low",
                        "rollback": "-- Review before rollback",
                    }
                    for idx, iss in enumerate(payload["issues"])
                ]
            })

        planner = OptimizationPlannerAgent()
        with patch.dict(os.environ, {"PLANNER_USE_LLM": "true", "PLANNER_BATCH_SIZE": "6"}):
            with patch("auditbot.agents.planner.call_llm", side_effect=fake_call_llm):
                plan = planner.plan({"issues": issues}, schema_ddl=ddl, schema_name="public", dialect="postgresql")

        self.assertEqual(calls, [6, 6, 3])
        self.assertEqual(len(plan["actions"]), 15)
        for act in plan["actions"]:
            self.assertNotIn("Review before rollback", act["rollback"])

    # HIGH-05: MetaRepository.save_issues isolates sessions & LOW-03 sorting/filtering
    def test_repository_per_session_issue_isolation_and_reconcile(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "meta.db"

            def _conn():
                c = sqlite3.connect(db_path)
                c.row_factory = sqlite3.Row
                c.execute("PRAGMA foreign_keys=ON")
                return c

            init_c = _conn()
            init_c.executescript(_SCHEMA_SQL)
            init_c.commit()
            init_c.close()

            with patch.dict(os.environ, {"PUBLIC_DEMO_MODE": "false"}), patch("auditbot.db.repository.get_meta_connection", side_effect=_conn):
                repo = MetaRepository()
                s1 = repo.create_session("postgresql://u:p@h/db1", "public", "h/db1", "s1")
                s2 = repo.create_session("postgresql://u:p@h/db1", "public", "h/db1", "s2")
                sample = [
                    {"id": "i1", "type": "missing_index", "table": "users", "column": "email", "severity": "low"},
                    {"id": "i2", "type": "missing_primary_key", "table": "logs", "column": None, "severity": "high"},
                ]
                repo.save_issues(s1, sample)
                repo.save_issues(s2, sample)

                self.assertEqual(len(repo.get_session_issues(s1)), 2)
                self.assertEqual(len(repo.get_session_issues(s2)), 2)
                # Semantic severity order: high first, then low
                self.assertEqual(repo.get_session_issues(s1)[0]["severity"], "high")
                # Deleting s2 must NOT steal or delete s1 issues
                repo.delete_session(s2)
                self.assertEqual(len(repo.get_session_issues(s1)), 2)
                # Invalid session_uid returns [] in get_audit_log
                repo.log_audit_event(s1, "scan_started", "agent")
                self.assertEqual(repo.get_audit_log(session_uid="nonexistent"), [])

                # Reconcile stale running sessions
                c = _conn()
                c.execute("UPDATE scan_sessions SET started_at='2020-01-01T00:00:00Z' WHERE session_uid=?", (s1,))
                c.commit()
                c.close()
                updated = repo.reconcile_stale_running_sessions(max_age_minutes=30)
                self.assertEqual(updated, 1)

    # HIGH-06: Parser, filter ID, and rate_limiter edge cases
    def test_parser_filter_and_rate_limiter_guards(self):
        self.assertFalse(validate_issue_report([{"type": "missing_index"}]))
        self.assertFalse(validate_issue_report({"issues": [{"type": "x", "table": None, "severity": "high"}]}))
        self.assertFalse(validate_action_plan([{"sql": "SELECT 1;"}]))

        kept = apply_committee_voting(
            [{"id": "issue_dirty_1", "type": "dirty_data", "table": "t", "column": "c"}],
            set(), set(), llm_issue_count_for_voting=1, has_insert_data=True,
        )
        self.assertEqual(kept, [])

        self.assertEqual(_wait_for_slot(0, {"last_request_ts": 0.0}), 0.0)
        with patch.dict(os.environ, {"OMNIROUTE_RPM": "10", "OMNIROUTE_RPD": "100"}):
            self.assertEqual(_get_limits("omniroute"), (10, 100))

    # MED-03: Non-id PK, UUID PK, DECIMAL(15,2), and string literal quoting
    def test_planner_non_id_pk_decimal_and_literal_quoting(self):
        ddl = """
        CREATE TABLE IF NOT EXISTS "carriers" (
            carrier_id UUID PRIMARY KEY,
            amount DECIMAL(15, 2) NOT NULL,
            email VARCHAR(100)
        );
        CREATE TABLE IF NOT EXISTS shipments (
            shipment_id SERIAL PRIMARY KEY,
            carrier_id UUID
        );
        """
        planner = OptimizationPlannerAgent()
        self.assertEqual(planner.get_column_type(ddl, "carriers", "amount"), "decimal(15, 2)")
        self.assertEqual(planner.get_table_pk(ddl, "carriers"), "carrier_id")

        quoted = planner._ensure_quoted("UPDATE \"fullName\" SET note = 'keep fullName literal' WHERE fullName IS NULL;", "fullName")
        self.assertIn("'keep fullName literal'", quoted)
        self.assertIn('WHERE "fullName" IS NULL', quoted)

        issues = [{
            "id": "i1", "type": "missing_foreign_key", "table": "shipments", "column": "carrier_id",
            "severity": "medium",
            "suggested_fix": "ALTER TABLE public.shipments ADD CONSTRAINT fk_sc FOREIGN KEY (carrier_id) REFERENCES public.carriers(carrier_id);",
        }]
        with patch.dict(os.environ, {"PLANNER_USE_LLM": "false"}):
            plan = planner.plan({"issues": issues}, schema_ddl=ddl, schema_name="public", dialect="postgresql")
        sql = plan["actions"][0]["sql"]
        self.assertIn('SELECT "carrier_id" FROM "public"."carriers" LIMIT 1', sql)
        self.assertNotIn("MIN(id)", sql)

    # MED-04 & MED-05: IF NOT EXISTS + filters balanced parens
    def test_if_not_exists_and_filters_balanced_parens(self):
        ddl = """
        CREATE TABLE IF NOT EXISTS orders (
            id SERIAL PRIMARY KEY,
            code VARCHAR(50),
            user_id INT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        """
        self.assertEqual(len(parse_ddl_tables(ddl)), 1)
        self.assertEqual(get_defined_tables(ddl), {"orders"})
        filtered = apply_ddl_aware_validation(
            [{"type": "missing_index", "table": "orders", "column": "user_id", "severity": "high"}],
            ddl,
            {},
        )
        # Explicit FK + PK on same table suppresses missing_index
        self.assertEqual(filtered, [])

    # MED-06: Expression index [None] in extractor
    def test_extractor_handles_expression_index_none(self):
        eng = create_engine("sqlite:///:memory:")
        try:
            with eng.begin() as conn:
                conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT);"))
                conn.execute(text("CREATE INDEX idx_lower_email ON users (LOWER(email));"))
                conn.execute(text("CREATE INDEX idx_email ON users (email);"))
            res = extract_schema(eng, None)
            self.assertIn("idx_email", res["ddl"])
            self.assertNotIn("None", res["ddl"])
        finally:
            eng.dispose()

    # MED-07 & MED-09: Orchestrator remaining_high + custom_rules dict formatting
    def test_analyst_custom_rules_dict_formatting(self):
        ddl = "CREATE TABLE clean_t (id INT PRIMARY KEY);"
        captured_prompts = []

        def fake_call(system_prompt, user_content, **kwargs):
            captured_prompts.append(system_prompt)
            return '{"issues": []}'

        agent = SchemaAnalystAgent()
        with patch.dict(os.environ, {"HYBRID_VOTE_MODE": "single", "LLM_BATCHING": "off"}):
            with patch("auditbot.agents.analyst.call_llm", side_effect=fake_call):
                agent.analyze(ddl, custom_rules=[{"name": "Audit Cols", "severity": "high", "rule_text": "Require created_at"}])
        self.assertIn("Rule 1 [HIGH] (Audit Cols): Require created_at", captured_prompts[0])
        self.assertNotIn("{'name':", captured_prompts[0])

    # MED-10 & CRIT-01: XSS escaping & URI redaction
    def test_xss_escaping_and_uri_redaction(self):
        card = issue_card_html("<script>alert(1)</script>", "missing_index", "<b>bad</b>", "<img src=x>", "high", 0.9, column="<svg>")
        self.assertNotIn("<script>", card)
        self.assertIn("&lt;script&gt;", card)
        row = schema_table_row_html("<script>x</script>", 1, 2, 3)
        self.assertNotIn("<script>", row)
        self.assertEqual(_redact_uri_secrets("postgresql://user:secret123@localhost:5433/db"), "postgresql://user:***@localhost:5433/db")

    # LOW-01 & LOW-02: Missing f-string & id_idx=-1
    def test_schema_rules_fstring_and_data_rules_no_id_col(self):
        ddl = """
        CREATE TABLE users (id INT PRIMARY KEY);
        CREATE TABLE posts (id INT PRIMARY KEY, user_id INT);
        """
        found = []
        check_missing_foreign_keys(ddl, lambda **kw: found.append(kw))
        self.assertEqual(len(found), 1)
        self.assertNotIn("{col_name_raw}", found[0]["impact"])

        ddl_no_id = (
            "CREATE TABLE members (email VARCHAR(100), note VARCHAR(100));\n"
            "INSERT INTO members (email, note) VALUES ('a@b.com', 'one'), ('a@b.com', 'two');\n"
        )
        dirty = []
        check_dirty_data(ddl_no_id, lambda **kw: dirty.append(kw))
        self.assertTrue(any("for ids: , " in d["reason"] for d in dirty))

    def test_llm_client_reasoning_effort_calibration(self):
        from auditbot.utils.llm_client import call_llm

        captured_calls = []

        class _Delta:
            content = '{"issues": []}'

        class _Choice:
            delta = _Delta()

        class _Chunk:
            choices = [_Choice()]

        class _FakeCompletions:
            def create(self, **kwargs):
                captured_calls.append(kwargs)
                return [_Chunk()]

        class _FakeChat:
            completions = _FakeCompletions()

        class _FakeClient:
            chat = _FakeChat()

        env_clean = {k: v for k, v in os.environ.items() if k != "LLM_REASONING_EFFORT"}
        with patch.dict(os.environ, env_clean, clear=True):
            with patch("auditbot.utils.llm_client._rate_acquire"):
                with patch("auditbot.utils.llm_client.get_llm_client", return_value=(_FakeClient(), "GH/gpt-6.2-sol")):
                    call_llm("sys", "usr", provider_override="9router", model_override="GH/gpt-6.2-sol")
                with patch("auditbot.utils.llm_client.get_llm_client", return_value=(_FakeClient(), "GH/deepseek-v4.1-flash")):
                    call_llm("sys", "usr", provider_override="9router", model_override="GH/deepseek-v4.1-flash")

        with patch.dict(os.environ, {"LLM_REASONING_EFFORT": "low"}):
            with patch("auditbot.utils.llm_client._rate_acquire"):
                with patch("auditbot.utils.llm_client.get_llm_client", return_value=(_FakeClient(), "GH/gpt-6.2-sol")):
                    call_llm("sys", "usr", provider_override="9router", model_override="GH/gpt-6.2-sol")

        with patch.dict(os.environ, {"LLM_REASONING_EFFORT": "off"}):
            with patch("auditbot.utils.llm_client._rate_acquire"):
                with patch("auditbot.utils.llm_client.get_llm_client", return_value=(_FakeClient(), "GH/gpt-6.2-sol")):
                    call_llm("sys", "usr", provider_override="9router", model_override="GH/gpt-6.2-sol")

        self.assertEqual(captured_calls[0].get("reasoning_effort"), "medium")
        self.assertNotIn("reasoning_effort", captured_calls[1])
        self.assertEqual(captured_calls[2].get("reasoning_effort"), "low")
        self.assertNotIn("reasoning_effort", captured_calls[3])


if __name__ == "__main__":
    unittest.main()
