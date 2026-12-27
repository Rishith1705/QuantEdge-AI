# AI log

**Tool:** Claude Code (Anthropic). It wrote the code, tests, charts and first drafts of the documents from our project brief. The brief set the product, the five factors, the weights, the thresholds and the risk limits.

## What the AI got wrong

| Problem | How it was found | Fix |
|---|---|---|
| Its price cleaning skipped special weekend sessions. A false open on 14 Nov 2020 triggered a stop that never really happened | One day lost 1.5%, which should not happen when a trade risks 0.5% | Days with no index price are removed and counted |
| The Run backtest button crashed | An automated test pressed it | A naming clash was fixed |
| Company lookup found nothing for a full question such as "is tcs good" | Trying real questions against the live search | Common question words are removed before searching |
| Company lookup showed "no match" for a single letter such as "H" | We typed one letter | The box now suggests companies from NSE's official list while typing |
| The first "locked" fingerprint covered settings and prices, but not the trading code | Review before locking | The code is now part of the fingerprint |

## What was accepted

- Checking every ETF price against the index, after finding 160 days that opened more than 4% away from the last close
- Assuming the stop was hit first when a candle touches both levels
- Adding a benchmark with the same average exposure, because the system is mostly in cash

## What was rejected or changed

- Trading on raw Yahoo prices: false highs and lows made the 2021 average range about four times too large
- Changing the target or stop because they looked better on validation
- Any change after seeing the final test
- Presenting confidence as a chance of profit. It only measures how strongly the factors agree

## How it was checked

Automated tests cover the factors, decisions, sizing, stops, targets, costs, risk limits and accounting. Several change or remove future prices and confirm that past results stay the same. Others open every dashboard page.
