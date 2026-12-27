"""QuantEdge AI dashboard. Start with: streamlit run app.py"""
from __future__ import annotations

import streamlit as st

from backtesting.walk_forward import versions_seen
from config import APP_NAME, ROOT, TAGLINE
from dashboard import (analytics, backtest, company, data_explorer, factor_analysis, methodology, overview,
                       risk_dashboard, signals)
from dashboard.common import CSS, DEVELOPMENT, FINAL, context
from data.validator import DataError

PAGES = {
    "Dashboard": (overview, "dashboard"), "Trading signals": (signals, "candlestick_chart"),
    "Five-factor analysis": (factor_analysis, "hub"), "Backtesting": (backtest, "science"),
    "Risk management": (risk_dashboard, "shield"), "Performance analytics": (analytics, "monitoring"),
    "Company lookup": (company, "search"),
    "Data explorer": (data_explorer, "database"), "Methodology & AI log": (methodology, "menu_book"),
}


def show(page) -> None:
    try:
        page.render(context(st.session_state["period"]))
    except DataError as error:
        st.error(str(error))
        st.info("Upload a CSV file on the Data explorer page, or run `python run.py refresh` with an internet connection.")


def main() -> None:
    st.set_page_config(page_title=APP_NAME, page_icon=":material/insights:", layout="wide")
    st.html(CSS)
    st.logo(str(ROOT / "assets" / "logo.svg"), size="large")
    pages = [st.Page(lambda page=page: show(page), title=title, icon=f":material/{icon}:",
                     url_path=title.lower().replace(" & ", "-").replace(" ", "-"), default=title == "Dashboard")
             for title, (page, icon) in PAGES.items()]
    current = st.navigation(pages)
    with st.sidebar:
        st.caption(TAGLINE)
        st.radio("Period", [FINAL, DEVELOPMENT], key="period",
                 help="Rules were set before the final test period was opened.")
        if st.session_state.get("upload"):
            st.warning(f"Using your file: {st.session_state['upload_name']}")
        else:
            seen = versions_seen()
            st.caption(f"Versions of the rules that have seen the final test: {seen}")
        st.caption("Historical simulation only. No broker connection, no real money, not investment advice.")
    current.run()


if __name__ == "__main__":
    main()
