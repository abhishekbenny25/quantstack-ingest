from __future__ import annotations

from datetime import date, datetime, time, timezone

from ibapi.contract import Contract

from .client import IbkrClient


def getEffectiveStartUtc(
    client: IbkrClient,
    contract: Contract,
    requestedStartDate: date,
    whatToShow: str,
    requestSpacingSeconds: float,
    identicalRequestCooldownSeconds: float,
    maxHistoricalRequestsPerTenMinutes: int,
) -> datetime:
    headTimestamp = client.requestHeadTimestamp(
        contract=contract,
        whatToShow=whatToShow,
        requestSpacingSeconds=requestSpacingSeconds,
        identicalRequestCooldownSeconds=identicalRequestCooldownSeconds,
        maxHistoricalRequestsPerTenMinutes=maxHistoricalRequestsPerTenMinutes,
    )
    headDateTime = parseIbkrTimestamp(headTimestamp)
    requestedStartUtc = datetime.combine(requestedStartDate, time.min, tzinfo=timezone.utc)
    return max(headDateTime, requestedStartUtc)


def parseIbkrTimestamp(timestampText: str) -> datetime:
    normalized = timestampText.strip()
    if normalized.isdigit():
        return datetime.fromtimestamp(int(normalized), tz=timezone.utc)
    return datetime.strptime(normalized, "%Y%m%d %H:%M:%S").replace(tzinfo=timezone.utc)
