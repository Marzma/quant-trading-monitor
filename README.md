# Quant Trading Monitor

Track daily moving averages, queue technical alerts, and compare trading rules against buy-and-hold returns. The dashboard runs locally and uses AAPL and MSFT as examples. No brokerage account is required. The software cannot place orders.

## Quick start

Use Python 3.11–3.13. Run these commands from the project directory on macOS or Linux.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python refresh.py
python alerts.py
```

Open `dashboard.html` locally after the refresh. Run the last two commands again after each session to check for new signals.

## Daily monitoring

- **refresh.py** downloads adjusted daily prices and GBPUSD rates from Yahoo Finance into `daily/`. Quotes can be delayed or unavailable. Check data usage terms and the last session date before interpreting results.
- **watch.py** builds `dashboard.html` from cached prices. The dashboard always shows 20- and 50-session simple moving averages.
- **alerts.py** sets a baseline on first use. Later runs queue only new changes in `daily/alerts.json`. An external sender can acknowledge a delivered event with `python alerts.py --sent EVENT_ID MESSAGE_ID`. No mail service, credentials, or scheduler is included.

## Configure a watchlist

Create an optional `local.json` in the project directory to replace the examples. Use USD tickers or sterling-denominated London tickers ending in `.L`. Local settings, generated reports, price caches, and alert history are excluded from version control.

```json
{"IBM":["MACD","RSI","BB"],"SPY":["BREAK","MA5-20","MA20-50","MA50-200"]}
```

| Rule | Entry | Exit |
| --- | --- | --- |
| MACD | 12/26 EMA difference crosses above its 9-session signal line | Crosses below |
| RSI | 14-session RSI falls below 30 | Recovers to 50 or higher |
| BB | Close below the lower 20-session Bollinger Band, two standard deviations from the mean | Close at or above the mean |
| BREAK | Close above the previous 10-session closing high | Close below the previous 5-session closing low |
| MA | Short average reaches or exceeds the long average | Short average falls below the long average |

## Backtests

Run these commands after downloading the data. Backtests compare predefined rules independently of the alert selection.

| Command | Output | Question |
| --- | --- | --- |
| `python compare.py` | `comparison.html` and CSV | Which rule led over the full sample and trailing year? |
| `python month.py` | `monthly.csv` | How often did each rule beat holding over 21 sessions? |
| `python year.py` | `annual.html` and three CSV files | How did immediate entry, waiting for a signal, and active trading compare? |

Simulations use GBP returns, next-session closing prices, and a 0.15% cost per side. Monthly and annual tests sell at the end of each window. The full-sample comparison marks open positions to market. Overlapping windows share observations. Historical results do not predict future returns.

## London Breakout example

Download `gbpusd.csv` from the [upstream data directory](https://github.com/je-suis-tm/quant-trading/tree/611b73f2c3f577ac5b28aaa19ac8c43d3236c7a5/data), place it next to `run_london.py`, and run `python run_london.py` to export charts and simulated signals.

## Attribution

This project builds on [je-suis-tm/quant-trading](https://github.com/je-suis-tm/quant-trading/tree/611b73f2c3f577ac5b28aaa19ac8c43d3236c7a5). The adapted London Breakout example changes file paths, pandas indexing, and chart exports. Additions include the multi-symbol dashboard, local alert queue, and rolling backtests. See the [Apache License 2.0](LICENSE).
