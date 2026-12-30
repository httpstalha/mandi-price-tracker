"""From-scratch forecasting: linear regression + exponential smoothing.

Simple, explainable models for short horizons. Forecasts are estimates
from past sample data, never a guarantee of future mandi rates.
"""
from __future__ import annotations

import math
import statistics
from datetime import timedelta


def linear_regression(values) -> tuple[float, float]:
    """Least-squares (slope, intercept) for x = 0..n-1."""
    ys = [float(v) for v in values]
    if len(ys) < 2:
        raise ValueError("need at least 2 points for linear regression")
    n = len(ys)
    mean_x = (n - 1) / 2
    mean_y = sum(ys) / n
    denom = sum((x - mean_x) ** 2 for x in range(n))
    slope = sum((x - mean_x) * (y - mean_y)
                for x, y in enumerate(ys)) / denom
    return slope, mean_y - slope * mean_x


def exponential_smoothing(values, alpha: float = 0.3) -> list[float]:
    if not 0 < alpha <= 1:
        raise ValueError("alpha must be in (0, 1]")
    ys = [float(v) for v in values]
    if not ys:
        raise ValueError("need at least 1 point for exponential smoothing")
    level = ys[0]
    out = [level]
    for value in ys[1:]:
        level = alpha * value + (1 - alpha) * level
        out.append(level)
    return out


def _residual_std(values, slope, intercept) -> float:
    residuals = [float(y) - (slope * x + intercept)
                 for x, y in enumerate(values)]
    if len(residuals) < 2:
        return 0.0
    return statistics.pstdev(residuals)


def forecast_prices(values, horizon: int = 7, alpha: float = 0.3) -> dict:
    """Blend trend extrapolation with the smoothed level.

    Point forecast = 0.6 * linear-trend value + 0.4 * (smoothed level
    carried forward with the same slope). Band = +/- 1.96 * residual
    standard deviation, widening with sqrt(step).
    """
    ys = [float(v) for v in values]
    if len(ys) < 3:
        raise ValueError("need at least 3 points to forecast")
    if horizon <= 0 or horizon > 90:
        raise ValueError("horizon must be between 1 and 90 days")
    slope, intercept = linear_regression(ys)
    level = exponential_smoothing(ys, alpha)[-1]
    sigma = _residual_std(ys, slope, intercept)
    points = []
    for step in range(1, horizon + 1):
        x = len(ys) - 1 + step
        trend_value = slope * x + intercept
        smoothed_value = level + slope * step
        point = max(0.0, 0.6 * trend_value + 0.4 * smoothed_value)
        band = 1.96 * sigma * math.sqrt(step)
        points.append({
            "step": step,
            "forecast": round(point, 2),
            "lower": round(max(0.0, point - band), 2),
            "upper": round(point + band, 2),
        })
    return {
        "method": "linear trend + exponential smoothing blend",
        "slope_per_day": round(slope, 4),
        "intercept": round(intercept, 2),
        "smoothed_level": round(level, 2),
        "residual_std": round(sigma, 2),
        "points": points,
        "note": "Estimate from past data only; not a guaranteed future rate.",
    }


def forecast_records(records, crop, mandi, horizon: int = 7) -> dict | None:
    from .analytics import _series
    rows = _series(records, crop, mandi)
    if len(rows) < 3:
        return None
    result = forecast_prices([float(r.modal_price) for r in rows], horizon)
    last_day = rows[-1].day
    for point in result["points"]:
        point["date"] = (last_day + timedelta(days=point["step"])).isoformat()
    result.update({"crop": rows[-1].crop, "mandi": rows[-1].mandi,
                   "last_date": last_day.isoformat(),
                   "last_price": str(rows[-1].modal_price)})
    return result


def mape(actual, predicted) -> float:
    pairs = [(float(a), float(p)) for a, p in zip(actual, predicted)
             if float(a) != 0]
    if not pairs:
        raise ValueError("MAPE needs non-zero actual values")
    return round(sum(abs(a - p) / abs(a) for a, p in pairs)
                 / len(pairs) * 100, 4)


def backtest(values, holdout: int = 7) -> dict:
    """Train on all but the last `holdout` points, score MAPE on the tail."""
    ys = [float(v) for v in values]
    if holdout <= 0:
        raise ValueError("holdout must be positive")
    if len(ys) <= holdout + 2:
        raise ValueError("not enough points for this holdout")
    train, test = ys[:-holdout], ys[-holdout:]
    predicted = [p["forecast"]
                 for p in forecast_prices(train, holdout)["points"]]
    return {"holdout": holdout, "train_points": len(train),
            "actual": test, "predicted": predicted,
            "mape_percent": mape(test, predicted)}
