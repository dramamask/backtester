# Historical stock prices

This project stores daily OHLCV and adjusted-price history in one Parquet file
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
