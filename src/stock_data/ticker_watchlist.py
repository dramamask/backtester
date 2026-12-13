import argparse
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3

DB_PATH = Path("data/app_state.sqlite")
DEFAULT_EARLIEST_DATE = "2006-01-01"


def init_db():
  DB_PATH.parent.mkdir(parents=True, exist_ok=True)
  with sqlite3.connect(DB_PATH) as conn:
    conn.execute("""
            CREATE TABLE IF NOT EXISTS tickers (
                symbol TEXT PRIMARY KEY,
                active INTEGER DEFAULT 1,
                earliest_date TEXT DEFAULT '2006-01-01',
                last_synced_date TEXT,
                last_updated_at TEXT
            )
        """)


def add_tickers(symbols: list[str]):
  """Easily add one or more new tickers (case-insensitive)."""
  with sqlite3.connect(DB_PATH) as conn:
    conn.executemany(
        "INSERT OR IGNORE INTO tickers (symbol, earliest_date) VALUES (?, ?)",
        [(s.strip().upper(), DEFAULT_EARLIEST_DATE) for s in symbols],
    )


def get_sync_plan() -> list[tuple[str, str]]:
  """Return (symbol, next_start_date) for all active tickers."""
  with sqlite3.connect(DB_PATH) as conn:
    rows = conn.execute(
        """
        SELECT symbol, earliest_date, last_synced_date
        FROM tickers
        WHERE active = 1
        """
    ).fetchall()

  plan = []
  for symbol, earliest_date, last_date in rows:
    if last_date is None:
      plan.append((symbol, earliest_date or DEFAULT_EARLIEST_DATE))
    else:
      next_day = (
          datetime.strptime(last_date, "%Y-%m-%d") + timedelta(days=1)
      ).strftime("%Y-%m-%d")
      plan.append((symbol, next_day))
  return plan


def get_earliest_date(symbol: str) -> str:
  """Return the first date to use when refreshing a ticker's full history."""
  with sqlite3.connect(DB_PATH) as conn:
    row = conn.execute(
        "SELECT earliest_date FROM tickers WHERE symbol = ?",
        (symbol.upper(),),
    ).fetchone()
  if row is None:
    raise ValueError(f"Ticker {symbol.upper()} is not in the watchlist")
  return row[0] or DEFAULT_EARLIEST_DATE


def mark_synced(symbol: str, earliest_date: str, latest_date: str):
  """Update metadata after saving the Parquet file."""
  now = datetime.now().isoformat(timespec="seconds")
  with sqlite3.connect(DB_PATH) as conn:
    conn.execute(
        """
            UPDATE tickers
            SET earliest_date = COALESCE(earliest_date, ?),
                last_synced_date = ?,
                last_updated_at = ?
            WHERE symbol = ?
            """,
        (earliest_date, latest_date, now, symbol.upper()),
    )


def main(argv: list[str] | None = None) -> None:
  parser = argparse.ArgumentParser(description="Add ticker symbols to the watchlist.")
  parser.add_argument("symbols", nargs="+", help="Ticker symbols to add")
  args = parser.parse_args(argv)
  symbols = [symbol.strip().upper() for symbol in args.symbols]
  if any(not symbol for symbol in symbols):
    parser.error("ticker symbols cannot be empty")

  init_db()
  add_tickers(symbols)
  print(f"Saved ticker(s): {', '.join(symbols)}")


if __name__ == "__main__":
  main()
