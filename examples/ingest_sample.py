"""Write the sample QQQ history to data/QQQ.parquet and read it back."""

import json
from pathlib import Path

from stock_data import ParquetPriceRepository


def main() -> None:
    sample_path = Path(__file__).with_name("qqq.json")
    records = json.loads(sample_path.read_text(encoding="utf-8"))
    repository = ParquetPriceRepository()
    repository.save_prices("QQQ", records)
    print("Saved QQQ history")
    rows = repository.load_prices("QQQ").select("date", "close", "volume").to_dicts()
    for row in rows:
        print(row)


if __name__ == "__main__":
    main()
