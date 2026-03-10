from __future__ import annotations

from pathlib import Path

from quantstack_ingest.config import loadConfig
from quantstack_ingest.ibkr.client import IbkrClient


def main() -> None:
    projectRoot = Path(__file__).resolve().parents[1]
    config = loadConfig(projectRoot)
    client = IbkrClient()
    try:
        client.connectAndStart(config.ibkrHost, config.ibkrPort, config.ibkrClientId)
        print(f"IBKR handshake succeeded: host={config.ibkrHost} port={config.ibkrPort} clientId={config.ibkrClientId}")
    finally:
        client.disconnectAndStop()


if __name__ == "__main__":
    main()
