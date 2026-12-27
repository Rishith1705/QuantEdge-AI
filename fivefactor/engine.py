"""Turn five scores into BUY, SELL or STAY OUT, and say why."""
import math
from dataclasses import dataclass

from .config import Config

BUY, SELL, OUT = "BUY", "SELL", "STAY OUT"

PHRASES = {  # factor: (when it says buy, when it says sell)
    "trend": ("six-month trend is up", "six-month trend is down"),
    "fear": ("fear is already priced in", "the market looks too calm for its real swings"),
    "rupee": ("rupee is holding firm", "rupee is weakening"),
    "dip": ("price has pulled back this week", "price has run up this week"),
    "curiosity": ("few people are reading about crashes", "crash-reading is unusually high"),
}


@dataclass(frozen=True)
class Decision:
    action: str
    conviction: float
    agree: int
    scores: dict[str, float]
    note: str

    @property
    def reason(self) -> str:
        """The verdict, then each factor's say, strongest first."""
        ranked = sorted(self.scores.items(), key=lambda item: -abs(item[1]))
        parts = [f"{PHRASES[n][0 if s > 0 else 1]} ({s:+.2f})" for n, s in ranked if s]
        return f"{self.action} at conviction {self.conviction:+.2f}: {self.note}. " + "; ".join(parts)


def decide(scores: dict[str, float], cfg: Config) -> Decision:
    """Weigh the scores. The reported numbers are each factor's weighted push."""
    active = {n: w for n, w in cfg.weights.items() if w > 0}
    if any(math.isnan(scores[n]) for n in active):
        return Decision(OUT, 0.0, 0, {}, "not enough data yet")
    total = sum(active.values())
    pushes = {n: w * scores[n] / total for n, w in active.items()}
    conviction = sum(pushes.values())
    side = 1 if conviction > 0 else -1
    agree = sum(scores[n] * side >= cfg.lean for n in active)
    needed = math.ceil(cfg.min_agree * len(active) - 1e-9)
    votes = f"{agree} of {len(active)} factors agree"

    strong = conviction >= cfg.buy_at or conviction <= cfg.sell_at
    if strong and agree >= needed:
        return Decision(BUY if side > 0 else SELL, conviction, agree, pushes, votes)
    note = f"only {votes}, {needed} needed" if strong else "conviction is too weak"
    return Decision(OUT, conviction, agree, pushes, note)
