"""Collect results and write one self-contained HTML report."""
import json
from pathlib import Path

import pandas as pd

from . import research
from .backtest import Result, run
from .config import DESIGN, SEALED, Config
from .engine import decide
from .metrics import by_period, drawdown, hold, sharpe, summary

TEMPLATE = Path(__file__).with_name("report.html")
OUTPUT = Path(__file__).resolve().parent.parent / "report" / "index.html"
KEEP = ["total", "sharpe", "max_drawdown", "trades", "win_rate"]


def _table(frame: pd.DataFrame) -> list[dict]:
    return [{"name": str(name), **row} for name, row in
            zip(frame.index, frame.astype(float).to_dict("records"))]


def _periods(equity: pd.Series, capital: float, rule: str, style: str) -> dict[str, float]:
    return {d.strftime(style): float(v) for d, v in by_period(equity, capital, rule).items()}


def _trades(result: Result) -> list[dict]:
    return [{"side": "Buy" if t.side > 0 else "Sell", "lots": t.lots,
             "in": f"{t.entry_day:%Y-%m-%d}", "out": f"{t.exit_day:%Y-%m-%d}",
             "entry": t.entry, "exit": t.exit, "why_out": t.exit_reason,
             "pnl": t.pnl, "share": t.pnl / t.equity_before, "why": t.reason}
            for t in result.trades]


def window_results(prices, scores, cfg: Config, window) -> dict:
    """Everything the report says about one period."""
    result = run(prices, scores, cfg, *window)
    stats = summary(result, cfg)
    matched = hold(prices, cfg, *window, share=stats["avg_exposure"])
    full = hold(prices, cfg, *window)
    slid = research.luck(prices, scores, cfg, window)
    return {
        "from": f"{result.equity.index[0]:%Y-%m-%d}", "to": f"{result.equity.index[-1]:%Y-%m-%d}",
        "stats": stats,
        "dates": [f"{d:%Y-%m-%d}" for d in result.equity.index],
        "equity": (result.equity / cfg.capital * 100).round(3).tolist(),
        "matched": (matched / cfg.capital * 100).round(3).tolist(),
        "drawdown": (drawdown(result.equity, cfg.capital) * 100).round(3).tolist(),
        "hold": {"total": full.iloc[-1] / cfg.capital - 1, "sharpe": sharpe(full, cfg.capital),
                 "max_drawdown": drawdown(full, cfg.capital).min()},
        "matched_total": matched.iloc[-1] / cfg.capital - 1,
        "years": _periods(result.equity, cfg.capital, "YE", "%Y"),
        "months": _periods(result.equity, cfg.capital, "ME", "%Y-%m"),
        "factors": _table(research.factor_checks(prices, scores, cfg, window)),
        "stress": _table(research.stress(prices, scores, cfg, window)[KEEP]),
        "luck": {"totals": slid.round(4).tolist(), "beaten_by": float((slid >= stats["total"]).mean())},
        "trades": _trades(result),
        "days": [[f"{day:%Y-%m-%d}", row.did, row.call.reason,
                  {n: round(p, 3) for n, p in row.call.scores.items()}]
                 for day, row in result.journal.iterrows()],
    }


def build(prices, scores, cfg: Config, sealed_too: bool) -> dict:
    windows = {"design": window_results(prices, scores, cfg, DESIGN)}
    if sealed_too:
        windows["sealed"] = window_results(prices, scores, cfg, SEALED)
    latest = decide(scores.iloc[-1].to_dict(), cfg)
    return {"windows": windows,
            "revisions": _table(research.revisions(prices, scores, cfg, DESIGN)[KEEP]),
            "latest": {"date": f"{scores.index[-1]:%Y-%m-%d}", "reason": latest.reason},
            "limits": {"month_target": cfg.month_target, "month_loss": cfg.month_loss,
                       "max_drawdown": cfg.max_drawdown, "risk_per_trade": cfg.risk_per_trade,
                       "conviction": [cfg.sell_at, cfg.buy_at]}}


def write(payload: dict, path: Path = OUTPUT) -> Path:
    path.parent.mkdir(exist_ok=True)
    blob = json.dumps(payload, allow_nan=False, default=float).replace("</", "<\\/")
    page = TEMPLATE.read_text(encoding="utf-8").replace("__PAYLOAD__", blob)
    path.write_text(page, encoding="utf-8", newline="\n")
    return path
