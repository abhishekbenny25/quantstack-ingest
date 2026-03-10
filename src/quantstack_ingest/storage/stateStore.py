from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from ..models import StateRecord


class StateStore:
    def __init__(self, statePath: Path) -> None:
        self.statePath = statePath
        self.statePath.parent.mkdir(parents=True, exist_ok=True)
        self._state = self._loadState()

    def getRecord(self, symbol: str, quarter: str) -> dict | None:
        return self._state.get(symbol, {}).get(quarter)

    def upsertRecord(self, record: StateRecord) -> None:
        symbolState = self._state.setdefault(record.symbol, {})
        symbolState[record.quarter] = asdict(record)
        self._persist()

    def mark(
        self,
        symbol: str,
        quarter: str,
        status: str,
        path: str,
        rowCount: int,
        error: str | None = None,
    ) -> None:
        self.upsertRecord(
            StateRecord(
                symbol=symbol,
                quarter=quarter,
                status=status,
                path=path,
                rowCount=rowCount,
                lastUpdated=datetime.now(timezone.utc).isoformat(),
                error=error,
            )
        )

    def _loadState(self) -> dict:
        if not self.statePath.exists():
            return {}
        with self.statePath.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def _persist(self) -> None:
        with self.statePath.open("w", encoding="utf-8") as handle:
            json.dump(self._state, handle, indent=2)
