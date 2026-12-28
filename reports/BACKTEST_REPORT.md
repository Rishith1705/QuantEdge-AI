# Backtest report

Nippon India ETF Nifty 50 BeES (NIFTYBEES.NS), daily data to 24 Dec 2026. Rs 1,000,000 of simulated money, restarted for each period. Created by `python run.py report`.

Versions of the rules that have seen the final test: **1**.

## Training: 02 Jan 2015 to 08 Mar 2022

| Measure | QuantEdge | Buy and hold | EMA crossover | Hold, same exposure |
|---|---|---|---|---|
| Total return | +12.1% | +104.8% | +126.8% | +11.6% |
| Yearly return (CAGR) | +1.6% | +10.5% | +12.1% | +1.5% |
| Win rate | 58% | – | 64% | – |
| Profit factor | 1.88 | – | 7.88 | – |
| Sharpe ratio | 0.97 | 0.72 | 1.17 | 0.70 |
| Sortino ratio | 1.40 | 0.98 | 1.69 | 0.94 |
| Largest drawdown | -3.5% | -36.3% | -13.8% | -5.9% |
| Average win | Rs 7,833 | – | Rs 207,400 | – |
| Average loss | Rs -5,729 | – | Rs -46,059 | – |
| Closed trades | 57 | 0 | 11 | 0 |
| Average exposure | 11% | 100% | 69% | 14% |
| Days invested | 51% | 100% | 69% | 100% |
| Costs paid | Rs 20,763 | Rs 709 | Rs 19,278 | Rs 100 |
| Worst day | -0.6% | -10.2% | -5.8% | -1.2% |
| Worst trade | -0.7% | – | -5.3% | – |
| Worst month | -1.2% | -22.9% | -6.4% | -3.4% |
| Months reaching target | 0 | 35 | 23 | 0 |
| Months tested | 87 | 87 | 87 | 87 |

## Validation: 09 Mar 2022 to 30 Jul 2024

| Measure | QuantEdge | Buy and hold | EMA crossover | Hold, same exposure |
|---|---|---|---|---|
| Total return | +1.9% | +59.0% | +41.5% | +6.4% |
| Yearly return (CAGR) | +0.8% | +21.4% | +15.6% | +2.6% |
| Win rate | 46% | – | 67% | – |
| Profit factor | 1.22 | – | 3.93 | – |
| Sharpe ratio | 0.47 | 1.72 | 1.56 | 1.78 |
| Sortino ratio | 0.64 | 2.58 | 2.33 | 2.66 |
| Largest drawdown | -2.6% | -14.5% | -7.2% | -1.7% |
| Average win | Rs 7,653 | – | Rs 80,048 | – |
| Average loss | Rs -5,290 | – | Rs -40,751 | – |
| Closed trades | 24 | 0 | 3 | 0 |
| Average exposure | 11% | 100% | 73% | 13% |
| Days invested | 53% | 100% | 73% | 100% |
| Costs paid | Rs 7,775 | Rs 709 | Rs 4,739 | Rs 98 |
| Worst day | -1.0% | -3.0% | -3.0% | -0.5% |
| Worst trade | -0.5% | – | -4.1% | – |
| Worst month | -0.8% | -4.6% | -3.7% | -0.5% |
| Months reaching target | 0 | 13 | 10 | 0 |
| Months tested | 29 | 29 | 29 | 29 |

## Final test: 31 Jul 2024 to 24 Dec 2026

| Measure | QuantEdge | Buy and hold | EMA crossover | Hold, same exposure |
|---|---|---|---|---|
| Total return | -1.5% | +4.0% | +0.5% | +0.3% |
| Yearly return (CAGR) | -0.6% | +1.7% | +0.2% | +0.1% |
| Win rate | 40% | – | 40% | – |
| Profit factor | 0.78 | – | 0.88 | – |
| Sharpe ratio | -0.46 | 0.20 | 0.07 | 0.14 |
| Sortino ratio | -0.66 | 0.29 | 0.10 | 0.21 |
| Largest drawdown | -3.0% | -15.2% | -7.5% | -1.4% |
| Average win | Rs 6,195 | – | Rs 23,362 | – |
| Average loss | Rs -5,310 | – | Rs -17,635 | – |
| Closed trades | 15 | 0 | 5 | 0 |
| Average exposure | 9% | 100% | 53% | 9% |
| Days invested | 38% | 100% | 53% | 100% |
| Costs paid | Rs 5,553 | Rs 709 | Rs 7,165 | Rs 82 |
| Worst day | -0.4% | -3.1% | -2.3% | -0.2% |
| Worst trade | -0.6% | – | -2.1% | – |
| Worst month | -0.8% | -11.2% | -5.4% | -1.0% |
| Months reaching target | 0 | 9 | 5 | 0 |
| Months tested | 30 | 30 | 30 | 30 |

## Could it be luck?

The average trade as a share of equity, with a 95% range from picking the same trades at random 10,000 times. Better than zero does not mean better than buying and holding. Added after the final test was opened. It changes no rule.

| Period | Closed trades | Average trade | 95% range | Reading |
|---|---|---|---|---|
| Training | 57 | +0.20% | +0.03% to +0.36% | Probably better than zero |
| Validation | 24 | +0.07% | -0.20% to +0.33% | Could be luck |
| Final test | 15 | -0.07% | -0.36% to +0.23% | Could be luck |

## Factor removal

`Value of the factor` is the full system's return minus the return without it.

### Development

| System | Total return | Sharpe ratio | Largest drawdown | Closed trades | Win rate | Value of the factor |
|---|---|---|---|---|---|---|
| All five factors | +14.2% | 0.84 | -3.5% | 81 | 54% | +0.0% |
| Without Trend strength | +11.3% | 0.75 | -3.0% | 77 | 49% | +2.9% |
| Without Momentum | +10.7% | 0.66 | -3.7% | 73 | 52% | +3.5% |
| Without Volatility regime | +12.8% | 0.75 | -4.0% | 81 | 53% | +1.4% |
| Without Volume confirmation | +12.7% | 0.73 | -2.9% | 84 | 52% | +1.5% |
| Without Overnight shock absorption | +11.7% | 0.68 | -4.5% | 95 | 51% | +2.5% |

### Final test

| System | Total return | Sharpe ratio | Largest drawdown | Closed trades | Win rate | Value of the factor |
|---|---|---|---|---|---|---|
| All five factors | -1.5% | -0.46 | -3.0% | 15 | 40% | +0.0% |
| Without Trend strength | -1.5% | -0.38 | -4.0% | 16 | 38% | +0.0% |
| Without Momentum | -0.2% | -0.08 | -1.7% | 9 | 44% | -1.3% |
| Without Volatility regime | -1.6% | -0.49 | -3.2% | 14 | 36% | +0.1% |
| Without Volume confirmation | -1.8% | -0.60 | -3.0% | 12 | 33% | +0.3% |
| Without Overnight shock absorption | -2.8% | -0.81 | -3.9% | 16 | 31% | +1.3% |

## Small changes, on validation data only

These judge fragility. None was adopted.

| Change | Total return | Sharpe ratio | Largest drawdown | Closed trades | Win rate |
|---|---|---|---|---|---|
| As designed | +1.9% | 0.47 | -2.6% | 24 | 46% |
| Thresholds at 25 | +2.3% | 0.55 | -2.6% | 28 | 46% |
| Thresholds at 30 | +1.6% | 0.39 | -2.6% | 27 | 44% |
| Thresholds at 40 | -0.1% | -0.01 | -3.7% | 23 | 39% |
| Thresholds at 45 | +0.3% | 0.08 | -3.1% | 20 | 40% |
| Stop at 1.5 ATR | +1.4% | 0.27 | -3.2% | 30 | 37% |
| Stop at 2.5 ATR | +3.4% | 0.98 | -1.5% | 20 | 60% |
| Target at 2 ATR | +2.4% | 0.64 | -1.6% | 30 | 60% |
| Target at 4 ATR | +5.0% | 1.26 | -1.3% | 16 | 50% |
| Trailing stop at 2.5 ATR | +3.4% | 0.96 | -2.0% | 24 | 46% |
| Double slippage | +1.0% | 0.25 | -2.6% | 25 | 44% |
| Triple slippage | +1.1% | 0.27 | -2.7% | 24 | 46% |

## Year by year, development period

| Year | Total return | Sharpe ratio | Largest drawdown | Closed trades | Win rate |
|---|---|---|---|---|---|
| 2015 | +0.0% | – | +0.0% | 0 | – |
| 2016 | +1.1% | 0.71 | -1.5% | 5 | 60% |
| 2017 | +4.0% | 1.77 | -1.7% | 12 | 67% |
| 2018 | +1.3% | 0.79 | -2.3% | 12 | 50% |
| 2019 | +0.6% | 0.37 | -1.7% | 9 | 44% |
| 2020 | +2.4% | 1.31 | -2.1% | 9 | 67% |
| 2021 | +3.0% | 1.57 | -1.3% | 9 | 67% |
| 2022 | -0.4% | -0.27 | -1.7% | 8 | 38% |
| 2023 | +2.8% | 1.90 | -1.1% | 10 | 60% |
| 2024 | +0.8% | 0.65 | -1.0% | 4 | 50% |

## Without our price corrections

| Period | Total return | Sharpe ratio | Largest drawdown | Closed trades | Win rate |
|---|---|---|---|---|---|
| Training | +3.0% | 0.24 | -5.5% | 60 | 42% |
| Validation | +2.1% | 0.45 | -3.2% | 19 | 47% |
| Final test | -2.2% | -0.70 | -3.1% | 12 | 25% |

## Risk limits reached

None in any period.

## Data cleaning

- Removed: unreadable date: 0
- Removed: repeated date: 0
- Removed: blank value: 0
- Removed: no shares traded: 5
- Removed: impossible prices: 0
- Removed: no index price to check against: 8
- Corrected: share split applied twice: 2
- Corrected: price contradicted by the index: 747
