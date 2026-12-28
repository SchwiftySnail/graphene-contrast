"""GrapheneM data access and the two measurements shared with the browser."""

import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile
from collections import defaultdict
import numpy as np
from PIL import Image
from pycocotools import mask as coco
from scipy.ndimage import maximum_filter, gaussian_filter

ROOT = Path(__file__).resolve().parent
ZIP = ROOT / "data/Real_GrapheneM.zip"
MD5 = "a7bf792efd979a062d7a86d600b0fe5f"
OUT = ROOT / "docs/results"
ASSETS = ROOT / "docs/assets"
RGB = ["red", "green", "blue"]
METHODS = {"colour": RGB, "contrast": ["c_" + c for c in RGB]}
LEVELS = {
    "original": [0],
    "brightness": [0.6, 0.8, 1.2, 1.4],
    "noise": [2, 5, 10],
    "blur": [0.5, 1, 2],
}
GAP, OUTER, MIN_RING = 2, 10, 100


def check_archive(path=ZIP):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "md5").hexdigest() != MD5:
            raise ValueError("The archive does not match the checksum on Zenodo.")


def records(z, split):
    """Use filenames and mask geometry to join the two COCO files, never list order."""
    prefix = next(
        n.split("RLE_annotations/")[0]
        for n in z.namelist()
        if n.endswith("RLE_annotations/train_annotations_300.json")
    )

    def read(name):
        return json.loads(z.read(prefix + name))

    meta = read(f"meta_data/{split}_set_name_to_uuid.json")
    groups = {}
    for group, files in meta.items():
        for file in files:
            stem = Path(file).stem
            if stem in groups:
                raise ValueError("Ambiguous run for " + stem)
            groups[stem] = group
    fg = read(f"RLE_annotations/{split}_annotations_300.json")
    ref = read(f"RLE_annotations/{split}_annotations_with_class_300.json")

    def names(obj):
        return {i["id"]: i["file_name"] for i in obj["images"]}

    def key(a, files):
        s = a["segmentation"]
        return (files[a["image_id"]], tuple(s["size"]), str(s["counts"]))

    f, r = names(fg), names(ref)
    if set(f.values()) != set(r.values()) or len(set(f.values())) != len(fg["images"]):
        raise ValueError("Image index conflict")
    layers = {c["id"]: int(c["name"].split("-")[0]) for c in ref["categories"]}
    labels = {key(a, r): layers[a["category_id"]] for a in ref["annotations"]}
    if len(labels) != len(ref["annotations"]) or set(layers.values()) != {1, 2, 3, 4}:
        raise ValueError("Ambiguous reference labels")
    anns = defaultdict(list)
    for a in fg["annotations"]:
        filename = f[a["image_id"]]
        anns[filename].append((a["id"], a["segmentation"], labels.pop(key(a, f))))
    if labels:
        raise ValueError("Unmatched labelled outlines")
    for i, filename in sorted(f.items()):
        yield {
            "image": filename,
            "number": i,
            "split": split,
            "run": groups[Path(filename).stem],
            "path": prefix + split + "_images/" + filename,
            "flakes": anns[filename],
        }


def decode(s):
    return coco.decode(s).astype(bool)


def read_rgb(z, rec):
    with Image.open(io.BytesIO(z.read(rec["path"]))) as img:
        return np.asarray(img.convert("RGB"))


def example(split, flake_id, path=ZIP):
    with ZipFile(path) as z:
        for rec in records(z, split):
            for k, s, y in rec["flakes"]:
                if k == flake_id:
                    return read_rgb(z, rec), decode(s), y
    raise KeyError((split, flake_id))


def regions(mask):
    """Evaluate only a padded crop. The extra eight pixels cover the widest blur."""
    y, x = np.nonzero(mask)
    if not len(y):
        raise ValueError("Empty flake mask")
    pad = OUTER + 8
    box = (
        slice(max(0, y.min() - pad), y.max() + pad + 1),
        slice(max(0, x.min() - pad), x.max() + pad + 1),
    )
    inside = mask[box]

    def dilate(r):
        return maximum_filter(inside, size=2 * r + 1, mode="constant")

    band = dilate(OUTER) & ~dilate(GAP)
    if band.sum() < MIN_RING:
        raise ValueError("Too little surrounding substrate")
    return box, inside, band


def features(flake, surface):
    f = flake.astype(float).mean(axis=0)
    s = np.median(surface, axis=0)
    if (s <= 0).any():
        raise ValueError("Substrate signal is zero")
    return np.r_[f, s, (s - f) / s]


def measure(image, mask):
    if image.shape[:2] != mask.shape:
        raise ValueError("Image and mask dimensions differ")
    box, inside, band = regions(mask)
    return features(image[box][inside], image[box][band])


def uniform(index):
    # Mix each channel's pixel index independently, with 32-bit wraparound.
    x = np.asarray(index, dtype=np.uint32)
    x = (x ^ (x >> 16)) * np.uint32(0x7FEB352D)
    x = (x ^ (x >> 15)) * np.uint32(0x846CA68B)
    return ((x ^ (x >> 16)).astype(float) + 0.5) / 4294967296


def normal(index, seed):
    # Box-Muller. An overlapping pixel gets the same noise in every flake crop.
    i = (index.astype(np.uint32) * 2) ^ np.uint32((seed * 2654435761) & 0xFFFFFFFF)
    return np.sqrt(-2 * np.log(uniform(i))) * np.cos(2 * np.pi * uniform(i + 1))


def quantise(values):
    return np.floor(np.clip(values, 0, 255) + 0.5).astype(np.uint8)


def transform(rgb, kind, level, seed=0, indices=None):
    a = rgb.astype(float)
    if kind == "brightness":
        a *= level
    elif kind == "noise":
        if indices is None:
            indices = np.arange(rgb.size).reshape(rgb.shape)
        a += normal(indices, seed) * level
    elif kind == "blur":
        a = gaussian_filter(a, (level, level, 0), mode="nearest", truncate=4)
    elif kind != "original":
        raise ValueError(kind)
    return quantise(a)


def measurements(image, mask, number, evaluate=True):
    box, inside, band = regions(mask)
    patch = image[box]
    raw = np.vstack([patch[inside], patch[band]])
    n = int(inside.sum())

    def row(arr, kind, level, seed=0, clipped=0):
        return (
            kind,
            level,
            seed,
            n,
            len(raw) - n,
            clipped,
            *features(arr[:n], arr[n:]),
        )

    yield row(raw, "original", 0)
    if not evaluate:
        return
    for gain in LEVELS["brightness"]:
        yield row(
            transform(raw, "brightness", gain),
            "brightness",
            gain,
            clipped=float(np.mean((raw * gain > 255).any(axis=1))),
        )
    for width in LEVELS["blur"]:
        blurred = transform(patch, "blur", width)
        yield row(np.vstack([blurred[inside], blurred[band]]), "blur", width)

    def indices(region):
        y, x = np.nonzero(region)
        pixel = (y + box[0].start) * image.shape[1] + x + box[1].start
        return pixel[:, None] * 3 + np.arange(3)

    ii = np.vstack([indices(inside), indices(band)])
    for seed in range(10 * number + 1, 10 * number + 11):
        field = normal(ii, seed)
        for sd in LEVELS["noise"]:
            yield row(quantise(raw + field * sd), "noise", sd, seed)


def predict(model, values):
    x = (np.asarray(values) - model["mean"]) / model["scale"]
    return np.take(
        model["classes"],
        (x @ np.array(model["weights"]).T + model["bias"]).argmax(axis=-1),
    )
