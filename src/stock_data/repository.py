"""Price repository contract and its Parquet-backed implementation."""

from pathlib import Path
from typing import Any, Protocol

import polars as pl

from stock_data.storage import (
    load_prices as load_parquet_prices,
    save_prices as save_parquet_prices,
    scan_prices as scan_parquet_prices,
)


class PriceRepository(Protocol):
    """Application-facing interface for storing and querying price history."""

    def list_tickers(self) -> list[str]:
        """Return the symbols with stored histories."""
        ...

    def save_prices(
        self,
        ticker: str,
        records: list[dict[str, Any]],
    ) -> None:
        """Merge records into the stored history for a ticker."""
        ...

    def load_prices(self, ticker: str) -> pl.DataFrame:
        """Load a ticker's complete history."""
        ...

    def scan_prices(self) -> pl.LazyFrame:
        """Lazily scan stored history across tickers."""
        ...


class ParquetPriceRepository:
    """Price repository backed by ticker-specific Parquet files."""

    def __init__(self, data_dir: str | Path = "data") -> None:
        self._data_dir = Path(data_dir)

    def list_tickers(self) -> list[str]:
        return sorted(
            path.stem
            for path in self._data_dir.glob("*.parquet")
            if path.is_file()
        )

    def save_prices(
        self,
        ticker: str,
        records: list[dict[str, Any]],
    ) -> None:
        save_parquet_prices(ticker, records, self._data_dir)

    def load_prices(self, ticker: str) -> pl.DataFrame:
        return load_parquet_prices(ticker, self._data_dir)

    def scan_prices(self) -> pl.LazyFrame:
        return scan_parquet_prices(self._data_dir)
