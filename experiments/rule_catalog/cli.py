"""CLI entry point for the frozen reference rule baseline."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from experiments.rule_catalog.engine import evaluate_ddl, load_catalog


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate PostgreSQL-style DDL with reference rule catalog v1."
    )
    parser.add_argument("ddl", type=Path, help="Path to a UTF-8 SQL DDL file")
    parser.add_argument(
        "--include-advisories",
        action="store_true",
        help="Include Tier C workload/policy advisories in output.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format (default: json).",
    )
    args = parser.parse_args(argv)

    if not args.ddl.is_file():
        parser.error(f"DDL file does not exist: {args.ddl}")

    findings = evaluate_ddl(
        args.ddl.read_text(encoding="utf-8"),
        include_advisories=args.include_advisories,
    )
    if args.format == "text":
        print(f"catalog={load_catalog()['catalog_id']} findings={len(findings)}")
        for finding in findings:
            location = finding.table if finding.column is None else f"{finding.table}.{finding.column}"
            print(f"{finding.rule_id}\t{finding.severity}\t{location}\t{finding.message}")
    else:
        payload = {
            "catalog": load_catalog()["catalog_id"],
            "version": load_catalog()["version"],
            "include_advisories": args.include_advisories,
            "findings": [asdict(finding) for finding in findings],
        }
        print(json.dumps(payload, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())