"""Performance analytics."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from backtesting.metrics import contribution_by_outcome, monthly_returns, summary
from dashboard.backtest import MEASURES, trades_view
from backtesting.backtest_engine import trade_table
from dashboard.common import (BAD, BLUE, Context, ablation, cache_key, chart, comparison, drawdown_chart, equity_chart,
                              fragility, glossary, style)
from reports.report_generator import luck_table, pretty
from risk.drawdown import drawdown

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _heatmap(months: pd.Series) -> go.Figure:
    grid = pd.DataFrame({"year": months.index.year.astype(str), "month": months.index.month, "value": months.values * 100}
                        ).pivot(index="year", columns="month", values="value").reindex(columns=range(1, 13))
    reach = max(0.5, float(months.abs().max() * 100))
    fig = go.Figure(go.Heatmap(z=grid, x=MONTHS, y=grid.index, zmid=0, zmin=-reach, zmax=reach, xgap=2, ygap=2,
                               text=grid.map(lambda v: "" if pd.isna(v) else f"{v:+.1f}"), texttemplate="%{text}",
                               colorscale=[[0, "#dc3c3d"], [0.5, "#26334a"], [1, "#338ced"]], showscale=False,
                               hoverongaps=False, hovertemplate="%{x} %{y}: %{z:+.2f}%<extra></extra>"))
    fig.update_yaxes(autorange="reversed", type="category", showgrid=False)
    fig.update_xaxes(showgrid=False)
    return style(fig, 90 + 34 * len(grid)).update_layout(hovermode="closest")


def _trade_charts(ctx: Context) -> None:
    trades = ctx.result.trades
    if not trades:
        st.info("No completed trades in this period.")
        return
    left, right = st.columns(2)
    with left:
        st.subheader("Size of wins and losses")
        fig = go.Figure([go.Histogram(x=[100 * t.pnl / t.equity_before for t in trades if (t.pnl > 0) == won], name=name,
                                      marker_color=colour, xbins=dict(size=0.1), hovertemplate="%{y} trades<extra></extra>")
                         for won, name, colour in ((True, "Wins", BLUE), (False, "Losses", BAD))])
        fig.update_xaxes(title="Profit, % of equity")
        chart(style(fig).update_layout(barmode="stack", hovermode="closest", bargap=0.08), "outcomes")
    with right:
        st.subheader("Profit against days held")
        fig = go.Figure([go.Scatter(x=[t.days_held for t in trades if (t.pnl > 0) == won],
                                    y=[100 * t.pnl / t.equity_before for t in trades if (t.pnl > 0) == won],
                                    mode="markers", name=name, marker=dict(size=10, color=colour, symbol=symbol),
                                    hovertemplate="%{x} days, %{y:+.2f}%<extra></extra>")
                         for won, name, colour, symbol in ((True, "Wins", BLUE, "circle"), (False, "Losses", BAD, "diamond"))])
        fig.update_xaxes(title="Calendar days held")
        chart(style(fig, suffix="%").update_layout(hovermode="closest"), "durations")


def render(ctx: Context) -> None:
    st.title("Performance analytics")
    key = cache_key(ctx)
    results = comparison(ctx, ctx.period, *key)
    left, right = st.columns(2)
    with left:
        st.subheader("Growth of ₹100")
        chart(equity_chart(results, ctx.capital), "perf_equity")
    with right:
        st.subheader("Drawdown")
        chart(drawdown_chart(drawdown(ctx.result.equity, ctx.capital)), "perf_drawdown")

    st.subheader("Against the benchmarks")
    stats = pd.DataFrame({n: summary(r, ctx.capital) for n, r in results.items()}).T
    st.dataframe(pretty(stats, MEASURES).T, width="stretch")
    st.caption("Ratios use a zero risk-free rate, and idle cash earns nothing. QuantEdge is mostly in cash, so compare it "
               "with “Hold, same exposure” as well as with full buy and hold.")
    glossary()
    st.subheader("Monthly returns (%)")
    chart(_heatmap(monthly_returns(ctx.result.equity, ctx.capital)), "months")
    _trade_charts(ctx)

    st.subheader("Could it be luck?")
    st.dataframe(luck_table({"This period": ctx.result}), width="stretch")
    st.caption("We picked the same trades at random 10,000 times to see how much the average moves. If the range includes zero, "
               "there are too few trades to tell skill from luck. Better than zero does not mean better than buying and holding.")

    st.subheader("What was each factor worth?")
    table = ablation(ctx, ctx.period, *key)
    parts = table.iloc[1:]
    left, right = st.columns([1, 1.3])
    with left:
        points = parts.helped * 100
        fig = go.Figure(go.Bar(x=points, y=[n.removeprefix("Without ") for n in parts.index], orientation="h",
                               text=[f"{v:+.1f}" for v in points], textposition="outside", cliponaxis=False,
                               marker=dict(color=[BLUE if v >= 0 else BAD for v in points], cornerradius=4),
                               hovertemplate="%{y}: %{x:+.2f} points<extra></extra>"))
        reach = max(0.5, points.abs().max() * 1.4)
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(range=[-reach, reach], title="Percentage points of return")
        chart(style(fig, 300).update_layout(hovermode="closest"), "ablation")
    with right:
        st.dataframe(pretty(table, ["total_return", "sharpe", "max_drawdown", "trades", "helped"]), width="stretch")
        osa = float(table.loc["Without Overnight shock absorption", "helped"])
        st.write(f"In this period, overnight shock absorption was worth **{osa * 100:+.1f} points** of return, "
                 f"across only {len(ctx.result.trades)} trades. That is evidence, not proof.")

    if ctx.result.trades:
        st.subheader("Factor scores behind wins and losses")
        st.dataframe(contribution_by_outcome(ctx.result).style.format("{:+.1f}"), width="stretch")
        st.caption("Average points each factor added when the trade was opened. Similar columns mean the factor "
                   "did not tell winners from losers.")
    with st.expander("How fragile is it? Small changes, on validation data only"):
        st.dataframe(pretty(fragility(ctx, *key), ["total_return", "sharpe", "max_drawdown", "trades", "win_rate"]), width="stretch")
        st.caption("Some changes look better here. We adopted none, because choosing the best of twelve is how backtests mislead.")
    with st.expander("Every trade"):
        trades_view(trade_table(ctx.result), "perf_trades")
