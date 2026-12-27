"""Shared state, colours and chart styling for every page."""
from __future__ import annotations

import io
from dataclasses import dataclass

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from backtesting.ablation import ablate
from backtesting.backtest_engine import Result, Window, run
from backtesting.metrics import summary
from backtesting.walk_forward import is_locked, sensitivity, split
from config import BUY, SELL, Settings
from data.data_loader import Dataset, load, load_csv
from engine.strategy import Signals, prepare
from factors.common import ema
from reports.report_generator import compare

BLUE, ORANGE, TEAL, GREY = "#338ced", "#e76624", "#00a888", "#7d8ca6"
GOOD, BAD, WARN = "#0aac23", "#dc3c3d", "#fbb315"
SURFACE, GRID, INK = "#0f1a2e", "#22304a", "#c5d0e2"
LINE_COLOURS = {"QuantEdge": BLUE, "EMA crossover": ORANGE, "Buy and hold": TEAL, "Hold, same exposure": GREY}
DEVELOPMENT, FINAL = "Development (2015 to mid-2024)", "Final test (unseen)"

HINTS = {
    "score": "The five factors combined, from −100 (sell) to +100 (buy). A buy needs +35 or more.",
    "confidence": "How strongly and unanimously the factors lean. It is not the chance of a profit.",
    "equity": "What the simulated account is worth. It started with ₹10,00,000.",
    "return": "Profit or loss after all costs, as a share of the starting money.",
    "drawdown": "The largest fall from a high point. −3% means it was once 3% below its best value.",
    "win_rate": "The share of completed trades that made money.",
    "trades": "Completed trades: bought and later sold.",
    "exposure": "How much of the money was in the market on an average day. The rest was cash.",
    "sharpe": "Return compared with how bumpy the ride was. Higher is better. Above 1 is usually called good.",
    "stop": "If the price falls to here, the position is sold to limit the loss.",
    "target": "If the price rises to here, the position is sold to take the profit.",
    "ratio": "Possible profit compared with possible loss.",
    "atr": "Measured in ATRs. One ATR is how far the price normally moves in a day.",
}
GLOSSARY = """
| Term | Meaning |
|---|---|
| **Backtest** | Running the rules on past prices to see what would have happened |
| **Final test** | The most recent years, kept aside until the rules were fixed |
| **Stop-loss / take-profit** | Prices at which a position is sold, to limit a loss or collect a gain |
| **ATR** | Average true range: how far the price normally moves in a day |
| **EMA** | A moving average that gives recent days more weight |
| **Drawdown** | How far the account fell from its highest value |
| **Sharpe and Sortino ratio** | Return compared with risk. Higher is better |
| **Profit factor** | Total profit from wins divided by total loss from losses. Above 1 means a net profit |
| **CAGR** | The steady yearly growth that would give the same total |
| **Exposure** | The share of money in the market rather than in cash |
| **Buy and hold** | Buying once and never selling: the simplest strategy to beat |
| **EMA crossover** | A common simple strategy: hold while the 20-day average is above the 50-day one |
"""

CSS = """<style>
.block-container{padding-top:3.2rem;max-width:1440px}
[data-testid=stMetric]{background:#0f1a2e;border:1px solid #22304a;border-radius:8px;padding:14px 16px}
[data-testid=stMetricValue]{font-size:1.65rem;font-variant-numeric:tabular-nums}
h1{font-size:2rem!important}h2{font-size:1.35rem!important}h3{font-size:1.08rem!important}
.call{border-radius:8px;padding:18px 22px;background:#0f1a2e;border:1px solid #22304a;margin-bottom:14px}
.call b{font-size:2rem;display:block;line-height:1.2}
.bar{height:10px;border-radius:5px;background:#22304a;overflow:hidden;margin:6px 0 4px}.bar i{display:block;height:100%}
[role=option][data-key=__creatable__]>div{font-size:0}
[role=option][data-key=__creatable__]>div::after{content:"Search for what you typed";font-size:.875rem}
</style>"""


@st.cache_data(show_spinner="Loading prices")
def _dataset(upload: bytes | None, name: str) -> Dataset:
    return load() if upload is None else load_csv(io.BytesIO(upload), name)


@st.cache_data(show_spinner="Scoring the five factors")
def _signals(upload: bytes | None, name: str) -> Signals:
    return prepare(_dataset(upload, name).prices, Settings().strategy)


@dataclass
class Context:
    """Everything a page needs. All results use the locked default settings."""
    data: Dataset
    signals: Signals
    settings: Settings
    windows: dict[str, Window]
    period: str
    result: Result
    locked: bool

    @property
    def window(self) -> Window:
        return self.windows[self.period]

    @property
    def capital(self) -> float:
        return self.settings.risk.capital

    def stats(self) -> dict[str, float]:
        return summary(self.result, self.capital, self.settings.risk.month_target)


def context(period: str) -> Context:
    key = st.session_state.get("upload"), st.session_state.get("upload_name", "")
    data, signals, settings = _dataset(*key), _signals(*key), Settings()
    parts = split(data.prices.index)
    windows = {DEVELOPMENT: (parts["Training"][0], parts["Validation"][1]), FINAL: parts["Final test"],
               "Validation": parts["Validation"]}
    return Context(data, signals, settings, windows, period, run(signals, settings, windows[period]),
                   is_locked(settings, data.prices))


@st.cache_data(show_spinner="Comparing with the benchmarks")
def comparison(_ctx: Context, period: str, last_day: pd.Timestamp, rows: int) -> dict[str, Result]:
    return compare(_ctx.data.prices, _ctx.settings, _ctx.window, _ctx.result)


@st.cache_data(show_spinner="Removing one factor at a time")
def ablation(_ctx: Context, period: str, last_day: pd.Timestamp, rows: int) -> pd.DataFrame:
    return ablate(_ctx.signals, _ctx.settings, _ctx.window)


@st.cache_data(show_spinner="Trying small changes")
def fragility(_ctx: Context, last_day: pd.Timestamp, rows: int) -> pd.DataFrame:
    return sensitivity(_ctx.signals, _ctx.settings, _ctx.windows["Validation"])


def cache_key(ctx: Context) -> tuple[pd.Timestamp, int]:
    """Identifies the dataset, so an upload never shows another file's cached results."""
    return ctx.data.last_day, hash(ctx.data.prices.close.sum())


def style(fig: go.Figure, height: int = 320, suffix: str = "") -> go.Figure:
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=30, b=8), paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
                      font=dict(color=INK, size=13), hovermode="x unified", bargap=0.25,
                      legend=dict(orientation="h", y=1.12, x=0), hoverlabel=dict(bgcolor="#16233b"))
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=GREY, ticksuffix=suffix)
    return fig


def chart(fig: go.Figure, key: str) -> None:
    st.plotly_chart(fig, key=key, width="stretch", config={"displayModeBar": False})


def equity_chart(results: dict[str, Result], capital: float) -> go.Figure:
    fig = go.Figure([go.Scatter(x=r.equity.index, y=r.equity / capital * 100, name=name, mode="lines",
                                line=dict(color=LINE_COLOURS[name], width=2,
                                          dash="dot" if name == "Hold, same exposure" else "solid"),
                                hovertemplate="%{y:.1f}") for name, r in results.items()])
    return style(fig)


def drawdown_chart(series: pd.Series, limit: float | None = None) -> go.Figure:
    fig = go.Figure(go.Scatter(x=series.index, y=series * 100, fill="tozeroy", mode="lines", name="Drawdown",
                               line=dict(color=BAD, width=1.5), hovertemplate="%{y:.2f}%"))
    if limit:
        fig.add_hline(y=-limit * 100, line=dict(color=WARN, dash="dash"),
                      annotation_text=f"Shutdown limit −{limit:.0%}", annotation_font_color=INK)
    return style(fig, suffix="%")


def contribution_chart(contributions: dict[str, float]) -> go.Figure:
    from config import FACTOR_NAMES
    names, values = [FACTOR_NAMES[n] for n in contributions], list(contributions.values())
    fig = go.Figure(go.Bar(x=values, y=names, orientation="h", text=[f"{v:+.1f}" for v in values],
                           marker=dict(color=[BLUE if v >= 0 else BAD for v in values], cornerradius=4),
                           textposition="outside", cliponaxis=False, hovertemplate="%{y}: %{x:+.1f}<extra></extra>"))
    reach = max(12.0, max(map(abs, values)) * 1.35)
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(range=[-reach, reach], title="Points added to the combined score")
    return style(fig, 290).update_layout(hovermode="closest")


def call_card(action: str, headline: str, detail: str) -> None:
    colour = {BUY: GOOD, SELL: BAD}.get(action, WARN)
    icon = {BUY: "▲", SELL: "▼"}.get(action, "■")
    st.html(f'<div class="call"><span>{headline}</span><b><span style="color:{colour}">{icon}</span> {action}</b>{detail}</div>')


def glossary() -> None:
    with st.expander("What do these words mean?", icon=":material/help:"):
        st.markdown(GLOSSARY)


def price_chart(prices: pd.DataFrame, result: Result, days: int) -> go.Figure:
    """Candles, moving averages, and where the simulation bought and sold."""
    shown = prices.loc[:result.equity.index[-1]].tail(min(days, len(result.equity)))
    dates = shown.index
    fig = go.Figure(go.Candlestick(x=dates, open=shown.open, high=shown.high, low=shown.low, close=shown.close,
                                   name="Price", increasing_line_color=GOOD, decreasing_line_color=BAD))
    for span, colour in ((20, BLUE), (50, ORANGE), (200, TEAL)):
        fig.add_scatter(x=dates, y=ema(prices.close, span).loc[dates], name=f"{span}-day average", mode="lines",
                        line=dict(color=colour, width=1.6), hovertemplate="%{y:.1f}")
    held = [result.open_trade] if result.open_trade else []
    buys = [t for t in result.trades + held if t.entry_day in dates]
    exits = [t for t in result.trades if t.exit_day in dates]
    fig.add_scatter(x=[t.entry_day for t in buys], y=[t.entry for t in buys], mode="markers", name="Bought",
                    marker=dict(symbol="triangle-up", size=14, color="#fff", line=dict(color=GOOD, width=3)),
                    hovertemplate="Bought at %{y:.2f}")
    fig.add_scatter(x=[t.exit_day for t in exits], y=[t.exit for t in exits], mode="markers", name="Sold",
                    marker=dict(symbol="triangle-down", size=14, color="#fff", line=dict(color=BAD, width=3)),
                    text=[t.exit_reason for t in exits], hovertemplate="Sold at %{y:.2f} (%{text})")
    fig.update_xaxes(rangeslider_visible=False, rangebreaks=[dict(bounds=["sat", "mon"])])
    return style(fig, 430)


def percent(value: float, places: int = 1) -> str:
    return "–" if pd.isna(value) else f"{value:+.{places}%}"
