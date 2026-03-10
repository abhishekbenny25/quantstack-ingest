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
1. Load ticker universe from CSV
2. Build contracts from CSV fields
    - verify that market data exists for the date range requested (by checking headtimestamp)
3. Download 1 minute data for each ticker
4. Save files as `YYYYQ-TICKER-1m.parquet`
5. Store intraday and daily outputs in separate directories
6. Create daily OHLCV aggregates from 1 minute data
7. Skip existing files unless overwrite is requested
8. Log progress and failures clearly

Preferred structure:
- modular functions
- clear separation between ingest, download, storage, and aggregation
- parquet output only
- code should be easy to extend later for additional frequencies

Constraints:
- do not use any third party packages for tws interaction (only ibapi)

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