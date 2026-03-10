from __future__ import annotations

import queue
import threading
import time
from collections import deque
from dataclasses import dataclass

from ibapi.client import EClient
from ibapi.contract import Contract
from ibapi.wrapper import EWrapper


@dataclass
class HistoricalBar:
    timestampText: str
    openPrice: float
    highPrice: float
    lowPrice: float
    closePrice: float
    volume: int


class IbkrClient(EWrapper, EClient):
    def __init__(self) -> None:
        EClient.__init__(self, self)
        self._nextRequestId: int | None = None
        self._requestIdReady = threading.Event()
        self._thread: threading.Thread | None = None
        self._headTimestampQueues: dict[int, queue.Queue] = {}
        self._historicalQueues: dict[int, queue.Queue] = {}
        self._errorQueues: dict[int, queue.Queue] = {}
        self._requestTimes: deque[float] = deque()
        self._requestKeys: dict[str, float] = {}
        self._lock = threading.Lock()

    def connectAndStart(self, host: str, port: int, clientId: int) -> None:
        self.connect(host, port, clientId)
        self._thread = threading.Thread(target=self.run, daemon=True)
        self._thread.start()
        if not self._requestIdReady.wait(timeout=10):
            raise TimeoutError("IBKR nextValidId was not received.")

    def disconnectAndStop(self) -> None:
        if self.isConnected():
            self.disconnect()
        if self._thread is not None:
            self._thread.join(timeout=2)

    def nextValidId(self, orderId: int) -> None:
        self._nextRequestId = orderId
        self._requestIdReady.set()

    def error(self, reqId, errorTime, errorCode, errorString, advancedOrderReject="") -> None:
        errorPayload = {
            "reqId": reqId,
            "errorTime": errorTime,
            "errorCode": errorCode,
            "errorString": errorString,
            "advancedOrderReject": advancedOrderReject,
        }
        queueRef = self._errorQueues.get(reqId)
        if queueRef is not None:
            queueRef.put(errorPayload)

    def headTimestamp(self, reqId: int, headTimestamp: str) -> None:
        queueRef = self._headTimestampQueues.get(reqId)
        if queueRef is not None:
            queueRef.put(headTimestamp)

    def historicalData(self, reqId: int, bar) -> None:
        queueRef = self._historicalQueues.get(reqId)
        if queueRef is None:
            return
        queueRef.put(
            HistoricalBar(
                timestampText=bar.date,
                openPrice=bar.open,
                highPrice=bar.high,
                lowPrice=bar.low,
                closePrice=bar.close,
                volume=int(bar.volume),
            )
        )

    def historicalDataEnd(self, reqId: int, start: str, end: str) -> None:
        queueRef = self._historicalQueues.get(reqId)
        if queueRef is not None:
            queueRef.put(None)

    def requestHeadTimestamp(
        self,
        contract: Contract,
        whatToShow: str,
        requestSpacingSeconds: float,
        identicalRequestCooldownSeconds: float,
        maxHistoricalRequestsPerTenMinutes: int,
    ) -> str:
        requestKey = f"head:{contract.symbol}:{whatToShow}"
        reqId = self._allocateRequestId()
        resultQueue: queue.Queue = queue.Queue()
        errorQueue: queue.Queue = queue.Queue()
        self._headTimestampQueues[reqId] = resultQueue
        self._errorQueues[reqId] = errorQueue
        self._throttle(requestKey, requestSpacingSeconds, identicalRequestCooldownSeconds, maxHistoricalRequestsPerTenMinutes)
        self.reqHeadTimeStamp(reqId, contract, whatToShow, 1, 2)
        return self._awaitHeadTimestamp(reqId, resultQueue, errorQueue)

    def requestHistoricalBars(
        self,
        contract: Contract,
        endDateTime: str,
        durationString: str,
        barSizeSetting: str,
        whatToShow: str,
        useRegularTradingHours: bool,
        requestSpacingSeconds: float,
        identicalRequestCooldownSeconds: float,
        maxHistoricalRequestsPerTenMinutes: int,
    ) -> list[HistoricalBar]:
        requestKey = f"history:{contract.symbol}:{endDateTime}:{durationString}:{barSizeSetting}:{whatToShow}:{useRegularTradingHours}"
        reqId = self._allocateRequestId()
        resultQueue: queue.Queue = queue.Queue()
        errorQueue: queue.Queue = queue.Queue()
        self._historicalQueues[reqId] = resultQueue
        self._errorQueues[reqId] = errorQueue
        self._throttle(requestKey, requestSpacingSeconds, identicalRequestCooldownSeconds, maxHistoricalRequestsPerTenMinutes)
        self.reqHistoricalData(
            reqId,
            contract,
            endDateTime,
            durationString,
            barSizeSetting,
            whatToShow,
            1 if useRegularTradingHours else 0,
            2,
            False,
            [],
        )
        return self._awaitHistoricalBars(reqId, resultQueue, errorQueue)

    def _allocateRequestId(self) -> int:
        if self._nextRequestId is None:
            raise RuntimeError("IBKR request id is not initialized.")
        with self._lock:
            reqId = self._nextRequestId
            self._nextRequestId += 1
            return reqId

    def _awaitHeadTimestamp(self, reqId: int, resultQueue: queue.Queue, errorQueue: queue.Queue) -> str:
        try:
            while True:
                try:
                    errorPayload = errorQueue.get_nowait()
                    raise RuntimeError(f"IBKR error {errorPayload['errorCode']}: {errorPayload['errorString']}")
                except queue.Empty:
                    pass

                try:
                    result = resultQueue.get(timeout=30)
                    self.cancelHeadTimeStamp(reqId)
                    return result
                except queue.Empty:
                    continue
        finally:
            self._headTimestampQueues.pop(reqId, None)
            self._errorQueues.pop(reqId, None)

    def _awaitHistoricalBars(self, reqId: int, resultQueue: queue.Queue, errorQueue: queue.Queue) -> list[HistoricalBar]:
        bars: list[HistoricalBar] = []
        try:
            while True:
                try:
                    errorPayload = errorQueue.get_nowait()
                    raise RuntimeError(f"IBKR error {errorPayload['errorCode']}: {errorPayload['errorString']}")
                except queue.Empty:
                    pass

                try:
                    item = resultQueue.get(timeout=300)
                except queue.Empty as exc:
                    self.cancelHistoricalData(reqId)
                    raise TimeoutError(f"Timed out waiting for historical data response for request {reqId}") from exc

                if item is None:
                    self.cancelHistoricalData(reqId)
                    return bars
                bars.append(item)
        finally:
            self._historicalQueues.pop(reqId, None)
            self._errorQueues.pop(reqId, None)

    def _throttle(
        self,
        requestKey: str,
        requestSpacingSeconds: float,
        identicalRequestCooldownSeconds: float,
        maxHistoricalRequestsPerTenMinutes: int,
    ) -> None:
        now = time.monotonic()
        lastRequestAt = self._requestKeys.get(requestKey)
        if lastRequestAt is not None:
            elapsed = now - lastRequestAt
            if elapsed < identicalRequestCooldownSeconds:
                time.sleep(identicalRequestCooldownSeconds - elapsed)

        while self._requestTimes and now - self._requestTimes[0] > 600:
            self._requestTimes.popleft()

        if len(self._requestTimes) >= maxHistoricalRequestsPerTenMinutes:
            sleepFor = 600 - (now - self._requestTimes[0])
            if sleepFor > 0:
                time.sleep(sleepFor)

        if self._requestTimes:
            spacingElapsed = now - self._requestTimes[-1]
            if spacingElapsed < requestSpacingSeconds:
                time.sleep(requestSpacingSeconds - spacingElapsed)

        now = time.monotonic()
        self._requestTimes.append(now)
        self._requestKeys[requestKey] = now
