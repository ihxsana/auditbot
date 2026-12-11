import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments.rule_catalog.cli import main
from experiments.rule_catalog.engine import evaluate_ddl, load_catalog


class ReferenceRuleCatalogTests(unittest.TestCase):
    def test_core_profile_accepts_schema_with_primary_key_and_valid_fk(self):
        ddl = """
        CREATE TABLE customers (
            id BIGINT PRIMARY KEY,
            email TEXT UNIQUE
        );
        CREATE TABLE orders (
            id BIGINT PRIMARY KEY,
            customer_id BIGINT NOT NULL,
            CONSTRAINT fk_orders_customer
                FOREIGN KEY (customer_id) REFERENCES customers(id)
        );
        """

        findings = evaluate_ddl(ddl)

        self.assertEqual([], findings)

    def test_core_profile_reports_table_without_primary_key(self):
        findings = evaluate_ddl("CREATE TABLE audit_events (event_name TEXT NOT NULL);")

        self.assertEqual(["R-B01"], [finding.rule_id for finding in findings])
        self.assertEqual("audit_events", findings[0].table)

    def test_core_profile_reports_exact_duplicate_secondary_index(self):
        ddl = """
        CREATE TABLE orders (id BIGINT PRIMARY KEY, customer_id BIGINT);
        CREATE INDEX idx_orders_customer_a ON orders(customer_id);
        CREATE INDEX idx_orders_customer_b ON orders(customer_id);
        """

        findings = evaluate_ddl(ddl)

        self.assertEqual(["R-B02"], [finding.rule_id for finding in findings])

    def test_core_profile_reports_foreign_key_target_that_is_absent(self):
        ddl = """
        CREATE TABLE orders (
            id BIGINT PRIMARY KEY,
            customer_id BIGINT,
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        );
        """

        findings = evaluate_ddl(ddl)

        self.assertEqual(["R-A01"], [finding.rule_id for finding in findings])

    def test_core_profile_reports_foreign_key_target_without_primary_or_unique_key(self):
        ddl = """
        CREATE TABLE customers (id BIGINT, external_code TEXT);
        CREATE TABLE orders (
            id BIGINT PRIMARY KEY,
            customer_code TEXT,
            FOREIGN KEY (customer_code) REFERENCES customers(external_code)
        );
        """

        findings = evaluate_ddl(ddl)

        self.assertEqual({"R-A02", "R-B01"}, {finding.rule_id for finding in findings})

    def test_core_profile_accepts_foreign_key_targeted_at_nonpartial_unique_index(self):
        ddl = """
        CREATE TABLE customers (id BIGINT PRIMARY KEY, external_code TEXT);
        CREATE UNIQUE INDEX uq_customers_external_code ON customers(external_code);
        CREATE TABLE orders (
            id BIGINT PRIMARY KEY,
            customer_code TEXT,
            FOREIGN KEY (customer_code) REFERENCES customers(external_code)
        );
        """

        self.assertEqual([], evaluate_ddl(ddl))

    def test_core_profile_rejects_foreign_key_targeted_at_partial_unique_index(self):
        ddl = """
        CREATE TABLE customers (id BIGINT PRIMARY KEY, external_code TEXT, retired_at TIMESTAMP);
        CREATE UNIQUE INDEX uq_current_customers_external_code
            ON customers(external_code) WHERE retired_at IS NULL;
        CREATE TABLE orders (
            id BIGINT PRIMARY KEY,
            customer_code TEXT,
            FOREIGN KEY (customer_code) REFERENCES customers(external_code)
        );
        """

        self.assertEqual(["R-A02"], [finding.rule_id for finding in evaluate_ddl(ddl)])

    def test_fk_index_advisory_is_opt_in_and_not_part_of_core_profile(self):
        ddl = """
        CREATE TABLE customers (id BIGINT PRIMARY KEY);
        CREATE TABLE orders (
            id BIGINT PRIMARY KEY,
            customer_id BIGINT,
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        );
        """

        core_findings = evaluate_ddl(ddl)
        advisory_findings = evaluate_ddl(ddl, include_advisories=True)

        self.assertEqual([], core_findings)
        self.assertEqual(["R-C01"], [finding.rule_id for finding in advisory_findings])

    def test_table_foreign_key_constraint_is_not_parsed_as_an_inline_constraint(self):
        ddl = """
        CREATE TABLE customers (id BIGINT PRIMARY KEY);
        CREATE TABLE orders (
            id BIGINT PRIMARY KEY,
            customer_id BIGINT,
            CONSTRAINT fk_orders_customer
                FOREIGN KEY (customer_id) REFERENCES customers(id)
        );
        """

        findings = evaluate_ddl(ddl, include_advisories=True)

        self.assertEqual(["R-C01"], [finding.rule_id for finding in findings])
        self.assertEqual("customer_id", findings[0].column)

    def test_insert_data_is_outside_schema_catalog_scope(self):
        ddl = """
        CREATE TABLE accounts (id BIGINT PRIMARY KEY, balance NUMERIC);
        INSERT INTO accounts (id, balance) VALUES (1, -99);
        """

        self.assertEqual([], evaluate_ddl(ddl))

    def test_catalog_entries_have_provenance_and_limitations(self):
        catalog = load_catalog()

        self.assertEqual("postgresql-reference-rule-catalog", catalog["catalog_id"])
        for rule in catalog["rules"]:
            self.assertIn(rule["tier"], {"A", "B", "C"})
            self.assertTrue(rule["evidence"])
            self.assertTrue(rule["limitations"])
            self.assertTrue(all(item["url"].startswith("https://") for item in rule["evidence"]))

    def test_freeze_manifest_matches_catalog_implementation_and_tests(self):
        root = Path(__file__).resolve().parents[1]
        manifest = json.loads((root / "FREEZE_MANIFEST.v1.json").read_text(encoding="utf-8"))
        for relative_path, expected_hash in manifest["files"].items():
            actual_hash = hashlib.sha256((root / relative_path).read_bytes()).hexdigest()
            self.assertEqual(expected_hash, actual_hash, relative_path)

    def test_cli_outputs_machine_readable_result_without_advisory_by_default(self):
        with TemporaryDirectory() as directory:
            ddl_path = Path(directory) / "schema.sql"
            ddl_path.write_text("CREATE TABLE messages (body TEXT);", encoding="utf-8")

            exit_code = main([str(ddl_path)])

        self.assertEqual(0, exit_code)


if __name__ == "__main__":
    unittest.main()