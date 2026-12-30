"""Deterministic synthetic sample data — NOT live mandi prices.

A seeded generator produces plausible-looking daily series so analytics,
forecasts and the recommender can be demonstrated and tested offline.
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal

from .models import PriceRecord

START = date(2026, 1, 1)
DAYS = 90
SEED = 42

# crop -> (base modal PKR/maund, daily drift, daily volatility)
BASE = {
    "wheat": (3900, 2.0, 25), "rice": (9800, 5.0, 90),
    "cotton": (8200, -3.0, 110), "maize": (3100, 1.5, 35),
    "potato": (1400, 4.0, 60), "onion": (2600, -6.0, 120),
    "tomato": (1800, 8.0, 160), "sugarcane": (450, 0.3, 6),
}
# mandi -> price offset factor (bigger markets usually pay a bit more)
MANDI_FACTOR = {
    "Lahore": 1.03, "Faisalabad": 1.02, "Multan": 1.01,
    "Bahawalpur": 0.99, "Okara": 0.98, "Sahiwal": 1.00,
}
# Illustrative distances (km) from a sample village near Bahawalpur.
SAMPLE_DISTANCES = {
    "Bahawalpur": 18, "Multan": 95, "Sahiwal": 165,
    "Okara": 210, "Faisalabad": 260, "Lahore": 310,
}


def _money(value: float) -> Decimal:
    return Decimal(str(round(max(10.0, value), 2)))


def generate_sample_prices(seed: int = SEED, days: int = DAYS,
                           start: date = START) -> list[PriceRecord]:
    rng = random.Random(seed)
    records: list[PriceRecord] = []
    for crop, (base, drift, vol) in BASE.items():
        level = float(base)
        series = []
        for step in range(days):
            level = max(base * 0.4, level + drift + rng.gauss(0, vol))
            series.append(level)
        for mandi, factor in MANDI_FACTOR.items():
            mandi_rng = random.Random(f"{seed}-{crop}-{mandi}")
            for step, value in enumerate(series):
                modal = value * factor + mandi_rng.gauss(0, vol * 0.15)
                spread = abs(mandi_rng.gauss(0, vol * 0.6)) + vol * 0.2
                records.append(PriceRecord(
                    crop=crop, mandi=mandi,
                    day=start + timedelta(days=step),
                    min_price=_money(modal - spread),
                    max_price=_money(modal + spread),
                    modal_price=_money(modal),
                    arrivals_maunds=Decimal(
                        str(mandi_rng.randint(200, 5000))),
                ))
    return sorted(records, key=lambda r: (r.day, r.crop, r.mandi))


def sample_prices() -> list[PriceRecord]:
    return generate_sample_prices()
