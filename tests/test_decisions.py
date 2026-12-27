from dataclasses import replace

import pytest

from config import BUY, FACTOR_NAMES, OUT, SELL, Settings, Strategy
from engine.decision_engine import decide
from engine.signal_explainer import explain

RULES = Strategy()


def all_at(value, **changes):
    return dict.fromkeys(FACTOR_NAMES, value) | changes


def test_three_possible_decisions():
    assert decide(all_at(60), 0.5, RULES).action == BUY
    assert decide(all_at(-60), 0.5, RULES).action == SELL
    assert decide(all_at(10), 0.5, RULES).action == OUT


def test_thresholds_are_inclusive():
    assert decide(all_at(35), 0.5, RULES).action == BUY
    assert decide(all_at(34.9), 0.5, RULES).action == OUT


def test_score_is_the_weighted_sum():
    call = decide({"trend": 80, "momentum": 40, "volatility": 50, "volume": -20, "osa": 10}, 0.5, RULES)
    assert call.score == pytest.approx(80 * .25 + 40 * .2 + 50 * .15 - 20 * .2 + 10 * .2)
    assert sum(call.contributions.values()) == pytest.approx(call.score)


@pytest.mark.parametrize("scores, vol_rank, words", [
    (all_at(100, trend=-10), 0.5, "trend does not confirm"),
    (all_at(100, momentum=-10), 0.5, "momentum does not confirm"),
    (all_at(60), 0.99, "volatility is excessive"),
    (all_at(float("nan")), 0.5, "not enough history"),
])
def test_refusals_say_why(scores, vol_rank, words):
    call = decide(scores, vol_rank, RULES)
    assert call.action == OUT
    assert words in explain(call)


def test_weights_are_rescaled_when_a_factor_is_removed():
    rules = replace(RULES, weights={**RULES.weights, "osa": 0.0})
    call = decide(all_at(60), 0.5, rules)
    assert call.score == pytest.approx(60)
    assert "osa" not in call.contributions


def test_explanation_names_support_and_opposition():
    text = explain(decide(all_at(80, osa=-60), 0.5, RULES))
    assert text.startswith("BUY because the trend is up")
    assert "Against it: overnight shocks are not being absorbed" in text


def test_bad_settings_are_refused():
    with pytest.raises(ValueError):
        Settings(strategy=Strategy(weights=dict.fromkeys(FACTOR_NAMES, 0.0)))
    with pytest.raises(ValueError):
        Settings(strategy=Strategy(buy_at=-50))
