"""Pydantic request schemas for the API."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field

from .models import PriceRecord


class PriceIn(BaseModel):
    crop: str
    mandi: str
    date: date
    min_price: Decimal
    max_price: Decimal
    modal_price: Decimal
    arrivals_maunds: Decimal | None = None

    def to_record(self) -> PriceRecord:
        return PriceRecord(
            crop=self.crop, mandi=self.mandi, day=self.date,
            min_price=self.min_price, max_price=self.max_price,
            modal_price=self.modal_price,
            arrivals_maunds=self.arrivals_maunds)


class BestMandiIn(BaseModel):
    crop: str
    distances_km: dict[str, float]
    quantity: float = 100
    quantity_unit: str = "maund"
    rate_per_maund_km: Decimal = Decimal("2.50")
    loading_per_maund: Decimal = Decimal("30")


class AlertIn(BaseModel):
    crop: str
    mandi: str | None = None
    direction: str = "above"
    threshold: Decimal | None = None
    percent_move: float | None = Field(default=None, gt=0)
    days: int = 7
