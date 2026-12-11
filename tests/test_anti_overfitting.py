"""B1 Anti-Overfitting Gate: forbid benchmark data literals in runtime code."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path


_AUDITBOT_ROOT = Path(__file__).resolve().parents[1]
_LITERALS_FILE = Path(__file__).resolve().with_name("forbidden_literals.txt")
_CODE_ROOTS = [_AUDITBOT_ROOT / "agents", _AUDITBOT_ROOT / "utils", _AUDITBOT_ROOT / "db"]


def load_forbidden_literals(path: Path = _LITERALS_FILE) -> list[str]:
    """Load non-empty, non-comment forbidden literals from an external list file."""
    literals: list[str] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        literals.append(line)
    return literals


def scan_code_for_literals(roots: list[Path], literals: list[str]) -> list[tuple[str, int, str]]:
    """Scan all Python files under ``roots`` for forbidden literals (case-insensitive)."""
    if not literals:
        return []
    lowered = [(lit, lit.lower()) for lit in literals]
    violations: list[tuple[str, int, str]] = []
    for root in roots:
        if not root.exists():
            continue
        for py_file in sorted(root.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            for lineno, line in enumerate(py_file.read_text(encoding="utf-8").splitlines(), start=1):
                line_low = line.lower()
                for orig_lit, low_lit in lowered:
                    if low_lit in line_low:
                        violations.append((str(py_file), lineno, orig_lit))
    return violations


class AntiOverfittingGateTests(unittest.TestCase):
    def test_runtime_code_contains_no_forbidden_data_literals(self):
        literals = load_forbidden_literals()
        self.assertGreater(len(literals), 0)
        violations = scan_code_for_literals(_CODE_ROOTS, literals)
        self.assertEqual(
            violations,
            [],
            msg=f"Forbidden benchmark data literal(s) found in runtime code: {violations}",
        )

    def test_gate_fails_when_forbidden_literal_is_injected(self):
        literals = load_forbidden_literals()
        self.assertGreater(len(literals), 0)
        with tempfile.TemporaryDirectory() as tmpdir:
            injected_file = Path(tmpdir) / "overfit_probe.py"
            injected_file.write_text(f"BAD_VAL = {literals[0]!r}\n", encoding="utf-8")
            violations = scan_code_for_literals([Path(tmpdir)], literals)
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0][2], literals[0])


if __name__ == "__main__":
    unittest.main()
