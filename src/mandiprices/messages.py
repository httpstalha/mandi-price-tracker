"""WhatsApp-ready price summaries in English and Roman Urdu."""
from __future__ import annotations

from .analytics import summarize_crop
from .models import CROP_LABELS, DISCLAIMER
from .recommender import rank_mandis
from .units import convert_price, format_pkr

TREND_EN = {"rising": "rising", "falling": "falling", "flat": "stable",
            "insufficient_data": "not enough data yet"}
TREND_UR = {"rising": "barh raha hai", "falling": "gir raha hai",
            "flat": "stable hai",
            "insufficient_data": "abhi data kam hai"}


def _pct(change) -> str:
    if not change:
        return "n/a"
    return f"{change['change_percent']:+.2f}%"


def summary_message(records, crop, mandi, language: str = "en") -> str:
    if language not in ("en", "roman_urdu"):
        raise ValueError("language must be 'en' or 'roman_urdu'")
    summary = summarize_crop(records, crop, mandi)
    if summary is None:
        raise ValueError(f"no price data for {crop} in {mandi}")
    label = CROP_LABELS[summary["crop"]]
    modal = summary["latest_modal_price"]
    per_kg = convert_price(modal, "maund", "kg")
    if language == "roman_urdu":
        return (
            f"Mandi rate update: {label}\n"
            f"Mandi: {summary['mandi']} ({summary['latest_date']})\n"
            f"Modal rate: {format_pkr(modal)} per 40kg maund "
            f"({format_pkr(per_kg)} per kg)\n"
            f"Kal se tabdeeli: {_pct(summary['day_change'])} | "
            f"Haftay se: {_pct(summary['week_change'])}\n"
            f"Trend: rate {TREND_UR[summary['trend_7d']]}.\n"
            f"Note: ye sample data hai, asal live rate mandi se confirm "
            f"kar lein.")
    return (
        f"Mandi price update: {label}\n"
        f"Mandi: {summary['mandi']} ({summary['latest_date']})\n"
        f"Modal price: {format_pkr(modal)} per 40kg maund "
        f"({format_pkr(per_kg)} per kg)\n"
        f"Change vs previous day: {_pct(summary['day_change'])} | "
        f"vs a week ago: {_pct(summary['week_change'])}\n"
        f"Trend: prices are {TREND_EN[summary['trend_7d']]}.\n"
        f"Note: {DISCLAIMER}")


def best_mandi_message(records, crop, distances_km,
                       language: str = "en", **kwargs) -> str:
    if language not in ("en", "roman_urdu"):
        raise ValueError("language must be 'en' or 'roman_urdu'")
    ranked = rank_mandis(records, crop, distances_km, **kwargs)
    if not ranked:
        raise ValueError("no mandi prices available for the given distances")
    best = ranked[0]
    label = CROP_LABELS[best["crop"]]
    if language == "roman_urdu":
        lines = [f"{label} bechne ke liye best mandi: {best['mandi']}",
                 f"Rate {format_pkr(best['modal_price'])}/maund, "
                 f"transport ke baad net {format_pkr(best['net_price_per_maund'])}/maund",
                 f"{best['quantity_maunds']} maund par kul takreeban "
                 f"{format_pkr(best['total_earnings'])}"]
    else:
        lines = [f"Best mandi to sell {label}: {best['mandi']}",
                 f"Modal {format_pkr(best['modal_price'])}/maund, net after "
                 f"transport {format_pkr(best['net_price_per_maund'])}/maund",
                 f"Estimated total for {best['quantity_maunds']} maunds: "
                 f"{format_pkr(best['total_earnings'])}"]
    for row in ranked[1:4]:
        lines.append(f"- {row['mandi']}: net "
                     f"{format_pkr(row['net_price_per_maund'])}/maund "
                     f"({row['distance_km']:.0f} km)")
    return "\n".join(lines)
