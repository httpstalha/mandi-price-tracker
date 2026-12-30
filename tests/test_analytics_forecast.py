import pytest

from conftest import make_record
from mandiprices.analytics import (
    change_over_days, daily_percent_changes, latest_price, latest_prices,
    moving_average, moving_averages, percent_change, price_range,
    summarize_crop, trend_direction, volatility)
from mandiprices.forecast import (
    backtest, exponential_smoothing, forecast_prices, forecast_records,
    linear_regression, mape)


def test_latest_prices_one_per_pair(sample_records):
    rows = latest_prices(sample_records)
    assert len(rows) == 8 * 6
    assert all(r.day.isoformat() == "2026-03-31" for r in rows)


def test_latest_prices_filtered(sample_records):
    rows = latest_prices(sample_records, crop="wheat")
    assert len(rows) == 6 and all(r.crop == "wheat" for r in rows)


def test_latest_price(rising_series):
    assert latest_price(rising_series, "wheat", "Multan").modal_price == 4390
    assert latest_price(rising_series, "rice", "Multan") is None


@pytest.mark.parametrize("old,new,expected", [
    (4000, 4400, 10.0), (4000, 3600, -10.0), (4000, 4000, 0.0),
    (2000, 2100, 5.0),
])
def test_percent_change(old, new, expected):
    assert percent_change(old, new) == expected


def test_percent_change_zero_rejected():
    with pytest.raises(ValueError):
        percent_change(0, 100)


def test_change_over_days(rising_series):
    week = change_over_days(rising_series, "wheat", "Multan", 7)
    assert week["days"] == 7
    assert week["from_price"] == "4320" and week["to_price"] == "4390"
    day = change_over_days(rising_series, "wheat", "Multan", 1)
    assert day["change_percent"] == pytest.approx(10 / 4380 * 100, abs=0.001)


def test_change_over_days_insufficient():
    assert change_over_days([make_record()], "wheat", "Multan", 7) is None
    with pytest.raises(ValueError):
        change_over_days([], "wheat", "Multan", 0)


@pytest.mark.parametrize("values,window,expected", [
    ([10, 20, 30, 40], 2, [15.0, 25.0, 35.0]),
    ([10, 20, 30], 3, [20.0]),
    ([10, 20], 5, []),
    ([5], 1, [5.0]),
])
def test_moving_average(values, window, expected):
    assert moving_average(values, window) == expected


def test_moving_average_bad_window():
    with pytest.raises(ValueError):
        moving_average([1, 2], 0)


def test_moving_averages(rising_series):
    result = moving_averages(rising_series, "wheat", "Multan")
    # last 7: 4330..4390 mean 4360; last 30: 4100..4390 mean 4245
    assert result["ma_7"] == 4360.0
    assert result["ma_30"] == 4245.0
    assert result["points"] == 40 and result["latest"] == 4390.0


def test_daily_changes_and_volatility(rising_series):
    changes = daily_percent_changes(rising_series, "wheat", "Multan")
    assert len(changes) == 39 and all(c > 0 for c in changes)
    assert volatility(rising_series, "wheat", "Multan") > 0
    flat = [make_record(i, 4000) for i in range(10)]
    assert volatility(flat, "wheat", "Multan") == 0.0
    assert volatility(flat[:2], "wheat", "Multan") is None


def test_price_range(rising_series):
    result = price_range(rising_series, "wheat", "Multan")
    assert result["lowest"] == "4000" and result["highest"] == "4390"
    assert result["average"] == 4195.0 and result["points"] == 40
    assert price_range([], "wheat") is None


@pytest.mark.parametrize("step,expected", [
    (10, "rising"), (-10, "falling"), (0, "flat"),
])
def test_trend_direction(step, expected):
    records = [make_record(i, 4000 + step * i) for i in range(20)]
    assert trend_direction(records, "wheat", "Multan") == expected


def test_trend_insufficient():
    assert trend_direction([make_record()], "wheat", "Multan") == \
        "insufficient_data"


def test_summarize_crop(rising_series):
    summary = summarize_crop(rising_series, "wheat", "Multan")
    assert summary["latest_modal_price"] == "4390"
    assert summary["trend_7d"] == "rising"
    assert summarize_crop(rising_series, "rice", "Multan") is None


def test_linear_regression_exact():
    slope, intercept = linear_regression([4000 + 10 * i for i in range(10)])
    assert slope == 10.0 and intercept == 4000.0


def test_linear_regression_flat_and_falling():
    assert linear_regression([5, 5, 5])[0] == 0.0
    slope, _ = linear_regression([100, 90, 80, 70])
    assert slope == -10.0


def test_linear_regression_needs_two():
    with pytest.raises(ValueError):
        linear_regression([100])


@pytest.mark.parametrize("alpha", [0, -0.1, 1.5])
def test_smoothing_bad_alpha(alpha):
    with pytest.raises(ValueError):
        exponential_smoothing([1, 2], alpha)


def test_exponential_smoothing_values():
    assert exponential_smoothing([100, 200], 0.5) == [100.0, 150.0]
    assert exponential_smoothing([5, 9, 7], 1.0) == [5.0, 9.0, 7.0]
    with pytest.raises(ValueError):
        exponential_smoothing([])


def test_forecast_rising_series():
    result = forecast_prices([4000 + 10 * i for i in range(20)], 7)
    points = result["points"]
    assert len(points) == 7
    assert result["slope_per_day"] == 10.0
    assert points[-1]["forecast"] > points[0]["forecast"] > 4190
    for point in points:
        assert point["lower"] <= point["forecast"] <= point["upper"]


def test_forecast_band_widens():
    noisy = [4000, 4200, 3900, 4300, 3950, 4250, 4050, 4350]
    points = forecast_prices(noisy, 5)["points"]
    widths = [p["upper"] - p["lower"] for p in points]
    assert widths[-1] > widths[0] > 0


@pytest.mark.parametrize("horizon", [0, -1, 91])
def test_forecast_bad_horizon(horizon):
    with pytest.raises(ValueError):
        forecast_prices([1, 2, 3], horizon)


def test_forecast_needs_three_points():
    with pytest.raises(ValueError):
        forecast_prices([1, 2], 7)


def test_forecast_never_negative():
    points = forecast_prices([100, 60, 30, 10], 10)["points"]
    assert all(p["forecast"] >= 0 and p["lower"] >= 0 for p in points)


def test_forecast_records_dates(rising_series):
    result = forecast_records(rising_series, "wheat", "Multan", 3)
    assert result["last_date"] == "2026-02-09"
    assert [p["date"] for p in result["points"]] == [
        "2026-02-10", "2026-02-11", "2026-02-12"]
    assert forecast_records(rising_series[:2], "wheat", "Multan") is None


def test_mape():
    assert mape([100, 200], [110, 180]) == 10.0
    assert mape([100], [100]) == 0.0
    with pytest.raises(ValueError):
        mape([0], [5])


def test_backtest_rising():
    result = backtest([4000 + 10 * i for i in range(40)], holdout=7)
    assert result["train_points"] == 33 and len(result["actual"]) == 7
    assert result["mape_percent"] < 2.0


def test_backtest_bad_holdout():
    with pytest.raises(ValueError):
        backtest([1, 2, 3, 4], holdout=7)
    with pytest.raises(ValueError):
        backtest([1, 2, 3, 4, 5, 6], holdout=0)
