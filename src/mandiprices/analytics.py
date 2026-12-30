"""Trend analytics over price records (modal price, PKR per maund)."""
from __future__ import annotations

import statistics
from datetime import timedelta

from .models import normalize_crop, normalize_mandi


def _series(records, crop=None, mandi=None):
    crop_key = normalize_crop(crop) if crop else None
    mandi_key = normalize_mandi(mandi) if mandi else None
    rows = [r for r in records
            if (crop_key is None or r.crop == crop_key)
            and (mandi_key is None or r.mandi == mandi_key)]
    return sorted(rows, key=lambda r: r.day)


def latest_prices(records, crop=None) -> list:
    """Most recent record for each (crop, mandi) pair, newest first."""
    best: dict[tuple, object] = {}
    for record in _series(records, crop=crop):
        key = (record.crop, record.mandi)
        if key not in best or record.day > best[key].day:
            best[key] = record
    return sorted(best.values(),
                  key=lambda r: (-r.day.toordinal(), r.crop, r.mandi))


def latest_price(records, crop, mandi=None):
    rows = _series(records, crop, mandi)
    return rows[-1] if rows else None


def percent_change(old, new) -> float:
    old_f, new_f = float(old), float(new)
    if old_f == 0:
        raise ValueError("percent change from zero is undefined")
    return round((new_f - old_f) / old_f * 100, 4)


def change_over_days(records, crop, mandi, days: int) -> dict | None:
    """Compare latest modal price with the record closest to `days` before."""
    if days <= 0:
        raise ValueError("days must be positive")
    rows = _series(records, crop, mandi)
    if len(rows) < 2:
        return None
    latest = rows[-1]
    target = latest.day - timedelta(days=days)
    earlier = [r for r in rows if r.day <= target] or [rows[0]]
    base = earlier[-1]
    if base.day == latest.day:
        return None
    return {
        "crop": latest.crop, "mandi": latest.mandi,
        "from_date": base.day.isoformat(), "to_date": latest.day.isoformat(),
        "from_price": str(base.modal_price),
        "to_price": str(latest.modal_price),
        "change_percent": percent_change(base.modal_price,
                                         latest.modal_price),
        "days": (latest.day - base.day).days,
    }


def moving_average(values, window: int) -> list[float]:
    if window <= 0:
        raise ValueError("window must be positive")
    nums = [float(v) for v in values]
    if window > len(nums):
        return []
    return [round(sum(nums[i - window + 1:i + 1]) / window, 4)
            for i in range(window - 1, len(nums))]


def moving_averages(records, crop, mandi, windows=(7, 30)) -> dict:
    rows = _series(records, crop, mandi)
    prices = [float(r.modal_price) for r in rows]
    out = {}
    for window in windows:
        averages = moving_average(prices, window)
        out[f"ma_{window}"] = averages[-1] if averages else None
    out["points"] = len(prices)
    out["latest"] = prices[-1] if prices else None
    return out


def daily_percent_changes(records, crop, mandi) -> list[float]:
    rows = _series(records, crop, mandi)
    return [percent_change(a.modal_price, b.modal_price)
            for a, b in zip(rows, rows[1:])]


def volatility(records, crop, mandi) -> float | None:
    """Standard deviation of day-to-day percent changes."""
    changes = daily_percent_changes(records, crop, mandi)
    if len(changes) < 2:
        return None
    return round(statistics.pstdev(changes), 4)


def price_range(records, crop, mandi=None, start=None, end=None) -> dict | None:
    rows = [r for r in _series(records, crop, mandi)
            if (start is None or r.day >= start)
            and (end is None or r.day <= end)]
    if not rows:
        return None
    highest = max(rows, key=lambda r: r.modal_price)
    lowest = min(rows, key=lambda r: r.modal_price)
    prices = [float(r.modal_price) for r in rows]
    return {
        "crop": rows[0].crop, "mandi": mandi, "points": len(rows),
        "highest": str(highest.modal_price),
        "highest_date": highest.day.isoformat(),
        "highest_mandi": highest.mandi,
        "lowest": str(lowest.modal_price),
        "lowest_date": lowest.day.isoformat(),
        "lowest_mandi": lowest.mandi,
        "average": round(sum(prices) / len(prices), 2),
    }


def trend_direction(records, crop, mandi, days: int = 7,
                    flat_threshold_percent: float = 0.5) -> str:
    change = change_over_days(records, crop, mandi, days)
    if change is None:
        return "insufficient_data"
    pct = change["change_percent"]
    if abs(pct) <= flat_threshold_percent:
        return "flat"
    return "rising" if pct > 0 else "falling"


def summarize_crop(records, crop, mandi) -> dict | None:
    latest = latest_price(records, crop, mandi)
    if latest is None:
        return None
    return {
        "crop": latest.crop, "mandi": latest.mandi,
        "latest_date": latest.day.isoformat(),
        "latest_modal_price": str(latest.modal_price),
        "day_change": change_over_days(records, crop, mandi, 1),
        "week_change": change_over_days(records, crop, mandi, 7),
        "moving_averages": moving_averages(records, crop, mandi),
        "volatility_percent": volatility(records, crop, mandi),
        "range": price_range(records, crop, mandi),
        "trend_7d": trend_direction(records, crop, mandi, 7),
    }
