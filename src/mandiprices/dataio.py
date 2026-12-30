"""CSV import/export with row-level errors collected, round-trip safe."""
from __future__ import annotations

import csv
import io
from datetime import date

from .models import PriceRecord, check_duplicates

FIELDS = ["crop", "mandi", "date", "min_price", "max_price",
          "modal_price", "arrivals_maunds"]


def export_prices_csv(records) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=FIELDS)
    writer.writeheader()
    for record in sorted(records, key=lambda r: (r.day, r.crop, r.mandi)):
        writer.writerow({
            "crop": record.crop, "mandi": record.mandi,
            "date": record.day.isoformat(),
            "min_price": str(record.min_price),
            "max_price": str(record.max_price),
            "modal_price": str(record.modal_price),
            "arrivals_maunds": ("" if record.arrivals_maunds is None
                                else str(record.arrivals_maunds)),
        })
    return buffer.getvalue()


def import_prices_csv(text: str, today: date | None = None):
    """Return (records, errors). Bad rows are reported, never fatal."""
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        return [], ["empty CSV: header row missing"]
    missing = [f for f in FIELDS[:6] if f not in reader.fieldnames]
    if missing:
        return [], [f"missing columns: {', '.join(missing)}"]
    records, errors = [], []
    for line_no, row in enumerate(reader, start=2):
        try:
            arrivals = (row.get("arrivals_maunds") or "").strip()
            record = PriceRecord(
                crop=(row.get("crop") or "").strip(),
                mandi=(row.get("mandi") or "").strip(),
                day=date.fromisoformat((row.get("date") or "").strip()),
                min_price=(row.get("min_price") or "").strip(),
                max_price=(row.get("max_price") or "").strip(),
                modal_price=(row.get("modal_price") or "").strip(),
                arrivals_maunds=arrivals or None,
            )
            if today is not None:
                record.validate_not_future(today)
            records.append(record)
        except (ValueError, TypeError) as exc:
            errors.append(f"row {line_no}: {exc}")
    for crop, mandi, day in check_duplicates(records):
        errors.append(
            f"duplicate record: {crop} in {mandi} on {day.isoformat()}")
    if any(e.startswith("duplicate") for e in errors):
        seen, unique = set(), []
        for record in records:
            if record.key not in seen:
                seen.add(record.key)
                unique.append(record)
        records = unique
    return records, errors
