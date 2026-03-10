from __future__ import annotations

from ibapi.contract import Contract

from ..models import UniverseRow


def buildContract(row: UniverseRow) -> Contract:
    if row.currency != "USD":
        raise ValueError(f"Unsupported currency for {row.symbol}: {row.currency}")

    if row.sectype not in {"STK", "ETF"}:
        raise ValueError(f"Unsupported security type for {row.symbol}: {row.sectype}")

    contract = Contract()
    contract.symbol = row.symbol
    contract.secType = "STK"
    contract.currency = row.currency
    contract.exchange = row.exchange
    contract.primaryExchange = row.primaryExchange
    return contract
