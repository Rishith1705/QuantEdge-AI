"""Run every experiment and write the results as Markdown and CSV."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from backtesting.ablation import ablate
from backtesting.backtest_engine import Result, rejected, run, trade_table
from backtesting.benchmark import buy_and_hold, ema_crossover
from backtesting.metrics import monthly_returns, summary
from backtesting.uncertainty import average_trade_range, verdict
from backtesting.walk_forward import by_year, is_locked, log_opening, sensitivity, split
from config import SYMBOL, SYMBOL_NAME, Settings
from data import data_loader
from data.validator import DataError
from engine.strategy import prepare

FOLDER = Path(__file__).resolve().parent
PERCENT = {"total_return", "cagr", "max_drawdown", "win_rate", "exposure", "worst_day", "worst_trade",
           "worst_month", "time_invested", "helped"}
RUPEES = {"average_win", "average_loss", "costs"}
COUNTS = {"trades", "months", "months_on_target"}
LABELS = {
    "total_return": "Total return", "cagr": "Yearly return (CAGR)", "win_rate": "Win rate",
    "profit_factor": "Profit factor", "sharpe": "Sharpe ratio", "sortino": "Sortino ratio",
    "max_drawdown": "Largest drawdown", "average_win": "Average win", "average_loss": "Average loss",
    "trades": "Closed trades", "exposure": "Average exposure", "time_invested": "Days invested",
    "costs": "Costs paid", "worst_day": "Worst day", "worst_trade": "Worst trade", "worst_month": "Worst month",
    "months_on_target": "Months reaching target", "months": "Months tested", "helped": "Value of the factor",
}


def show(name: str, value: float) -> str:
    if pd.isna(value):
        return "–"
    if name in PERCENT:
        return f"{value:+.1%}" if name not in {"win_rate", "exposure", "time_invested"} else f"{value:.0%}"
    if name in RUPEES:
        return f"Rs {value:,.0f}"
    return f"{value:.0f}" if name in COUNTS else f"{value:.2f}"


def markdown(table: pd.DataFrame, corner: str = "") -> str:
    lines = [f"| {corner} | " + " | ".join(map(str, table.columns)) + " |", "|---" * (len(table.columns) + 1) + "|"]
    return "\n".join(lines + [f"| {i} | " + " | ".join(map(str, row)) + " |"
                              for i, row in zip(table.index, table.to_numpy())])


def pretty(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Rows stay as rows; numbers become readable text."""
    return pd.DataFrame({LABELS[c]: [show(c, v) for v in table[c]] for c in columns}, index=table.index)


def compare(prices: pd.DataFrame, settings: Settings, window, ours: Result) -> dict[str, Result]:
    """Our strategy beside its benchmarks, including one with the same average exposure."""
    return {"QuantEdge": ours,
            "Buy and hold": buy_and_hold(prices, settings, window),
            "EMA crossover": ema_crossover(prices, settings, window),
            "Hold, same exposure": buy_and_hold(prices, settings, window, float(ours.exposure.mean()))}


def luck_table(results: dict[str, Result]) -> pd.DataFrame:
    """The average trade in each period, with the range that luck alone could explain."""
    rows = {}
    for name, result in results.items():
        luck = average_trade_range(result)
        low, high = luck["low"], luck["high"]
        rows[name] = {"Closed trades": luck["trades"],
                      "Average trade": "–" if pd.isna(luck["average"]) else f"{luck['average']:+.2%}",
                      "95% range": "–" if pd.isna(low) else f"{low:+.2%} to {high:+.2%}", "Reading": verdict(luck)}
    return pd.DataFrame(rows).T


def build_report() -> str:
    settings, data = Settings(), data_loader.load()
    if not is_locked(settings, data.prices):
        raise DataError("The rules or data differ from the locked version. Run `python run.py lock` first.")
    capital, target = settings.risk.capital, settings.risk.month_target
    signals, windows = prepare(data.prices, settings.strategy), split(data.prices.index)
    development = (windows["Training"][0], windows["Validation"][1])
    results = {name: run(signals, settings, w) for name, w in windows.items()}
    final = results["Final test"]
    versions = log_opening(settings, data.prices, summary(final, capital)["total_return"])

    raw = data_loader.load(correct_prints=False).prices
    raw_signals = prepare(raw, settings.strategy)
    raw_runs = {name: summary(run(raw_signals, settings, w), capital) for name, w in windows.items()}

    text = [f"# Backtest report\n\n{SYMBOL_NAME} ({SYMBOL}), daily data to {data.last_day:%d %b %Y}. "
            f"Rs {capital:,.0f} of simulated money, restarted for each period. Created by `python run.py report`.\n\n"
            f"Versions of the rules that have seen the final test: **{versions}**.\n"]
    for name, window in windows.items():
        table = pd.DataFrame({k: summary(r, capital, target)
                              for k, r in compare(data.prices, settings, window, results[name]).items()})
        table = table.loc[[k for k in LABELS if k in table.index]]
        nice = table.apply(lambda row: pd.Series([show(row.name, v) for v in row], row.index), axis=1)
        text.append(f"## {name}: {window[0]:%d %b %Y} to {window[1]:%d %b %Y}\n\n"
                    + markdown(nice.rename(index=LABELS), "Measure") + "\n")
    short = ["total_return", "sharpe", "max_drawdown", "trades", "win_rate"]
    text.append("## Could it be luck?\n\nThe average trade as a share of equity, with a 95% range from picking the same trades at random "
                "10,000 times. Better than zero does not mean better than buying and holding. Added after the final test was "
                "opened. It changes no rule.\n\n" + markdown(luck_table(results), "Period") + "\n")
    text.append("## Factor removal\n\n`Value of the factor` is the full system's return minus the return without it.\n")
    for name, window in {"Development": development, "Final test": windows["Final test"]}.items():
        text.append(f"### {name}\n\n" + markdown(pretty(ablate(signals, settings, window), short + ["helped"]), "System") + "\n")
    text.append("## Small changes, on validation data only\n\nThese judge fragility. None was adopted.\n\n"
                + markdown(pretty(sensitivity(signals, settings, windows["Validation"]), short), "Change") + "\n")
    text.append("## Year by year, development period\n\n"
                + markdown(pretty(by_year(signals, settings, development), short), "Year") + "\n")
    text.append("## Without our price corrections\n\n"
                + markdown(pretty(pd.DataFrame(raw_runs).T, short), "Period") + "\n")
    breaches = [(d, k, v, p) for p, r in results.items() for d, k, v in r.risk.breaches]
    text.append("## Risk limits reached\n\n" + ("\n".join(
        f"- {p}: {k} limit on {d:%d %b %Y} ({v:.2%})" for d, k, v, p in breaches) or "None in any period.") + "\n")
    text.append("## Data cleaning\n\n" + "\n".join(f"- {k}: {v}" for k, v in data.quality.counts.items()) + "\n")
    (FOLDER / "BACKTEST_REPORT.md").write_text("\n".join(text), encoding="utf-8", newline="\n")

    pd.concat({n: trade_table(r) for n, r in results.items()}, names=["Period"]).droplevel(1).to_csv(FOLDER / "trades.csv")
    pd.concat({n: rejected(signals, r) for n, r in results.items()}, names=["Period"]).to_csv(FOLDER / "refused_trades.csv")
    pd.concat({n: monthly_returns(r.equity, capital) for n, r in results.items()},
              names=["Period", "Month"]).rename("Return").to_csv(FOLDER / "monthly_returns.csv")
    return "\n".join(text)
