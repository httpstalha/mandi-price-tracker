from datetime import date
from pathlib import Path

import pytest

from conftest import make_record
from mandiprices.dataio import export_prices_csv, import_prices_csv
from mandiprices.models import check_duplicates
from mandiprices.sample import (
    SAMPLE_DISTANCES, generate_sample_prices, sample_prices)

ROOT = Path(__file__).resolve().parents[1]
HEADER = "crop,mandi,date,min_price,max_price,modal_price,arrivals_maunds\n"


def test_csv_round_trip(sample_records):
    imported, errors = import_prices_csv(export_prices_csv(sample_records))
    assert errors == []
    assert len(imported) == len(sample_records)
    assert imported[0].key == sample_records[0].key
    assert imported[0].modal_price == sample_records[0].modal_price


def test_csv_round_trip_no_arrivals():
    records = [make_record(0), make_record(1, modal=4050)]
    imported, errors = import_prices_csv(export_prices_csv(records))
    assert errors == [] and len(imported) == 2
    assert imported[0].arrivals_maunds is None


def test_csv_row_errors_collected():
    text = (HEADER
            + "wheat,Multan,2026-01-01,3900,4100,4000,500\n"
            + "banana,Multan,2026-01-01,1,2,1.5,\n"
            + "wheat,Multan,not-a-date,3900,4100,4000,\n"
            + "wheat,Lahore,2026-01-01,4200,4100,4150,\n")
    records, errors = import_prices_csv(text)
    assert len(records) == 1
    assert len(errors) == 3
    assert all(e.startswith("row ") for e in errors)


def test_csv_missing_columns():
    records, errors = import_prices_csv("crop,mandi\nwheat,Multan\n")
    assert records == [] and "missing columns" in errors[0]


def test_csv_empty():
    records, errors = import_prices_csv("")
    assert records == [] and errors


def test_csv_duplicates_reported_and_deduped():
    row = "wheat,Multan,2026-01-01,3900,4100,4000,\n"
    records, errors = import_prices_csv(HEADER + row + row)
    assert len(records) == 1
    assert any("duplicate" in e for e in errors)


def test_csv_future_dates_rejected_with_today():
    text = HEADER + "wheat,Multan,2026-06-01,3900,4100,4000,\n"
    records, errors = import_prices_csv(text, today=date(2026, 1, 15))
    assert records == [] and len(errors) == 1
    records, errors = import_prices_csv(text)
    assert len(records) == 1 and errors == []


def test_sample_deterministic():
    first, second = generate_sample_prices(), generate_sample_prices()
    assert [r.modal_price for r in first] == [r.modal_price for r in second]


def test_sample_shape(sample_records):
    assert len(sample_records) == 8 * 6 * 90
    assert check_duplicates(sample_records) == []
    assert {r.crop for r in sample_records} == {
        "wheat", "rice", "cotton", "maize", "potato", "onion",
        "tomato", "sugarcane"}
    assert all(r.min_price <= r.modal_price <= r.max_price
               for r in sample_records)


def test_sample_seed_changes_data():
    assert (generate_sample_prices(seed=1)[0].modal_price
            != generate_sample_prices(seed=2)[0].modal_price)


def test_sample_distances_cover_mandis(sample_records):
    assert set(SAMPLE_DISTANCES) == {r.mandi for r in sample_records}
    assert all(km > 0 for km in SAMPLE_DISTANCES.values())


def test_bundled_csv_matches_generator():
    text = (ROOT / "data" / "sample_prices.csv").read_text(encoding="utf-8")
    records, errors = import_prices_csv(text)
    assert errors == []
    assert len(records) == len(sample_prices())
