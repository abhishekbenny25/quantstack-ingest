from __future__ import annotations

import csv
from pathlib import Path

from .models import UniverseRow


REQUIRED_FIELDS = ["symbol", "sectype", "currency", "exchange", "primaryExchange"]


def loadUniverse(universePath: Path, symbolFilter: str | None) -> list[UniverseRow]:
    if not universePath.exists():
        raise FileNotFoundError(f"Ticker universe file not found: {universePath}")

    with universePath.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missingFields = [field for field in REQUIRED_FIELDS if field not in (reader.fieldnames or [])]
        if missingFields:
            raise ValueError(f"Ticker universe missing required fields: {missingFields}")

        rows: list[UniverseRow] = []
        for rawRow in reader:
            row = UniverseRow(
                symbol=(rawRow["symbol"] or "").strip().upper(),
                sectype=(rawRow["sectype"] or "").strip().upper(),
                currency=(rawRow["currency"] or "").strip().upper(),
                exchange=(rawRow["exchange"] or "").strip().upper(),
                primaryExchange=(rawRow["primaryExchange"] or "").strip().upper(),
            )
            if not row.symbol:
                continue
            if symbolFilter is not None and row.symbol != symbolFilter.upper():
                continue
            rows.append(row)

    if not rows:
        raise ValueError("Ticker universe produced no rows after filtering.")

    return rows
