# This is a test of codex as an agentic coding tool.

The objective of this project is to create a tool that downloads historical data from a ticker universe in a .csv file using codex.

It will: 
0) Ingest a ticker Universe (+ contract details)
1) download 1min OHLCV data from 2023-01-01 to 2026-01-01 into parquet files 
    - Partitioned by ticker and calendar quarter
    - Files named "YYYYQ-TICKER-1m.parquet"
    - Example: "202501-AAPL-1m.parquet"
2) create day aggregates and store it in another directory.
    - Not partitioned
    - Files named "Ticker-1d.parquet"
