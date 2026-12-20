#!/usr/bin/env python3
"""Validate every bundled Hyperstead theme with the exact production schema."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import designs  # noqa: E402


def main():
    catalog = Path(__file__).resolve().parent / "catalog"
    files = sorted(catalog.glob("*.json"))
    if not files:
        print("No theme JSON files found.")
        return 1
    failed = 0
    for path in files:
        try:
            data = designs.validate(path.read_text(encoding="utf-8"))
            print(f"PASS  {path.name}: {data['name']}")
        except (OSError, designs.DesignError) as exc:
            failed += 1
            print(f"FAIL  {path.name}: {exc}")
    print(f"\n{len(files) - failed}/{len(files)} themes passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
