"""Best-mandi-to-sell: modal price minus the cost of getting there."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from .analytics import latest_prices
from .models import normalize_crop, normalize_mandi
from .units import quantity_to_maunds


def _q(value) -> Decimal:
    return Decimal(str(value)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP)


def transport_cost_per_maund(distance_km, rate_per_maund_km,
                             loading_per_maund=0) -> Decimal:
    distance, rate = Decimal(str(distance_km)), Decimal(str(rate_per_maund_km))
    loading = Decimal(str(loading_per_maund))
    if distance < 0 or rate < 0 or loading < 0:
        raise ValueError("distance, rate and loading cannot be negative")
    return _q(distance * rate + loading)


def net_price(modal_price, distance_km, rate_per_maund_km,
              loading_per_maund=0) -> Decimal:
    return _q(Decimal(str(modal_price)) - transport_cost_per_maund(
        distance_km, rate_per_maund_km, loading_per_maund))


def break_even_distance(modal_price, reference_net, rate_per_maund_km,
                        loading_per_maund=0) -> float | None:
    """Distance at which this mandi's net price equals `reference_net`."""
    rate = Decimal(str(rate_per_maund_km))
    if rate <= 0:
        return None
    headroom = (Decimal(str(modal_price)) - Decimal(str(loading_per_maund))
                - Decimal(str(reference_net)))
    if headroom < 0:
        return 0.0
    return round(float(headroom / rate), 2)


def rank_mandis(records, crop, distances_km: dict, quantity=100,
                quantity_unit: str = "maund", rate_per_maund_km="2.50",
                loading_per_maund="30") -> list[dict]:
    """Rank mandis by net price per maund after transport.

    `distances_km` maps mandi name -> distance from the farm/village.
    Mandis without a distance are skipped (we never invent distances).
    """
    crop_key = normalize_crop(crop)
    maunds = quantity_to_maunds(quantity, quantity_unit)
    if maunds <= 0:
        raise ValueError("quantity must be positive")
    distances = {normalize_mandi(k): v for k, v in distances_km.items()}
    rows = []
    for record in latest_prices(records, crop=crop_key):
        if record.mandi not in distances:
            continue
        distance = distances[record.mandi]
        cost = transport_cost_per_maund(distance, rate_per_maund_km,
                                        loading_per_maund)
        net = _q(record.modal_price - cost)
        rows.append({
            "crop": crop_key, "mandi": record.mandi,
            "date": record.day.isoformat(),
            "modal_price": str(record.modal_price),
            "distance_km": float(distance),
            "transport_per_maund": str(cost),
            "net_price_per_maund": str(net),
            "quantity_maunds": str(maunds),
            "total_earnings": str(_q(net * maunds)),
            "gross_earnings": str(_q(record.modal_price * maunds)),
        })
    rows.sort(key=lambda r: Decimal(r["net_price_per_maund"]), reverse=True)
    if rows:
        best_net = Decimal(rows[0]["net_price_per_maund"])
        for row in rows:
            row["difference_from_best_per_maund"] = str(
                _q(best_net - Decimal(row["net_price_per_maund"])))
            row["break_even_distance_km"] = break_even_distance(
                row["modal_price"], best_net, rate_per_maund_km,
                loading_per_maund)
    return rows


def best_mandi(records, crop, distances_km, **kwargs) -> dict | None:
    ranked = rank_mandis(records, crop, distances_km, **kwargs)
    return ranked[0] if ranked else None
