import unittest

from auditbot.experiments.comparative.evaluator import aggregate_scores, bootstrap_micro_f1, score_schema, signature


class StrictEvaluatorTests(unittest.TestCase):
    def test_signature_normalizes_case_and_quotes_only(self):
        issue = {
            "type": "missing_primary_key",
            "table": '"Orders"',
            "column": None,
        }

        self.assertEqual(("missing_primary_key", "orders", ""), signature(issue))

    def test_signature_does_not_treat_camel_case_as_snake_case(self):
        expected = [{"id": "H-01", "type": "invalid_foreign_key_target", "table": "orders", "column": "customer_id"}]
        detected = [{"type": "invalid_foreign_key_target", "table": "orders", "column": "customerId"}]

        score = score_schema("holdout_a", expected, detected)

        self.assertEqual((0, 1, 1), (score["tp"], score["fp"], score["fn"]))

    def test_duplicate_detection_only_matches_one_ground_truth_label(self):
        expected = [{"id": "H-01", "type": "missing_primary_key", "table": "events", "column": None}]
        detected = [
            {"type": "missing_primary_key", "table": "events", "column": None},
            {"type": "missing_primary_key", "table": "events", "column": None},
        ]

        score = score_schema("holdout_a", expected, detected)

        self.assertEqual((1, 1, 0), (score["tp"], score["fp"], score["fn"]))

    def test_duplicate_ground_truth_signature_is_rejected(self):
        expected = [
            {"id": "H-01", "type": "missing_primary_key", "table": "events", "column": None},
            {"id": "H-02", "type": "missing_primary_key", "table": "events", "column": None},
        ]

        with self.assertRaisesRegex(ValueError, "Duplicate ground-truth signature"):
            score_schema("holdout_a", expected, [])

    def test_bootstrap_interval_is_reproducible_at_schema_unit(self):
        scores = [
            {"tp": 2, "fp": 0, "fn": 0},
            {"tp": 0, "fp": 1, "fn": 1},
        ]

        first = bootstrap_micro_f1(scores, iterations=200, seed=42)
        second = bootstrap_micro_f1(scores, iterations=200, seed=42)

        self.assertEqual(first, second)
        self.assertLessEqual(first["lower"], first["estimate"])
        self.assertLessEqual(first["estimate"], first["upper"])

    def test_aggregate_reports_micro_and_macro_metrics(self):
        scores = [
            {"tp": 2, "fp": 0, "fn": 0, "f1": 1.0,
             "true_positive_details": [], "false_positive_details": [], "false_negative_details": []},
            {"tp": 0, "fp": 1, "fn": 1, "f1": 0.0,
             "true_positive_details": [], "false_positive_details": [], "false_negative_details": []},
        ]

        result = aggregate_scores(scores)

        self.assertEqual(2, result["schemas"])
        self.assertEqual(0.5, result["macro_f1"])

    def test_clean_schema_pass_is_reported_without_lowering_macro_f1(self):
        anomalous = score_schema(
            "anomalous",
            [{"id": "A-01", "type": "missing_primary_key", "table": "events", "column": None}],
            [{"type": "missing_primary_key", "table": "events", "column": None}],
        )
        clean = score_schema("clean", [], [])

        result = aggregate_scores([anomalous, clean])

        self.assertTrue(clean["is_clean_control"])
        self.assertTrue(clean["clean_pass"])
        self.assertEqual(1, result["anomalous_schemas"])
        self.assertEqual(1, result["clean_control_schemas"])
        self.assertEqual(1, result["clean_passes"])
        self.assertEqual(1, result["clean_pass_rate"])
        self.assertEqual(1.0, result["macro_f1"])

    def test_clean_schema_false_positive_is_reported_as_clean_failure(self):
        clean = score_schema(
            "clean",
            [],
            [{"type": "duplicate_index", "table": "events", "column": "created_at"}],
        )

        result = aggregate_scores([clean])

        self.assertTrue(clean["is_clean_control"])
        self.assertFalse(clean["clean_pass"])
        self.assertEqual(1, result["clean_false_positives"])
        self.assertEqual(0, result["clean_passes"])
        self.assertEqual(0.0, result["clean_pass_rate"])