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
from reports.report_generator import compare

BLUE, ORANGE, TEAL, GREY = "#338ced", "#e76624", "#00a888", "#7d8ca6"
GOOD, BAD, WARN = "#0aac23", "#dc3c3d", "#fbb315"
SURFACE, GRID, INK = "#0f1a2e", "#22304a", "#c5d0e2"
LINE_COLOURS = {"QuantEdge": BLUE, "EMA crossover": ORANGE, "Buy and hold": TEAL, "Hold, same exposure": GREY}
DEVELOPMENT, FINAL = "Development (2015 to mid-2024)", "Final test (unseen)"

CSS = """<style>
.block-container{padding-top:3.2rem;max-width:1440px}
[data-testid=stMetric]{background:#0f1a2e;border:1px solid #22304a;border-radius:8px;padding:14px 16px}
[data-testid=stMetricValue]{font-size:1.65rem;font-variant-numeric:tabular-nums}
h1{font-size:2rem!important}h2{font-size:1.35rem!important}h3{font-size:1.08rem!important}
.call{border-radius:8px;padding:18px 22px;background:#0f1a2e;border:1px solid #22304a;margin-bottom:14px}
.call b{font-size:2rem;display:block;line-height:1.2}
.bar{height:10px;border-radius:5px;background:#22304a;overflow:hidden;margin:6px 0 4px}.bar i{display:block;height:100%}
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


def percent(value: float, places: int = 1) -> str:
    return "–" if pd.isna(value) else f"{value:+.{places}%}"
