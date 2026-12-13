# Historical stock prices

This project stores daily OHLCV (Open, High, Low, Close, and Volume) and adjusted-price history in one Parquet file
per ticker and uses Polars for reading and querying it. Each row includes a
`ticker` column; `date` is stored as a Polars `Date`.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,dashboard]"
```

## Try the sample

```powershell
python .\examples\ingest_sample.py
```

The script writes the supplied two-day QQQ example to `data/QQQ.parquet`.
Calling `repository.save_prices` again merges records with the existing
history; an incoming record replaces any existing row for the same date.

## Use in the application

```python
from stock_data import ParquetPriceRepository

# `records` is a list of daily records in the same shape as examples/qqq.json.
repository = ParquetPriceRepository()
repository.save_prices("QQQ", records)

qqq = repository.load_prices("QQQ")
recent = qqq.filter(qqq["date"] >= qqq["date"].max())

# Lazily query all ticker files together.
all_prices = repository.scan_prices()
qqq_lazy = all_prices.filter(all_prices["ticker"] == "QQQ")
```

Use `.collect()` on a lazy query when you need a DataFrame:

```python
qqq_lazy.collect()
```

The repository interface separates application code from storage: backfill
depends on `PriceRepository`, while `ParquetPriceRepository` is the current
implementation. Pass a different data directory when constructing it. Run the
tests with:

```powershell
python -m pytest
```

## Dashboard

Run the local Streamlit dashboard from the project root:

```powershell
streamlit run src/ui/app.py
```

It reads tickers and price history through `ParquetPriceRepository`, provides
a date-range filter and optional 20/50-day moving-average overlays, and plots
candlesticks with volume. Trade markers are deferred until a trade data source
is available.

## Manage the ticker watchlist

Add a ticker to the SQLite watchlist with:

```powershell
make add-ticker TICKER=QQQ
```

The command initializes `data/app_state.sqlite` if needed and stores the
symbol in uppercase. Existing symbols are left unchanged.

## Backfill prices

Set `HISTORICAL_DATA_DRIVER=tiingo` and `TIINGO_TOKEN` in the root `.env` file
(see `.env.example`), then run:

```powershell
make backfill
```

The backfill workflow is independent of the data provider. It gets a driver
from `HISTORICAL_DATA_DRIVER`; Tiingo is the current driver and the default
when the setting is omitted. Each driver returns daily price records in the
application's canonical format.

The command downloads daily history for every active watchlist ticker. It
uses `earliest_date` for a ticker's first download and starts one calendar day
after `last_synced_date` on later runs. The request end date defaults to today;
it can be overridden for a reproducible run:

```powershell
make backfill END_DATE=2026-12-10
```

Successful responses are merged into each ticker's Parquet file, replacing
matching dates, and the watchlist's `last_synced_date` is updated to the last
date returned by the selected driver. Empty responses are left unmarked so
they can be retried on a later run.

If an incremental response contains a split (`splitFactor` other than `1`) or
a cash dividend (`divCash` greater than `0`), the workflow fetches that
ticker's full history from `earliest_date` through the request end date and
merges it into Parquet to refresh previously stored adjusted values. The
initial full-history download is not repeated when it already contains such
an event.
