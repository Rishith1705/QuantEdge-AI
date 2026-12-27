"""The five factors side by side."""
from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from config import FACTOR_NAMES, FACTOR_REASONS
from dashboard.company_search import choose, load_prices
from dashboard.common import BLUE, GRID, SURFACE, Context, chart, contribution_chart, style
from engine.signal_explainer import explain, phrase, state
from engine.strategy import prepare
from factors.overnight_shock import details

ICONS = {"Bullish": "▲", "Neutral": "■", "Bearish": "▼"}


def render(ctx: Context) -> None:
    st.title("Five-factor analysis")
    chosen = choose("factor_company", "NIFTYBEES (our index fund). Type to analyse a company instead")
    if chosen:
        data = load_prices(*chosen)
        if data is None:
            return
        prices, title = data.prices, chosen[1]
        signals, window = prepare(prices, ctx.settings.strategy), (prices.index[0], prices.index[-1])
    elif st.session_state.get("factor_company"):
        return  # The search box is still asking which company was meant.
    else:
        prices, signals, window = ctx.data.prices, ctx.signals, ctx.window
        title = "Your uploaded file" if st.session_state.get("upload") else "Nippon India ETF Nifty 50 BeES (NIFTYBEES)"
    st.header(title)
    days = prices.index
    picked = st.date_input("Day", value=days[-1], min_value=window[0], max_value=days[-1])
    row = days.searchsorted(str(picked), side="right") - 1
    call, weights = signals.decisions[row], ctx.settings.strategy.weights
    if not call.factors:
        st.info("Not enough history on this day. The slowest indicators need about 200 trading days.")
        return
    st.caption(f"Scores at the close of {days[row]:%d %b %Y}, from −100 (bearish) to +100 (bullish).")
    st.markdown(explain(call))
    if chosen:
        st.caption("The output of our rules, not advice. They were built and tested on NIFTYBEES, not on this company.")
    for cell, (name, value) in zip(st.columns(5), call.factors.items()):
        with cell.container(border=True, height="stretch"):
            st.markdown(f"**{FACTOR_NAMES[name]}**", help=FACTOR_REASONS[name])
            st.markdown(f"## {value:+.0f}")
            st.markdown(f"{ICONS[state(value)]} {state(value)}")
            st.caption(f"{phrase(name, value).capitalize()}. Weight {weights[name]:.0%}, "
                       f"adds {call.contributions[name]:+.1f} points.")
    with st.expander("Why did we choose these five factors?", icon=":material/help:"):
        st.markdown("\n".join(f"- **{FACTOR_NAMES[n]}:** {reason}" for n, reason in FACTOR_REASONS.items()))
    left, right = st.columns(2)
    with left:
        st.subheader("Shape of the evidence")
        names, values = [FACTOR_NAMES[n] for n in call.factors], list(call.factors.values())
        fig = go.Figure([
            go.Scatterpolar(r=[0] * 6, theta=names + names[:1], mode="lines", name="Neutral",
                            line=dict(color="#7d8ca6", dash="dot"), hoverinfo="skip"),
            go.Scatterpolar(r=values + values[:1], theta=names + names[:1], fill="toself", name="Score",
                            line=dict(color=BLUE, width=2), hovertemplate="%{theta}: %{r:+.0f}<extra></extra>")])
        fig.update_polars(bgcolor=SURFACE, radialaxis=dict(range=[-100, 100], gridcolor=GRID, tickvals=[-100, 0, 100]),
                          angularaxis=dict(gridcolor=GRID))
        style(fig, 340).update_layout(hovermode="closest", margin=dict(l=90, r=90, t=40, b=30))
        chart(fig, "radar")
    with right:
        st.subheader(f"What adds up to {call.score:+.0f}")
        chart(contribution_chart(call.contributions), "factor_parts")

    left, right = st.columns(2)
    with left:
        st.subheader("Do the factors repeat each other?")
        table = signals.scores.loc[window[0]:window[1]].corr()
        labels = [FACTOR_NAMES[n] for n in table]
        fig = go.Figure(go.Heatmap(z=table, x=labels, y=labels, zmin=-1, zmax=1, texttemplate="%{z:.2f}",
                                   colorscale=[[0, "#dc3c3d"], [0.5, "#383f4d"], [1, "#338ced"]],
                                   hovertemplate="%{y} and %{x}: %{z:.2f}<extra></extra>", colorbar=dict(title="")))
        fig.update_yaxes(autorange="reversed")
        chart(style(fig, 380).update_layout(hovermode="closest"), "correlation")
        pairs = table.where(~(table == 1)).stack()
        a, b = pairs.idxmax()
        st.caption(f"{FACTOR_NAMES[a]} and {FACTOR_NAMES[b].lower()} overlap most ({pairs.max():.2f}), "
                   "so together they are less than two independent opinions.")
    with right:
        st.subheader("Inside overnight shock absorption")
        parts = details(prices).iloc[max(0, row - 9):row + 1].sort_index(ascending=False)
        shown = parts.assign(gap=parts.gap * 100, recovery=parts.recovery * 100)[
            ["gap", "recovery", "shock", "close_place", "event"]]
        st.dataframe(shown, width="stretch", height=380, column_config={
            "date": st.column_config.DateColumn("Day", format="DD MMM"),
            "gap": st.column_config.NumberColumn("Overnight gap", format="%+.2f%%"),
            "recovery": st.column_config.NumberColumn("Open to close", format="%+.2f%%"),
            "shock": st.column_config.NumberColumn("Shock size", format="%.2f", help="1 means at least half a normal day's range"),
            "close_place": st.column_config.NumberColumn("Close position", format="%+.2f", help="+1 closed at the high, −1 at the low"),
            "event": st.column_config.NumberColumn("Result", format="%+.2f", help="+1 fully absorbed, −1 not absorbed")})
        st.caption("The last 10 days. Bigger and more recent shocks count for more.")
