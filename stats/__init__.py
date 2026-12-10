"""Run statistics: per-episode logging and comparison figures.

`run_log.EpisodeLog` writes each run's CSV while the agent plays; `plot_learning` reads those
CSVs and draws the curves. `EpisodeLog` is always imported, but the `plot_learning` functions
are loaded only when asked for: that keeps matplotlib out of `dino.py`.
"""

from __future__ import annotations

from .run_log import EpisodeLog

__all__ = ["EpisodeLog", "load_runs", "plot_versions", "plot_v3_long_run"]


def __getattr__(name: str):
    if name in __all__:
        from . import plot_learning

        return getattr(plot_learning, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
