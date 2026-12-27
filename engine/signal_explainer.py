"""Turn a decision into plain English."""
from __future__ import annotations

from config import BUY, FACTOR_NAMES, OUT, SELL
from engine.decision_engine import Decision

NEUTRAL = 15    # a score closer to zero than this counts as neutral

WORDS = {   # factor: (bullish, neutral, bearish)
    "trend": ("the trend is up", "the trend is mixed", "the trend is down"),
    "momentum": ("momentum is positive", "momentum is flat", "momentum is negative"),
    "volatility": ("volatility is normal", "volatility gives no clear message", "volatility is high"),
    "volume": ("heavier volume came on rising days", "volume confirms neither side",
               "heavier volume came on falling days"),
    "osa": ("buyers are absorbing overnight shocks", "overnight shocks tell us little",
            "overnight shocks are not being absorbed"),
}


def state(score: float) -> str:
    return "Bullish" if score > NEUTRAL else "Bearish" if score < -NEUTRAL else "Neutral"


def phrase(factor: str, score: float) -> str:
    return WORDS[factor][{"Bullish": 0, "Neutral": 1, "Bearish": 2}[state(score)]]


def _join(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"


def explain(decision: Decision) -> str:
    if not decision.factors:
        return f"{OUT}: {_join(list(decision.objections))}."
    ranked = sorted(decision.contributions, key=lambda n: -abs(decision.contributions[n]))
    if decision.action == OUT:
        text = f"{OUT} because {_join(list(decision.objections))}."
        return f"{text} Today {_join([phrase(n, decision.factors[n]) for n in ranked])}."
    side = 1 if decision.action == BUY else -1
    support = [phrase(n, decision.factors[n]) for n in ranked if side * decision.factors[n] > NEUTRAL]
    against = [phrase(n, decision.factors[n]) for n in ranked if side * decision.factors[n] < -NEUTRAL]
    text = f"{decision.action} because {_join(support or ['the combined score crossed the line'])}."
    if against:
        text += f" Against it: {_join(against)}."
    if decision.action == SELL:
        text += " This strategy only holds or exits, so SELL means close any open position."
    return text


def contribution_line(decision: Decision) -> str:
    return "; ".join(f"{FACTOR_NAMES[n]} {v:+.1f}" for n, v in decision.contributions.items())
