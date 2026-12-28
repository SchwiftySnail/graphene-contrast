"""Reproduce the figures from the public results and example PNGs."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import pandas as pd
import numpy as np
from PIL import Image
from flakes import ASSETS, OUT, transform
from examples import overlay

SEA = "#067060"
RUST = "#b45027"
INK = "#183531"


def curves(summary):
    fig, axs = plt.subplots(
        1, 3, figsize=(10.3, 3.65), sharey=True, layout="constrained"
    )
    for ax, (name, title, unit) in zip(
        axs,
        [
            ("brightness", "Brightness", "Multiplier"),
            ("noise", "Added noise", "Standard deviation (0–255)"),
            ("blur", "Gaussian blur", "Width (pixels)"),
        ],
    ):
        rows = summary[summary.condition.isin(["original", name])].copy()
        rows.loc[rows.condition == "original", "level"] = int(name == "brightness")
        rows = rows.sort_values("level")
        for key, label, colour, marker in [
            ("colour", "Raw colour", RUST, "o"),
            ("contrast", "Local contrast", SEA, "s"),
        ]:
            ax.plot(
                rows.level,
                rows[key],
                color=colour,
                lw=2.4,
                marker=marker,
                ms=6,
                label=label,
            )
        ax.axhline(0.25, color="#83928c", lw=1.2, ls="--")
        ax.set_title(title, loc="left", fontweight="bold", color=INK, pad=9)
        ax.set_xticks(rows.level, [f"{x:g}" for x in rows.level])
        ax.set_xlabel(unit, labelpad=9, color=INK)
        ax.yaxis.set_major_formatter(PercentFormatter(1, 0))
        ax.set_ylim(0.18, 0.72)
        ax.set_yticks([0.2, 0.3, 0.4, 0.5, 0.6, 0.7])
        ax.tick_params(length=0, pad=7, colors=INK)
        ax.grid(axis="y", color="#dee5e1")
        ax.spines[:].set_visible(False)
    axs[0].set_ylabel("Balanced accuracy", labelpad=8, color=INK)
    axs[1].legend(
        frameon=False, loc="center right", bbox_to_anchor=(1, 0.29), fontsize=9
    )
    return fig


def matrices(predictions):
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.25), layout="constrained")
    base = predictions[predictions.condition == "original"]
    for ax, key, title in zip(
        axs, ["colour", "contrast"], ["Raw colour", "Local contrast"]
    ):
        c = pd.crosstab(base.label, base[key]).reindex(
            index=[1, 2, 3, 4], columns=[1, 2, 3, 4], fill_value=0
        )
        ax.imshow(c.values, vmin=0, vmax=145, cmap="BuGn", interpolation="none")
        ax.set_title(title, fontweight="bold", loc="left", color=INK)
        for (i, j), val in np.ndenumerate(c.to_numpy()):
            ax.text(
                j,
                i,
                str(val),
                ha="center",
                va="center",
                fontsize=12,
                color="white" if val > 87 else INK,
            )
        ax.set_xticks(range(4), [1, 2, 3, 4])
        ax.set_yticks(range(4), [1, 2, 3, 4])
        ax.tick_params(length=0, pad=6)
        ax.set_xlabel("Predicted layers")
        ax.set_ylabel("Labelled layers")
        ax.spines[:].set_visible(False)
    return fig


def build():
    for name, chart in [
        ("accuracy", curves(pd.read_csv(OUT / "summary.csv"))),
        ("errors", matrices(pd.read_csv(OUT / "predictions.csv"))),
    ]:
        chart.savefig(OUT / (name + ".png"), dpi=215)
        plt.close(chart)
    a = np.asarray(Image.open(ASSETS / "test-540.png"))
    m = np.asarray(Image.open(ASSETS / "test-540-mask.png")) > 0
    for name, arr in [("original", a), ("dim", transform(a, "brightness", 0.6))]:
        overlay(arr, m).save(ASSETS / ("detail-" + name + ".png"))


if __name__ == "__main__":
    build()
