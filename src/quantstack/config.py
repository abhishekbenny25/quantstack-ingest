from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv

from .models import AppConfig


def loadConfig(projectRoot: Path) -> AppConfig:
    dotenvPath = projectRoot / ".env"
    load_dotenv(dotenv_path=dotenvPath if dotenvPath.exists() else None)

    ibkrHost = _getEnvValue(["IBKR_HOST", "ibkrHost"], "127.0.0.1").strip().strip('"')
    ibkrPort = int(_getEnvValue(["IBKR_PORT", "ibkrPort"], "7497").strip().strip('"'))
    ibkrClientId = int(_getEnvValue(["IBKR_CLIENT_ID", "ibkrClient"], "7").strip().strip('"'))

    universePath = projectRoot / os.getenv("UNIVERSE_PATH", "tickerUniverse.csv")
    dataDir = projectRoot / os.getenv("DATA_DIR", "data")
    logsDir = projectRoot / os.getenv("LOGS_DIR", "logs")
    statePath = projectRoot / os.getenv("STATE_PATH", "data/state/historyState.json")

    startDate = date.fromisoformat(os.getenv("START_DATE", "2023-01-01"))
    endDateExclusiveText = os.getenv("END_DATE_EXCLUSIVE")
    endDateExclusive = date.fromisoformat(endDateExclusiveText) if endDateExclusiveText else _getDefaultEndDateExclusive()

    overwrite = os.getenv("OVERWRITE", "false").lower() == "true"
    symbolFilter = os.getenv("SYMBOL_FILTER", "AAPL").strip() or None

    requestSpacingSeconds = float(os.getenv("REQUEST_SPACING_SECONDS", "1.0"))
    identicalRequestCooldownSeconds = float(os.getenv("IDENTICAL_REQUEST_COOLDOWN_SECONDS", "15.0"))
    maxHistoricalRequestsPerTenMinutes = int(os.getenv("MAX_HISTORICAL_REQUESTS_PER_TEN_MINUTES", "30"))
    historicalChunkDuration = os.getenv("HISTORICAL_CHUNK_DURATION", "7 D")
    whatToShow = os.getenv("WHAT_TO_SHOW", "TRADES")
    useRegularTradingHours = os.getenv("USE_REGULAR_TRADING_HOURS", "true").lower() == "true"

    return AppConfig(
        ibkrHost=ibkrHost,
        ibkrPort=ibkrPort,
        ibkrClientId=ibkrClientId,
        universePath=universePath,
        dataDir=dataDir,
        logsDir=logsDir,
        statePath=statePath,
        startDate=startDate,
        endDateExclusive=endDateExclusive,
        overwrite=overwrite,
        symbolFilter=symbolFilter,
        requestSpacingSeconds=requestSpacingSeconds,
        identicalRequestCooldownSeconds=identicalRequestCooldownSeconds,
        maxHistoricalRequestsPerTenMinutes=maxHistoricalRequestsPerTenMinutes,
        historicalChunkDuration=historicalChunkDuration,
        whatToShow=whatToShow,
        useRegularTradingHours=useRegularTradingHours,
    )


def _getEnvValue(keys: list[str], defaultValue: str) -> str:
    for key in keys:
        value = os.getenv(key)
        if value is not None:
            return value
    return defaultValue


def _getDefaultEndDateExclusive() -> date:
    return date.today() + timedelta(days=1)
