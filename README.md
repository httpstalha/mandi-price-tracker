# Mandi Price Tracker

[![CI](https://github.com/httpstalha/mandi-price-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/httpstalha/mandi-price-tracker/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Pakistani farmers and traders often sell a crop at the nearest mandi
(wholesale market) without knowing the rate in nearby cities — and even
when a farther mandi quotes a higher price, transport cost can quietly
eat the whole difference. There is usually no trend view, no alert when
a rate moves, and no simple answer to *"where should I sell?"*

**Mandi Price Tracker** answers that offline: crop price records per
40 kg maund, unit conversion, trend and volatility analytics,
from-scratch forecasting with a backtest score, a best-mandi-to-sell
recommender that subtracts transport and loading cost before ranking,
price alerts, WhatsApp-ready summaries in English and Roman Urdu, and
CSV import/export — through a FastAPI service, a Streamlit dashboard
and a CLI.

> **Not live prices:** the bundled dataset is synthetic sample data,
> generated deterministically for learning and testing. It is **not**
> live mandi pricing. Always confirm the current rate with your local
> mandi before selling. Forecasts are estimates from past data, never a
> guarantee of a future rate.

## Features

- **Price records** — wheat, rice, cotton, maize, potato, onion,
  tomato, sugarcane, mustard and chickpea (Roman Urdu names like
  *gandum*, *kapas* and *aloo* are accepted too), per mandi/city, with
  min / max / modal price in PKR per 40 kg maund and optional arrivals.
  Validation enforces `min <= modal <= max`, positive prices, no
  future-dated records relative to a given reference date, and
  duplicate detection per crop + mandi + date.
- **Unit conversion** — per kg, per 40 kg maund, per 100 kg quintal and
  per ton, with `Decimal` arithmetic and documented rounding
  (ROUND_HALF_UP to 2 places). Quantities convert back to maunds.
- **Analytics** — latest price per crop/mandi, change versus the
  previous record and versus a week ago (%), 7- and 30-record moving
  averages, volatility (standard deviation of percent changes),
  highest/lowest/average in range, and a rising / falling / stable
  trend call.
- **Forecasting from scratch** — least-squares linear regression
  blended with exponential smoothing, a next-N forecast with a simple
  confidence band that widens with horizon, and a MAPE backtest on a
  held-out tail so the model's past accuracy is visible, not hidden.
- **Best mandi to sell** — net price = modal price − (distance km ×
  transport rate per maund-km + loading per maund), ranked across
  mandis with total earnings for your quantity, the gap to the best
  option, and a break-even distance for each mandi. Mandis without a
  distance you supply are skipped — distances are never invented.
- **Price alerts** — threshold alerts (above/below a PKR/maund level)
  and percent-move alerts over a chosen window, evaluated against the
  latest records with plain-language reasons.
- **WhatsApp-ready summaries** — one short message per crop/mandi in
  English or Roman Urdu, with per-kg equivalent and trend, ready to
  paste into a farmer or trader group.
- **CSV import/export** — round-trip safe, with row-level errors
  collected and reported together instead of crashing on the first
  bad row; duplicates are flagged and de-duplicated.
- **Three interfaces** — FastAPI, Streamlit and CLI, plus a synthetic
  sample dataset (`data/sample_prices.csv`, 4,320 records across
  8 crops and 6 mandis) and a deterministic offline evaluation.

## How the net-price ranking works

1. Take the latest modal price for the crop in each mandi.
2. Transport per maund = distance (km) × rate (PKR per maund-km)
   + loading (PKR per maund).
3. Net price per maund = modal price − transport per maund.
4. Rank by net price, and multiply by your quantity (converted to
   maunds) for estimated total earnings.

Example: wheat at PKR 4,300/maund in a mandi 200 km away, at
PKR 2.50 per maund-km plus PKR 30 loading, nets
4,300 − (200 × 2.50 + 30) = **PKR 3,770/maund** — less than
PKR 4,000/maund in a mandi 20 km away, which nets PKR 3,920/maund.
The higher headline rate is not always the better sale.

## Quick start

```bash
pip install -r requirements.txt
pip install -e .

# Latest synthetic sample price for every crop and mandi
mandi-price-tracker demo

# Where should 100 maunds of wheat be sold?
mandi-price-tracker best-mandi --crop wheat --quantity 100

# Trend, forecast with backtest score, and a Roman Urdu summary
mandi-price-tracker trend --crop wheat --mandi Bahawalpur
mandi-price-tracker forecast --crop wheat --mandi Bahawalpur --days 7
mandi-price-tracker summary --crop wheat --mandi Bahawalpur --language roman_urdu

# Alert when wheat crosses a level, and unit conversion
mandi-price-tracker alerts --crop wheat --mandi Bahawalpur --threshold 4200
mandi-price-tracker convert --price 4000
```

Example output:

```text
1. Bahawalpur   modal PKR 4,045.75  transport PKR 75.00  net PKR 3,970.75/maund  total PKR 397,075.00
2. Multan       modal PKR 4,135.21  transport PKR 267.50  net PKR 3,867.71/maund  total PKR 386,771.00
3. Sahiwal      modal PKR 4,088.72  transport PKR 442.50  net PKR 3,646.22/maund  total PKR 364,622.00
```

```text
Mandi rate update: Wheat (Gandum)
Mandi: Bahawalpur (2026-03-31)
Modal rate: PKR 4,045.75 per 40kg maund (PKR 101.14 per kg)
Kal se tabdeeli: -0.07% | Haftay se: +0.35%
Trend: rate stable hai.
Note: ye sample data hai, asal live rate mandi se confirm kar lein.
```

## API

```bash
uvicorn mandiprices.api:app --reload
```

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Status, record count, disclaimer |
| GET | `/crops` | Supported crops and mandis |
| GET | `/prices/latest?crop=wheat` | Latest price per crop/mandi |
| POST | `/prices` | Add a price record (409 on duplicate) |
| GET | `/prices/{crop}/{mandi}/summary` | Trend analytics + unit prices |
| GET | `/prices/{crop}/{mandi}/forecast?horizon=7` | Forecast with band |
| GET | `/prices/{crop}/{mandi}/backtest` | Held-out MAPE score |
| POST | `/best-mandi` | Rank mandis by net price after transport |
| POST | `/alerts/evaluate` | Evaluate a threshold / percent-move alert |
| GET | `/prices/{crop}/{mandi}/message?language=roman_urdu` | WhatsApp-ready summary |
| GET | `/prices.csv` | Export all records as CSV |

## Dashboard

```bash
streamlit run app.py
```

Tabs for latest prices, trend & forecast (with chart and summary
message), and the best-mandi ranking with editable quantity, transport
rate and loading cost.

## CSV format

```csv
crop,mandi,date,min_price,max_price,modal_price,arrivals_maunds
wheat,Bahawalpur,2026-03-31,3995.75,4095.75,4045.75,2500
```

Prices are PKR per 40 kg maund. `arrivals_maunds` may be left empty.
Import collects every row error with its line number; export is
round-trip safe.

```bash
mandi-price-tracker export --output prices.csv
mandi-price-tracker import prices.csv
```

## Project layout

```text
src/mandiprices/
  models.py       price records, validation, duplicate detection
  units.py        kg / maund / quintal / ton conversion
  analytics.py    latest, changes, moving averages, volatility, trend
  forecast.py     linear regression + exponential smoothing, MAPE backtest
  recommender.py  best-mandi ranking after transport cost
  alerts.py       threshold and percent-move alerts
  messages.py     English / Roman Urdu WhatsApp-ready summaries
  dataio.py       CSV import/export with row-level errors
  sample.py       deterministic synthetic dataset generator
  schemas.py      API request schemas
  api.py          FastAPI application
  cli.py          command-line interface
app.py            Streamlit dashboard
data/             synthetic sample prices (not live rates)
eval/             deterministic offline evaluation
scripts/          sample-data validation
tests/            pytest suite
```

## Development

```bash
pip install -r requirements.txt
python -m pytest -q
python eval/run_eval.py
python scripts/check_data.py
```

Docker:

```bash
docker compose up --build
# API on http://localhost:8000, dashboard on http://localhost:8501
```

## Limitations

- Sample prices, mandi offsets and example distances are synthetic /
  illustrative. Real decisions need current local rates, your actual
  distance, vehicle rate and loading cost.
- The forecast is a simple trend model for short horizons; weather,
  arrivals, government support prices and market shocks are not
  modelled. Check the backtest MAPE before trusting a forecast.
- Storage is in-memory / CSV based; there is no database or user
  account system.

## License

MIT — see [LICENSE](LICENSE).
