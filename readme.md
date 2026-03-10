# Quantstack-Ingest

This project requires IBKR Trader Workstation (TWS) to be installed, running, and API-accessible on the local machine before the demo can work. The demo connects to your local TWS session and will not run without it.

## Quick Start

1. Install the package:

```powershell
py -3 -m pip install -e .
```

2. Confirm your `.env` has valid IBKR connection settings:

```env
ibkrHost = "localhost"
ibkrPort = 7497 #This is the default host for paper trading
ibkrClient = 0 #any integer.
```

3. Optional: verify the API handshake before a full run:

```powershell
py -3 scripts\probe_ibkr.py
```

4. Run the demo:

```powershell
py -3 demos\ingestDemo.py
```

## What The Demo Does

The demo currently runs:
- collects 1m bars from "QQQ" because `symbolFilter="QQQ"`
- from `2025-10-01`
- through the present day because `endDateExclusive=None`

Approximate runtime is 4 minutes. 

## Change The Demo Inputs

Edit [scripts/demo.py](C:/Users/abhis/Documents/0000 - Important/Python/codex-demo-quantstack/scripts/demo.py).

The key arguments are:

```python
runIngestion(
    projectRoot=projectRoot,
    startDate=date(2025, 7, 1),
    endDateExclusive=None,
    symbolFilter=None,
)
```

Meaning:
- `startDate=date(2025, 7, 1)` sets the first requested date
- `endDateExclusive=None` means run through the present day
- `symbolFilter=None` means run all tickers in `tickerUniverse.csv`

Examples:
- one ticker only: `symbolFilter="AAPL"`
- fixed window: `endDateExclusive=date(2026, 1, 1)`
- all tickers for a shorter range: keep `symbolFilter=None` and adjust the dates

## IBKR Config

Connection settings come from `.env` in the repo root.

Current keys:

```env
ibkrHost = "localhost"
ibkrPort = 7497
ibkrClient = 7
```

## Outputs

Intraday parquet files:

```text
data/intraday/<SYMBOL>/YYYYQn-<SYMBOL>-1m.parquet
```

Daily parquet files:

```text
data/daily/<SYMBOL>-1d.parquet
```

State file:

```text
data/state/historyState.json
```

Run logs:

```text
logs/runs/YYYYMMDD-HHMMSS.log
logs/runs/YYYYMMDD-HHMMSS.jsonl
```

## Notes

- Daily aggregates exclude the current New York trading day, so mid-session runs do not write partial daily bars.
- Existing valid quarter files are skipped unless overwrite is enabled in code or config.
