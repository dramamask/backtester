from datetime import date
from pathlib import Path

import pytest

from stock_data import load_prices, save_prices, scan_prices


def record(date: str, close: float) -> dict[str, object]:
    return {
        "date": f"{date}T00:00:00.000Z",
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


def test_saves_and_merges_ticker_histories(tmp_path: Path) -> None:
    data_dir = tmp_path / "prices"
    save_prices("qqq", [record("2026-12-09", 653.69)], data_dir)
    save_prices(
        "QQQ",
        [
            record("2026-12-09", 654.0),
            record("2026-12-10", 632.6),
        ],
        data_dir,
    )
    save_prices("SPY", [record("2026-12-10", 690.0)], data_dir)

    qqq = load_prices("QQQ", data_dir)
    assert qqq["date"].to_list() == [date(2026, 12, 9), date(2026, 12, 10)]
    assert qqq["close"].to_list() == [654.0, 632.6]
    assert qqq["ticker"].unique().to_list() == ["QQQ"]
    assert str(qqq.schema["date"]) == "Date"
    counts = scan_prices(data_dir).collect().group_by("ticker").len()
    assert dict(zip(counts["ticker"].to_list(), counts["len"].to_list())) == {
        "QQQ": 2,
        "SPY": 1,
    }


def test_rejects_ticker_path_traversal(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        save_prices("../QQQ", [record("2026-12-09", 653.69)], tmp_path)
