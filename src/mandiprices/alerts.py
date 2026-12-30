"""Price alerts: threshold and percent-move rules over price records."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .analytics import change_over_days, latest_price
from .models import normalize_crop, normalize_mandi


@dataclass(frozen=True)
class PriceAlert:
    crop: str
    mandi: str | None = None
    direction: str = "above"          # "above" | "below"
    threshold: Decimal | None = None  # PKR per maund
    percent_move: float | None = None  # e.g. 5 means +/-5% in `days`
    days: int = 7

    def __post_init__(self):
        object.__setattr__(self, "crop", normalize_crop(self.crop))
        if self.mandi:
            object.__setattr__(self, "mandi", normalize_mandi(self.mandi))
        if self.direction not in ("above", "below"):
            raise ValueError("direction must be 'above' or 'below'")
        if self.threshold is None and self.percent_move is None:
            raise ValueError("set threshold and/or percent_move")
        if self.threshold is not None:
            object.__setattr__(self, "threshold",
                               Decimal(str(self.threshold)))
            if self.threshold <= 0:
                raise ValueError("threshold must be positive")
        if self.percent_move is not None and self.percent_move <= 0:
            raise ValueError("percent_move must be positive")
        if self.days <= 0:
            raise ValueError("days must be positive")


def evaluate_alert(alert: PriceAlert, records) -> dict:
    latest = latest_price(records, alert.crop, alert.mandi)
    result = {"crop": alert.crop, "mandi": alert.mandi,
              "direction": alert.direction, "triggered": False,
              "reasons": [], "latest_price": None, "latest_date": None}
    if latest is None:
        result["reasons"].append("no price data for this crop/mandi")
        return result
    result.update({"mandi": latest.mandi,
                   "latest_price": str(latest.modal_price),
                   "latest_date": latest.day.isoformat()})
    if alert.threshold is not None:
        hit = (latest.modal_price >= alert.threshold
               if alert.direction == "above"
               else latest.modal_price <= alert.threshold)
        if hit:
            result["triggered"] = True
            result["reasons"].append(
                f"modal price {latest.modal_price} is {alert.direction} "
                f"threshold {alert.threshold} PKR/maund")
    if alert.percent_move is not None:
        change = change_over_days(records, alert.crop, latest.mandi,
                                  alert.days)
        if change is not None:
            pct = change["change_percent"]
            hit = (pct >= alert.percent_move if alert.direction == "above"
                   else pct <= -alert.percent_move)
            result["change_percent"] = pct
            if hit:
                result["triggered"] = True
                result["reasons"].append(
                    f"price moved {pct:+.2f}% in {change['days']} days "
                    f"(alert at {alert.percent_move}%)")
    return result


def evaluate_alerts(alerts, records) -> list[dict]:
    return [evaluate_alert(alert, records) for alert in alerts]
