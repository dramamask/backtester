"""Download Tiingo daily prices and backfill watchlist Parquet files."""

import argparse
from datetime import date
import json
import os
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from dotenv import load_dotenv

from stock_data.storage import save_prices
from stock_data.ticker_watchlist import (
    get_sync_plan,
    init_db,
    mark_synced,
)

TIINGO_API_URL = "https://api.tiingo.com/tiingo/daily"
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def fetch_daily_prices(
    ticker: str,
    start_date: str,
    end_date: str,
) -> list[dict[str, Any]]:
    """Fetch daily price records from Tiingo for an inclusive date range."""
    date.fromisoformat(start_date)
    date.fromisoformat(end_date)
    if start_date > end_date:
        raise ValueError("start_date must be on or before end_date")

    load_dotenv(PROJECT_ROOT / ".env")
    token = os.environ.get("TIINGO_TOKEN")
    if not token:
        raise RuntimeError("TIINGO_TOKEN is missing from the environment or project .env file")

    query = urlencode({"startDate": start_date, "endDate": end_date})
    url = f"{TIINGO_API_URL}/{quote(ticker.lower(), safe='')}/prices/?{query}"
    request = Request(
        url,
        headers={
            "Authorization": f"Token {token}",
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
        raise ValueError(f"Unexpected Tiingo response for {ticker}: expected a list of price records")
    return payload


def backfill_active_tickers(
    end_date: date | None = None,
    data_dir: str | Path = "data",
) -> None:
    """Fetch and persist price history for all active watchlist tickers."""
    through = end_date or date.today()
    init_db()
    sync_plan = get_sync_plan()
    if not sync_plan:
        print("No active tickers to backfill.")
        return

    for ticker, start_date in sync_plan:
        if date.fromisoformat(start_date) > through:
            print(f"Skipping {ticker}: start date {start_date} is after {through}.")
            continue

        records = fetch_daily_prices(ticker, start_date, through.isoformat())
        if not records:
            print(f"No new prices returned for {ticker}.")
            continue

        returned_dates = [
            date.fromisoformat(str(record["date"])[:10]) for record in records
        ]
        save_prices(ticker, records, data_dir)
        first_date = min(returned_dates).isoformat()
        last_date = max(returned_dates).isoformat()
        mark_synced(ticker, first_date, last_date)
        print(f"Updated {ticker} through {last_date}.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Backfill active ticker histories from Tiingo.")
    parser.add_argument(
        "--end-date",
        type=date.fromisoformat,
        default=date.today(),
        help="Inclusive request end date (defaults to today)",
    )
    args = parser.parse_args(argv)
    backfill_active_tickers(args.end_date)


if __name__ == "__main__":
    main()
