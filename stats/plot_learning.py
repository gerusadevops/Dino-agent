"""Plots of the runs in `logs/`: how each agent version learned over time.

It reads every `logs/qagent*.csv`, groups them by version (`qagent_` → v1, `qagentv2_` → v2,
`qagentv3_` → v3) and writes two JPGs into `docs/`:

- `aprendizaje_versiones.jpg`: one column per version, with `score`, `top_speed` and rows
  learned per episode; vertical cuts separate runs and red ones are runs that started from
  an empty table.
- `aprendizaje_v3_corrida.jpg`: the last v3 run (the 8.5 h one) in detail, with `score`,
  `top_speed`, `q_max` and `epsilon`.

Usage: `./.venv/bin/python -m stats.plot_learning [--logs logs] [--out docs]`.
"""

from __future__ import annotations

import argparse
import csv
import glob
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent  # default paths do not depend on the cwd
VERSIONS = ("v1", "v2", "v3")
COLORS = {"v1": "#1f77b4", "v2": "#d97706", "v3": "#15803d"}
LABELS = {
    "v1": "v1 · 24 filas",
    "v2": "v2 · 48 filas (cactus por tamaño)",
    "v3": "v3 · 16 filas (acciones enmascaradas)",
}
ROLLING_WINDOW = 21


@dataclass
class Run:
    """One run: a single CSV from `logs/`."""

    path: Path
    start: str
    rows: list[dict]
    tick: float | None
    penalty: float
    from_scratch: bool  # the table started almost empty: trained from scratch


def version_of(path: Path) -> str:
    name = path.name
    for version, prefix in (("v3", "qagentv3_"), ("v2", "qagentv2_"), ("v1", "qagent_")):
        if name.startswith(prefix):
            return version
    raise ValueError(f"log sin versión reconocible: {name}")


def load_runs(folder: Path) -> dict[str, list[Run]]:
    runs: dict[str, list[Run]] = defaultdict(list)
    for raw in sorted(glob.glob(str(folder / "qagent*.csv"))):
        path = Path(raw)
        with path.open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        if not rows:  # runs that died before the first episode
            continue
        penalties = [float(r["reward"]) - (int(r["steps"]) - 1) for r in rows]
        tick = rows[0].get("tick") or None
        runs[version_of(path)].append(
            Run(
                path=path,
                start=rows[0]["timestamp"][11:16],
                rows=rows,
                tick=float(tick) if tick else None,
                penalty=float(np.median(penalties)),
                from_scratch=float(rows[0]["filas_aprendidas"]) <= 5,
            )
        )
    return runs


def rolling(values: list[float], window: int = ROLLING_WINDOW) -> np.ndarray:
    """Centered rolling median, with the window clipped at both ends."""
    data = np.asarray(values, dtype=float)
    half = window // 2
    return np.array(
        [np.median(data[max(0, i - half) : i + half + 1]) for i in range(len(data))]
    )


def series(runs: list[Run], column: str) -> tuple[np.ndarray, np.ndarray]:
    values = [float(r[column]) for run in runs for r in run.rows]
    return np.arange(1, len(values) + 1), np.asarray(values)


def mark_runs(ax, runs: list[Run]) -> None:
    """Draw the cuts between runs; in red where the table was started from scratch."""
    left = 1
    for run in runs:
        if left > 1:
            zero = run.from_scratch
            ax.axvline(left - 0.5, color="#b91c1c" if zero else "#9ca3af",
                       linestyle=(0, (3, 2)), linewidth=1.1 if zero else 0.8)
        left += len(run.rows)


def plot_versions(runs: dict[str, list[Run]], out: Path) -> None:
    fig, axes = plt.subplots(3, 3, figsize=(15.5, 10.6),
                             gridspec_kw={"height_ratios": (1.0, 1.0, 0.75)})
    for row in (0, 1):  # score and speed are comparable across versions; rows are not
        for col in (1, 2):
            axes[row, col].sharey(axes[row, 0])
    fig.suptitle(
        "Cómo fue aprendiendo cada versión\n"
        "x = episodios acumulados de la versión · línea fina = episodio · gruesa = mediana "
        "móvil 21 · corte rojo = corrida que empezó con la tabla vacía",
        fontsize=12,
    )
    for col, version in enumerate(VERSIONS):
        group = runs.get(version, [])
        if not group:
            continue
        episodes, score = series(group, "score")
        _, speed = series(group, "top_speed")
        color = COLORS[version]

        top = axes[0, col]
        top.plot(episodes, score, color=color, linewidth=0.7, alpha=0.3)
        top.plot(episodes, rolling(score), color=color, linewidth=2.2)
        top.set_title(
            f"{LABELS[version]}\n{len(group)} corridas · {len(score)} episodios · "
            f"score mediano {np.median(score):.0f} · máx {score.max():.0f}",
            fontsize=10,
        )

        middle = axes[1, col]
        middle.plot(episodes, speed, color=color, linewidth=0.7, alpha=0.3)
        middle.plot(episodes, rolling(speed), color=color, linewidth=2.2)
        middle.axhline(8.5, color="#6b7280", linestyle=":", linewidth=1)
        middle.text(len(speed) * 0.99, 8.55, "aparecen pterodáctilos", fontsize=7,
                    ha="right", va="bottom", color="#6b7280")
        middle.set_title(f"velocidad máxima · mediana {np.median(speed):.2f} · "
                         f"máx {speed.max():.2f}", fontsize=9)

        for ax in (top, middle):
            mark_runs(ax, group)

        if version == "v3" and len(group) > 1:
            # the five earlier runs are the 48-row v3: another table, another agent
            split = sum(len(run.rows) for run in group[:-1]) + 1
            top.axvline(split - 0.5, color="#111827", linewidth=1.3)
            for x, text in ((len(group[0].rows) * 1.6, "v3 anterior · 48 filas"),
                            (split + (len(score) - split) / 2, "v3 actual · 16 filas")):
                top.text(x, 1960, text, fontsize=7.5, ha="center", va="center", color="#111827",
                         bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.75,
                               "pad": 1.5})

    axes[0, 0].set_ylabel("score (distancia recorrida)")
    axes[1, 0].set_ylabel("velocidad máxima del episodio")
    axes[2, 0].set_ylabel("filas aprendidas")
    for ax in axes.ravel():
        ax.grid(alpha=0.25)
        ax.set_xlabel("episodio")
    axes[0, 0].set_ylim(0, 2150)
    axes[1, 0].set_ylim(5.8, 13.2)

    ceilings = {"v1": 16, "v2": 36, "v3": 16}  # reachable rows of each version's table
    for col, version in enumerate(VERSIONS):
        group = runs.get(version, [])
        if not group:
            continue
        episodes, rows_learned = series(group, "filas_aprendidas")
        ceiling = ceilings[version]
        ax = axes[2, col]
        ax.step(episodes, rows_learned, color=COLORS[version], linewidth=1.8, where="post")
        first = 1
        if version == "v3" and len(group) > 1:  # the 16 ceiling only holds for the long run
            first = sum(len(run.rows) for run in group[:-1]) + 1
        ax.plot([first, len(rows_learned)], [ceiling, ceiling], color="#6b7280",
                linestyle="--", linewidth=1)
        ax.set_ylim(0, max(ceiling, rows_learned.max()) * 1.12)
        ax.set_title(f"filas con valor en la tabla · alcanzables {ceiling}", fontsize=9)
        ax.text(0.99, ceiling, f"{ceiling}", transform=ax.get_yaxis_transform(),
                ha="right", va="bottom", fontsize=7, color="#6b7280")
        mark_runs(ax, group)

    fig.tight_layout(rect=(0, 0, 1, 0.94), h_pad=2.0)
    fig.savefig(out, dpi=110, pil_kwargs={"quality": 92})
    plt.close(fig)


def plot_v3_long_run(run: Run, out: Path) -> None:
    rows = run.rows
    x = np.arange(1, len(rows) + 1)
    score = np.array([float(r["score"]) for r in rows])
    speed = np.array([float(r["top_speed"]) for r in rows])
    q_max = np.array([float(r["q_max"]) for r in rows])
    epsilon = np.array([float(r["epsilon"]) for r in rows])
    started = rows[0]["timestamp"][:16].replace("T", " ")
    ended = rows[-1]["timestamp"][11:16]
    tick = f"{run.tick:.2f}".replace(".", ",")

    fig, axes = plt.subplots(3, 1, figsize=(15, 9.7), sharex=True)
    fig.suptitle(
        f"v3 · última corrida ({started} → {ended}) · {len(rows)} episodios · "
        f"score mediano {np.median(score):.0f} · máx {score.max():.0f}\n"
        f"TICK = {tick} s · P = −{abs(run.penalty):.0f} · la tabla llega a 16/16 filas en el "
        "episodio 6 y no vuelve a mejorar",
        fontsize=12,
    )

    ax = axes[0]
    ax.plot(x, score, color="#9ca3af", linewidth=0.6, alpha=0.6, label="episodio")
    ax.plot(x, rolling(score), color="#15803d", linewidth=2.2, label="mediana móvil 21")
    ax.plot(x, np.maximum.accumulate(score), color="#111827", linewidth=1.2,
            linestyle="--", label="récord")
    ax.set_ylabel("score")
    ax.set_ylim(0, 2150)
    ax.legend(loc="lower right", fontsize=8, ncol=3)

    ax = axes[1]
    ax.plot(x, speed, color="#9ca3af", linewidth=0.6, alpha=0.6)
    ax.plot(x, rolling(speed), color="#15803d", linewidth=2.2)
    ax.axhline(8.5, color="#6b7280", linestyle=":", linewidth=1)
    ax.set_ylabel("velocidad máxima")
    ax.set_ylim(5.8, 13.2)

    ax = axes[2]
    ax.plot(x, q_max, color="#1d4ed8", linewidth=1.6, label="q_max")
    ax.set_ylabel("q_max", color="#1d4ed8")
    ax.tick_params(axis="y", labelcolor="#1d4ed8")
    twin = ax.twinx()
    twin.plot(x, epsilon, color="#b91c1c", linewidth=1.6, label="epsilon")
    twin.set_ylabel("epsilon", color="#b91c1c")
    twin.tick_params(axis="y", labelcolor="#b91c1c")
    ax.set_xlabel("episodio de la corrida")

    for ax in axes:
        ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out, dpi=115, pil_kwargs={"quality": 92})
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", default=ROOT / "logs", type=Path)
    parser.add_argument("--out", default=ROOT / "docs", type=Path)
    args = parser.parse_args()

    runs = load_runs(args.logs)
    args.out.mkdir(parents=True, exist_ok=True)
    plot_versions(runs, args.out / "aprendizaje_versiones.jpg")
    written = [args.out / "aprendizaje_versiones.jpg"]
    if runs.get("v3"):
        last = runs["v3"][-1]
        plot_v3_long_run(last, args.out / "aprendizaje_v3_corrida.jpg")
        written.append(args.out / "aprendizaje_v3_corrida.jpg")
    for path in written:
        print(f"escrito {path}")


if __name__ == "__main__":
    main()
