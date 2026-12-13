import sqlite3
from pathlib import Path

import pytest

from stock_data import ticker_watchlist


def test_cli_initializes_database_and_adds_ticker(tmp_path: Path, monkeypatch) -> None:
    db_path = tmp_path / "data" / "watchlist.sqlite"
    monkeypatch.setattr(ticker_watchlist, "DB_PATH", db_path)

    ticker_watchlist.main(["qqq"])
    ticker_watchlist.main(["QQQ"])

    with sqlite3.connect(db_path) as connection:
        rows = connection.execute(
            "SELECT symbol, earliest_date FROM tickers"
        ).fetchall()
        column_defaults = {
            row[1]: row[4] for row in connection.execute("PRAGMA table_info(tickers)")
        }
    assert rows == [("QQQ", "2006-01-01")]
    assert column_defaults["earliest_date"] == "'2006-01-01'"


def test_add_ticker_sets_default_in_existing_database(
    tmp_path: Path, monkeypatch
) -> None:
    db_path = tmp_path / "existing.sqlite"
    monkeypatch.setattr(ticker_watchlist, "DB_PATH", db_path)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """
            CREATE TABLE tickers (
                symbol TEXT PRIMARY KEY,
                active INTEGER DEFAULT 1,
                earliest_date TEXT,
                last_synced_date TEXT,
                last_updated_at TEXT
            )
            """
        )

    ticker_watchlist.init_db()
    ticker_watchlist.add_tickers(["SPY"])

    with sqlite3.connect(db_path) as connection:
        row = connection.execute(
            "SELECT symbol, earliest_date FROM tickers"
        ).fetchone()
    assert row == ("SPY", "2006-01-01")


def test_cli_rejects_empty_symbol_without_creating_database(
    tmp_path: Path, monkeypatch
) -> None:
    db_path = tmp_path / "watchlist.sqlite"
    monkeypatch.setattr(ticker_watchlist, "DB_PATH", db_path)

    with pytest.raises(SystemExit):
        ticker_watchlist.main([""])

    assert not db_path.exists()
