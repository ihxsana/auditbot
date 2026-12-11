import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from auditbot.experiments.comparative.protocol import execute_experiment, seal_manifest


class HoldoutProtocolTests(unittest.TestCase):
    def _write_draft_dataset(self, root: Path) -> Path:
        (root / "ddl").mkdir()
        (root / "labels").mkdir()
        (root / "ddl" / "H-01.sql").write_text(
            "CREATE TABLE event_log (event_name TEXT NOT NULL);",
            encoding="utf-8",
        )
        (root / "labels" / "H-01.json").write_text(
            json.dumps({
                "schema_id": "H-01",
                "issues": [{
                    "id": "H-01-I-001",
                    "type": "missing_primary_key",
                    "table": "event_log",
                    "column": None,
                    "rationale": "Table has no explicit PRIMARY KEY.",
                }],
            }),
            encoding="utf-8",
        )
        manifest = {
            "dataset_id": "holdout-protocol-test",
            "status": "draft",
            "cases": [{
                "schema_id": "H-01",
                "family": "synthetic_protocol_only",
                "ddl_file": "ddl/H-01.sql",
                "labels_file": "labels/H-01.json",
            }],
        }
        path = root / "manifest.draft.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        return path

    def test_seal_manifest_records_hashes_for_each_case(self):
        with TemporaryDirectory() as directory:
            draft = self._write_draft_dataset(Path(directory))
            sealed_path = Path(directory) / "manifest.sealed.json"

            sealed = seal_manifest(draft, sealed_path)

        self.assertEqual("sealed", sealed["status"])
        self.assertIn("ddl_sha256", sealed["cases"][0])
        self.assertIn("labels_sha256", sealed["cases"][0])

    def test_rule_experiment_writes_an_append_only_evidence_artifact(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            draft = self._write_draft_dataset(root)
            sealed_path = root / "manifest.sealed.json"
            seal_manifest(draft, sealed_path)

            artifact_path, artifact = execute_experiment(
                sealed_path,
                mode="rule",
                repetitions=1,
                output_root=root / "runs",
            )

            self.assertTrue(artifact_path.is_file())
            self.assertEqual("rule", artifact["mode"])
            self.assertEqual(1.0, artifact["summary"]["micro_f1"])
            self.assertEqual(1, len(artifact["runs"]))

    def test_execution_rejects_dataset_modified_after_sealing(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            draft = self._write_draft_dataset(root)
            sealed_path = root / "manifest.sealed.json"
            seal_manifest(draft, sealed_path)
            (root / "labels" / "H-01.json").write_text('{"schema_id":"H-01","issues":[]}', encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                execute_experiment(sealed_path, mode="rule", repetitions=1, output_root=root / "runs")