"""Price records for crops traded in Pakistani mandis (wholesale markets).

All prices are PKR per 40 kg maund unless a conversion says otherwise.
Bundled data is synthetic and is NOT live mandi pricing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

CROPS = (
    "wheat", "rice", "cotton", "maize", "potato",
    "onion", "tomato", "sugarcane", "mustard", "chickpea",
)
CROP_LABELS = {
    "wheat": "Wheat (Gandum)", "rice": "Rice (Chawal)",
    "cotton": "Cotton (Kapas)", "maize": "Maize (Makai)",
    "potato": "Potato (Aloo)", "onion": "Onion (Piyaz)",
    "tomato": "Tomato (Tamatar)", "sugarcane": "Sugarcane (Ganna)",
    "mustard": "Mustard (Sarson)", "chickpea": "Chickpea (Chana)",
}
ALIASES = {
    "gandum": "wheat", "chawal": "rice", "kapas": "cotton",
    "makai": "maize", "aloo": "potato", "piyaz": "onion",
    "tamatar": "tomato", "ganna": "sugarcane", "sarson": "mustard",
    "chana": "chickpea", "paddy": "rice", "corn": "maize",
}
MANDIS = (
    "Lahore", "Faisalabad", "Multan", "Bahawalpur", "Sargodha",
    "Gujranwala", "Sahiwal", "Hyderabad", "Sukkur", "Peshawar",
    "Rawalpindi", "Okara",
)

DISCLAIMER = ("Sample prices are synthetic examples for learning and testing. "
              "They are not live mandi rates — always confirm the current "
              "rate with your local mandi before selling.")


def _dec(value) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"not a valid number: {value!r}") from exc


def normalize_crop(crop: str) -> str:
    if not isinstance(crop, str) or not crop.strip():
        raise ValueError("crop must be a non-empty string")
    key = crop.strip().lower().replace(" ", "_").replace("-", "_")
    key = ALIASES.get(key, key)
    if key not in CROPS:
        raise ValueError(
            f"unknown crop {crop!r}; supported: {', '.join(CROPS)}")
    return key


def normalize_mandi(mandi: str) -> str:
    if not isinstance(mandi, str) or not mandi.strip():
        raise ValueError("mandi must be a non-empty string")
    cleaned = " ".join(mandi.strip().split())
    for known in MANDIS:
        if known.lower() == cleaned.lower():
            return known
    return cleaned.title()


@dataclass(frozen=True)
class PriceRecord:
    """One crop's price in one mandi on one day (PKR per 40 kg maund)."""

    crop: str
    mandi: str
    day: date
    min_price: Decimal
    max_price: Decimal
    modal_price: Decimal
    arrivals_maunds: Decimal | None = None

    def __post_init__(self):
        if not isinstance(self.day, date):
            raise ValueError("day must be a datetime.date")
        object.__setattr__(self, "crop", normalize_crop(self.crop))
        object.__setattr__(self, "mandi", normalize_mandi(self.mandi))
        for name in ("min_price", "max_price", "modal_price"):
            object.__setattr__(self, name, _dec(getattr(self, name)))
        if self.arrivals_maunds is not None:
            object.__setattr__(
                self, "arrivals_maunds", _dec(self.arrivals_maunds))
            if self.arrivals_maunds < 0:
                raise ValueError("arrivals_maunds cannot be negative")
        for name in ("min_price", "max_price", "modal_price"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive")
        if self.min_price > self.modal_price:
            raise ValueError("min_price cannot exceed modal_price")
        if self.modal_price > self.max_price:
            raise ValueError("modal_price cannot exceed max_price")

    @property
    def key(self) -> tuple[str, str, date]:
        return (self.crop, self.mandi, self.day)

    @property
    def spread(self) -> Decimal:
        return self.max_price - self.min_price

    @property
    def spread_percent(self) -> float:
        return float(self.spread / self.modal_price * 100)

    def validate_not_future(self, today: date) -> None:
        if self.day > today:
            raise ValueError(
                f"price date {self.day.isoformat()} is after "
                f"today {today.isoformat()}")

    def to_dict(self) -> dict:
        return {
            "crop": self.crop, "mandi": self.mandi,
            "date": self.day.isoformat(),
            "min_price": str(self.min_price),
            "max_price": str(self.max_price),
            "modal_price": str(self.modal_price),
            "arrivals_maunds": (str(self.arrivals_maunds)
                                if self.arrivals_maunds is not None else None),
            "unit": "PKR per 40kg maund",
        }


def check_duplicates(records) -> list[tuple[str, str, date]]:
    """Return keys that appear more than once (crop, mandi, date)."""
    seen: dict[tuple, int] = {}
    for record in records:
        seen[record.key] = seen.get(record.key, 0) + 1
    return sorted(k for k, n in seen.items() if n > 1)


@dataclass
class PriceBook:
    """In-memory collection with duplicate protection."""

    records: list[PriceRecord] = field(default_factory=list)

    def add(self, record: PriceRecord, today: date | None = None) -> PriceRecord:
        if today is not None:
            record.validate_not_future(today)
        if any(r.key == record.key for r in self.records):
            raise ValueError(
                f"duplicate price record for {record.crop} in "
                f"{record.mandi} on {record.day.isoformat()}")
        self.records.append(record)
        return record

    def add_many(self, records, today: date | None = None) -> int:
        count = 0
        for record in records:
            self.add(record, today=today)
            count += 1
        return count

    def filter(self, crop=None, mandi=None,
               start=None, end=None) -> list[PriceRecord]:
        crop_key = normalize_crop(crop) if crop else None
        mandi_key = normalize_mandi(mandi) if mandi else None
        out = [r for r in self.records
               if (crop_key is None or r.crop == crop_key)
               and (mandi_key is None or r.mandi == mandi_key)
               and (start is None or r.day >= start)
               and (end is None or r.day <= end)]
        return sorted(out, key=lambda r: (r.day, r.crop, r.mandi))

    def crops(self) -> list[str]:
        return sorted({r.crop for r in self.records})

    def mandis(self) -> list[str]:
        return sorted({r.mandi for r in self.records})

    def __len__(self) -> int:
        return len(self.records)
