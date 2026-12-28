"""Run the frozen comparison. Use --download once to retrieve the original archive."""

import argparse
import hashlib
import json
import shutil
import urllib.request
from zipfile import ZipFile
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import LeaveOneGroupOut, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.metrics import balanced_accuracy_score
from flakes import (
    ZIP,
    ROOT,
    OUT,
    ASSETS,
    METHODS,
    LEVELS,
    RGB,
    records,
    check_archive,
    read_rgb,
    decode,
    measurements,
    predict,
)


def download():
    if not ZIP.exists():
        ZIP.parent.mkdir(exist_ok=True)
        url = "https://zenodo.org/records/15765514/files/" + ZIP.name
        temp = ZIP.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=120) as src, temp.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        check_archive(temp)
        temp.rename(ZIP)


def audit(z):
    sets = {s: list(records(z, s)) for s in ["train", "test"]}
    seen, runs = set(), set()
    rows = []
    for split, batch in sets.items():
        group = sorted({r["run"] for r in batch})
        if runs.intersection(group):
            raise ValueError("A preparation occurs in both splits")
        runs.update(group)
        for r in batch:
            signature = hashlib.sha256(z.read(r["path"])).hexdigest()
            if signature in seen:
                raise ValueError("Duplicate image bytes")
            seen.add(signature)
            r["run"] = split[0:2] + str(1 + group.index(r["run"])).zfill(2)
            rows.append(
                [split, r["number"], r["image"], r["run"], len(r["flakes"]), signature]
            )
    df = pd.DataFrame(
        rows, columns=["split", "number", "image", "run", "flakes", "sha256"]
    )
    if df.image.duplicated().any():
        raise ValueError("Repeated filenames")
    df.to_csv(OUT / "inventory.csv", index=False)
    print(
        df.groupby("split").agg({"image": "count", "flakes": "sum", "run": "nunique"}),
        flush=True,
    )
    return sets


def extract(z, batch, excluded):
    rows = []
    for n, r in enumerate(batch):
        if not r["flakes"]:
            continue
        img = read_rgb(z, r)
        for k, seg, y in r["flakes"]:
            mask = decode(seg)
            if mask.shape != img.shape[:2]:
                raise ValueError("Wrong image size")
            key = [r["split"], r["number"], r["run"], k, y]
            try:
                sample = list(
                    measurements(img, mask, r["number"], r["split"] == "test")
                )
            except ValueError as error:
                if str(error) not in (
                    "Empty flake mask",
                    "Too little surrounding substrate",
                    "Substrate signal is zero",
                ):
                    raise
                excluded.append([*key, str(error)])
                continue
            rows.extend([*key, *row] for row in sample)
        if n % 50 == 0:
            print(r["split"], n, len(rows), flush=True)
    columns = [
        "split",
        "number",
        "run",
        "flake",
        "label",
        "condition",
        "level",
        "seed",
        "pixels",
        "band",
        "clipped",
        *RGB,
        *["s_" + c for c in RGB],
        *METHODS["contrast"],
    ]
    df = pd.DataFrame(rows, columns=columns)
    if df.duplicated(["flake", "condition", "level", "seed"]).any():
        raise ValueError("Duplicate instance keys")
    return df


def train(frame):
    result = {}
    for method, cols in METHODS.items():
        X = frame[cols].to_numpy()
        y = frame.label.to_numpy()
        model = make_pipeline(
            StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=2000)
        )
        cv = cross_val_predict(model, X, y, groups=frame.run, cv=LeaveOneGroupOut())
        frame["cv_" + method] = cv
        print(
            "Training, leave one run out:",
            method,
            balanced_accuracy_score(y, cv),
            flush=True,
        )
        scale, lr = model.fit(X, y).steps
        scale, lr = scale[1], lr[1]
        result[method] = {
            "columns": cols,
            "mean": scale.mean_.tolist(),
            "scale": scale.scale_.tolist(),
            "classes": lr.classes_.tolist(),
            "weights": lr.coef_.tolist(),
            "bias": lr.intercept_.tolist(),
        }
        np.testing.assert_array_equal(predict(result[method], X), model.predict(X))
    return result


def score(df, models):
    for method, cols in METHODS.items():
        df[method] = predict(models[method], df[cols].to_numpy())
        initial = df[df.condition == "original"].set_index("flake")[method]
        df[method + "_flip"] = (df[method] != df.flake.map(initial)).astype(int)
        df[method + "_right"] = (df[method] == df.label).astype(int)


def summarise(df):
    """Average repeats within each flake first. Resample whole runs in pairs."""
    table = []
    for (cond, level), rows in df.groupby(["condition", "level"], sort=False):
        means = rows.groupby(["run", "flake", "label"], as_index=False).mean(
            numeric_only=True
        )
        g = means.groupby(["run", "label"])
        sizes = g.size().unstack(fill_value=0)
        if len(sizes.columns) != 4:
            raise ValueError("Incomplete classes")
        w = np.random.default_rng(714).multinomial(
            len(sizes), [1 / len(sizes)] * len(sizes), size=2000
        )
        counts = w @ sizes.to_numpy()
        ok = (counts > 0).all(axis=1)
        entry = dict(
            condition=cond,
            level=level,
            n=len(means),
            runs=len(sizes),
            trials=len(rows),
            draws=int(ok.sum()),
            clipping=means.clipped.mean(),
        )
        scores = {}
        for method in METHODS:
            hits = g[method + "_right"].sum().unstack(fill_value=0)
            scores[method] = ((w[ok] @ hits.to_numpy()) / counts[ok]).mean(axis=1)
            recall = hits.sum() / sizes.sum()
            entry[method] = recall.mean()
            entry[method + "_flip"] = means[method + "_flip"].mean()
            for label in range(1, 5):
                entry[method + "_L" + str(label)] = recall[label]
        diff = scores["contrast"] - scores["colour"]
        entry["difference"] = entry["contrast"] - entry["colour"]
        entry["low"], entry["high"] = np.percentile(diff, [2.5, 97.5])
        table.append(entry)
    result = pd.DataFrame(table)
    for method in METHODS:
        result[method + "_change"] = (
            result[method] - result.loc[result.condition == "original", method].item()
        )
    return result


def main(fetch=False):
    if fetch:
        download()
    OUT.mkdir(exist_ok=True, parents=True)
    ASSETS.mkdir(exist_ok=True, parents=True)
    check_archive()
    protocol = json.loads((ROOT / "protocol.json").read_text())
    assert all(protocol[k] == v for k, v in LEVELS.items() if k != "original")
    excluded = []
    with ZipFile(ZIP) as z:
        print(
            "Notices:",
            [
                p
                for p in z.namelist()
                if any(w in p.lower() for w in ("license", "readme", "licence"))
            ],
        )
        sets = audit(z)
        tr = extract(z, sets["train"], excluded)
        models = train(tr)
        tr.to_csv(OUT / "training.csv", index=False)
        (ASSETS / "models.json").write_text(json.dumps(models, indent=2) + "\n")
        te = extract(z, sets["test"], excluded)
    pd.DataFrame(
        excluded, columns=["split", "number", "run", "flake", "label", "reason"]
    ).to_csv(OUT / "excluded.csv", index=False)
    score(te, models)
    te["majority"] = tr.label.mode().iloc[0]
    te.to_csv(OUT / "predictions.csv", index=False, float_format="%.12g")
    result = summarise(te)
    result.to_csv(OUT / "summary.csv", index=False)
    print(
        result[["condition", "level", "n", "colour", "contrast", "low", "high"]]
        .round(4)
        .to_string(index=False)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    main(parser.parse_args().download)
