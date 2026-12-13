from unittest.mock import Mock

import pytest

from stock_data.driver_factory import create_historical_data_driver
from stock_data.tiingo import TiingoDriver


def test_factory_uses_driver_configured_in_environment(monkeypatch) -> None:
    monkeypatch.setattr("stock_data.driver_factory.load_dotenv", Mock())
    monkeypatch.setenv("HISTORICAL_DATA_DRIVER", "tiingo")
    monkeypatch.setenv("TIINGO_TOKEN", "test-token")

    driver = create_historical_data_driver()

    assert isinstance(driver, TiingoDriver)


def test_factory_rejects_unknown_driver(monkeypatch) -> None:
    monkeypatch.setattr("stock_data.driver_factory.load_dotenv", Mock())
    monkeypatch.setenv("HISTORICAL_DATA_DRIVER", "unknown")

    with pytest.raises(ValueError, match="Unsupported historical data driver"):
        create_historical_data_driver()


def test_tiingo_factory_requires_token(monkeypatch) -> None:
    monkeypatch.setattr("stock_data.driver_factory.load_dotenv", Mock())
    monkeypatch.setenv("HISTORICAL_DATA_DRIVER", "tiingo")
    monkeypatch.delenv("TIINGO_TOKEN", raising=False)

    with pytest.raises(RuntimeError, match="TIINGO_TOKEN is required"):
        create_historical_data_driver()
