# Method and formulas

QuantEdge scores NIFTYBEES once a day, after the close. Five factors each give a score from −100 (bearish) to +100 (bullish). Their weighted sum decides BUY, SELL or STAY OUT, and any trade happens at the next day's open.

## Why these five factors

| Factor | Weight | Why we chose it | Added in development | Added in final test |
|---|---|---|---|---|
| Trend strength | 25% | Markets that have been rising often keep rising for a while, so we prefer to buy with the trend | +2.9 points | 0.0 |
| Momentum | 20% | A trend can be old and tired. Momentum checks that the move still has speed | +3.5 | −1.3 |
| Volatility regime | 15% | In wild markets, stops are hit more often and gaps are larger, so we hold back | +1.4 | +0.1 |
| Volume confirmation | 20% | A move that many people traded is more believable than one on a quiet day | +1.5 | +0.3 |
| Overnight shock absorption (OSA) | 20% | How buyers respond to a surprise open shows real demand | +2.5 | +1.3 |

"Added" is the full system's return minus its return without that factor, in percentage points. All five helped in development. Only OSA added more than 0.3 points in the final test, which had just 15 trades.

## Formulas

`clip(x, a, b)` limits x to the range a to b. `EMA` is an exponential moving average. `ATR` is the 14-day average true range, a normal day's travel.

**Trend** = 100 × (0.5 × alignment + 0.3 × position + 0.2 × separation)
- alignment: +1 if EMA20 > EMA50 > EMA200, −1 if the reverse, otherwise 0
- position: average of sign(close − EMA) over the three averages
- separation: tanh((EMA20 − EMA50) ÷ (2 × ATR))

**Momentum** = 100 × (0.4 × level + 0.4 × speed + 0.2 × direction)
- level: clip((RSI14 − 50) ÷ 20, −1, 1). Extreme RSI readings add nothing extra
- speed: tanh(10-day change ÷ (20-day daily volatility × √10))
- direction: sign of RSI's change over 3 days

**Volatility**: rank ATR ÷ close and 20-day volatility against the past year, and average the two ranks. Ranks of 0, 0.2, 0.6, 0.8 and 1 score 0, +50, +50, 0 and −100, with straight lines between. A rank above 0.95 blocks buying.

**Volume** = 100 × Σ(daily change × relative volume) ÷ Σ|daily change × relative volume| over 10 days, multiplied by average relative volume (at most 1). Relative volume is today's volume ÷ its 20-day average.

## OSA, our original factor

**Idea.** News lands while the market is shut, so the open is a surprise and the day is the response. If prices open lower and buyers repair the damage by the close, someone wanted those shares. If a higher open fades, nobody defended it.

1. gap = open − previous close
2. shock = clip(|gap| ÷ (0.5 × yesterday's ATR), 0, 1)
3. response = clip((close − open) ÷ |gap|, −1, 1). A rise that keeps rising earns half credit, because that is ordinary momentum
4. close position = 2 × (close − low) ÷ (high − low) − 1
5. event = 0.6 × response + 0.4 × close position
6. OSA = 100 × Σ(w × shock × event) ÷ max(1, Σ(w × shock)) over 10 days, where w halves every 3 days

**Assumptions.** The numbers 0.5, 0.6, 0.4, 10 and 3 are judgement calls, set before testing and never tuned. OSA depends on clean opening prices, which this ETF does not always have.

**We do not claim OSA predicts the market.** Removing it lowered the return in both the development period and the final test, but the final test has only 15 trades.

## Decision rules

- **BUY**: score ≥ +35, trend and momentum both above 0, volatility rank ≤ 0.95, and no risk limit in force
- **SELL**: score ≤ −35, with trend or momentum below 0. This closes a position. It never opens a short
- **STAY OUT**: everything else, always with a reason
- **Confidence** = 50 × min(1, |score| ÷ 70) + 50 × share of weight on the same side as the score. It measures strength and agreement, not the chance of a profit

## Trading and risk rules

- Buy at the next open. Stop-loss 2 × ATR below entry, take-profit 3 × ATR above
- Shares = floor(equity × 0.5% ÷ (entry − stop)), then capped by 100% exposure and by cash
- After a 1% daily loss: no new trade the next day. After a 3% weekly loss: close, and wait for next week. After a 10% drawdown: stop for good
- If one candle touches both the stop and the target, we assume the stop came first. A gap past a level fills at the open
- Costs: 0.05% slippage and up to ₹20 brokerage each way, plus exchange charges, GST, stamp duty, STT and a depository fee. All are assumptions in `config.py`. Capital gains tax is not included

## Testing

- 60% training, 20% validation and 20% final test, in date order
- Settings came from the project brief. Training and validation were used to find bugs and judge fragility, not to pick settings
- The rules, code and data were locked with a fingerprint before the final test. `python run.py report` refuses to run if any of them change, and logs every opening
