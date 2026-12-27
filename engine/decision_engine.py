"""Five scores in, one decision out: BUY, SELL or STAY OUT."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd

from config import BUY, OUT, SELL, Strategy


@dataclass(frozen=True)
class Decision:
    action: str
    score: float                        # -100 to +100
    confidence: float                   # 0 to 100: strength and agreement, not odds of profit
    factors: dict[str, float] = field(default_factory=dict)
    contributions: dict[str, float] = field(default_factory=dict)   # these add up to `score`
    objections: tuple[str, ...] = ()    # why a trade was refused


def decide(scores: dict[str, float], vol_rank: float, rules: Strategy) -> Decision:
    active = {name: w for name, w in rules.weights.items() if w > 0}
    if math.isnan(vol_rank) or any(math.isnan(scores[name]) for name in active):
        return Decision(OUT, 0.0, 0.0, objections=("there is not enough history yet",))
    total = sum(active.values())
    parts = {name: w / total * scores[name] for name, w in active.items()}
    score = sum(parts.values())
    same_side = sum(active[n] for n in active if scores[n] * score > 0) / total
    confidence = 50 * min(1.0, abs(score) / 70) + 50 * same_side

    # A factor switched off (weight 0) can neither confirm nor veto.
    trend, momentum = (scores[n] if n in active else math.copysign(1, score) for n in ("trend", "momentum"))
    action, objections = OUT, []
    if score >= rules.buy_at:
        if trend <= 0:
            objections.append("the trend does not confirm a buy")
        if momentum <= 0:
            objections.append("momentum does not confirm a buy")
        if vol_rank > rules.max_vol_rank:
            objections.append("volatility is excessive")
        action = OUT if objections else BUY
    elif score <= rules.sell_at:
        if trend < 0 or momentum < 0:
            action = SELL
        else:
            objections.append("neither trend nor momentum confirms a sell")
    else:
        objections.append(f"the score {score:+.0f} is between {rules.sell_at:+.0f} and {rules.buy_at:+.0f}")
        if min(parts.values()) < -5 and max(parts.values()) > 5:
            objections.append("the factors disagree")
    return Decision(action, score, confidence, {n: scores[n] for n in active}, parts, tuple(objections))


def decide_all(scores: pd.DataFrame, vol_rank: pd.Series, rules: Strategy) -> list[Decision]:
    """One decision per day, each from that day's row alone."""
    names = list(scores.columns)
    return [decide(dict(zip(names, row)), v, rules)
            for row, v in zip(scores.to_numpy().tolist(), vol_rank.tolist())]
