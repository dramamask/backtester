from datetime import date
from io import BytesIO
import json
import sqlite3
from pathlib import Path
from unittest.mock import Mock
from urllib.parse import parse_qs, urlparse

from stock_data import tiingo, ticker_watchlist
from stock_data.storage import load_prices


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

    monkeypatch.setattr(tiingo, "urlopen", fake_urlopen)

    records = tiingo.fetch_daily_prices("QQQ", "2026-12-09", "2026-12-10")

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
    tmp_path: Path, monkeypatch
) -> None:
    db_path = tmp_path / "app_state.sqlite"
    data_dir = tmp_path / "prices"
    monkeypatch.setattr(ticker_watchlist, "DB_PATH", db_path)
    ticker_watchlist.init_db()
    ticker_watchlist.add_tickers(["QQQ", "SPY"])
    with sqlite3.connect(db_path) as connection:
        connection.execute("UPDATE tickers SET active = 0 WHERE symbol = 'SPY'")

    requested = []

    def fake_fetch(ticker: str, start_date: str, end_date: str):
        requested.append((ticker, start_date, end_date))
        return [
            price_record("2026-12-09", 653.69),
            price_record("2026-12-10", 632.6),
        ]

    monkeypatch.setattr(tiingo, "fetch_daily_prices", fake_fetch)

    tiingo.backfill_active_tickers(date(2026, 12, 10), data_dir)

    assert requested == [("QQQ", "2006-01-01", "2026-12-10")]
    assert load_prices("QQQ", data_dir)["date"].to_list() == [
        date(2026, 12, 9),
        date(2026, 12, 10),
    ]
    assert ticker_watchlist.get_sync_plan() == [("QQQ", "2026-12-11")]


def test_empty_tiingo_response_does_not_mark_ticker_synced(
    tmp_path: Path, monkeypatch
) -> None:
    db_path = tmp_path / "app_state.sqlite"
    monkeypatch.setattr(ticker_watchlist, "DB_PATH", db_path)
    ticker_watchlist.init_db()
    ticker_watchlist.add_tickers(["QQQ"])
    monkeypatch.setattr(tiingo, "fetch_daily_prices", Mock(return_value=[]))

    tiingo.backfill_active_tickers(date(2026, 12, 10), tmp_path / "prices")

    assert ticker_watchlist.get_sync_plan() == [("QQQ", "2006-01-01")]
    assert not (tmp_path / "prices").exists()
