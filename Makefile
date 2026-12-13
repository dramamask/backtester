PYTHON ?= python

.PHONY: test add-ticker backfill ui

# Run tests using pytest
test:
	$(PYTHON) -m pytest

# Add a ticker to the watchlist. Specify the ticker symbol with TICKER=SYMBOL.
add-ticker:
	$(PYTHON) -m stock_data.ticker_watchlist "$(TICKER)"

# Backfill stock data for all tickers in the watchlist. Optionally specify an end date with END_DATE=YYYY-MM-DD.
backfill:
	$(PYTHON) -m stock_data.backfill $(if $(END_DATE),--end-date $(END_DATE),)

# Run the UI
ui:
	streamlit run src/ui/app.py