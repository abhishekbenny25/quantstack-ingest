from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Final

from .aggregate import updateDailyAggregate
from .config import loadConfig
from .ibkr.availability import getEffectiveStartUtc
from .ibkr.client import IbkrClient
from .ibkr.contracts import buildContract
from .ibkr.history import buildQuarterWindows, downloadQuarterFrame
from .loggingSetup import createRunLogger
from .storage.parquetStore import getIntradayRowCount, validateIntradayFile, writeIntradayParquet
from .storage.paths import getDailyFilePath, getIntradayFilePath
from .storage.stateStore import StateStore
from .universe import loadUniverse


USE_CONFIG_SYMBOL_FILTER: Final = object()


def runIngestion(
    projectRoot: Path,
    startDate: date | None = None,
    endDateExclusive: date | None = None,
    symbolFilter: str | None | object = USE_CONFIG_SYMBOL_FILTER,
    overwrite: bool | None = None,
) -> None:
    config = loadConfig(projectRoot)
    shouldReplaceConfig = any(value is not None for value in [startDate, endDateExclusive, overwrite]) or symbolFilter is not USE_CONFIG_SYMBOL_FILTER
    if shouldReplaceConfig:
        config = replace(
            config,
            startDate=startDate if startDate is not None else config.startDate,
            endDateExclusive=endDateExclusive if endDateExclusive is not None else config.endDateExclusive,
            symbolFilter=config.symbolFilter if symbolFilter is USE_CONFIG_SYMBOL_FILTER else symbolFilter,
            overwrite=overwrite if overwrite is not None else config.overwrite,
        )

    runLogger = createRunLogger(config.logsDir)
    stateStore = StateStore(config.statePath)

    universeRows = loadUniverse(config.universePath, config.symbolFilter)
    runLogger.info(
        f"Loaded ticker universe with {len(universeRows)} symbol(s).",
        event="universe_loaded",
        symbolCount=len(universeRows),
        symbolFilter=config.symbolFilter,
        startDate=config.startDate.isoformat(),
        endDateExclusive=config.endDateExclusive.isoformat(),
    )

    client = IbkrClient()
    client.connectAndStart(config.ibkrHost, config.ibkrPort, config.ibkrClientId)
    runLogger.info(
        f"Connected to IBKR at {config.ibkrHost}:{config.ibkrPort} with client id {config.ibkrClientId}.",
        event="ibkr_connected",
    )

    try:
        for universeRow in universeRows:
            contract = buildContract(universeRow)
            effectiveStartUtc = getEffectiveStartUtc(
                client=client,
                contract=contract,
                requestedStartDate=config.startDate,
                whatToShow=config.whatToShow,
                requestSpacingSeconds=config.requestSpacingSeconds,
                identicalRequestCooldownSeconds=config.identicalRequestCooldownSeconds,
                maxHistoricalRequestsPerTenMinutes=config.maxHistoricalRequestsPerTenMinutes,
            )
            effectiveStartDate = effectiveStartUtc.date()
            runLogger.info(
                f"[{universeRow.symbol}] Effective start date is {effectiveStartDate.isoformat()}",
                event="effective_start_resolved",
                symbol=universeRow.symbol,
                effectiveStart=effectiveStartUtc.isoformat(),
            )

            quarterWindows = buildQuarterWindows(
                symbol=universeRow.symbol,
                startDate=effectiveStartDate,
                endDateExclusive=config.endDateExclusive,
            )

            for window in quarterWindows:
                intradayFilePath = getIntradayFilePath(config.dataDir, universeRow.symbol, window.quarterLabel)
                dailyFilePath = getDailyFilePath(config.dataDir, universeRow.symbol)

                if not config.overwrite and validateIntradayFile(intradayFilePath, window.startUtc, window.endUtcExclusive):
                    existingRowCount = getIntradayRowCount(intradayFilePath)
                    runLogger.info(
                        f"[{universeRow.symbol}][{window.quarterLabel}] Existing quarter is valid, skipping.",
                        event="quarter_skipped_existing",
                        symbol=universeRow.symbol,
                        quarter=window.quarterLabel,
                        path=str(intradayFilePath),
                        rowCount=existingRowCount,
                    )
                    stateStore.mark(universeRow.symbol, window.quarterLabel, "completed", str(intradayFilePath), existingRowCount)
                    continue

                try:
                    frame = downloadQuarterFrame(client, contract, window, config, runLogger)
                    if frame.empty:
                        runLogger.warning(
                            f"[{universeRow.symbol}][{window.quarterLabel}] No bars returned.",
                            event="quarter_empty",
                            symbol=universeRow.symbol,
                            quarter=window.quarterLabel,
                        )
                        stateStore.mark(universeRow.symbol, window.quarterLabel, "empty", str(intradayFilePath), 0)
                        continue

                    writeIntradayParquet(intradayFilePath, frame)
                    updatedDays = updateDailyAggregate(frame, dailyFilePath)
                    stateStore.mark(universeRow.symbol, window.quarterLabel, "completed", str(intradayFilePath), len(frame))
                    runLogger.info(
                        f"[{universeRow.symbol}][{window.quarterLabel}] Wrote {len(frame)} rows and updated {updatedDays} daily row(s).",
                        event="quarter_completed",
                        symbol=universeRow.symbol,
                        quarter=window.quarterLabel,
                        path=str(intradayFilePath),
                        rowCount=len(frame),
                        updatedDays=updatedDays,
                    )
                except Exception as exc:
                    stateStore.mark(universeRow.symbol, window.quarterLabel, "failed", str(intradayFilePath), 0, str(exc))
                    runLogger.error(
                        f"[{universeRow.symbol}][{window.quarterLabel}] Failed: {exc}",
                        event="quarter_failed",
                        symbol=universeRow.symbol,
                        quarter=window.quarterLabel,
                        error=str(exc),
                    )
                    raise
    finally:
        client.disconnectAndStop()
        runLogger.info(
            f"Run finished at {datetime.now(timezone.utc).isoformat()}",
            event="run_finished",
        )
