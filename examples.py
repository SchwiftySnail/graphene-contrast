"""Publish illustrative full-resolution examples plus small annotated views."""

from PIL import Image
import numpy as np
import pandas as pd
import json
from flakes import ASSETS, OUT, example, regions
from scipy.ndimage import minimum_filter


def overlay(a, m):
    box, fg, ring = regions(m)
    out = a.copy()
    out[box][ring] = np.rint(0.55 * out[box][ring] + np.array([253, 189, 92]) * 0.45)
    out[box][fg & ~minimum_filter(fg, 3)] = [126, 255, 211]
    y, x = np.nonzero(m)
    h, w = m.shape
    side = min(max(np.ptp(x), np.ptp(y)) + 100, min(h, w))
    left = int(np.clip((x.max() + x.min() - side) // 2, 0, w - side))
    top = int(np.clip((y.max() + y.min() - side) // 2, 0, h - side))
    return Image.fromarray(out[top : top + side, left : left + side])


def export():
    data = pd.read_csv(OUT / "predictions.csv")
    base = data[data.condition == "original"].set_index("flake")

    def trial(c, level):
        return (
            data[(data.condition == c) & (data.level == level)]
            .set_index("flake")
            .reindex(base.index)
        )

    dim, blur = trial("brightness", 0.6), trial("blur", 2)
    ok = (base.contrast == base.label) & (base.colour == base.label)
    clean = ok & (dim.colour != base.label) & (dim.contrast == base.label)
    failed = (base.contrast == base.label) & (blur.contrast != base.label)
    chosen = []
    for filt in [clean, failed] + [base.label == n for n in range(1, 5)]:
        use = base[filt & ~base.label.isin([c["label"] for c in chosen])]
        if use.empty:
            continue
        i = int(use.pixels.idxmax())
        row = base.loc[i]
        a, m, label = example("test", i)
        assert row.label == label
        stem = f"test-{i}"
        Image.fromarray(a).save(ASSETS / (stem + ".png"))
        Image.fromarray(m.astype("uint8") * 255).save(ASSETS / (stem + "-mask.png"))
        overlay(a, m).save(ASSETS / (stem + "-view.png"))
        case = dict(
            id=i,
            number=int(row.number),
            stem=stem,
            label=int(label),
            seed=int(row.number) * 10 + 1,
            pixels=int(m.sum()),
            band=int(row.band),
        )
        chosen.append(case)
        print(case)
    # Add a centred example to make the overlay legible on a phone.
    for i in base[clean].sort_values("pixels", ascending=False).index:
        a, m, label = example("test", i)
        y, x = np.nonzero(m)
        if (
            min(x.min(), y.min(), a.shape[0] - 1 - y.max(), a.shape[1] - 1 - x.max())
            < 30
        ):
            continue
        if not any(c["id"] == i for c in chosen):
            row = base.loc[i]
            stem = f"test-{i}"
            Image.fromarray(a).save(ASSETS / (stem + ".png"))
            Image.fromarray(m.astype("uint8") * 255).save(ASSETS / (stem + "-mask.png"))
            overlay(a, m).save(ASSETS / (stem + "-view.png"))
            chosen.insert(
                0,
                dict(
                    id=int(i),
                    number=int(row.number),
                    stem=stem,
                    label=int(label),
                    seed=int(row.number) * 10 + 1,
                    pixels=int(m.sum()),
                    band=int(row.band),
                ),
            )
        break
    (ASSETS / "cases.json").write_text(json.dumps(chosen, indent=2) + "\n")
    summary = pd.read_csv(OUT / "summary.csv")
    summary.to_json(ASSETS / "summary.json", orient="records", indent=2)


if __name__ == "__main__":
    export()
