"""Executive dashboard."""
from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from config import SYMBOL, SYMBOL_NAME
from dashboard.common import (BAD, BLUE, FINAL, GOOD, ORANGE, TEAL, Context, cache_key, call_card, chart, comparison,
                              drawdown_chart, equity_chart, percent, style)
from engine.signal_explainer import explain
from factors.common import ema
from risk.drawdown import drawdown


def _candles(ctx: Context) -> go.Figure:
    prices = ctx.data.prices
    shown = prices.loc[ctx.window[0]:ctx.window[1]].tail(st.session_state.get("candle_days", 180))
    gaps = shown.index
    fig = go.Figure(go.Candlestick(x=gaps, open=shown.open, high=shown.high, low=shown.low, close=shown.close,
                                   name="Price", increasing_line_color=GOOD, decreasing_line_color=BAD))
    for days, colour in ((20, BLUE), (50, ORANGE), (200, TEAL)):
        fig.add_scatter(x=gaps, y=ema(prices.close, days).loc[gaps], name=f"EMA {days}", mode="lines",
                        line=dict(color=colour, width=1.6), hovertemplate="%{y:.1f}")
    held = [ctx.result.open_trade] if ctx.result.open_trade else []
    buys = [t for t in ctx.result.trades + held if t.entry_day in gaps]
    exits = [t for t in ctx.result.trades if t.exit_day in gaps]
    fig.add_scatter(x=[t.entry_day for t in buys], y=[t.entry for t in buys], mode="markers", name="Bought",
                    marker=dict(symbol="triangle-up", size=14, color="#fff", line=dict(color=GOOD, width=3)),
                    hovertemplate="Bought at %{y:.2f}")
    fig.add_scatter(x=[t.exit_day for t in exits], y=[t.exit for t in exits], mode="markers", name="Sold",
                    marker=dict(symbol="triangle-down", size=14, color="#fff", line=dict(color=BAD, width=3)),
                    text=[t.exit_reason for t in exits], hovertemplate="Sold at %{y:.2f} (%{text})")
    fig.update_xaxes(rangeslider_visible=False, rangebreaks=[dict(bounds=["sat", "mon"])])
    return style(fig, 430)


def render(ctx: Context) -> None:
    stats, results = ctx.stats(), comparison(ctx, ctx.period, *cache_key(ctx))
    hold = results["Buy and hold"].equity.iloc[-1] / ctx.capital - 1
    ours = stats["total_return"]
    st.title("Executive dashboard")
    era = "On the period it had never seen" if ctx.period == FINAL else "On the period it was developed on"
    st.markdown(f"{era}, QuantEdge returned **{percent(ours)}** after costs. "
                f"Buying and holding returned **{percent(hold)}**.")

    latest = ctx.signals.decisions[-1]
    left, right = st.columns([1.15, 2])
    with left:
        call_card(latest.action, f"Decision at the close of {ctx.data.last_day:%d %b %Y}",
                  f"Score {latest.score:+.0f} of 100. Confidence {latest.confidence:.0f}%.")
        st.write(explain(latest))
        name = f"{SYMBOL_NAME} ({SYMBOL})" if "CSV" not in ctx.data.source else "Uploaded instrument"
        st.caption(f"{name}. Confidence measures how strongly and unanimously the factors lean, "
                   "not the chance of a profit.")
    with right:
        top, bottom = st.columns(3), st.columns(3)
        top[0].metric("Portfolio equity", f"₹{ctx.result.equity.iloc[-1]:,.0f}")
        top[1].metric("Total return", percent(ours))
        top[2].metric("Largest drawdown", percent(stats["max_drawdown"]))
        bottom[0].metric("Win rate", "–" if not stats["trades"] else f"{stats['win_rate']:.0%}")
        bottom[1].metric("Closed trades", stats["trades"])
        bottom[2].metric("Average exposure", f"{stats['exposure']:.0%}")

    st.subheader("Price, averages and trades")
    st.segmented_control("Trading days shown", [90, 180, 365], default=180, key="candle_days")
    chart(_candles(ctx), "candles")
    a, b = st.columns(2)
    with a:
        st.subheader("Growth of ₹100")
        chart(equity_chart(results, ctx.capital), "home_equity")
    with b:
        st.subheader("Drawdown")
        chart(drawdown_chart(drawdown(ctx.result.equity, ctx.capital)), "home_drawdown")
