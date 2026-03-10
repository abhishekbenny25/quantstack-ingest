from __future__ import annotations

from pathlib import Path

from .ingest import runIngestion


def main() -> None:
    projectRoot = Path(__file__).resolve().parents[2]
    runIngestion(projectRoot)
