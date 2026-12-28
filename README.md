# FlakeLab

**Can a model still count graphene layers when a microscope image gets darker, noisier or less sharp?**

[Try the experiment](https://schwiftysnail.github.io/graphene-contrast/#test-540) · [Read the four-page report](docs/paper.pdf) · [Inspect the results](docs/results/summary.csv)

Start with test 540, a region labelled as two layers. Move brightness from 100% to 60%. The model using raw colour switches from two to four layers. The model comparing the flake with its surroundings stays at two. Switch to test 38 and add two pixels of blur to see where contrast fails.

| Original · Test 540 | 60% brightness · Test 540 | Original · Test 38 |
| --- | --- | --- |
| ![Bilayer with its outline and substrate band](docs/assets/detail-original.png) | ![The same marked flake after dimming](docs/assets/detail-dim.png) | ![A different bilayer near a brighter region](docs/assets/test-38-view.png) |

Green outlines the flake. Amber marks the surrounding band. The examples were selected after evaluation to illustrate model behaviour. The crops have different scales. Images adapted from [Uslu et al. (2025)](https://doi.org/10.5281/zenodo.15765514).

## What the experiment found

Raw colour performed better on the original test images. The ranking reversed at 60% brightness. In the noisiest trial, the contrast model changed its answer much more often. Stability and accuracy answer different questions.

![Balanced accuracy for two models under brightness, noise and blur](docs/results/accuracy.png)

| Condition | Raw colour | Local contrast | Contrast minus colour, percentage points (95% interval) |
| --- | ---: | ---: | ---: |
| Original | 61.5% | 46.8% | −14.7 (−39.8, +17.5) |
| 60% brightness | 25.8% | 45.2% | +19.4 (+10.7, +30.5) |
| Noise SD 10 on an 8-bit scale | 61.4% | 48.6% | −12.8 (−35.1, +15.4) |
| Blur width 2 pixels | 52.5% | 50.5% | −2.1 (−26.1, +27.3) |

Balanced accuracy is the average of the four class recalls. Always guessing the most common training class gives 25%. Only 10 of 166 three-layer regions were correctly classified by local contrast on the original images. See the [confusion matrices](docs/results/errors.png) before using a prediction.

## How it works

1. **Use an existing outline.** Match MaskTerial's unlabelled 300-pixel COCO masks to the labelled records by file and geometry. The labels are training targets and test references. Only pixel measurements go into the models.
2. **Calculate two descriptions.** For each colour channel, measure the mean inside the flake (F) and the median in a square band 3 to 10 pixels outside it (S). Compare F with relative contrast, (S − F) / S. An ideal positive multiplier cancels out of this ratio. Rounding, clipping and contamination of the band can change it.
3. **Fit the same classifier twice.** Train standardised multinomial logistic regressions on 518 labelled regions from eight runs. Leave one run out at a time for training checks. Keep the nine test runs separate. No altered copies enter training.
4. **Change one condition at a time.** Score the same 671 regions under all 11 settings, using ten paired noise draws per noise level. Average repeats within a region. Resample whole test runs in pairs 2,000 times to estimate uncertainty. With only nine test runs these intervals are exploratory.

The study assumes an existing outline. Automatic detection is a separate research question. The test images are real. Changes to channel values are digital simulations. Performance on other substrates, cameras or microscopes remains untested. An imported mask may include multiple thicknesses or sample an unsuitable background.

## Reproduce the study

The released CSV files and PNG examples work without downloading the full archive. The two notebooks show [mask conversion and measurement](notebooks/01_mask_and_measurement.ipynb) and [figure reproduction](notebooks/02_reproduce_results.ipynb). Select the project environment as the notebook kernel in a Jupyter-compatible editor.

For a full rebuild, use Python 3.13. The tested environment was macOS on Apple silicon. The lock file records that environment. On another platform install the direct dependencies in `requirements.txt`.

```bash
git clone https://github.com/SchwiftySnail/graphene-contrast.git
cd graphene-contrast
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python reproduce.py --download
python tests/notebooks.py
```

The first rebuild retrieves the 815 MB [Real_GrapheneM.zip archive](https://zenodo.org/records/15765514/files/Real_GrapheneM.zip) and checks its Zenodo MD5. You can also place that file in `data/` and omit `--download`. The script rebuilds the tables, example images, trained models, figures and PDF. The [experiment settings](protocol.json) were recorded before scoring.

The [dataset guide](https://github.com/Jaluus/MaskTerial/blob/main/DATASETS.md) and [paper, Table 1](https://doi.org/10.1039/D5DD00156K) reverse the number of training and test images. The downloaded files put 325 in training and 357 in testing. The [inventory](docs/results/inventory.csv) preserves the archive split, records anonymised run IDs and includes images with no eligible masks. The audit checks for repeated filenames, duplicate image bytes, shared run names and missing annotation matches.

### Explore a local image

Serve the static site from the repository root.

```bash
python -m http.server 8423 --bind 127.0.0.1 --directory docs
```

Open [localhost](http://127.0.0.1:8423/). Use a PNG or JPEG and a matching opaque PNG mask. Use white (255) for one region and black (0) elsewhere. Images are limited to five million pixels. The app calculates estimates locally using the [exported model parameters](docs/assets/models.json). There is no image upload endpoint. The results charts always refer to the GrapheneM test set.

### Checks

```bash
python -m pytest -q
python tests/fixtures.py
npm install --no-save --package-lock=false playwright
node tests/site.cjs
```

For the last command, keep the local server running and have Chrome installed. The browser checks compare five images at eleven settings with the Python output, including one noise seed per level. They cover the reset control, invalid masks, local import traffic and phone layout. The independent Python checks use all noise repeats.

### Data and contributions

Uslu, J.-L., Nekrasov, A., Hermans, A., Beschoten, B., Leibe, B., Waldecker, L. and Stampfer, C. (2025) [Datasets from “MaskTerial: A Foundation Model for Automated 2D Material Flake Detection”](https://doi.org/10.5281/zenodo.15765514). Version 1. Zenodo. The [MIT notice](docs/assets/MaskTerial-LICENSE.txt) accompanies the supplied examples. JPEGs were decoded to PNG, masks were exported and illustrative crops were overlaid or dimmed.

This is an independent undergraduate project. The student selected the question, comparison scope and deliverables. OpenAI Codex implemented and ran the analysis, built the app and drafted the paper and documentation. The original researchers supplied the images and annotations. The report has not been peer reviewed.
