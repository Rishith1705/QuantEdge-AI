"""Position size and the limits that can overrule the decision engine."""
import math
from dataclasses import dataclass

from .config import Config


def lots_for(equity: float, price: float, stop_distance: float, cfg: Config) -> int:
    """Whole lots such that hitting the stop loses about `risk_per_trade`, costs included."""
    if stop_distance <= 0:
        return 0
    loss_per_unit = stop_distance + 2 * cfg.cost_side * price
    by_risk = equity * cfg.risk_per_trade / (loss_per_unit * cfg.lot)
    by_leverage = equity * cfg.max_leverage / (price * cfg.lot)
    return max(0, math.floor(min(by_risk, by_leverage)))


@dataclass
class RiskDesk:
    """Watches equity at each close. Its orders apply from the next open."""
    cfg: Config
    peak: float
    month_start: float
    month: tuple[int, int] | None = None
    target_hit: bool = False
    month_stopped: bool = False
    shut: bool = False

    def new_day(self, day, equity: float) -> None:
        if (day.year, day.month) != self.month:
            self.month = (day.year, day.month)
            self.month_start = equity
            self.target_hit = self.month_stopped = False

    def close_of_day(self, equity: float) -> None:
        self.peak = max(self.peak, equity)
        change = equity / self.month_start - 1
        self.target_hit |= change >= self.cfg.month_target
        self.month_stopped |= change <= -self.cfg.month_loss
        self.shut |= equity / self.peak - 1 <= -self.cfg.max_drawdown

    @property
    def must_exit(self) -> str | None:
        if self.shut:
            return "overall loss limit"
        return "monthly loss limit" if self.month_stopped else None

    @property
    def entry_block(self) -> str | None:
        return self.must_exit or ("monthly target reached" if self.target_hit else None)
