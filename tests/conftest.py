from datetime import date, timedelta
from decimal import Decimal

import pytest

from mandiprices.models import PriceRecord
from mandiprices.sample import sample_prices


def make_record(offset=0, modal=4000, crop="wheat", mandi="Multan",
                spread=50, arrivals=None):
    modal = Decimal(str(modal))
    return PriceRecord(
        crop=crop, mandi=mandi,
        day=date(2026, 1, 1) + timedelta(days=offset),
        min_price=modal - spread, max_price=modal + spread,
        modal_price=modal, arrivals_maunds=arrivals)


@pytest.fixture(scope="session")
def sample_records():
    return sample_prices()


@pytest.fixture()
def rising_series():
    """Wheat in Multan rising exactly PKR 10/day for 40 days."""
    return [make_record(i, 4000 + 10 * i) for i in range(40)]
