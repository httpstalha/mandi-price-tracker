"""Validate the sample CSV in data/ imports cleanly with no row errors."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mandiprices.dataio import import_prices_csv  # noqa: E402
from mandiprices.sample import sample_prices  # noqa: E402


def main() -> int:
    path = ROOT / "data" / "sample_prices.csv"
    records, errors = import_prices_csv(path.read_text(encoding="utf-8"))
    for error in errors:
        print(f"ERROR {path.name}: {error}")
    expected = len(sample_prices())
    print(f"{path.name}: {len(records)} records, {len(errors)} errors "
          f"(generator produces {expected})")
    if len(records) != expected:
        print("ERROR record count does not match the sample generator")
        return 1
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
