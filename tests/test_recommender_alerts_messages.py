from decimal import Decimal

import pytest

from conftest import make_record
from mandiprices.alerts import PriceAlert, evaluate_alert, evaluate_alerts
from mandiprices.messages import best_mandi_message, summary_message
from mandiprices.recommender import (
    best_mandi, break_even_distance, net_price, rank_mandis,
    transport_cost_per_maund)

TWO_MANDIS = [make_record(0, 4000, mandi="Multan"),
              make_record(0, 4300, mandi="Lahore")]
DISTANCES = {"Multan": 20, "Lahore": 200}


def test_transport_cost():
    assert transport_cost_per_maund(100, "2.50", "30") == Decimal("280.00")
    assert transport_cost_per_maund(0, "2.50", "30") == Decimal("30.00")


@pytest.mark.parametrize("args", [(-1, "2.5", "30"), (10, "-1", "30"),
                                  (10, "2.5", "-30")])
def test_transport_cost_rejects_negative(args):
    with pytest.raises(ValueError):
        transport_cost_per_maund(*args)


def test_net_price():
    assert net_price(4000, 100, "2.50", "30") == Decimal("3720.00")


def test_break_even_distance():
    assert break_even_distance(4300, 3720, "2.50", "30") == 220.0
    assert break_even_distance(4300, 3720, "0", "30") is None
    assert break_even_distance(3000, 3720, "2.50", "30") == 0.0


def test_rank_mandis_net_beats_headline():
    ranked = rank_mandis(TWO_MANDIS, "wheat", DISTANCES, quantity=100)
    # Lahore headline is higher but transport eats it: Multan wins.
    assert [r["mandi"] for r in ranked] == ["Multan", "Lahore"]
    assert ranked[0]["net_price_per_maund"] == "3920.00"
    assert ranked[0]["total_earnings"] == "392000.00"
    assert ranked[1]["difference_from_best_per_maund"] == "150.00"
    assert ranked[0]["gross_earnings"] == "400000.00"


def test_rank_mandis_quantity_units():
    ranked = rank_mandis(TWO_MANDIS, "wheat", DISTANCES,
                         quantity=1000, quantity_unit="kg")
    assert ranked[0]["quantity_maunds"] == "25.0000"
    assert ranked[0]["total_earnings"] == "98000.00"


def test_rank_mandis_skips_unknown_distance():
    ranked = rank_mandis(TWO_MANDIS, "wheat", {"Multan": 20})
    assert [r["mandi"] for r in ranked] == ["Multan"]
    assert rank_mandis(TWO_MANDIS, "rice", DISTANCES) == []


def test_rank_mandis_bad_quantity():
    with pytest.raises(ValueError):
        rank_mandis(TWO_MANDIS, "wheat", DISTANCES, quantity=0)


def test_best_mandi(sample_records):
    from mandiprices.sample import SAMPLE_DISTANCES
    best = best_mandi(sample_records, "wheat", SAMPLE_DISTANCES)
    assert best is not None and best["crop"] == "wheat"
    assert best_mandi(sample_records, "wheat", {}) is None


def test_alert_threshold_above(rising_series):
    alert = PriceAlert("wheat", "Multan", "above", threshold=4300)
    result = evaluate_alert(alert, rising_series)
    assert result["triggered"] is True
    assert result["latest_price"] == "4390"


def test_alert_threshold_not_hit(rising_series):
    alert = PriceAlert("wheat", "Multan", "above", threshold=5000)
    assert evaluate_alert(alert, rising_series)["triggered"] is False
    below = PriceAlert("wheat", "Multan", "below", threshold=4000)
    assert evaluate_alert(below, rising_series)["triggered"] is False


def test_alert_below_hit():
    falling = [make_record(i, 4000 - 20 * i) for i in range(20)]
    alert = PriceAlert("wheat", "Multan", "below", threshold=3700)
    assert evaluate_alert(alert, falling)["triggered"] is True


def test_alert_percent_move(rising_series):
    # +70 on 4320 over 7 days is about +1.62%
    hit = PriceAlert("wheat", "Multan", "above", percent_move=1.0, days=7)
    assert evaluate_alert(hit, rising_series)["triggered"] is True
    miss = PriceAlert("wheat", "Multan", "above", percent_move=5.0, days=7)
    assert evaluate_alert(miss, rising_series)["triggered"] is False


def test_alert_no_data(rising_series):
    alert = PriceAlert("rice", "Multan", "above", threshold=9000)
    result = evaluate_alert(alert, rising_series)
    assert result["triggered"] is False and result["latest_price"] is None


@pytest.mark.parametrize("kwargs", [
    {"direction": "sideways", "threshold": 1},
    {},  # neither threshold nor percent
    {"threshold": -5},
    {"percent_move": 0},
    {"threshold": 100, "days": 0},
])
def test_alert_validation(kwargs):
    with pytest.raises(ValueError):
        PriceAlert("wheat", "Multan", **kwargs)


def test_evaluate_alerts_batch(rising_series):
    alerts = [PriceAlert("wheat", "Multan", "above", threshold=4300),
              PriceAlert("wheat", "Multan", "below", threshold=4000)]
    results = evaluate_alerts(alerts, rising_series)
    assert [r["triggered"] for r in results] == [True, False]


def test_summary_message_english(rising_series):
    text = summary_message(rising_series, "wheat", "Multan", "en")
    assert "Wheat (Gandum)" in text and "Multan" in text
    assert "PKR 4,390.00" in text and "rising" in text
    assert "not live mandi rates" in text


def test_summary_message_roman_urdu(rising_series):
    text = summary_message(rising_series, "wheat", "Multan", "roman_urdu")
    assert "Mandi rate update" in text
    assert "barh raha hai" in text
    assert "confirm" in text


def test_summary_message_errors(rising_series):
    with pytest.raises(ValueError):
        summary_message(rising_series, "wheat", "Multan", "urdu_script")
    with pytest.raises(ValueError):
        summary_message(rising_series, "rice", "Multan", "en")


def test_best_mandi_message():
    text = best_mandi_message(TWO_MANDIS, "wheat", DISTANCES, "en")
    assert "Best mandi" in text and "Multan" in text
    urdu = best_mandi_message(TWO_MANDIS, "wheat", DISTANCES, "roman_urdu")
    assert "best mandi: Multan" in urdu
    with pytest.raises(ValueError):
        best_mandi_message(TWO_MANDIS, "wheat", {}, "en")
    with pytest.raises(ValueError):
        best_mandi_message(TWO_MANDIS, "wheat", DISTANCES, "fr")
