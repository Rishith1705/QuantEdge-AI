"""Company lookup: the same rules on any NSE share. Separate from the tested result."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from backtesting.backtest_engine import run, trade_table
from backtesting.benchmark import buy_and_hold
from backtesting.metrics import summary
from config import Settings
from dashboard.backtest import trades_view
from dashboard.common import HINTS, Context, call_card, chart, equity_chart, percent, price_chart
from dashboard.company_search import choose, load_prices
from engine.signal_explainer import explain
from engine.strategy import prepare


def _past_returns(close: pd.Series) -> dict[str, float]:
    """Price change over the last 1, 3 and 5 years, where the history is long enough."""
    result = {}
    for years in (1, 3, 5):
        start = close.index[-1] - pd.DateOffset(years=years)
        result[f"Last {years} year{'s' * (years > 1)}"] = (
            close.iloc[-1] / close.asof(start) - 1 if start >= close.index[0] else float("nan"))
    return result


def render(ctx: Context) -> None:
    st.title("Company lookup")
    st.write("See how an NSE company's share behaved in the past, and how our five-factor rules would have traded it.")
    chosen = choose("company_search")
    if not chosen:
        if not st.session_state.get("company_search"):
            st.info("Type one or more letters and pick a company from the list. Capital and small letters both work.")
        return
    name = chosen[1]
    data = load_prices(*chosen)
    if data is None:
        return
    settings = Settings()
    prices, capital = data.prices, settings.risk.capital
    signals = prepare(prices, settings.strategy)
    window = (prices.index[0], prices.index[-1])
    result, holding = run(signals, settings, window), buy_and_hold(prices, settings, window)
    ours, hold = summary(result, capital), summary(holding, capital)

    st.header(name)
    count = ours["trades"]
    st.markdown(f"From {window[0]:%b %Y} to {window[1]:%b %Y}, simply holding this share returned **{percent(hold['total_return'], 0)}**, "
                f"with a worst fall of **{percent(hold['max_drawdown'], 0)}** along the way. Our rules returned "
                f"**{percent(ours['total_return'])}** over {count} completed trade{'s' * (count != 1)}, with a worst fall of "
                f"**{percent(ours['max_drawdown'])}**.")
    st.warning("This cannot tell you whether the company is a good investment. It uses only past prices and volume, not profits, "
               "debt or news. The rules were built for an index fund and lost money in their final test.", icon=":material/info:")

    left, right = st.columns([1.15, 2])
    with left:
        call = signals.decisions[-1]
        call_card(call.action, f"What our rules said on {window[1]:%d %b %Y}",
                  f"Score {call.score:+.0f} of 100. Confidence {call.confidence:.0f}%.")
        st.write(explain(call))
        st.caption("The output of our rules, not advice.")
    with right:
        for cell, (label, value) in zip(st.columns(3), _past_returns(prices.close).items()):
            cell.metric(label, percent(value, 0), help="Change in the share price, without dividends.")
        cells = st.columns(3)
        cells[0].metric("Our rules: total return", percent(ours["total_return"]), help=HINTS["return"])
        cells[1].metric("Our rules: win rate", f"{ours['win_rate']:.0%}" if count else "–", help=HINTS["win_rate"])
        cells[2].metric("Our rules: trades", count, help=HINTS["trades"])

    st.subheader("Price and simulated trades")
    chart(price_chart(prices, result, 365), "company_prices")
    st.subheader("Growth of ₹100")
    chart(equity_chart({"QuantEdge": result, "Buy and hold": holding}, capital), "company_growth")
    st.caption("Our rules risk only 0.5% of the money on each trade and stay mostly in cash, so they gain and lose far less than the share.")

    st.subheader("Past simulated trades")
    if result.trades:
        trades_view(trade_table(result).iloc[::-1], "company_trades")
    else:
        st.info("The rules made no completed trades for this share.")
    st.caption(f"Prices from Yahoo Finance, {len(prices):,} trading days, not checked against an index. Companies people look up "
               "are often ones that already did well, so good results here say little about the future.")
