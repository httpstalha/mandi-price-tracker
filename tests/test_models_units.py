from datetime import date
from decimal import Decimal

import pytest

from conftest import make_record
from mandiprices.models import (
    CROPS, PriceBook, PriceRecord, check_duplicates, normalize_crop,
    normalize_mandi)
from mandiprices.units import (
    convert_price, format_pkr, normalize_unit, price_table,
    quantity_to_maunds)


@pytest.mark.parametrize("raw,expected", [
    ("wheat", "wheat"), ("Wheat", "wheat"), (" gandum ", "wheat"),
    ("kapas", "cotton"), ("aloo", "potato"), ("piyaz", "onion"),
    ("tamatar", "tomato"), ("ganna", "sugarcane"), ("makai", "maize"),
    ("chawal", "rice"), ("sarson", "mustard"), ("chana", "chickpea"),
])
def test_normalize_crop(raw, expected):
    assert normalize_crop(raw) == expected


@pytest.mark.parametrize("bad", ["", "  ", "banana", None, 42])
def test_normalize_crop_rejects(bad):
    with pytest.raises(ValueError):
        normalize_crop(bad)


def test_all_crops_supported():
    for crop in CROPS:
        assert normalize_crop(crop) == crop


@pytest.mark.parametrize("raw,expected", [
    ("lahore", "Lahore"), (" BAHAWALPUR ", "Bahawalpur"),
    ("new  mandi", "New Mandi"),
])
def test_normalize_mandi(raw, expected):
    assert normalize_mandi(raw) == expected


@pytest.mark.parametrize("bad", ["", None])
def test_normalize_mandi_rejects(bad):
    with pytest.raises(ValueError):
        normalize_mandi(bad)


def test_record_normalizes_fields():
    record = PriceRecord("Gandum", "multan", date(2026, 1, 5),
                         "3900", "4100", "4000")
    assert record.crop == "wheat" and record.mandi == "Multan"
    assert record.modal_price == Decimal("4000")


@pytest.mark.parametrize("min_p,max_p,modal", [
    (4100, 4200, 4000),   # min > modal
    (3900, 3950, 4000),   # modal > max
    (0, 4100, 4000),      # non-positive min
    (3900, 4100, -5),     # negative modal
    (3900, 0, 0),
])
def test_record_rejects_bad_prices(min_p, max_p, modal):
    with pytest.raises(ValueError):
        PriceRecord("wheat", "Multan", date(2026, 1, 5),
                    min_p, max_p, modal)


def test_record_equal_prices_ok():
    record = PriceRecord("wheat", "Multan", date(2026, 1, 5), 4000, 4000, 4000)
    assert record.spread == 0


def test_record_rejects_negative_arrivals():
    with pytest.raises(ValueError):
        make_record(arrivals=-1)


def test_record_rejects_bad_date_type():
    with pytest.raises(ValueError):
        PriceRecord("wheat", "Multan", "2026-01-05", 3900, 4100, 4000)


def test_record_spread_and_percent():
    record = make_record(modal=4000, spread=100)
    assert record.spread == Decimal("200")
    assert record.spread_percent == 5.0


def test_validate_not_future():
    record = make_record(offset=10)
    record.validate_not_future(date(2026, 1, 11))
    with pytest.raises(ValueError):
        record.validate_not_future(date(2026, 1, 10))


def test_to_dict():
    data = make_record(arrivals=500).to_dict()
    assert data["crop"] == "wheat" and data["date"] == "2026-01-01"
    assert data["arrivals_maunds"] == "500"
    assert "40kg" in data["unit"]


def test_check_duplicates():
    records = [make_record(0), make_record(0, modal=4100), make_record(1)]
    assert check_duplicates(records) == [("wheat", "Multan", date(2026, 1, 1))]
    assert check_duplicates(records[:1]) == []


def test_price_book_add_and_duplicate():
    book = PriceBook()
    book.add(make_record(0))
    with pytest.raises(ValueError, match="duplicate"):
        book.add(make_record(0, modal=4200))
    assert len(book) == 1


def test_price_book_future_guard():
    book = PriceBook()
    with pytest.raises(ValueError):
        book.add(make_record(30), today=date(2026, 1, 15))


def test_price_book_filter(sample_records):
    book = PriceBook(list(sample_records))
    wheat = book.filter(crop="gandum", mandi="lahore")
    assert len(wheat) == 90
    assert all(r.crop == "wheat" and r.mandi == "Lahore" for r in wheat)
    window = book.filter(crop="wheat", start=date(2026, 2, 1),
                         end=date(2026, 2, 28))
    assert all(date(2026, 2, 1) <= r.day <= date(2026, 2, 28)
               for r in window)
    assert "wheat" in book.crops() and "Lahore" in book.mandis()


@pytest.mark.parametrize("price,src,dst,expected", [
    (4000, "maund", "kg", "100.00"),
    (4000, "maund", "quintal", "10000.00"),
    (4000, "maund", "ton", "100000.00"),
    (100, "kg", "maund", "4000.00"),
    (10000, "quintal", "maund", "4000.00"),
    (100000, "ton", "kg", "100.00"),
    (3900, "maund", "maund", "3900.00"),
    (0, "maund", "kg", "0.00"),
])
def test_convert_price(price, src, dst, expected):
    assert convert_price(price, src, dst) == Decimal(expected)


@pytest.mark.parametrize("alias,expected", [
    ("kilogram", "kg"), ("40kg", "maund"), ("100kg", "quintal"),
    ("tonne", "ton"), ("mann", "maund"), (" KG ", "kg"),
])
def test_normalize_unit(alias, expected):
    assert normalize_unit(alias) == expected


@pytest.mark.parametrize("bad", ["", "litre", None])
def test_normalize_unit_rejects(bad):
    with pytest.raises(ValueError):
        normalize_unit(bad)


def test_convert_negative_rejected():
    with pytest.raises(ValueError):
        convert_price(-1, "maund", "kg")


def test_price_table():
    table = price_table(4000)
    assert table == {"kg": "100.00", "maund": "4000.00",
                     "quintal": "10000.00", "ton": "100000.00"}


@pytest.mark.parametrize("qty,unit,expected", [
    (1000, "kg", "25.0000"), (1, "ton", "25.0000"),
    (2, "quintal", "5.0000"), (10, "maund", "10.0000"),
])
def test_quantity_to_maunds(qty, unit, expected):
    assert quantity_to_maunds(qty, unit) == Decimal(expected)


def test_quantity_negative_rejected():
    with pytest.raises(ValueError):
        quantity_to_maunds(-1, "kg")


def test_format_pkr():
    assert format_pkr(1234567.5) == "PKR 1,234,567.50"
    assert format_pkr(0) == "PKR 0.00"
