from __future__ import annotations

from pathlib import Path


def getIntradayFilePath(dataDir: Path, symbol: str, quarterLabel: str) -> Path:
    return dataDir / "intraday" / symbol / f"{quarterLabel}-{symbol}-1m.parquet"


def getDailyFilePath(dataDir: Path, symbol: str) -> Path:
    return dataDir / "daily" / f"{symbol}-1d.parquet"


def ensureParentDirectory(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
