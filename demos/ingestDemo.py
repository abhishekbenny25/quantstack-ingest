from __future__ import annotations

from datetime import date
from pathlib import Path

from quantstack_ingest.ingest import runIngestion


def main() -> None:
    projectRoot = Path(__file__).resolve().parents[1]
    runIngestion(
        projectRoot=projectRoot,
        startDate=date(2025, 10, 1),
        endDateExclusive=None,  # None means run through the present day.
        symbolFilter="QQQ",  # None means all tickers in tickerUniverse.csv.
    )


if __name__ == "__main__":
    main()
