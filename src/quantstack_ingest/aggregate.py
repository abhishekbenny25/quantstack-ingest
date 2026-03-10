from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from .storage.parquetStore import readDailyParquet, writeDailyParquet


NEW_YORK_TZ = ZoneInfo("America/New_York")


def updateDailyAggregate(intradayFrame: pd.DataFrame, dailyFilePath) -> int:
    if intradayFrame.empty:
        return 0

    aggregateInput = intradayFrame.copy()
    aggregateInput["date"] = aggregateInput["timestamp"].dt.tz_convert("America/New_York").dt.date

    currentNewYorkDate = datetime.now(NEW_YORK_TZ).date()
    aggregateInput = aggregateInput[aggregateInput["date"] < currentNewYorkDate]
    if aggregateInput.empty:
        return 0

    dailyFrame = (
        aggregateInput.groupby("date", as_index=False)
        .agg(
            Open=("Open", "first"),
            High=("High", "max"),
            Low=("Low", "min"),
            Close=("Close", "last"),
            Volume=("Volume", "sum"),
        )
        .sort_values("date")
        .reset_index(drop=True)
    )

    existing = readDailyParquet(dailyFilePath)
    if existing.empty:
        merged = dailyFrame
    else:
        existing = existing[~existing["date"].isin(dailyFrame["date"])]
        merged = pd.concat([existing, dailyFrame], ignore_index=True).sort_values("date").reset_index(drop=True)

    writeDailyParquet(dailyFilePath, merged)
    return len(dailyFrame)
