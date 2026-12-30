"""Offline CLI working on the synthetic sample data."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .alerts import PriceAlert, evaluate_alert
from .analytics import latest_prices, summarize_crop
from .dataio import export_prices_csv, import_prices_csv
from .forecast import backtest, forecast_records
from .messages import best_mandi_message, summary_message
from .models import DISCLAIMER
from .recommender import rank_mandis
from .sample import SAMPLE_DISTANCES, sample_prices
from .units import format_pkr, price_table


def _distances(text: str | None) -> dict:
    if not text:
        return dict(SAMPLE_DISTANCES)
    out = {}
    for part in text.split(","):
        name, _, km = part.partition(":")
        if not name.strip() or not km.strip():
            raise ValueError("distances must look like 'Lahore:310,Multan:95'")
        out[name.strip()] = float(km)
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mandi-price-tracker",
        description="Offline mandi price tracker (synthetic sample data).")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("demo", help="show latest sample price per crop/mandi")

    latest = sub.add_parser("latest", help="latest prices for one crop")
    latest.add_argument("--crop", default="wheat")

    trend = sub.add_parser("trend", help="trend summary for crop + mandi")
    trend.add_argument("--crop", default="wheat")
    trend.add_argument("--mandi", default="Bahawalpur")

    forecast = sub.add_parser("forecast", help="forecast next N days")
    forecast.add_argument("--crop", default="wheat")
    forecast.add_argument("--mandi", default="Bahawalpur")
    forecast.add_argument("--days", type=int, default=7)

    best = sub.add_parser("best-mandi",
                          help="rank mandis by net price after transport")
    best.add_argument("--crop", default="wheat")
    best.add_argument("--quantity", type=float, default=100)
    best.add_argument("--unit", default="maund")
    best.add_argument("--rate", default="2.50",
                      help="transport PKR per maund-km")
    best.add_argument("--loading", default="30",
                      help="loading PKR per maund")
    best.add_argument("--distances",
                      help="e.g. 'Bahawalpur:18,Multan:95,Lahore:310'")

    alerts = sub.add_parser("alerts", help="evaluate a price alert")
    alerts.add_argument("--crop", default="wheat")
    alerts.add_argument("--mandi", default="Bahawalpur")
    alerts.add_argument("--direction", choices=["above", "below"],
                        default="above")
    alerts.add_argument("--threshold")
    alerts.add_argument("--percent-move", type=float)
    alerts.add_argument("--days", type=int, default=7)

    summary = sub.add_parser("summary",
                             help="WhatsApp-ready summary message")
    summary.add_argument("--crop", default="wheat")
    summary.add_argument("--mandi", default="Bahawalpur")
    summary.add_argument("--language", choices=["en", "roman_urdu"],
                         default="en")
    summary.add_argument("--best-mandi", action="store_true",
                         help="also show best-mandi recommendation")

    convert = sub.add_parser("convert", help="convert a price between units")
    convert.add_argument("--price", required=True,
                         help="price per 40kg maund in PKR")

    export = sub.add_parser("export", help="export sample prices to CSV")
    export.add_argument("--output", default="prices.csv")

    imp = sub.add_parser("import", help="validate a prices CSV file")
    imp.add_argument("path")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    records = sample_prices()
    try:
        if args.command == "demo":
            print("Latest synthetic sample prices (PKR per 40kg maund):")
            for record in latest_prices(records):
                print(f"{record.crop:<10} {record.mandi:<12} "
                      f"{record.day.isoformat()}  modal "
                      f"{format_pkr(record.modal_price)}")
            print(f"\n{DISCLAIMER}")
        elif args.command == "latest":
            for record in latest_prices(records, crop=args.crop):
                print(f"{record.mandi:<12} {record.day.isoformat()}  "
                      f"min {record.min_price}  modal "
                      f"{record.modal_price}  max {record.max_price}")
        elif args.command == "trend":
            result = summarize_crop(records, args.crop, args.mandi)
            if result is None:
                print("No data for that crop/mandi.", file=sys.stderr)
                return 1
            print(json.dumps(result, indent=2))
        elif args.command == "forecast":
            result = forecast_records(records, args.crop, args.mandi,
                                      args.days)
            if result is None:
                print("Not enough data to forecast.", file=sys.stderr)
                return 1
            print(f"{result['crop']} in {result['mandi']}: last "
                  f"{result['last_price']} on {result['last_date']} "
                  f"(slope {result['slope_per_day']:+.2f} PKR/day)")
            for point in result["points"]:
                print(f"{point['date']}  forecast {point['forecast']:.2f}  "
                      f"band {point['lower']:.2f}-{point['upper']:.2f}")
            from .analytics import _series
            rows = _series(records, args.crop, args.mandi)
            score = backtest([float(r.modal_price) for r in rows], 7)
            print(f"Backtest MAPE (last 7 days held out): "
                  f"{score['mape_percent']:.2f}%")
        elif args.command == "best-mandi":
            ranked = rank_mandis(
                records, args.crop, _distances(args.distances),
                quantity=args.quantity, quantity_unit=args.unit,
                rate_per_maund_km=args.rate,
                loading_per_maund=args.loading)
            for i, row in enumerate(ranked, 1):
                print(f"{i}. {row['mandi']:<12} modal "
                      f"{format_pkr(row['modal_price'])}  transport "
                      f"{format_pkr(row['transport_per_maund'])}  net "
                      f"{format_pkr(row['net_price_per_maund'])}/maund  "
                      f"total {format_pkr(row['total_earnings'])}")
        elif args.command == "alerts":
            alert = PriceAlert(crop=args.crop, mandi=args.mandi,
                               direction=args.direction,
                               threshold=args.threshold,
                               percent_move=args.percent_move,
                               days=args.days)
            print(json.dumps(evaluate_alert(alert, records), indent=2))
        elif args.command == "summary":
            print(summary_message(records, args.crop, args.mandi,
                                  args.language))
            if args.best_mandi:
                print()
                print(best_mandi_message(records, args.crop,
                                         SAMPLE_DISTANCES,
                                         language=args.language))
        elif args.command == "convert":
            for unit, value in price_table(args.price).items():
                print(f"per {unit:<8} {format_pkr(value)}")
        elif args.command == "export":
            Path(args.output).write_text(export_prices_csv(records),
                                         encoding="utf-8")
            print(f"Wrote {len(records)} records to {args.output}")
        elif args.command == "import":
            imported, errors = import_prices_csv(
                Path(args.path).read_text(encoding="utf-8"))
            for error in errors:
                print(f"ERROR {error}")
            print(f"{len(imported)} records, {len(errors)} errors")
            return 1 if errors else 0
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
