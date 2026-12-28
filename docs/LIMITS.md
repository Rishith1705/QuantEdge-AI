# Limits and what we left out

## Limits

- **No proven edge.** The final test lost 1.5% while buying and holding made 4.0%. Fifteen trades are too few to prove skill either way: the average trade was −0.07% of equity, with a 95% range from −0.36% to +0.23%.
- **We were not fully blind to the final period.** Before this version we tested a different five-factor system on the NIFTY index, and it lost 4.6% over 2024–2026. So we knew that period was difficult. We did not change QuantEdge's settings because of it.
- **Corrected prices.** This ETF's recorded opens, highs and lows are often wrong, mostly in 2020–2023. On 25% of days we replaced at least one with the price the index implies. Without the corrections, training return falls from 12.1% to 3.0%, and the final test from −1.5% to −2.2%.
- **The target does not fit the risk.** At 0.5% risk per trade, a win earns about 0.75% of equity. The 2% monthly target was never reached in any period.
- **Overlapping factors.** Momentum and volume often say the same thing, so five factors are fewer than five independent opinions.
- **Daily candles.** They cannot show the order of events within a day, and a loss limit cannot act before the close.
- **Idle cash earns nothing** in the simulation, although the account is about 90% cash. Real cash could earn interest.
- **Survivorship.** We chose an ETF that still exists today. The effect is small for a broad index fund.

## What we left out, and why

- **Machine learning:** fewer than 100 trades are too few to train on without memorising the past.
- **Short selling:** an ETF held for delivery cannot be sold short overnight. SELL means exit.
- **Improving settings after the final test:** the test would no longer be unseen.
- **Better-looking validation settings:** a 4 × ATR target did better on validation. Picking the best of twelve is how backtests mislead.
- **A tested result for individual companies:** the Company lookup page, and company scores on the Five-factor analysis page, are for exploring only. People tend to look up companies that already did well, which flatters any backtest.
- **Live trading and broker connections:** outside the rules, and unsafe.
