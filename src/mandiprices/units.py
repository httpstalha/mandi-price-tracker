"""Unit conversion: prices are stored per 40 kg maund."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

# kilograms in each unit
UNITS = {"kg": Decimal("1"), "maund": Decimal("40"),
         "quintal": Decimal("100"), "ton": Decimal("1000")}
ALIASES = {"kilogram": "kg", "kilograms": "kg", "40kg": "maund",
           "100kg": "quintal", "tonne": "ton", "tons": "ton",
           "mann": "maund"}


def normalize_unit(unit: str) -> str:
    if not isinstance(unit, str) or not unit.strip():
        raise ValueError("unit must be a non-empty string")
    key = unit.strip().lower().replace(" ", "").replace("_", "")
    key = ALIASES.get(key, key)
    if key not in UNITS:
        raise ValueError(
            f"unknown unit {unit!r}; supported: {', '.join(sorted(UNITS))}")
    return key


def convert_price(price, from_unit: str, to_unit: str) -> Decimal:
    """Convert a price-per-unit between kg / maund / quintal / ton."""
    amount = Decimal(str(price))
    if amount < 0:
        raise ValueError("price cannot be negative")
    src, dst = normalize_unit(from_unit), normalize_unit(to_unit)
    per_kg = amount / UNITS[src]
    return (per_kg * UNITS[dst]).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP)


def price_table(price_per_maund) -> dict[str, str]:
    return {unit: str(convert_price(price_per_maund, "maund", unit))
            for unit in ("kg", "maund", "quintal", "ton")}


def quantity_to_maunds(quantity, unit: str) -> Decimal:
    amount = Decimal(str(quantity))
    if amount < 0:
        raise ValueError("quantity cannot be negative")
    kg = amount * UNITS[normalize_unit(unit)]
    return (kg / Decimal("40")).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP)


def format_pkr(amount) -> str:
    value = Decimal(str(amount)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"PKR {value:,.2f}"
