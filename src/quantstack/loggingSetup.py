from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class JsonlEventLogger:
    def __init__(self, jsonlPath: Path) -> None:
        self.jsonlPath = jsonlPath
        self.jsonlPath.parent.mkdir(parents=True, exist_ok=True)

    def writeEvent(self, level: str, event: str, **payload: Any) -> None:
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "event": event,
            **payload,
        }
        with self.jsonlPath.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, default=str) + "\n")


class RunLogger:
    def __init__(self, logger: logging.Logger, eventLogger: JsonlEventLogger, runId: str) -> None:
        self.logger = logger
        self.eventLogger = eventLogger
        self.runId = runId

    def info(self, message: str, event: str | None = None, **payload: Any) -> None:
        self.logger.info(message)
        if event is not None:
            self.eventLogger.writeEvent("INFO", event, runId=self.runId, **payload)

    def warning(self, message: str, event: str | None = None, **payload: Any) -> None:
        self.logger.warning(message)
        if event is not None:
            self.eventLogger.writeEvent("WARNING", event, runId=self.runId, **payload)

    def error(self, message: str, event: str | None = None, **payload: Any) -> None:
        self.logger.error(message)
        if event is not None:
            self.eventLogger.writeEvent("ERROR", event, runId=self.runId, **payload)


def createRunLogger(logsDir: Path) -> RunLogger:
    runId = datetime.now().strftime("%Y%m%d-%H%M%S")
    runDir = logsDir / "runs"
    runDir.mkdir(parents=True, exist_ok=True)

    textLogPath = runDir / f"{runId}.log"
    jsonlPath = runDir / f"{runId}.jsonl"

    logger = logging.getLogger(f"quantstack.{runId}")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S")

    consoleHandler = logging.StreamHandler()
    consoleHandler.setFormatter(formatter)

    fileHandler = logging.FileHandler(textLogPath, encoding="utf-8")
    fileHandler.setFormatter(formatter)

    logger.addHandler(consoleHandler)
    logger.addHandler(fileHandler)

    return RunLogger(logger=logger, eventLogger=JsonlEventLogger(jsonlPath), runId=runId)
