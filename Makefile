PYTHON ?= python

.PHONY: test add-ticker backfill

test:
	$(PYTHON) -m pytest

add-ticker:
	$(PYTHON) -m stock_data.ticker_watchlist "$(TICKER)"

backfill:
	$(PYTHON) -m stock_data.tiingo $(if $(END_DATE),--end-date $(END_DATE),)