"""The company search box, shared by the pages that can analyse any NSE share."""
from __future__ import annotations

import streamlit as st

from data import data_loader
from data.data_loader import Dataset
from data.validator import DataError

DAY = 24 * 60 * 60
# Shown first when the box is opened. Large, well-known companies, not recommendations.
POPULAR = [f"{s}.NS" for s in ("RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "SBIN", "ITC", "BHARTIARTL")]


@st.cache_data(show_spinner=False)
def _companies() -> dict[str, str]:
    return data_loader.company_list()


@st.cache_data(ttl=DAY, show_spinner="Searching NSE companies")
def _find(question: str) -> dict[str, str]:
    return data_loader.find_companies(question)


@st.cache_data(ttl=DAY, show_spinner="Getting past prices")
def _load(symbol: str, name: str) -> Dataset:
    return data_loader.load_company(symbol, name)


def _label(symbol: str, name: str) -> str:
    return f"{symbol.removesuffix('.NS')} · {name}"


def choose(key: str, placeholder: str = "Start typing, for example: H, tcs or HDFC Bank") -> tuple[str, str] | None:
    """A search box that suggests companies while typing. Returns (symbol, name) once one is chosen."""
    companies = _companies()
    first = [s for s in POPULAR if s in companies]
    labels = {_label(s, companies[s]): s for s in [*first, *companies]}
    typed = st.selectbox("Company name or NSE symbol", list(labels), index=None, accept_new_options=True,
                         placeholder=placeholder, key=key)
    if not typed:
        return None
    if typed in labels:
        return labels[typed], companies[labels[typed]]
    matches = data_loader.search_list(typed, companies) or _find(typed)
    if not matches:
        st.warning("No NSE company matched. Check the spelling, or type just the first few letters.")
        return None
    symbol = next(iter(matches))
    if len(matches) > 1:
        exact = symbol.removesuffix(".NS").lower() == data_loader.company_words(typed).lower()
        symbol = st.selectbox(f"{len(matches):,} companies match. Which one?", list(matches), index=0 if exact or len(matches) <= 5 else None,
                              format_func=lambda s: _label(s, matches[s]), placeholder="Choose a company")
    return (symbol, matches[symbol]) if symbol else None


def load_prices(symbol: str, name: str) -> Dataset | None:
    """The company's past prices, or a clear message when they cannot be used."""
    try:
        return _load(symbol, name)
    except DataError as error:
        st.warning(f"We cannot show {name}. {error} Newly listed companies often have too little history. Please try another one.")
        return None
