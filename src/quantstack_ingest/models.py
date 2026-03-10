from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    ibkrHost: str
    ibkrPort: int
    ibkrClientId: int
    universePath: Path
    dataDir: Path
    logsDir: Path
    statePath: Path
    startDate: date
    endDateExclusive: date
    overwrite: bool
    symbolFilter: str | None
    requestSpacingSeconds: float
    identicalRequestCooldownSeconds: float
    maxHistoricalRequestsPerTenMinutes: int
    historicalChunkDuration: str
    whatToShow: str
    useRegularTradingHours: bool


@dataclass(frozen=True)
class UniverseRow:
    symbol: str
    sectype: str
    currency: str
    exchange: str
    primaryExchange: str


@dataclass(frozen=True)
class QuarterWindow:
    symbol: str
    quarterLabel: str
    startUtc: datetime
    endUtcExclusive: datetime


@dataclass(frozen=True)
class DownloadBatch:
    symbol: str
    startUtc: datetime
    endUtcExclusive: datetime
    durationString: str


@dataclass
class StateRecord:
    symbol: str
    quarter: str
    status: str
    path: str
    rowCount: int
    lastUpdated: str
    error: str | None = None
