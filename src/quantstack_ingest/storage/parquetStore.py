from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from .paths import ensureParentDirectory


INTRADAY_COLUMNS = ["timestamp", "Open", "High", "Low", "Close", "Volume"]
DAILY_COLUMNS = ["date", "Open", "High", "Low", "Close", "Volume"]


def validateIntradayFile(filePath: Path, startUtc: datetime, endUtcExclusive: datetime) -> bool:
    if not filePath.exists():
        return False

    frame = pd.read_parquet(filePath)
    if frame.empty or list(frame.columns) != INTRADAY_COLUMNS:
        return False

    if str(frame["timestamp"].dtype) != "datetime64[ns, UTC]":
        return False

    minTimestamp = frame["timestamp"].min()
    maxTimestamp = frame["timestamp"].max()
    if pd.isna(minTimestamp) or pd.isna(maxTimestamp):
        return False

    startTolerance = pd.Timestamp(startUtc + timedelta(days=7))
    endTolerance = pd.Timestamp(endUtcExclusive - timedelta(days=7))
    if minTimestamp > startTolerance:
        return False
    if maxTimestamp < endTolerance:
        return False

    return frame["timestamp"].is_monotonic_increasing


def getIntradayRowCount(filePath: Path) -> int:
    frame = pd.read_parquet(filePath, columns=["timestamp"])
    return len(frame)


def writeIntradayParquet(filePath: Path, frame: pd.DataFrame) -> None:
    ensureParentDirectory(filePath)
    tempPath = filePath.with_suffix(".tmp.parquet")
    frame.to_parquet(tempPath, index=False)
    tempPath.replace(filePath)


def readDailyParquet(filePath: Path) -> pd.DataFrame:
    if not filePath.exists():
        return pd.DataFrame(columns=DAILY_COLUMNS)
    return pd.read_parquet(filePath)


def writeDailyParquet(filePath: Path, frame: pd.DataFrame) -> None:
    ensureParentDirectory(filePath)
    tempPath = filePath.with_suffix(".tmp.parquet")
    frame.to_parquet(tempPath, index=False)
    tempPath.replace(filePath)
