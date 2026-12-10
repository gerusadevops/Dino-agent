"""Per-episode logging to CSV, to compare agents and watch learning progress.

Each run writes its own file in `logs/`, named after the agent and the start time, so two
runs never overwrite each other and can be compared side by side. The fixed columns describe
the episode; whatever `Agent.stats()` returns is appended after them, so every method exposes
its own metrics without this module knowing which one it is.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from agents.base import Agent

LOGS_DIR = Path(__file__).resolve().parent.parent / "logs"

BASE_COLUMNS = (
    "episode",
    "timestamp",
    "steps",
    "score",
    "distance",
    "reward",
    "top_speed",
    "duration_s",
    "period_s",
    "tick",
    "crash_action",
    "crash_type",
    "crash_width",
    "crash_distance",
)


class EpisodeLog:
    """One row per episode; the header is written with the first one."""

    def __init__(self, agent: Agent, directory: Path = LOGS_DIR) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        name = f"{type(agent).__name__.lower()}_{stamp}"
        path = directory / f"{name}.csv"
        suffix = 1
        while path.exists():  # two runs in the same second must not clobber each other
            suffix += 1
            path = directory / f"{name}-{suffix}.csv"
        self.path = path
        self._file = self.path.open("w", newline="", encoding="utf-8")
        self._writer: csv.DictWriter | None = None

    def write(self, *, stats: dict[str, float] | None = None, **fields: object) -> None:
        """Append a row: `fields` are the fixed columns and `stats` the agent extras.

        Agent metrics never overwrite a fixed column: if they share a name they are dropped
        and the loop's value wins.
        """
        extra = {k: v for k, v in (stats or {}).items() if k not in BASE_COLUMNS}
        if self._writer is None:
            self._writer = csv.DictWriter(
                self._file, fieldnames=BASE_COLUMNS + tuple(sorted(extra)), extrasaction="ignore"
            )
            self._writer.writeheader()
        self._writer.writerow({**extra, **fields})
        self._file.flush()  # Ctrl+C exits without cleanup: better not to lose the last row

    def close(self) -> None:
        self._file.close()
