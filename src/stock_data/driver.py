"""Interface implemented by historical end-of-day data providers."""

from typing import Any, Protocol


class HistoricalDataDriver(Protocol):
    """Fetch records in the application's canonical daily-price shape."""

    def fetch_daily_prices(
        self,
        ticker: str,
        start_date: str,
        end_date: str,
    ) -> list[dict[str, Any]]:
        """Return daily records for the inclusive date range."""
        ...
