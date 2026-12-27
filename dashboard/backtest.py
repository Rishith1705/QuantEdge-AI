"""Backtesting lab: change the rules, on development data only."""
from __future__ import annotations

from dataclasses import replace

import pandas as pd
import streamlit as st

from backtesting.backtest_engine import run, trade_table
from backtesting.metrics import summary
from config import FACTOR_NAMES, Settings
from dashboard.common import DEVELOPMENT, HINTS, Context, chart, equity_chart, glossary, percent
from engine.strategy import redecide
from reports.report_generator import compare, pretty

MEASURES = ["total_return", "cagr", "sharpe", "sortino", "max_drawdown", "trades", "win_rate",
            "profit_factor", "average_win", "average_loss", "exposure", "costs"]


def trades_view(table: pd.DataFrame, key: str) -> None:
    st.dataframe(table, key=key, width="stretch", hide_index=True, height=360, column_config={
        **{c: st.column_config.DateColumn(format="DD MMM YYYY") for c in ("Bought", "Sold")},
        **{c: st.column_config.NumberColumn(format="%.2f") for c in ("Entry", "Exit", "Stop", "Target")},
        "Profit (Rs)": st.column_config.NumberColumn(format="%+.0f"),
        "Profit (% of equity)": st.column_config.NumberColumn(format="%+.2f"),
        "Why it bought": st.column_config.TextColumn(width="large")})


def render(ctx: Context) -> None:
    st.title("Backtesting lab")
    st.write("Change a rule, press **Run backtest**, and see what would have happened on past prices.")
    first, last = ctx.windows[DEVELOPMENT]
    st.info(f"Experiments stop at {last:%d %b %Y}. The final test stays closed here, because tuning on it "
            "would make its result meaningless.", icon=":material/lock:")
    base: Settings = ctx.settings
    with st.form("lab_form"):
        a, b, c, d = st.columns([1.4, 1.2, 1, 1])
        dates = a.date_input("Date range", (first, last), min_value=first, max_value=last)
        capital = b.number_input("Starting capital (₹)", 50_000, 100_000_000, int(base.risk.capital), 50_000)
        buy_at = c.slider("Buy at or above", 5, 90, int(base.strategy.buy_at), help=HINTS["score"])
        sell_at = d.slider("Sell at or below", -90, -5, int(base.strategy.sell_at), help=HINTS["score"])
        with st.expander("Advanced: factor weights, exits and costs"):
            weights = {name: cell.slider(label, 0, 100, round(base.strategy.weights[name] * 100), 5, format="%d%%")
                       for cell, (name, label) in zip(st.columns(5), FACTOR_NAMES.items())}
            a, b, c, d = st.columns(4)
            stop = a.number_input("Stop-loss distance", 0.5, 6.0, base.strategy.stop_atr, 0.5,
                                  help=f"{HINTS['stop']} {HINTS['atr']}")
            target = b.number_input("Take-profit distance", 0.5, 10.0, base.strategy.target_atr, 0.5,
                                    help=f"{HINTS['target']} {HINTS['atr']}")
            slippage = c.number_input("Slippage each side (%)", 0.0, 1.0, base.costs.slippage * 100, 0.01, format="%.2f",
                                      help="How much worse the real price is than the one on screen.")
            brokerage = d.number_input("Brokerage each side (%)", 0.0, 1.0, base.costs.brokerage * 100, 0.01,
                                       format="%.2f", help="The broker's fee, capped at ₹20 an order.")
        go = st.form_submit_button("Run backtest", type="primary")
    if go:
        try:
            if len(dates) != 2:
                raise ValueError("Pick both a start and an end date.")
            rules = replace(base.strategy, weights={n: w / 100 for n, w in weights.items()},
                            buy_at=float(buy_at), sell_at=float(sell_at), stop_atr=stop, target_atr=target)
            settings = Settings(rules, replace(base.risk, capital=float(capital)),
                                replace(base.costs, slippage=slippage / 100, brokerage=brokerage / 100))
            window = tuple(pd.Timestamp(d) for d in dates)
            result = run(redecide(ctx.signals, rules), settings, window)
            st.session_state["lab"] = settings, window, result, ctx.data.source
        except ValueError as error:
            st.error(str(error))
            return
        st.session_state["lab_runs"] = st.session_state.get("lab_runs", 0) + 1
    saved = st.session_state.get("lab")
    if saved and saved[3] == ctx.data.source:
        settings, window, result, _ = saved
    else:
        settings, window = base, (first, last)
        result = run(ctx.signals, base, window)
    if runs := st.session_state.get("lab_runs"):
        st.caption(f"You have run {runs} experiment{'s' * (runs > 1)} this session. The more you try, the more likely "
                   "the best one is luck. Weights are rescaled to add up to 100%.")

    results = compare(ctx.data.prices, settings, window, result)
    stats = pd.DataFrame({n: summary(r, settings.risk.capital) for n, r in results.items()}).T
    cells = st.columns(4)
    cells[0].metric("Total return", percent(stats.total_return.iloc[0]), help=HINTS["return"])
    cells[1].metric("Sharpe ratio", "–" if pd.isna(stats.sharpe.iloc[0]) else f"{stats.sharpe.iloc[0]:.2f}", help=HINTS["sharpe"])
    cells[2].metric("Largest drawdown", percent(stats.max_drawdown.iloc[0]), help=HINTS["drawdown"])
    cells[3].metric("Closed trades", int(stats.trades.iloc[0]), help=HINTS["trades"])
    st.subheader("Growth of ₹100")
    chart(equity_chart(results, settings.risk.capital), "lab_equity")
    st.subheader("Against the benchmarks")
    st.dataframe(pretty(stats, MEASURES).T, width="stretch")
    glossary()
    st.subheader("Every trade")
    if not result.trades:
        st.info("These rules made no completed trades. Try lower thresholds or a longer date range.")
        return
    table = trade_table(result)
    trades_view(table, "lab_trades")
    st.download_button("Download trades (CSV)", table.to_csv(index=False), "quantedge_trades.csv", "text/csv")
