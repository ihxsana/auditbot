import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from auditbot.experiments.comparative.live_scan import (
    list_holdout_ddl_files,
    run_controlled_scan,
    run_holdout_ddl_scan,
)


class ControlledLiveScanTests(unittest.TestCase):
    def setUp(self):
        self.schema_data = {
            "ddl": "CREATE TABLE event_log (event_name TEXT NOT NULL);",
            "tables": ["event_log"],
            "stats": {"table_count": 1, "index_count": 0, "fk_count": 0},
        }

    @patch("auditbot.experiments.comparative.live_scan.extract_schema")
    @patch("auditbot.experiments.comparative.live_scan.get_engine")
    @patch("auditbot.experiments.comparative.live_scan.run_rule_only")
    def test_rule_scan_uses_reference_runner_without_llm(self, run_rule, get_engine, extract_schema):
        get_engine.return_value = object()
        extract_schema.return_value = self.schema_data
        run_rule.return_value = [{
            "type": "missing_primary_key",
            "table": "event_log",
            "column": None,
            "severity": "warning",
            "reason": "Table has no PRIMARY KEY.",
            "rule_id": "R-B01",
            "origin": "rule",
        }]

        report = run_controlled_scan("postgresql://example", "public", mode="rule")

        run_rule.assert_called_once_with(self.schema_data["ddl"])
        self.assertEqual("rule", report["scan_mode"])
        self.assertEqual("controlled_comparative_scan", report["scan_profile"])
        issue = report["iterations"][0]["issue_report"]["issues"][0]
        self.assertEqual("R-B01", issue["rule_id"])
        self.assertEqual("rule", issue["origin"])
        self.assertEqual(0, report["total_sql_generated"])

    @patch("auditbot.experiments.comparative.live_scan.extract_schema")
    @patch("auditbot.experiments.comparative.live_scan.get_engine")
    @patch("auditbot.experiments.comparative.live_scan.run_llm_only")
    def test_llm_scan_uses_isolated_llm_runner(self, run_llm, get_engine, extract_schema):
        get_engine.return_value = object()
        extract_schema.return_value = self.schema_data
        run_llm.return_value = [{
            "type": "missing_primary_key",
            "table": "event_log",
            "column": None,
            "severity": "high",
            "reason": "LLM finding.",
            "origin": "llm",
        }]

        report = run_controlled_scan("postgresql://example", "public", mode="llm")

        run_llm.assert_called_once_with(self.schema_data["ddl"])
        self.assertEqual("llm", report["scan_mode"])
        self.assertEqual("llm", report["iterations"][0]["issue_report"]["issues"][0]["origin"])

    @patch("auditbot.experiments.comparative.live_scan.extract_schema")
    @patch("auditbot.experiments.comparative.live_scan.get_engine")
    @patch("auditbot.experiments.comparative.live_scan.run_hybrid")
    def test_hybrid_scan_uses_isolated_hybrid_runner(self, run_hybrid, get_engine, extract_schema):
        get_engine.return_value = object()
        extract_schema.return_value = self.schema_data
        run_hybrid.return_value = [{
            "type": "missing_primary_key",
            "table": "event_log",
            "column": None,
            "severity": "warning",
            "reason": "Merged finding.",
            "origin": "hybrid",
            "origins": ["llm", "rule"],
            "rule_id": "R-B01",
        }]

        report = run_controlled_scan("postgresql://example", "public", mode="hybrid")

        run_hybrid.assert_called_once_with(self.schema_data["ddl"])
        self.assertEqual("hybrid", report["scan_mode"])
        self.assertEqual(["llm", "rule"], report["iterations"][0]["issue_report"]["issues"][0]["origins"])

    def test_rejects_unknown_scan_mode(self):
        with self.assertRaisesRegex(ValueError, "Unsupported controlled scan mode"):
            run_controlled_scan("postgresql://example", "public", mode="legacy")

    def test_lists_only_top_level_holdout_sql_files_in_stable_order(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "H-08.sql").write_text("CREATE TABLE h08 (id BIGINT PRIMARY KEY);", encoding="utf-8")
            (root / "H-01.sql").write_text("CREATE TABLE h01 (id BIGINT PRIMARY KEY);", encoding="utf-8")
            (root / "notes.txt").write_text("not a DDL fixture", encoding="utf-8")
            (root / "nested").mkdir()
            (root / "nested" / "H-99.sql").write_text("CREATE TABLE ignored (id BIGINT);", encoding="utf-8")

            with patch("auditbot.experiments.comparative.live_scan._HOLDOUT_ROOT", root):
                self.assertEqual(["H-01.sql", "H-08.sql"], list_holdout_ddl_files())

    @patch("auditbot.experiments.comparative.live_scan.get_engine")
    @patch("auditbot.experiments.comparative.live_scan.run_rule_only")
    def test_holdout_file_scan_reads_selected_ddl_without_postgresql(self, run_rule, get_engine):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "H-01.sql").write_text(
                "CREATE TABLE event_log (event_name TEXT NOT NULL);",
                encoding="utf-8",
            )
            run_rule.return_value = [{
                "type": "missing_primary_key",
                "table": "event_log",
                "column": None,
                "severity": "warning",
                "reason": "Table has no PRIMARY KEY.",
                "rule_id": "R-B01",
                "origin": "rule",
            }]

            with patch("auditbot.experiments.comparative.live_scan._HOLDOUT_ROOT", root):
                report = run_holdout_ddl_scan("H-01.sql", mode="rule")

        get_engine.assert_not_called()
        run_rule.assert_called_once_with("CREATE TABLE event_log (event_name TEXT NOT NULL);")
        self.assertEqual("holdout_ddl", report["input_source"])
        self.assertEqual("H-01.sql", report["source_file"])
        self.assertTrue(report["read_only"])
        self.assertEqual(0, report["total_sql_generated"])

    def test_holdout_file_scan_rejects_paths_outside_the_holdout_directory(self):
        with self.assertRaisesRegex(ValueError, "Unknown holdout DDL file"):
            run_holdout_ddl_scan("../H-01.sql", mode="rule")


if __name__ == "__main__":
    unittest.main()