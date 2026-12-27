"""Executive dashboard."""
from __future__ import annotations

import streamlit as st

from config import SYMBOL, SYMBOL_NAME
from dashboard.common import (FINAL, HINTS, Context, cache_key, call_card, chart, comparison, drawdown_chart,
                              equity_chart, glossary, percent, price_chart)
from engine.signal_explainer import explain
from risk.drawdown import drawdown


GUIDE = """
1. **This page** shows the latest decision and how the rules did on past prices.
2. **Trading signals:** pick any day to see why the system said BUY, SELL or STAY OUT.
3. **Five-factor analysis:** see the five scores behind a decision.
4. **Backtesting:** change the rules and see what would have happened.
5. **Company lookup:** try the same rules on an NSE company, such as TCS. **Five-factor analysis** can score a company too.

Use **Period** in the sidebar to switch between the final test and the earlier years the rules were developed on.
Hover over any **?** for a short explanation.
"""


def render(ctx: Context) -> None:
    stats, results = ctx.stats(), comparison(ctx, ctx.period, *cache_key(ctx))
    hold = results["Buy and hold"].equity.iloc[-1] / ctx.capital - 1
    ours = stats["total_return"]
    st.title("Executive dashboard")
    st.write("QuantEdge checks an Indian index fund once a day, scores five factors, and decides to buy, sell or stay "
             "out. Everything here is a simulation on past prices.")
    with st.expander("New here? How to use this app", icon=":material/waving_hand:"):
        st.markdown(GUIDE)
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
        st.caption(f"{name}. {HINTS['confidence']}")
    with right:
        top, bottom = st.columns(3), st.columns(3)
        top[0].metric("Portfolio equity", f"₹{ctx.result.equity.iloc[-1]:,.0f}", help=HINTS["equity"])
        top[1].metric("Total return", percent(ours), help=HINTS["return"])
        top[2].metric("Largest drawdown", percent(stats["max_drawdown"]), help=HINTS["drawdown"])
        bottom[0].metric("Win rate", "–" if not stats["trades"] else f"{stats['win_rate']:.0%}", help=HINTS["win_rate"])
        bottom[1].metric("Closed trades", stats["trades"], help=HINTS["trades"])
        bottom[2].metric("Average exposure", f"{stats['exposure']:.0%}", help=HINTS["exposure"])

    st.subheader("Price, averages and trades")
    days = st.segmented_control("Trading days shown", [90, 180, 365], default=180) or 180
    chart(price_chart(ctx.data.prices, ctx.result, days), "candles")
    a, b = st.columns(2)
    with a:
        st.subheader("Growth of ₹100")
        chart(equity_chart(results, ctx.capital), "home_equity")
    with b:
        st.subheader("Drawdown")
        chart(drawdown_chart(drawdown(ctx.result.equity, ctx.capital)), "home_drawdown")
    glossary()
