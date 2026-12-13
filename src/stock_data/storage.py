"""Read and write daily stock prices as ticker-specific Parquet files."""

import re
from pathlib import Path
from typing import Any

import polars as pl

PRICE_COLUMNS = (
    "date",
    "close",
    "high",
    "low",
    "open",
    "volume",
    "adjClose",
    "adjHigh",
    "adjLow",
    "adjOpen",
    "adjVolume",
    "divCash",
    "splitFactor",
)

PRICE_TYPES = {
    "close": pl.Float64,
    "high": pl.Float64,
    "low": pl.Float64,
    "open": pl.Float64,
    "volume": pl.Int64,
    "adjClose": pl.Float64,
    "adjHigh": pl.Float64,
    "adjLow": pl.Float64,
    "adjOpen": pl.Float64,
    "adjVolume": pl.Int64,
    "divCash": pl.Float64,
    "splitFactor": pl.Float64,
}


def _normalize_ticker(ticker: str) -> str:
    normalized = ticker.strip().upper()
    if not re.fullmatch(r"[A-Z0-9.^_-]+", normalized):
        raise ValueError(f"Invalid ticker: {ticker!r}")
    return normalized


def _parquet_path(ticker: str, data_dir: Path) -> Path:
    return data_dir / f"{_normalize_ticker(ticker)}.parquet"


def _frame_from_records(ticker: str, records: list[dict[str, Any]]) -> pl.DataFrame:
    if not records:
        raise ValueError("At least one price record is required")

    frame = pl.DataFrame(records)
    missing = set(PRICE_COLUMNS).difference(frame.columns)
    if missing:
        raise ValueError(f"Price records are missing columns: {', '.join(sorted(missing))}")

    symbol = _normalize_ticker(ticker)
    casts = [pl.col(name).cast(dtype, strict=True) for name, dtype in PRICE_TYPES.items()]
    return (
        frame.with_columns(
            pl.col("date").str.to_datetime(time_zone="UTC").dt.date(),
            *casts,
        )
        .with_columns(pl.lit(symbol).alias("ticker"))
        .select("ticker", *PRICE_COLUMNS)
    )


def save_prices(
    ticker: str,
    records: list[dict[str, Any]],
    data_dir: str | Path = "data",
) -> Path:
    """Merge daily records into a ticker's Parquet file, replacing matching dates."""
    directory = Path(data_dir)
    path = _parquet_path(ticker, directory)
    incoming = _frame_from_records(ticker, records)

    directory.mkdir(parents=True, exist_ok=True)
    if path.exists():
        existing = pl.read_parquet(path)
        incoming = pl.concat([existing, incoming], how="vertical")

    incoming.unique(subset=["date"], keep="last").sort("date").write_parquet(path)
    return path


def load_prices(ticker: str, data_dir: str | Path = "data") -> pl.DataFrame:
    """Load one ticker's complete price history into a Polars DataFrame."""
    path = _parquet_path(ticker, Path(data_dir))
    if not path.is_file():
        raise FileNotFoundError(f"No Parquet history found for {_normalize_ticker(ticker)} at {path}")
    return pl.read_parquet(path)


def scan_prices(data_dir: str | Path = "data") -> pl.LazyFrame:
    """Lazily scan every ticker Parquet file in a data directory."""
    files = sorted(Path(data_dir).glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"No Parquet price files found in {data_dir}")
    return pl.scan_parquet(files)
