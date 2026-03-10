# Project Context

You are helping build a Python market data ingestion pipeline.

Goal:
Create a tool that reads a ticker universe from CSV, downloads historical 1 minute OHLCV data from 2023-01-01 to 2026-01-01, stores it in quarterly parquet files, and then derives daily aggregates into a separate directory.

Universe CSV fields:
- symbol
- sectype
- currency
- exchange
- primaryExchange

Required behavior:

0. Load IBKR config from .env -- use .env.example as a key example. 
1. Load ticker universe from CSV
2. Build contracts from CSV fields
    - verify that market data exists for the date range requested (by checking headtimestamp)
    - if only a partial history is available, go from first available date through end
    - expect only US equities.
3. Download 1 minute data for each ticker
    - Store timestamps in UTC (tz-aware)
    - Only use regular trading hours
    - IBKR Trades Datatype
    - Log and skip empty bars
4. Save files as `YYYYQn-TICKER-1m.parquet` (eg. `data/intraday/AAPL/2023Q1-AAPL-1m.parquet`)
5. Create daily OHLCV aggregates from 1 minute data
    - compute this from the intraday source
    - date - for aggregation use an America/New_York boundary (this is the key value per file)
    - open = first in day
    - high = max of day
    - low = min of day
    - close = last in day
    - vol = sum of day
    - Make it so that when an update is run, it only updates on a row/row basis rather than a full rewrite.
        - key daily rows by date
        - on rerun upsert affected days only
        - replace existing rows if dates are recomputed
6. Store intraday and daily outputs in separate directories (eg. `data/daily/AAPL-1d.parquet`)
7. Skip existing files unless overwrite is requested
    - Validate date ranges
    - if a file exists but is incomplete, overwrite the whole quarter
8. Log progress and failures clearly
    - console logs to see progress
    - log into a .log file
    - one human readable log file per run `logs/runs/YYYYMMDD-HHMMSS.log`
    - one JSONL per run
        - time, level, event, ticker,  event/function paramters (savepath, rows modified, time taken, ...)
    - one persistent state file keyed by symbol + quarter
        - symbol, quarter, status, path, rowCount, lastUpdated, error

Parquet schema:
- timestamp (timestamp[ns, UTC])
- Open [float]
- High [float]
- Low [float]
- Close [float]
- Volume [int]


Preferred structure:
- modular functions
- clear separation between ingest, download, storage, and aggregation
- parquet output only
- code should be easy to extend later for additional frequencies

Constraints:
- python 
- do not use any third party packages for tws interaction (only ibapi)
- Use any other python packages.

Historical data pacing / rate limit policy:
- Respect IBKR historical data pacing conservatively.
- Start with only 1 in-flight historical data request at a time.
- Wait at least 1 second between launching new historical data requests.
- Do not resend an identical historical request within 15 seconds.
- Keep total historical requests well below IBKR pacing thresholds; target no more than 30 requests per 10 minutes unless testing proves a higher rate is stable.
- If IBKR returns pacing, throttling, or disconnect-related errors, back off, log the event, and retry later rather than continuing at the same rate.
- Favor correctness and connection stability over throughput.

Git commit message prefixes:
- feat - feature augmentation
- fix - bugfixes
- minor - small changes
- doc - documentation
- style - for style changes
- perf - performance changes
- test - adds or modifies tests
- context - changes to agent context

Style notes:
- Use lower camelCase for function/variable naming style (eg. myNewFunction)
- Use PascalCase for classes (eg. ParquetWriter)


Example paths:
- `data/intraday/AAPL/2023Q1-AAPL-1m.parquet`
- `data/daily/AAPL-1d.parquet`

Priorities:
- correctness
- resumability
- clean file organization
- simple, maintainable code