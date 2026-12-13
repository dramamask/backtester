# Historical stock prices

This project stores daily OHLCV (Open, High, Low, Close, and Volume) and adjusted-price history in one Parquet file
per ticker and uses Polars for reading and querying it. Each row includes a
`ticker` column; `date` is stored as a Polars `Date`.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

## Try the sample

```powershell
python .\examples\ingest_sample.py
```

The script writes the supplied two-day QQQ example to `data/QQQ.parquet`.
Calling `save_prices` again merges records with the existing history; an
incoming record replaces any existing row for the same date.

## Use in the application

```python
from stock_data import load_prices, save_prices, scan_prices

# `records` is a list of daily records in the same shape as examples/qqq.json.
save_prices("QQQ", records)

qqq = load_prices("QQQ")
recent = qqq.filter(qqq["date"] >= qqq["date"].max())

# Lazily query all ticker files together.
all_prices = scan_prices()
qqq_lazy = all_prices.filter(all_prices["ticker"] == "QQQ")
```

Use `.collect()` on a lazy query when you need a DataFrame:

```python
qqq_lazy.collect()
```

Data files are written under `data/` by default. Pass a different directory
using the `data_dir` argument. Run the tests with:

```powershell
python -m pytest
```

## Manage the ticker watchlist

Add a ticker to the SQLite watchlist with:

```powershell
make add-ticker TICKER=QQQ
```

The command initializes `data/app_state.sqlite` if needed and stores the
symbol in uppercase. Existing symbols are left unchanged.

## Backfill prices from Tiingo

Set `TIINGO_TOKEN` in the root `.env` file (see `.env.example`), then run:

```powershell
make backfill
```

The command downloads daily history for every active watchlist ticker. It uses
`earliest_date` for a ticker's first download and starts one calendar day after
`last_synced_date` on later runs. The request end date defaults to today; it
can be overridden for a reproducible run:

```powershell
make backfill END_DATE=2026-12-10
```

Successful responses are merged into each ticker's Parquet file, replacing
matching dates, and the watchlist's `last_synced_date` is updated to the last
date returned by Tiingo. Empty responses are left unmarked so they can be
retried on a later run.
