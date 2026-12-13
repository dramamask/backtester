from datetime import date
from io import BytesIO
import json
import sqlite3
from pathlib import Path
from unittest.mock import Mock
from urllib.parse import parse_qs, urlparse

import pytest

from stock_data import backfill, ticker_watchlist
from stock_data.repository import ParquetPriceRepository, PriceRepository
from stock_data.tiingo import TiingoDriver


def price_record(day: str, close: float) -> dict[str, object]:
    return {
        "date": f"{day}T00:00:00.000Z",
        "close": close,
        "high": close + 2,
        "low": close - 2,
        "open": close - 1,
        "volume": 1000,
        "adjClose": close,
        "adjHigh": close + 2,
        "adjLow": close - 2,
        "adjOpen": close - 1,
        "adjVolume": 1000,
        "divCash": 0.0,
        "splitFactor": 1.0,
    }


def test_fetch_daily_prices_sends_authorization_and_dates(monkeypatch) -> None:
    monkeypatch.setenv("TIINGO_TOKEN", "test-token")
    payload = [price_record("2026-12-09", 653.69)]
    captured = {}

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr("stock_data.tiingo.urlopen", fake_urlopen)

    records = TiingoDriver("test-token").fetch_daily_prices(
        "QQQ", "2026-12-09", "2026-12-10"
    )

    request = captured["request"]
    parsed_url = urlparse(request.full_url)
    assert parsed_url.path == "/tiingo/daily/qqq/prices/"
    assert parse_qs(parsed_url.query) == {
        "startDate": ["2026-12-09"],
        "endDate": ["2026-12-10"],
    }
    assert request.headers["Authorization"] == "Token test-token"
    assert captured["timeout"] == 30
    assert records == payload


def test_backfill_uses_watchlist_dates_and_updates_parquet(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    db_path = tmp_path / "app_state.sqlite"
    data_dir = tmp_path / "prices"
    monkeypatch.setattr(ticker_watchlist, "DB_PATH", db_path)
    ticker_watchlist.init_db()
    ticker_watchlist.add_tickers(["QQQ", "AAPL", "SPY"])
    with sqlite3.connect(db_path) as connection:
        connection.execute("UPDATE tickers SET active = 0 WHERE symbol = 'SPY'")

    requested = []

    def fake_fetch(ticker: str, start_date: str, end_date: str):
        requested.append((ticker, start_date, end_date))
        if ticker == "QQQ":
            return []
        return [
            price_record("2026-12-09", 653.69),
            price_record("2026-12-10", 632.6),
        ]

    driver = Mock()
    driver.fetch_daily_prices.side_effect = fake_fetch
    repository = ParquetPriceRepository(data_dir)
    backfill.backfill_active_tickers(
        date(2026, 12, 10), data_dir, driver=driver, repository=repository
    )

    assert set(requested) == {
        ("QQQ", "2006-01-01", "2026-12-10"),
        ("AAPL", "2006-01-01", "2026-12-10"),
    }
    assert repository.load_prices("AAPL")["date"].to_list() == [
        date(2026, 12, 9),
        date(2026, 12, 10),
    ]
    assert set(ticker_watchlist.get_sync_plan()) == {
        ("QQQ", "2006-01-01"),
        ("AAPL", "2026-12-11"),
    }
    output = capsys.readouterr().out
    assert "[1/2] Checking " in output
    assert "[2/2] Checking " in output
    assert "No new prices returned for QQQ; this ticker remains due for sync." in output
    assert "Backfill complete: 1 updated, 1 with no new prices, 0 skipped (2 active tickers)." in output


def test_backfill_uses_injected_repository(tmp_path: Path, monkeypatch) -> None:
    db_path = tmp_path / "app_state.sqlite"
    data_dir = tmp_path / "prices"
    monkeypatch.setattr(ticker_watchlist, "DB_PATH", db_path)
    ticker_watchlist.init_db()
    ticker_watchlist.add_tickers(["QQQ"])

    records = [price_record("2026-12-10", 632.6)]
    driver = Mock()
    driver.fetch_daily_prices.return_value = records
    repository = Mock(spec=PriceRepository)

    backfill.backfill_active_tickers(
        date(2026, 12, 10),
        data_dir,
        driver=driver,
        repository=repository,
    )

    repository.save_prices.assert_called_once_with("QQQ", records)
    driver.fetch_daily_prices.assert_called_once_with(
        "QQQ", "2006-01-01", "2026-12-10"
    )
    assert not data_dir.exists()


@pytest.mark.parametrize(
    ("action_field", "action_value"),
    [("splitFactor", 4.0), ("divCash", 0.5)],
)
def test_backfill_refreshes_full_history_after_corporate_action(
    tmp_path: Path,
    monkeypatch,
    action_field: str,
    action_value: float,
) -> None:
    db_path = tmp_path / "app_state.sqlite"
    data_dir = tmp_path / "prices"
    monkeypatch.setattr(ticker_watchlist, "DB_PATH", db_path)
    ticker_watchlist.init_db()
    ticker_watchlist.add_tickers(["QQQ"])
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            "UPDATE tickers SET last_synced_date = '2026-12-09' "
            "WHERE symbol = 'QQQ'"
        )

    repository = ParquetPriceRepository(data_dir)
    cached_record = price_record("2006-01-03", 10.0)
    repository.save_prices("QQQ", [cached_record])

    action_record = price_record("2026-12-10", 20.0)
    action_record[action_field] = action_value
    refreshed_record = price_record("2006-01-03", 10.0)
    refreshed_record["adjClose"] = 2.5
    full_history = [refreshed_record, action_record]
    requested = []

    def fake_fetch(ticker: str, start_date: str, end_date: str):
        requested.append((ticker, start_date, end_date))
        return [action_record] if start_date == "2026-12-10" else full_history

    driver = Mock()
    driver.fetch_daily_prices.side_effect = fake_fetch

    backfill.backfill_active_tickers(
        date(2026, 12, 10), data_dir, driver=driver, repository=repository
    )

    assert requested == [
        ("QQQ", "2026-12-10", "2026-12-10"),
        ("QQQ", "2006-01-01", "2026-12-10"),
    ]
    prices = repository.load_prices("QQQ")
    refreshed_close = prices.filter(
        prices["date"] == date(2006, 1, 3)
    )["adjClose"].item()
    assert refreshed_close == 2.5
    assert prices.filter(prices["date"] == date(2026, 12, 10)).height == 1


def test_empty_tiingo_response_does_not_mark_ticker_synced(
    tmp_path: Path, monkeypatch
) -> None:
    db_path = tmp_path / "app_state.sqlite"
    monkeypatch.setattr(ticker_watchlist, "DB_PATH", db_path)
    ticker_watchlist.init_db()
    ticker_watchlist.add_tickers(["QQQ"])
    driver = Mock()
    driver.fetch_daily_prices.return_value = []

    backfill.backfill_active_tickers(
        date(2026, 12, 10), tmp_path / "prices", driver=driver
    )

    assert ticker_watchlist.get_sync_plan() == [("QQQ", "2006-01-01")]
    assert not (tmp_path / "prices").exists()
