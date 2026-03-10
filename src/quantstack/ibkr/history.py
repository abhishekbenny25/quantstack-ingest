from __future__ import annotations

import time
from datetime import date, datetime, time as timeValue, timedelta, timezone

import pandas as pd
from ibapi.contract import Contract

from ..loggingSetup import RunLogger
from ..models import AppConfig, DownloadBatch, QuarterWindow
from .client import HistoricalBar, IbkrClient


MAX_BATCH_RETRIES = 3
BATCH_RETRY_BACKOFF_SECONDS = 60


def buildQuarterWindows(symbol: str, startDate: date, endDateExclusive: date) -> list[QuarterWindow]:
    currentDate = startDate
    windows: list[QuarterWindow] = []
    while currentDate < endDateExclusive:
        quarter = ((currentDate.month - 1) // 3) + 1
        quarterStartMonth = (quarter - 1) * 3 + 1
        quarterStart = date(currentDate.year, quarterStartMonth, 1)
        if quarter == 4:
            quarterEnd = date(currentDate.year + 1, 1, 1)
        else:
            quarterEnd = date(currentDate.year, quarterStartMonth + 3, 1)

        windowStart = max(currentDate, quarterStart)
        windowEnd = min(endDateExclusive, quarterEnd)
        windows.append(
            QuarterWindow(
                symbol=symbol,
                quarterLabel=f"{quarterStart.year}Q{quarter}",
                startUtc=datetime.combine(windowStart, timeValue.min, tzinfo=timezone.utc),
                endUtcExclusive=datetime.combine(windowEnd, timeValue.min, tzinfo=timezone.utc),
            )
        )
        currentDate = windowEnd
    return windows


def buildDownloadBatches(window: QuarterWindow, chunkDurationDays: int) -> list[DownloadBatch]:
    batches: list[DownloadBatch] = []
    cursor = window.startUtc
    while cursor < window.endUtcExclusive:
        nextCursor = min(cursor + timedelta(days=chunkDurationDays), window.endUtcExclusive)
        durationDays = max(1, (nextCursor - cursor).days)
        batches.append(
            DownloadBatch(
                symbol=window.symbol,
                startUtc=cursor,
                endUtcExclusive=nextCursor,
                durationString=f"{durationDays} D",
            )
        )
        cursor = nextCursor
    return batches


def downloadQuarterFrame(
    client: IbkrClient,
    contract: Contract,
    window: QuarterWindow,
    config: AppConfig,
    runLogger: RunLogger,
) -> pd.DataFrame:
    chunkDurationDays = int(config.historicalChunkDuration.split()[0])
    bars: list[HistoricalBar] = []
    batches = buildDownloadBatches(window, chunkDurationDays)
    for batch in batches:
        endDateTime = batch.endUtcExclusive.strftime("%Y%m%d %H:%M:%S UTC")
        batchBars = _requestBatchWithRetry(client, contract, window, batch, endDateTime, config, runLogger)
        bars.extend(batchBars)

    frame = convertBarsToFrame(bars)
    frame = frame[(frame["timestamp"] >= pd.Timestamp(window.startUtc)) & (frame["timestamp"] < pd.Timestamp(window.endUtcExclusive))]
    frame = frame.drop_duplicates(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
    return frame


def convertBarsToFrame(bars: list[HistoricalBar]) -> pd.DataFrame:
    if not bars:
        frame = pd.DataFrame(columns=["timestamp", "Open", "High", "Low", "Close", "Volume"])
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
        frame["Volume"] = frame["Volume"].astype("int64")
        return frame

    records: list[dict] = []
    for bar in bars:
        timestamp = _parseHistoricalBarTimestamp(bar.timestampText)
        if bar.openPrice is None or bar.highPrice is None or bar.lowPrice is None or bar.closePrice is None:
            continue
        if timestamp.second != 0:
            timestamp = timestamp.replace(second=0, microsecond=0)
        records.append(
            {
                "timestamp": timestamp,
                "Open": float(bar.openPrice),
                "High": float(bar.highPrice),
                "Low": float(bar.lowPrice),
                "Close": float(bar.closePrice),
                "Volume": int(bar.volume),
            }
        )

    frame = pd.DataFrame.from_records(records, columns=["timestamp", "Open", "High", "Low", "Close", "Volume"])
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    frame["Volume"] = frame["Volume"].astype("int64")
    return frame


def _parseHistoricalBarTimestamp(timestampText: str) -> datetime:
    normalized = timestampText.strip()
    if normalized.isdigit():
        return datetime.fromtimestamp(int(normalized), tz=timezone.utc)
    try:
        parsed = datetime.strptime(normalized, "%Y%m%d  %H:%M:%S")
    except ValueError:
        parsed = datetime.strptime(normalized, "%Y%m%d %H:%M:%S")
    return parsed.replace(tzinfo=timezone.utc)


def _requestBatchWithRetry(
    client: IbkrClient,
    contract: Contract,
    window: QuarterWindow,
    batch: DownloadBatch,
    endDateTime: str,
    config: AppConfig,
    runLogger: RunLogger,
) -> list[HistoricalBar]:
    lastError: Exception | None = None
    for attempt in range(1, MAX_BATCH_RETRIES + 1):
        runLogger.info(
            f"[{window.symbol}][{window.quarterLabel}] Requesting {batch.startUtc.isoformat()} to {batch.endUtcExclusive.isoformat()} (attempt {attempt}/{MAX_BATCH_RETRIES})",
            event="historical_batch_started",
            symbol=window.symbol,
            quarter=window.quarterLabel,
            batchStart=batch.startUtc.isoformat(),
            batchEnd=batch.endUtcExclusive.isoformat(),
            attempt=attempt,
        )
        try:
            batchBars = client.requestHistoricalBars(
                contract=contract,
                endDateTime=endDateTime,
                durationString=batch.durationString,
                barSizeSetting="1 min",
                whatToShow=config.whatToShow,
                useRegularTradingHours=config.useRegularTradingHours,
                requestSpacingSeconds=config.requestSpacingSeconds,
                identicalRequestCooldownSeconds=config.identicalRequestCooldownSeconds,
                maxHistoricalRequestsPerTenMinutes=config.maxHistoricalRequestsPerTenMinutes,
            )
            runLogger.info(
                f"[{window.symbol}][{window.quarterLabel}] Received {len(batchBars)} bars for {batch.startUtc.date()} to {batch.endUtcExclusive.date()}",
                event="historical_batch_completed",
                symbol=window.symbol,
                quarter=window.quarterLabel,
                batchStart=batch.startUtc.isoformat(),
                batchEnd=batch.endUtcExclusive.isoformat(),
                rowCount=len(batchBars),
                attempt=attempt,
            )
            return batchBars
        except Exception as exc:
            lastError = exc
            if attempt >= MAX_BATCH_RETRIES:
                break
            runLogger.warning(
                f"[{window.symbol}][{window.quarterLabel}] Batch request failed on attempt {attempt}: {exc}. Backing off for {BATCH_RETRY_BACKOFF_SECONDS}s.",
                event="historical_batch_retry",
                symbol=window.symbol,
                quarter=window.quarterLabel,
                batchStart=batch.startUtc.isoformat(),
                batchEnd=batch.endUtcExclusive.isoformat(),
                attempt=attempt,
                error=str(exc),
            )
            time.sleep(BATCH_RETRY_BACKOFF_SECONDS)

    raise RuntimeError(
        f"Historical batch failed for {window.symbol} {window.quarterLabel} {batch.startUtc.isoformat()} to {batch.endUtcExclusive.isoformat()}: {lastError}"
    )
