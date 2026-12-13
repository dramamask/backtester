"""Create a historical data driver from application environment settings."""

import os
from pathlib import Path

from dotenv import load_dotenv

from stock_data.driver import HistoricalDataDriver
from stock_data.tiingo import TiingoDriver

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def create_historical_data_driver() -> HistoricalDataDriver:
    """Create the configured driver; Tiingo is the default source."""
    load_dotenv(PROJECT_ROOT / ".env")
    driver_name = os.environ.get("HISTORICAL_DATA_DRIVER", "tiingo").strip().lower()

    if driver_name == "tiingo":
        token = os.environ.get("TIINGO_TOKEN")
        if not token:
            raise RuntimeError(
                "TIINGO_TOKEN is required when HISTORICAL_DATA_DRIVER=tiingo"
            )
        return TiingoDriver(token)

    raise ValueError(
        f"Unsupported historical data driver {driver_name!r}; configured drivers: tiingo"
    )
