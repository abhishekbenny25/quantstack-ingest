from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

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


def runIngestion(projectRoot: Path) -> None:
    config = loadConfig(projectRoot)
    runLogger = createRunLogger(config.logsDir)
    stateStore = StateStore(config.statePath)

    universeRows = loadUniverse(config.universePath, config.symbolFilter)
    runLogger.info(
        f"Loaded ticker universe with {len(universeRows)} symbol(s).",
        event="universe_loaded",
        symbolCount=len(universeRows),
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
