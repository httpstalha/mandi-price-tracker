"""Streamlit dashboard: latest prices, trends, forecast, best mandi."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import streamlit as st  # noqa: E402

from mandiprices.analytics import latest_prices, summarize_crop  # noqa: E402
from mandiprices.forecast import forecast_records  # noqa: E402
from mandiprices.messages import summary_message  # noqa: E402
from mandiprices.models import CROP_LABELS, DISCLAIMER  # noqa: E402
from mandiprices.recommender import rank_mandis  # noqa: E402
from mandiprices.sample import SAMPLE_DISTANCES, sample_prices  # noqa: E402
from mandiprices.units import price_table  # noqa: E402

st.set_page_config(page_title="Mandi Price Tracker", layout="wide")
st.title("Mandi Price Tracker")
st.caption("Offline crop price analytics for Pakistani mandis — trends, "
           "forecasts and the best mandi to sell in after transport cost. "
           + DISCLAIMER)

records = sample_prices()
crops = sorted({r.crop for r in records})
mandis = sorted({r.mandi for r in records})

tab_latest, tab_trend, tab_best = st.tabs(
    ["Latest prices", "Trend & forecast", "Best mandi to sell"])

with tab_latest:
    crop = st.selectbox("Crop", crops,
                        format_func=lambda c: CROP_LABELS[c], key="latest_crop")
    st.dataframe([{
        "mandi": r.mandi, "date": r.day.isoformat(),
        "min": str(r.min_price), "modal": str(r.modal_price),
        "max": str(r.max_price),
        "arrivals (maunds)": str(r.arrivals_maunds),
    } for r in latest_prices(records, crop=crop)],
        use_container_width=True)
    st.caption("Prices are PKR per 40kg maund, synthetic sample data.")

with tab_trend:
    col1, col2 = st.columns(2)
    crop = col1.selectbox("Crop", crops,
                          format_func=lambda c: CROP_LABELS[c],
                          key="trend_crop")
    mandi = col2.selectbox("Mandi", mandis, key="trend_mandi")
    summary = summarize_crop(records, crop, mandi)
    if summary:
        st.metric("Latest modal price (PKR/maund)",
                  summary["latest_modal_price"],
                  f"{summary['week_change']['change_percent']:+.2f}% in a week"
                  if summary["week_change"] else None)
        st.write("Unit prices:", price_table(summary["latest_modal_price"]))
        st.write(f"Trend (7d): **{summary['trend_7d']}** · "
                 f"Volatility: {summary['volatility_percent']}% · "
                 f"Moving averages: {summary['moving_averages']}")
        history = [r for r in records
                   if r.crop == crop and r.mandi == mandi]
        st.line_chart({r.day.isoformat(): float(r.modal_price)
                       for r in sorted(history, key=lambda r: r.day)})
        forecast = forecast_records(records, crop, mandi, 7)
        if forecast:
            st.subheader("Next 7 days forecast (estimate only)")
            st.dataframe(forecast["points"], use_container_width=True)
        language = st.radio("Summary language", ["en", "roman_urdu"],
                            horizontal=True)
        st.code(summary_message(records, crop, mandi, language))

with tab_best:
    crop = st.selectbox("Crop", crops,
                        format_func=lambda c: CROP_LABELS[c], key="best_crop")
    quantity = st.number_input("Quantity (maunds)", min_value=1.0,
                               value=100.0)
    rate = st.number_input("Transport rate (PKR per maund-km)",
                           min_value=0.0, value=2.50)
    loading = st.number_input("Loading (PKR per maund)", min_value=0.0,
                              value=30.0)
    st.caption("Distances are illustrative kilometres from a sample "
               "village near Bahawalpur.")
    ranked = rank_mandis(records, crop, SAMPLE_DISTANCES,
                         quantity=quantity, rate_per_maund_km=str(rate),
                         loading_per_maund=str(loading))
    st.dataframe(ranked, use_container_width=True)
    if ranked:
        st.success(f"Best net price: {ranked[0]['mandi']} at PKR "
                   f"{ranked[0]['net_price_per_maund']} per maund after "
                   f"transport.")
