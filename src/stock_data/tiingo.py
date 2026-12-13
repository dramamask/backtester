"""Tiingo implementation of the historical data driver."""

from datetime import date
import json
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from stock_data.driver import HistoricalDataDriver

TIINGO_API_URL = "https://api.tiingo.com/tiingo/daily"


class TiingoDriver(HistoricalDataDriver):
    """Fetch canonical daily-price records from Tiingo."""

    def __init__(self, token: str) -> None:
        if not token.strip():
            raise ValueError("Tiingo API token cannot be empty")
        self._token = token.strip()

    def fetch_daily_prices(
        self,
        ticker: str,
        start_date: str,
        end_date: str,
    ) -> list[dict[str, Any]]:
        date.fromisoformat(start_date)
        date.fromisoformat(end_date)
        if start_date > end_date:
            raise ValueError("start_date must be on or before end_date")

        query = urlencode({"startDate": start_date, "endDate": end_date})
        url = f"{TIINGO_API_URL}/{quote(ticker.lower(), safe='')}/prices/?{query}"
        request = Request(
            url,
            headers={
                "Authorization": f"Token {self._token}",
                "Accept": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=30) as response:
                payload = json.load(response)
        except HTTPError as error:
            raise RuntimeError(
                f"Tiingo request failed for {ticker}: HTTP {error.code} {error.reason}"
            ) from error

        if not isinstance(payload, list) or any(
            not isinstance(record, dict) for record in payload
        ):
            raise ValueError(
                f"Unexpected Tiingo response for {ticker}: "
                "expected a list of price records"
            )
        return payload
