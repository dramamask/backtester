"""Source-agnostic orchestration for watchlist price backfills."""

import argparse
from datetime import date
from pathlib import Path
from typing import Any

from stock_data.driver import HistoricalDataDriver
from stock_data.driver_factory import create_historical_data_driver
from stock_data.repository import ParquetPriceRepository, PriceRepository
from stock_data.ticker_watchlist import (
    get_earliest_date,
    get_sync_plan,
    init_db,
    mark_synced,
)


def _contains_corporate_action(records: list[dict[str, Any]]) -> bool:
    return any(
        float(record["splitFactor"]) != 1.0 or float(record["divCash"]) > 0
        for record in records
    )


def backfill_active_tickers(
    end_date: date | None = None,
    data_dir: str | Path = "data",
    driver: HistoricalDataDriver | None = None,
    repository: PriceRepository | None = None,
) -> None:
    """Fetch and persist prices for active tickers using the supplied driver."""
    through = end_date or date.today()
    init_db()
    sync_plan = get_sync_plan()
    if not sync_plan:
        print("No active tickers to backfill.")
        return

    data_driver = (
        driver if driver is not None else create_historical_data_driver()
    )
    price_repository = (
        repository
        if repository is not None
        else ParquetPriceRepository(data_dir)
    )
    updated = 0
    no_prices = 0
    skipped = 0
    total = len(sync_plan)
    for index, (ticker, start_date) in enumerate(sync_plan, start=1):
        print(
            f"[{index}/{total}] Checking {ticker} from {start_date} through {through}."
        )
        if date.fromisoformat(start_date) > through:
            print(f"Skipping {ticker}: start date {start_date} is after {through}.")
            skipped += 1
            continue

        records = data_driver.fetch_daily_prices(
            ticker, start_date, through.isoformat()
        )
        if not records:
            print(
                f"No new prices returned for {ticker}; "
                "this ticker remains due for sync."
            )
            no_prices += 1
            continue

        if _contains_corporate_action(records):
            earliest_date = get_earliest_date(ticker)
            if start_date != earliest_date:
                print(
                    f"Corporate action found for {ticker}; "
                    f"refreshing full history from {earliest_date}."
                )
                full_history = data_driver.fetch_daily_prices(
                    ticker, earliest_date, through.isoformat()
                )
                if not full_history:
                    raise RuntimeError(
                        f"Full-history refresh returned no prices for {ticker}; "
                        "the ticker remains due for sync."
                    )
                records = full_history

        returned_dates = [
            date.fromisoformat(str(record["date"])[:10]) for record in records
        ]
        price_repository.save_prices(ticker, records)
        first_date = min(returned_dates).isoformat()
        last_date = max(returned_dates).isoformat()
        mark_synced(ticker, first_date, last_date)
        print(f"Updated {ticker} through {last_date}.")
        updated += 1

    print(
        f"Backfill complete: {updated} updated, {no_prices} with no new prices, "
        f"{skipped} skipped ({total} active tickers)."
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Backfill active ticker histories from the configured data source."
    )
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
