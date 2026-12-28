import json
import numpy as np
import pandas as pd
from PIL import Image
from sklearn.metrics import balanced_accuracy_score
import pytest
from flakes import (
    ASSETS,
    OUT,
    METHODS,
    regions,
    measure,
    measurements,
    transform,
    predict,
)
from study import summarise


def test_known_contrast_and_scale():
    mask = np.zeros((51, 51), bool)
    mask[22:29, 22:29] = True
    a = np.full((*mask.shape, 3), 100, dtype=np.uint8)
    a[mask] = 90
    assert np.allclose(measure(a, mask)[6:], 0.1)
    assert np.allclose(measure(a // 2, mask)[6:], 0.1)
    a[mask] = 0
    assert (measure(a, mask)[6:] == 1).all()
    for bad in [~mask, np.zeros_like(mask), np.ones_like(mask), mask[:-1]]:
        with pytest.raises(ValueError):
            measure(a, bad)
    with pytest.raises(ValueError):
        measure(a * 0, mask)


def test_band_and_identity():
    m = np.zeros((60, 70), bool)
    m[30, 35] = True
    assert regions(m)[2].sum() == 21**2 - 5**2
    a = np.random.default_rng(8).integers(0, 256, size=(60, 70, 3), dtype=np.uint8)
    for k, v in [("brightness", 1), ("blur", 0), ("noise", 0)]:
        np.testing.assert_array_equal(a, transform(a, k, v))


def test_crop_matches_full_field():
    # Edge, concavity and missing pixels inside a mask.
    m = np.zeros((128, 169), bool)
    m[:35, 38:71] = True
    m[7:11, 45:57] = False
    a = np.random.default_rng(3).integers(0, 255, size=(*m.shape, 3), dtype=np.uint8)
    for kind, v, seed, _, _, _, *values in measurements(a, m, 2):
        np.testing.assert_allclose(
            measure(transform(a, kind, v, seed), m), values, atol=1e-10
        )


def test_archive_inventory():
    a = pd.read_csv(OUT / "inventory.csv")
    assert a.sha256.is_unique and a.image.is_unique
    assert a.groupby("run").split.nunique().max() == 1
    assert a.groupby("split").size().to_dict() == {"train": 325, "test": 357}
    assert a.groupby("split").run.nunique().to_dict() == {"train": 8, "test": 9}
    assert a.groupby("split").flakes.sum().to_dict() == {"train": 518, "test": 671}
    assert pd.read_csv(OUT / "excluded.csv").empty


def test_inputs_and_reference_independence():
    tr = pd.read_csv(OUT / "training.csv")
    models = json.loads((ASSETS / "models.json").read_text())
    for name, cols in METHODS.items():
        assert models[name]["columns"] == cols
        pred = predict(models[name], tr[cols].to_numpy())
        other = tr.assign(label=5 - tr.label)
        np.testing.assert_array_equal(
            pred, predict(models[name], other[cols].to_numpy())
        )


def test_all_trials_and_independent_metrics():
    df = pd.read_csv(OUT / "predictions.csv")
    summary = pd.read_csv(OUT / "summary.csv")
    assert len(df) == 38 * 671 and len(summary) == 11
    assert (df.groupby("flake").size() == 38).all()
    assert (df.groupby("flake").label.nunique() == 1).all()
    assert (
        df.groupby(["number", "condition", "level"]).seed.nunique().loc[:, "noise", :]
        == 10
    ).all()
    orig = df[df.condition == "original"].set_index("flake")
    assert balanced_accuracy_score(orig.label, orig.majority) == 0.25
    for method, columns in METHODS.items():
        model = json.loads((ASSETS / "models.json").read_text())[method]
        np.testing.assert_array_equal(
            df[method], predict(model, df[columns].to_numpy())
        )
        for _, row in summary.iterrows():
            f = df[(df.condition == row.condition) & (df.level == row.level)]
            assert len(f) == row.trials and f.flake.nunique() == 671
            acc = balanced_accuracy_score(f.label, f[method])
            flip = (f[method] != f.flake.map(orig[method])).mean()
            assert row[method] == pytest.approx(acc)
            assert row[method + "_flip"] == pytest.approx(flip)
    pd.testing.assert_frame_equal(summarise(df), summary, check_dtype=False, atol=1e-9)


def test_real_cases():
    records = json.loads((ASSETS / "cases.json").read_text())
    assert {r["label"] for r in records} == {1, 2, 3, 4}
    df = pd.read_csv(OUT / "predictions.csv")
    for case in records:
        a = np.asarray(Image.open(ASSETS / (case["stem"] + ".png")))
        m = np.asarray(Image.open(ASSETS / (case["stem"] + "-mask.png"))) > 0
        r = df[(df.flake == case["id"]) & (df.condition == "original")].iloc[0]
        assert m.sum() == case["pixels"] == r.pixels
        np.testing.assert_allclose(
            measure(a, m),
            r[
                [
                    "red",
                    "green",
                    "blue",
                    "s_red",
                    "s_green",
                    "s_blue",
                    "c_red",
                    "c_green",
                    "c_blue",
                ]
            ].to_numpy(float),
        )
