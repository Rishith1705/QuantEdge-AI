# Demo walkthrough (about 4 minutes)

Start with `streamlit run app.py`, and load the page once before presenting.

| Step | Page | Show |
|---|---|---|
| 1 | Dashboard | The final-test result comes first: −1.5%, against +4.0% for buy and hold |
| 2 | Data explorer | Turn on "Only corrected days". This fund's recorded opening prices are often wrong, so we check them against the index |
| 3 | Five-factor analysis | The five scores for the latest day, and how they add up. Type a company, such as "tcs", to score it the same way |
| 4 | Trading signals | 1 Dec 2026: a BUY with its reason, entry, stop-loss, take-profit and share count |
| 5 | Trading signals | "Why were other trades rejected?" |
| 6 | Backtesting | Run a backtest. The lab stops in July 2024, so nobody can tune on the final test |
| 7 | Performance analytics | Buy and hold, EMA crossover, and "Could it be luck?" |
| 8 | Performance analytics | "What was each factor worth?" OSA helped in both periods, on few trades |
| 9 | Risk management | Limits, the largest drawdown, and why the 2% target was never reached |
| 10 | Company lookup | Type "tcs" and pick it from the suggestions. Show its history, our rules' trades, and the warning that this is not advice. Needs the internet |
| 11 | Methodology & AI log | Limits, and what the AI got wrong |

## Easy live changes

After any of these, `python run.py report` refuses to run until you lock again. That is the lock working.

- **Thresholds, weights or stops:** try them in the Backtesting page, or edit `config.py`.
- **Trailing stop:** set `trail_atr = 2.5` in `config.py`.
- **A new rule:** add an `if` with an objection in `decide()`, in `engine/decision_engine.py`. The reason then appears in the dashboard.
