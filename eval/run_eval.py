"""Offline evaluation: deterministic scenarios with hand-checkable answers."""
from __future__ import annotations

import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mandiprices.analytics import (  # noqa: E402
    change_over_days, moving_average, percent_change, volatility)
from mandiprices.dataio import export_prices_csv, import_prices_csv  # noqa: E402
from mandiprices.forecast import (  # noqa: E402
    exponential_smoothing, forecast_prices, linear_regression, mape)
from mandiprices.models import PriceRecord, check_duplicates  # noqa: E402
from mandiprices.recommender import (  # noqa: E402
    break_even_distance, net_price, rank_mandis, transport_cost_per_maund)
from mandiprices.sample import sample_prices  # noqa: E402
from mandiprices.units import convert_price, quantity_to_maunds  # noqa: E402


def rec(day_offset, modal, crop="wheat", mandi="Multan"):
    modal = Decimal(str(modal))
    return PriceRecord(crop, mandi, date(2026, 1, 1) + timedelta(days=day_offset),
                       modal - 50, modal + 50, modal)


def scenarios():
    series = [rec(i, 4000 + 10 * i) for i in range(10)]  # +10/day
    records = sample_prices()
    imported, errors = import_prices_csv(export_prices_csv(records))
    ranked = rank_mandis(
        [rec(0, 4000, mandi="Multan"), rec(0, 4300, mandi="Lahore")],
        "wheat", {"Multan": 20, "Lahore": 200}, quantity=100,
        rate_per_maund_km="2.50", loading_per_maund="30")
    return [
        # 4000/maund = 100/kg, 10000/quintal, 100000/ton
        ("per kg", convert_price(4000, "maund", "kg"), Decimal("100.00")),
        ("per quintal", convert_price(4000, "maund", "quintal"),
         Decimal("10000.00")),
        ("per ton", convert_price(4000, "maund", "ton"),
         Decimal("100000.00")),
        ("kg back to maund", convert_price(100, "kg", "maund"),
         Decimal("4000.00")),
        ("1000 kg in maunds", quantity_to_maunds(1000, "kg"),
         Decimal("25.0000")),
        # percent change 4000 -> 4400 = +10%
        ("percent change", percent_change(4000, 4400), 10.0),
        ("week change", change_over_days(series, "wheat", "Multan", 7)
         ["change_percent"], round(70 / 4020 * 100, 4)),
        ("moving average", moving_average([10, 20, 30, 40], 2),
         [15.0, 25.0, 35.0]),
        # constant +10 on growing base: changes shrink, volatility > 0
        ("volatility positive", volatility(series, "wheat", "Multan") > 0,
         True),
        # regression on 4000,4010,... slope 10 intercept 4000
        ("regression slope", linear_regression(
            [4000 + 10 * i for i in range(10)])[0], 10.0),
        ("regression intercept", linear_regression(
            [4000 + 10 * i for i in range(10)])[1], 4000.0),
        ("smoothing alpha 1", exponential_smoothing([5, 9, 7], 1.0),
         [5.0, 9.0, 7.0]),
        ("forecast rises", forecast_prices(
            [4000 + 10 * i for i in range(20)], 7)["points"][-1]
         ["forecast"] > 4190, True),
        ("mape exact", mape([100, 200], [110, 180]), 10.0),
        # transport: 100 km x 2.50 + 30 = 280; net 4000-280 = 3720
        ("transport cost", transport_cost_per_maund(100, "2.50", "30"),
         Decimal("280.00")),
        ("net price", net_price(4000, 100, "2.50", "30"),
         Decimal("3720.00")),
        # break-even: (4300-30-3720)/2.5 = 220 km
        ("break even", break_even_distance(4300, 3720, "2.50", "30"), 220.0),
        # Multan net 4000-(50+30)=3920 beats Lahore 4300-(500+30)=3770
        ("best mandi is nearer", ranked[0]["mandi"], "Multan"),
        ("best net", ranked[0]["net_price_per_maund"], "3920.00"),
        ("best total 100 maunds", ranked[0]["total_earnings"], "392000.00"),
        ("duplicates found", len(check_duplicates([rec(0, 4000),
                                                   rec(0, 4100)])), 1),
        ("csv round trip count", len(imported), len(records)),
        ("csv round trip errors", errors, []),
        ("sample deterministic", sample_prices()[0].modal_price,
         records[0].modal_price),
    ]


def main() -> int:
    results = scenarios()
    failures = [(n, g, w) for n, g, w in results if g != w]
    for name, got, want in failures:
        print(f"FAIL {name}: got {got!r}, expected {want!r}")
    print(f"{len(results) - len(failures)}/{len(results)} eval scenarios passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
