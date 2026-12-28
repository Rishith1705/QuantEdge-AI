# QuantEdge AI

**Five factors. One decision. Explainable trading intelligence.**

QuantEdge scores an Indian index fund (NIFTYBEES, NSE) on five factors each day, decides to **BUY, SELL or STAY OUT**, and explains why. Built for the Dumroo Hackathon 2026, Problem 1. Historical simulation only: no broker connection and no real money.

![Dashboard](docs/pages/1-dashboard.png)

Search for any NSE company to see its past and score it on the same five factors:

| Company lookup | Five-factor analysis |
|---|---|
| ![Company lookup showing TCS](docs/pages/9-company-lookup.png) | ![Five-factor scores for TCS](docs/pages/10-company-factors.png) |

[See every page](docs/pages)

## The result

| After costs | Training 2015–Mar 2022 | Validation to Jul 2024 | **Final test to Dec 2026** |
|---|---|---|---|
| QuantEdge | +12.1% | +1.9% | **−1.5%** |
| Buy and hold | +104.8% | +59.0% | +4.0% |
| EMA crossover | +126.8% | +41.5% | +0.5% |
| QuantEdge's largest drawdown | −3.5% | −2.6% | −3.0% |
| Buy and hold's largest drawdown | −36.3% | −14.5% | −15.2% |

**We found no proven edge.** The system kept losses small, mostly by holding about 90% cash. Our original factor, Overnight Shock Absorption, improved the return in both the development period (+2.5 points) and the final test (+1.3), but the final test has only 15 trades. Its average trade was −0.07% of equity, with a 95% range from −0.36% to +0.23%, so the result could be luck either way.

## Why these five factors

| Factor | Why we chose it |
|---|---|
| Trend strength | Rising markets often keep rising for a while |
| Momentum | Checks that the move still has speed |
| Volatility regime | Wild markets hit stops more often, so we hold back |
| Volume confirmation | A move many people traded is more believable |
| Overnight shock absorption (our own) | How buyers respond to a surprise open shows real demand |

The [method page](docs/METHODOLOGY.md) shows what each one added.

## Run it

Needs Python 3.11 or newer. Price data is included.

```
python -m venv .venv
.venv\Scripts\activate            # Mac or Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Open http://127.0.0.1:8501. If a chart fails to load right after startup, refresh the page.

| Command | What it does |
|---|---|
| `python -m pytest` | Runs all tests, in about 20 seconds |
| `python run.py report` | Repeats every experiment and rewrites `reports/`, in about 5 seconds |
| `python run.py refresh` | Downloads newer prices. This breaks the final-test lock |
| `python run.py lock` | Freezes the rules, code and data again |

The **Company lookup** page tries the same rules on any NSE company, and **Five-factor analysis** can score one too. It suggests names as you type, from a saved copy of NSE's official list. Prices need the internet, and the page is for exploring only: our tested result is for NIFTYBEES.

## How it works

```mermaid
flowchart LR
    A[Yahoo Finance or your CSV] --> B[Clean and check<br/>data/]
    B --> C[Five factors<br/>factors/]
    C --> D[Decision and reason<br/>engine/]
    D --> E[Day-by-day backtest<br/>backtesting/]
    F[Loss limits<br/>risk/] --> E
    E --> G[Dashboard<br/>dashboard/]
    E --> H[Reports<br/>reports/]
```

Data flows one way. We clean the prices, score five factors, make a decision, then simulate the trade under the risk limits. The dashboard sits on top: it shows results and can run experiments, but it contains no trading rules. So a rule can change without touching the screens, and the rules can be tested without opening the app.

Today's trade always uses yesterday's decision and fills at today's open. Tests change future prices and check that past results stay the same.

| To change | Edit |
|---|---|
| Weights, thresholds, stops, risk limits, costs | `config.py` |
| A factor's formula | its file in `factors/` |
| When to buy or sell | `engine/decision_engine.py` |
| The wording of explanations | `engine/signal_explainer.py` |
| Order fills and charges | `backtesting/execution.py` |

## Read more

- [Backtest report](reports/BACKTEST_REPORT.md): all metrics, benchmarks, factor removal and risk results
- [Method and formulas](docs/METHODOLOGY.md), including the OSA factor
- [Limits and what we left out](docs/LIMITS.md)
- [AI log](docs/AI_LOG.md)
- [One-page summary](docs/one-page.pdf)
- [Demo walkthrough](docs/DEMO.md)
