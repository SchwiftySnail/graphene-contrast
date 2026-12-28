"""Typeset the short paper. Generate the tables and numerical checks from the study."""

from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import matplotlib
import pandas as pd
from pathlib import Path
from flakes import ROOT, ASSETS, OUT

W, H = A4
M = 46
WIDTH = W - 2 * M
INK = "#173531"
SEA = "#086c58"
GREY = "#475c56"
RUST = "#a44926"
LINE = "#cedbd4"
SITE = "https://schwiftysnail.github.io/graphene-contrast/"
REPO = "https://github.com/SchwiftySnail/graphene-contrast"
for key, name in [
    ("Body", "DejaVuSans"),
    ("Bold", "DejaVuSans-Bold"),
    ("Title", "DejaVuSerif"),
]:
    pdfmetrics.registerFont(
        TTFont(
            key, str(Path(matplotlib.get_data_path()) / "fonts/ttf" / (name + ".ttf"))
        )
    )
pdfmetrics.registerFontFamily("Body", normal="Body", bold="Bold")
c = Canvas(str(ROOT / "docs/paper.pdf"), pagesize=A4, invariant=True)
c.setTitle("Graphene layer estimates under changes in image brightness, noise and blur")
c.setAuthor("FlakeLab | Undergraduate research project with AI assistance")


def text(x, t, s, size=10, font="Body", colour=INK, align="left"):
    c.setFont(font, size)
    c.setFillColor(HexColor(colour))
    (c.drawString if align == "left" else c.drawRightString)(x, H - t, s)


def rule(t):
    c.setStrokeColor(HexColor(LINE))
    c.setLineWidth(0.65)
    c.line(M, H - t, W - M, H - t)


def para(t, s, sz=10.3, lead=15.8, x=M, w=WIDTH, col=INK):
    p = Paragraph(
        s,
        ParagraphStyle(
            "body", fontName="Body", fontSize=sz, leading=lead, textColor=HexColor(col)
        ),
    )
    _, h = p.wrap(w, 800)
    p.drawOn(c, x, H - t - h)
    return t + h


def header(n, topic):
    text(M, 37, "FLAKELAB    /    GRAPHENE MICROSCOPY", 9, "Bold", SEA)
    text(W - M, 37, topic.upper(), 8.6, "Bold", GREY, "right")
    rule(49)
    rule(793)
    text(
        M,
        813,
        "Undergraduate research report     /     December 2026",
        8.6,
        "Body",
        GREY,
    )
    text(W - M, 813, f"{n}    /    4", 9, "Bold", SEA, "right")


def title(t, s):
    text(M, t, s, 23, "Title")


def sub(t, s):
    text(M, t, s, 13, "Bold", SEA)


def img(file, x, t, w, h):
    c.drawImage(
        ImageReader(str(file)),
        x,
        H - t - h,
        w,
        h,
        preserveAspectRatio=True,
        anchor="c",
        mask="auto",
    )


def finish(y):
    if y > 786:
        raise ValueError(f"Page overflow at {y}")
    print("Last element", round(y, 1))
    c.showPage()


def link(url, label):
    return '<a color="' + SEA + '" href="' + url + '"><u>' + label + "</u></a>"


s = pd.read_csv(OUT / "summary.csv")
d = pd.read_csv(OUT / "predictions.csv")
base = d[d.condition == "original"]


def get(k, v):
    return s[(s.condition == k) & (s.level == v)].iloc[0]


o = get("original", 0)
dim = get("brightness", 0.6)
assert len(base) == 671 and len(d) == 25498
assert (base[base.label == 3].contrast == 3).sum() == 10
assert (base[base.label == 3].contrast == 4).sum() == 118
assert list(d[(d.flake == 540) & (d.level == 0.6)][["colour", "contrast"]].iloc[0]) == [
    4,
    2,
]
assert list(
    d[(d.flake == 38) & (d.condition == "blur") & (d.level == 2)][
        ["colour", "contrast"]
    ].iloc[0]
) == [4, 3]

header(1, "Research question")
text(M, 92, "Graphene layer estimates under", 27, "Title")
text(M, 127, "changes in brightness, noise and blur", 25, "Title")
y = para(
    147,
    "How much does a thickness estimate depend on the way an optical microscope image is recorded? This study compares the colour of a graphene flake with its contrast against the surrounding surface.",
    12,
    18,
    col=GREY,
)
sub(y + 32, "Abstract")
y = para(
    y + 43,
    f"Two logistic regression models estimated one to four layers from supplied outlines in GrapheneM. Across {int(o.n)} held-out regions, raw colour gave higher balanced accuracy on the original images ({o.colour:.1%} versus {o.contrast:.1%}). When pixel values were multiplied by 0.6, the order reversed ({dim.colour:.1%} versus {dim.contrast:.1%}). Contrast estimates changed less under dimming but more under added noise. The contrast model correctly classified only 10 of 166 three-layer regions in the original images. These results describe sensitivity to digital changes on one dataset. They do not establish performance on a new microscope.",
)
y += 23
for j, (name, label) in enumerate(
    [
        ("detail-original", "Test 540   /   Original"),
        ("detail-dim", "Test 540   /   60% brightness"),
        ("test-38-view", "Test 38   /   Original"),
    ]
):
    x = M + j * 171
    img(ASSETS / (name + ".png"), x, y, 159, 159)
    text(x, y + 175, label, 8.6, "Bold", SEA)
y = para(
    y + 186,
    "<b>Figure 1.</b> Two regions labelled as bilayers. The green outline marks the sampled flake and the amber band estimates the background. The colour estimate for test 540 changes from two to four layers when dimmed. The contrast estimate stays at two. Crops have different scales. Adapted from Uslu et al. (2025a).",
    9,
    13,
    col=GREY,
)
sub(y + 31, "Why use the surrounding surface?")
y = para(
    y + 42,
    "Interference in the graphene, oxide and silicon stack makes visibility depend on illumination wavelength and oxide thickness (Blake et al., 2007). The substrate can therefore provide a local reference. If a uniform change scales both signals together, their ratio should stay constant. A neighbouring flake, a shadow or a clipped channel can invalidate that assumption.",
)
y = para(
    y + 16,
    link(SITE + "#test-540", "Try test 540 in the browser")
    + "     /     "
    + link(REPO, "Reproduce the analysis"),
    9.6,
)
finish(y)

header(2, "Methods")
title(91, "Measuring a marked flake")
sub(124, "Images and reference labels")
y = para(
    135,
    "The GrapheneM archive (Uslu et al., 2025a) contains 682 optical micrographs. Its folders assign 325 images from eight preparation runs to training and 357 from nine other runs to testing. The counts appear in reverse order in Table 1 of Uslu et al. (2025b). The analysis preserves the archive split. No preparation identifiers or identical image files crossed the split.",
)
y = para(
    y + 9,
    "The supplied 300-pixel annotation files contained 518 training and 671 test regions. The analysis matched unlabelled masks to reference labels by image and geometry. All regions passed the checks. A region is the unit of classification and an image can contain several. The labels come from the dataset. No independent thickness measurements were made here.",
)
sub(y + 29, "Two descriptions of the same region")
y = para(
    y + 40,
    "For each red, green and blue channel, F is the mean inside the outline and S is the median in a band 3 to 10 pixels outside it, measured by square dilation. The gap reduces direct edge contamination. A band with fewer than 100 pixels or a zero median in any channel fails the measurement.",
)
y += 12
c.setFillColor(HexColor("#e7f2eb"))
c.roundRect(M, H - y - 50, WIDTH, 50, 6, fill=1, stroke=0)
text(M + 13, y + 21, "C = (S − F) / S", 14, "Title", SEA)
text(
    M + 13,
    y + 39,
    "For test 540, the green channel gives (104 − 77.69) / 104 ≈ 0.253.",
    9.5,
)
y = para(
    y + 62,
    "Each model used three inputs, either the raw means F or the relative contrasts C. Scaling used training means and standard deviations. Both models used multinomial logistic regression with balanced class weights and L2 regularisation (C = 1 in scikit-learn). Training checks held out one preparation run at a time. The most frequent training class was two layers. Always choosing it gives 25% balanced accuracy.",
)
sub(y + 28, "Paired digital changes")
y = para(
    y + 39,
    "Each comparison kept the mask fixed and changed one factor. Brightness multipliers were 0.6, 0.8, 1.2 and 1.4. Gaussian blur widths were 0.5, 1 and 2 pixels. Independent additive Gaussian noise had a standard deviation of 2, 5 or 10 on the 0–255 channel scale. Both models received identical samples. Values were clipped to that range and rounded. Ten noise trials were averaged within each flake.",
)
y = para(
    y + 9,
    "Balanced accuracy averages the four class recalls. The change rate counts predictions that differ from the original estimate. For uncertainty, 2,000 paired resamples drew whole test runs with replacement. The 2.5th and 97.5th percentiles describe the gap in balanced accuracy. Only nine runs were available, so these intervals are exploratory.",
)
finish(y)

header(3, "Results")
title(90, "The effect depends on the change")
img(OUT / "accuracy.png", M, 107, WIDTH, 179)
y = para(
    296,
    "<b>Figure 2.</b> Balanced accuracy on the same 671 regions. A multiplier of 1 and zero added noise or blur denote the original images. The dashed line is the constant-class baseline. Lines join measured settings only.",
    9.1,
    13,
    col=GREY,
)
sub(y + 29, "Accuracy and changes in the predicted label")
y += 42
for i, fields in enumerate(
    [["Setting", "Colour", "Contrast", "Gap (95% interval)", "Changed (%)"]]
    + [
        [
            label,
            f"{r.colour:.1%}",
            f"{r.contrast:.1%}",
            f"{100 * r.difference:+.1f}  ({100 * r.low:+.1f}, {100 * r.high:+.1f})",
            f"{r.colour_flip:.1%} / {r.contrast_flip:.1%}",
        ]
        for label, r in [
            ("Original", o),
            ("Brightness ×0.6", dim),
            ("Brightness ×1.4", get("brightness", 1.4)),
            ("Noise SD 10", get("noise", 10)),
            ("Blur 2 px", get("blur", 2)),
        ]
    ]
):
    for j, (x, v) in enumerate(zip([0, 145, 211, 391, WIDTH], fields)):
        text(
            M + x,
            y + 16,
            v,
            9,
            "Bold" if i == 0 else "Body",
            SEA if i == 0 else INK,
            "right" if j else "left",
        )
    rule(y + 23)
    y += 23
y = para(
    y + 10,
    "<b>Table 1.</b> The gap is contrast minus colour in percentage points. The final column gives the percentage of predictions that changed for raw colour and relative contrast, in that order.",
    9.1,
    13,
    col=GREY,
)
sub(y + 29, "Dimming changed the ranking")
y = para(
    y + 40,
    f"At 60% brightness, the colour model lost {-100 * dim.colour_change:.1f} percentage points of balanced accuracy and the contrast model lost {-100 * dim.contrast_change:.1f}. Multiplying both F and S by an identical positive factor cancels in the ratio. Rounding and clipping can disturb this cancellation. At 140% brightness, an average of {get('brightness', 1.4).clipping:.1%} of sampled pixels per region exceeded the range in at least one channel before clipping.",
)
y = para(
    y + 10,
    "The pattern reversed for noise. At a standard deviation of 10, the contrast model changed 19.2% of decisions and the colour model changed 1.3%. With two-pixel blur their balanced accuracies were close. The intervals for the original, noisy and blurred images span zero, so the observed ranking may depend on which preparation runs are included.",
)
finish(y)

header(4, "Discussion")
title(90, "A stable answer can still be wrong")
img(OUT / "errors.png", M, 101, WIDTH, 158)
y = para(
    266,
    "<b>Figure 3.</b> Counts on original test images. Rows contain 184, 193, 166 and 128 labelled regions respectively. Correct estimates lie on the diagonal. The contrast model assigned 118 of the 166 three-layer regions to four layers.",
    9.1,
    13,
    col=GREY,
)
sub(y + 30, "Where the comparison breaks down")
y = para(
    y + 41,
    "The colour model called test 38, a bilayer, four layers before and after two-pixel blur. Its answer was stable and incorrect. The contrast estimate moved from two layers to three. Examples were chosen after scoring to illustrate specific errors.",
)
y = para(
    y + 10,
    "The band may contain other material. Nearby flakes and dirt can alter it, and blur can mix edge pixels into both regions. The data cannot isolate each cause. Accuracy also depends on the outlines. A detector could introduce missed flakes and additional boundary errors.",
)
sub(y + 28, "What to measure next")
y = para(
    y + 39,
    "Re-image the same regions at several exposure and focus settings. Hold the spectrum, substrate and camera processing fixed. Record raw intensities and verify the labels independently to test whether the brightness effect transfers to the microscope.",
)
sub(y + 28, "References")
y += 34
authors = "Uslu, J.-L., Nekrasov, A., Hermans, A., Beschoten, B., Leibe, B., Waldecker, L. and Stampfer, C."
for ref in [
    "Blake, P., Novoselov, K.S., Castro Neto, A.H., Jiang, D., Yang, R., Booth, T.J., Geim, A.K. and Hill, E.W. (2007) ‘Making graphene visible’, Applied Physics Letters, 91(6), 063124. "
    + link("https://doi.org/10.1063/1.2768624", "doi.org/10.1063/1.2768624"),
    authors
    + " (2025a) Datasets from “MaskTerial: A Foundation Model for Automated 2D Material Flake Detection”. Version 1 [Dataset]. Zenodo. "
    + link(
        "https://doi.org/10.5281/zenodo.15765514", "doi.org/10.5281/zenodo.15765514"
    ),
    authors
    + " (2025b) ‘MaskTerial: a foundation model for automated 2D material flake detection’, Digital Discovery, 4(12), pp. 3744–3752. "
    + link("https://doi.org/10.1039/D5DD00156K", "doi.org/10.1039/D5DD00156K"),
]:
    y = para(y + 5, ref, 8.4, 11.8)
y = para(
    y + 12,
    "<b>Contributions.</b> The student chose the research question and scope. OpenAI Codex implemented the analysis and website, ran the calculations and drafted this report. Uslu et al. supplied the images and labels. This independent undergraduate report has not undergone peer review.",
    8.5,
    12,
    col=GREY,
)
finish(y)
c.save()
