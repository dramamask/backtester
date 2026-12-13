"""Streamlit dashboard for exploring local historical price data."""

from pathlib import Path

import plotly.graph_objects as go
import polars as pl
import streamlit as st
from plotly.subplots import make_subplots

from stock_data.repository import ParquetPriceRepository

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"


@st.cache_data(ttl=300, show_spinner=False)
def load_price_history(ticker: str, data_dir: str) -> pl.DataFrame:
    """Cache repository reads so widget changes don't reload Parquet files."""
    return ParquetPriceRepository(data_dir).load_prices(ticker)


def main() -> None:
    st.set_page_config(page_title="Stock history", layout="wide")
    st.markdown(
        """
        <style>
        [data-testid="stHeader"],
        [data-testid="stToolbar"] {
            height: 44px;
            min-height: 0;
            align-items: flex-end;
        }
        [data-testid="stPlotlyChart"] .modebar-container {
            top: 22px !important;
        }
        [data-testid="stMainBlockContainer"] {
            padding-top: 0.5rem;
            padding-left: 0.75rem;
            padding-right: 0.75rem;
            padding-bottom: 0;
            height: calc(100vh - 10px);
        }
        [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {
            height: 100%;
            min-height: 0;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    repository = ParquetPriceRepository(DATA_DIR)
    tickers = repository.list_tickers()
    if not tickers:
        st.info("No Parquet price histories found in the data directory.")
        return

    with st.sidebar:
        st.header("Chart controls")
        ticker = st.selectbox("Ticker", options=tickers)

    history = load_price_history(ticker, str(DATA_DIR)).sort("date")
    if history.is_empty():
        st.info(f"No price data is available for {ticker}.")
        return

    first_date = history["date"].min()
    last_date = history["date"].max()
    if first_date is None or last_date is None:
        st.info(f"No dated price data is available for {ticker}.")
        return

    with st.sidebar:
        selected_range = st.date_input(
            "Date range",
            value=(first_date, last_date),
            min_value=first_date,
            max_value=last_date,
        )
        show_sma_20 = st.checkbox("20-day moving average", value=True)
        show_sma_50 = st.checkbox("50-day moving average", value=False)

    if not isinstance(selected_range, tuple) or len(selected_range) != 2:
        st.info("Select both a start and end date to display the chart.")
        return
    start_date, end_date = selected_range
    if start_date is None or end_date is None:
        st.info("Select both a start and end date to display the chart.")
        return

    overlays: list[pl.Expr] = []
    if show_sma_20:
        overlays.append(pl.col("adjClose").rolling_mean(window_size=20).alias("sma_20"))
    if show_sma_50:
        overlays.append(pl.col("adjClose").rolling_mean(window_size=50).alias("sma_50"))
    chart_history = history.with_columns(overlays) if overlays else history
    chart_data = chart_history.filter(
        pl.col("date").is_between(start_date, end_date, closed="both")
    )
    if chart_data.is_empty():
        st.info("No prices are available in the selected date range.")
        return

    rows = chart_data.to_dicts()
    dates = [row["date"] for row in rows]
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.04,
        row_heights=[0.74, 0.26],
    )
    fig.add_trace(
        go.Candlestick(
            x=dates,
            open=[row["adjOpen"] for row in rows],
            high=[row["adjHigh"] for row in rows],
            low=[row["adjLow"] for row in rows],
            close=[row["adjClose"] for row in rows],
            name=ticker,
        ),
        row=1,
        col=1,
    )

    if show_sma_20:
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=[row["sma_20"] for row in rows],
                mode="lines",
                name="SMA 20",
                line={"color": "#f5a623", "width": 1.5},
            ),
            row=1,
            col=1,
        )
    if show_sma_50:
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=[row["sma_50"] for row in rows],
                mode="lines",
                name="SMA 50",
                line={"color": "#4c9aff", "width": 1.5},
            ),
            row=1,
            col=1,
        )

    volume_colors = [
        "#26a69a" if row["adjClose"] >= row["adjOpen"] else "#ef5350"
        for row in rows
    ]
    fig.add_trace(
        go.Bar(
            x=dates,
            y=[row["adjVolume"] for row in rows],
            name="Volume",
            marker_color=volume_colors,
        ),
        row=2,
        col=1,
    )
    fig.update_layout(
        template="plotly_white",
        autosize=True,
        margin={"l": 0, "r": 0, "t": 40, "b": 0},
        legend={"orientation": "h", "y": 1.02, "x": 0},
        xaxis_rangeslider_visible=False,
        hovermode="x unified",
    )
    price_low = min(row["adjLow"] for row in rows)
    price_high = max(row["adjHigh"] for row in rows)
    price_span = max(price_high - price_low, abs(price_high) * 0.02, 0.01)
    fig.update_yaxes(
        title_text="Price",
        range=[price_low - price_span * 0.05, price_high + price_span * 0.12],
        row=1,
        col=1,
    )
    fig.update_yaxes(title_text="Volume", tickformat="~s", row=2, col=1)

    st.plotly_chart(
        fig,
        width="stretch",
        height="stretch",
        config={"displaylogo": False},
    )


if __name__ == "__main__":
    main()
