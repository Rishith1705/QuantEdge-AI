# Five-factor NIFTY trading system

Weighs five factors each day, then decides to **buy, sell or stay out** of NIFTY 50 futures, with a reason every time. Dumroo Hackathon 2026, Problem 1. Simulated money only.

**Result:** +11.5% on the design years (2016–2023), then **−4.6% on sealed years (2024–2026)** that were opened only after the rules were frozen. NIFTY, after the same carry cost, returned +0.2% over the sealed years. We found no reliable edge, and the report shows how we know.

## Run it

Needs Python 3.11 or newer. The data is included, so no internet or API key is needed after installing.

```
pip install -r requirements.txt
python -m unittest                        # 19 tests, a few seconds
python -m fivefactor final                # full backtest, about half a minute
```

Then open `report/index.html`.

| Command | What it does |
|---|---|
| `python -m fivefactor explain 2024-12-05` | Why it bought, sold or stayed out after that day's close |
| `python -m fivefactor design` | Backtest the design years only, for trying ideas |
| `python -m fivefactor seal` | Freeze the rules and data |
| `python -m fivefactor final` | Open the sealed years. Refuses if anything changed since the seal |
| `python -m fivefactor download` | Refresh the data. This breaks the seal |

## The five factors

Each scores from −1 (sell) to +1 (buy), using only data known at that day's close.

| Factor | Idea | Why we chose it |
|---|---|---|
| `trend` | Six-month move against normal volatility | Markets that have been rising often keep rising |
| `fear` | India VIX minus the volatility that really happened | When insurance is expensive, bad news is already priced in |
| `rupee` | Rupee's 20-day move against the dollar | A falling rupee often means foreign money is leaving |
| `dip` | Last week's move, reversed | Short-term moves often overshoot |
| `curiosity` | **Our own.** How unusually many people are reading Wikipedia's pages on crashes, bear markets, financial crises and recessions | People look up what worries them before they act on it |

## The rules

- **Decide:** average the five scores. Buy at +0.20 or more, sell at −0.35 or less, and only if at least 3 of 5 factors agree. Otherwise stay out.
- **Trade:** at the next day's open. Leave when conviction changes sign or the stop is hit.
- **Size:** hitting the stop (2 × average daily range) should cost 1% of equity. Borrowing is capped at 1.5 × equity.
- **Target:** 1% a month. Once reached, no new trades that month and a tighter stop on the open one.
- **Limits:** out for the month at −3%. Shut down for good at −12% from the peak.
- **Costs:** 0.05% each way, plus 5% a year for holding a long future.

## Where things are

| File | Job |
|---|---|
| `fivefactor/config.py` | Every number above. Start here to change behaviour |
| `fivefactor/data.py` | Download, clean, and delay each source to when it was really available |
| `fivefactor/factors.py` | The five factors |
| `fivefactor/engine.py` | Scores to decision and reason |
| `fivefactor/risk.py` | Position size and limits |
| `fivefactor/backtest.py` | Day-by-day simulation |
| `fivefactor/research.py` | Factor removal, wrong-date test, stress tests |
| `fivefactor/seal.py` | Freezes the rules and logs every opening |
| `docs/one-page.pdf` | Design, limits, what we left out, AI log |

Data: Yahoo Finance (NIFTY 50, India VIX, USD/INR) and Wikimedia page views.
