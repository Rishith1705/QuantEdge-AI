"""See, check and replace the data."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.common import Context
from data.data_loader import load_csv
from data.validator import DataError


def render(ctx: Context) -> None:
    st.title("Data explorer")
    prices, quality = ctx.data.prices, ctx.data.quality
    cells = st.columns(4)
    cells[0].metric("Source", ctx.data.source.split(" (")[0][:24])
    cells[1].metric("Last day", f"{ctx.data.last_day:%d %b %Y}")
    cells[2].metric("Usable days", f"{len(prices):,}")
    cells[3].metric("Days with a corrected price", f"{prices.corrected.mean():.0%}")

    st.subheader("What cleaning did")
    st.dataframe(pd.Series(quality.counts, name="Days").to_frame(), width="stretch")
    for note in quality.notes:
        st.warning(note)
    if prices.corrected.any():
        st.write("Closing prices are reliable, but many of this ETF's recorded opens, highs and lows are not. For example, some days "
                 "open 10% above the last close while the index barely moved. Where a price is more than 1% from "
                 "what the index implies, we use the index-implied price and mark the day. Closing prices are "
                 "never changed. The report also shows results without these corrections.")
    st.subheader("Daily prices")
    only = st.toggle("Only corrected days")
    shown = prices[prices.corrected] if only else prices
    st.dataframe(shown.sort_index(ascending=False), width="stretch", height=360, column_config={
        "date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
        **{c: st.column_config.NumberColumn(c.capitalize(), format="%.2f") for c in ("open", "high", "low", "close")},
        "volume": st.column_config.NumberColumn("Volume", format="localized"), "corrected": "Corrected"})
    st.download_button("Download clean prices (CSV)", prices.to_csv(), "clean_prices.csv", "text/csv")

    st.subheader("Test your own data")
    st.caption("A CSV of daily prices with date, open, high, low, close and volume columns, at least 260 days long. "
               "Every page will use it until you switch back.")
    file = st.file_uploader("CSV file", type="csv")
    if file and st.button("Use this file", type="primary"):
        try:
            load_csv(file, file.name)
        except DataError as error:
            st.error(str(error))
        else:
            st.session_state.update(upload=file.getvalue(), upload_name=file.name)
            st.rerun()
    if st.session_state.get("upload") and st.button("Switch back to NIFTYBEES"):
        del st.session_state["upload"], st.session_state["upload_name"]
        st.rerun()
