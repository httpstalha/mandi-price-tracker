"""FastAPI application. In-memory store; fully offline, no external calls."""
from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import PlainTextResponse

from .alerts import PriceAlert, evaluate_alert
from .analytics import latest_prices, summarize_crop
from .dataio import export_prices_csv
from .forecast import backtest, forecast_records
from .messages import summary_message
from .models import CROPS, DISCLAIMER, MANDIS, PriceBook
from .recommender import rank_mandis
from .sample import sample_prices
from .schemas import AlertIn, BestMandiIn, PriceIn
from .units import price_table


def create_app(seed: bool = True) -> FastAPI:
    app = FastAPI(title=os.environ.get("MANDIPRICES_PROJECT_NAME",
                                       "Mandi Price Tracker"),
                  version="0.1.0")
    book = PriceBook()
    if seed:
        book.add_many(sample_prices())
    app.state.book = book

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "records": len(book),
                "disclaimer": DISCLAIMER}

    @app.get("/crops")
    def crops() -> dict:
        return {"crops": list(CROPS), "mandis": list(MANDIS),
                "unit": "PKR per 40kg maund", "disclaimer": DISCLAIMER}

    @app.get("/prices/latest")
    def latest(crop: str | None = None) -> dict:
        try:
            rows = latest_prices(book.records, crop=crop)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"prices": [r.to_dict() for r in rows],
                "disclaimer": DISCLAIMER}

    @app.post("/prices", status_code=201)
    def add_price(payload: PriceIn) -> dict:
        try:
            record = book.add(payload.to_record())
        except ValueError as exc:
            status = 409 if "duplicate" in str(exc) else 422
            raise HTTPException(status, str(exc)) from exc
        return record.to_dict()

    @app.get("/prices/{crop}/{mandi}/summary")
    def summary(crop: str, mandi: str) -> dict:
        try:
            result = summarize_crop(book.records, crop, mandi)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        if result is None:
            raise HTTPException(404, f"no data for {crop} in {mandi}")
        result["unit_prices"] = price_table(result["latest_modal_price"])
        result["disclaimer"] = DISCLAIMER
        return result

    @app.get("/prices/{crop}/{mandi}/forecast")
    def forecast(crop: str, mandi: str,
                 horizon: int = Query(7, ge=1, le=90)) -> dict:
        try:
            result = forecast_records(book.records, crop, mandi, horizon)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        if result is None:
            raise HTTPException(404, f"not enough data for {crop} in {mandi}")
        return result

    @app.get("/prices/{crop}/{mandi}/backtest")
    def backtest_endpoint(crop: str, mandi: str,
                          holdout: int = Query(7, ge=1, le=30)) -> dict:
        from .analytics import _series
        try:
            rows = _series(book.records, crop, mandi)
            if len(rows) <= holdout + 2:
                raise HTTPException(404, "not enough data to backtest")
            return backtest([float(r.modal_price) for r in rows], holdout)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/best-mandi")
    def best_mandi(payload: BestMandiIn) -> dict:
        try:
            ranked = rank_mandis(
                book.records, payload.crop, payload.distances_km,
                quantity=payload.quantity,
                quantity_unit=payload.quantity_unit,
                rate_per_maund_km=payload.rate_per_maund_km,
                loading_per_maund=payload.loading_per_maund)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        if not ranked:
            raise HTTPException(404, "no mandi prices for given distances")
        return {"ranking": ranked, "disclaimer": DISCLAIMER}

    @app.post("/alerts/evaluate")
    def evaluate(payload: AlertIn) -> dict:
        try:
            alert = PriceAlert(
                crop=payload.crop, mandi=payload.mandi,
                direction=payload.direction, threshold=payload.threshold,
                percent_move=payload.percent_move, days=payload.days)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return evaluate_alert(alert, book.records)

    @app.get("/prices/{crop}/{mandi}/message")
    def message(crop: str, mandi: str, language: str = "en") -> dict:
        try:
            text = summary_message(book.records, crop, mandi, language)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"message": text}

    @app.get("/prices.csv", response_class=PlainTextResponse)
    def prices_csv() -> str:
        return export_prices_csv(book.records)

    return app


app = create_app()
