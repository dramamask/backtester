from datetime import date
from pathlib import Path

from stock_data import ParquetPriceRepository


def test_parquet_repository_saves_loads_and_scans_prices(tmp_path: Path) -> None:
    repository = ParquetPriceRepository(tmp_path)
    record = {
        "date": "2026-12-10T00:00:00.000Z",
        "close": 632.6,
        "high": 657.43,
        "low": 631.66,
        "open": 646.71,
        "volume": 58733389,
        "adjClose": 632.6,
        "adjHigh": 657.43,
        "adjLow": 631.66,
        "adjOpen": 646.71,
        "adjVolume": 58733389,
        "divCash": 0.0,
        "splitFactor": 1.0,
    }

    repository.save_prices("QQQ", [record])

    assert repository.load_prices("QQQ")["date"].to_list() == [date(2026, 12, 10)]
    assert repository.scan_prices().collect()["ticker"].to_list() == ["QQQ"]
    assert repository.list_tickers() == ["QQQ"]
