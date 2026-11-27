#!/usr/bin/env python3
"""Figure 2 of the Paper 3 manuscript: annual electricity consumption from CBECI's
best-guess estimates and from this repository's implementation of the CBECI methodology.

Reads <in-dir>/annual_comparison.csv, written by validation/cbeci_replication.py, and
writes <in-dir>/figure2_cbeci_replication.png at 300 dpi, or the path given by --out. It
refuses to overwrite an existing figure. The font is Liberation Serif, with DejaVu Serif
as the fallback; the script prints which one it used.

Two stacked panels share the year axis:
  (a) annual consumption in TWh on a logarithmic axis, CBECI against the implementation
      run with one-day hashrate and $50/MWh (columns CBECI_TWh and TWh_H_1day);
  (b) the percent difference of the implementation from CBECI (column PctDiff_H_1day).

The figure size in inches is read from the manuscript, so that the new image has the
aspect ratio of the drawing it replaces and the drawing's extent need not change. The
size is the wp:extent of the picture inside the Figure 2 caption's text box, found through
the bookmark Ref_Figure1_number_only. Pass --size-in WIDTH HEIGHT to bypass the docx.

The style is that of Figures 4-9, which scenarios/analyze_results.py draws (set_pub_style,
COLORS, top_legend). Those figures are drawn 14.5 in wide. The manuscript embeds
Figures 5-9 at 6.925 in wide and Figure 4 at 6.521 in wide. This figure is drawn at its
printed width, so every font size, line width, tick size and label pad of set_pub_style
is multiplied by SCALE = width / 14.5 (0.478 at the manuscript width of 6.925 in). The
printed text and lines then have the size they have in Figures 5-9. Figure 4 prints
about 6% smaller than this figure. The style elements taken from Figures 4-9 are these:
  * black text, ticks and left and bottom spines; the top and right spines are hidden;
  * CBECI, the reference series, is drawn in COLORS["hist"] (#111111) and the
    implementation and the bars in COLORS["fixed"] (#1f77b4);
  * a light grey grid (matplotlib's default grid colour at alpha 0.25) on both axes of
    panel (a), and on the y axis only in panel (b), as in Figure 8. Here the grid is
    drawn behind the bars. This differs from Figure 8, whose grid is drawn over its bars;
  * a frameless figure legend in one row, centred above panel (a), with the axes laid
    out by tight_layout below it.
The two series of panel (a) nearly coincide. CBECI is drawn dashed, with hollow squares,
on top of the implementation, which is drawn solid with filled circles. The implementation
shows through the gaps of the dashes and inside the hollow squares, and the two series
differ in line style and marker shape as well as in colour, so they stay distinguishable
in grayscale print.

Usage:
    python validation/plot_cbeci_replication.py
    python validation/plot_cbeci_replication.py --in-dir data/results/cbeci_replication_v3
    python validation/plot_cbeci_replication.py --out data/results/cbeci_replication_v3/figure2_cbeci_replication_liberation.png
"""

import argparse
import os
import sys
import zipfile
import xml.etree.ElementTree as ET

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_IN_DIR = "data/results/cbeci_replication_v3"
DEFAULT_DOCX = ("/home/jynurso/gitea/bitcoin-mining-research/Thesis_Papers/Paper_3/"
                "network_model_paper_3_short_version_restructured-tracked.docx")
OUT_NAME = "figure2_cbeci_replication.png"
DPI = 300
EMU_PER_INCH = 914400

# Copied from scenarios/analyze_results.py: NOTEBOOK_WIDTH_IN, COLORS["hist"] and
# COLORS["fixed"], and the sizes in set_pub_style. That module is not imported, because
# importing it reads config.py and the run settings. Keep these in step with it.
NOTEBOOK_WIDTH_IN = 14.5       # width at which Figures 4-9 are drawn
CBECI_COLOR = "#111111"        # COLORS["hist"]: the historical / reference series
IMPL_COLOR = "#1f77b4"         # COLORS["fixed"]: the simulated / model series
GRID_COLOR = "#b0b0b0"         # matplotlib's default grid.color, which Figures 4-9 use
# set_pub_style sizes at the notebook width, in points. tick_* and label_pad are
# matplotlib's defaults (ticks 3.5 pt long, 0.8 pt wide, 3.5 pt pad; axis labels 4.0 pt
# from the tick labels), which set_pub_style leaves unchanged.
NOTEBOOK_STYLE = {
    "font_size": 11, "label_size": 12, "title_size": 13, "legend_size": 10,
    "tick_label_size": 10, "axes_linewidth": 1.0, "grid_linewidth": 0.8,
    "line_width": 2.0, "tick_length": 3.5, "tick_width": 0.8, "tick_pad": 3.5,
    "label_pad": 4.0,
}
GRID_ALPHA = 0.25
# Marker sizes, the offset of the "+8.9%" label above its bar, and the pad of the white
# box behind that label, at the notebook width, in points; Figures 4-9 have neither
# markers nor bar labels. The pad must stay below ANNOTATION_OFFSET, or the box would
# cover the top of the bar.
MARKER_CIRCLE = 6.5
MARKER_SQUARE = 9.0
MARKER_EDGE = 1.2
ANNOTATION_OFFSET = 4.0
ANNOTATION_BOX_PAD = 2.0

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
}
BOOKMARK = "Ref_Figure1_number_only"


def figure_size_from_docx(path):
    """Return (width_in, height_in) of the Figure 2 picture, plus its media part name."""
    z = zipfile.ZipFile(path)
    doc = ET.fromstring(z.read("word/document.xml"))
    rels = ET.fromstring(z.read("word/_rels/document.xml.rels"))
    target = {r.get("Id"): r.get("Target") for r in rels}
    w = "{%s}" % NS["w"]
    parent = {c: p for p in doc.iter() for c in p}
    marks = [b for b in doc.iter(w + "bookmarkStart") if b.get(w + "name") == BOOKMARK]
    if not marks:
        sys.exit("bookmark %s not found in %s" % (BOOKMARK, path))
    # The first bookmark of that name sits in the Figure 2 caption, in the paragraph
    # that also holds the picture (mc:Choice copy).
    para = parent[marks[0]]
    inline = para.find(".//wp:inline", NS)
    if inline is None:
        sys.exit("no inline picture beside the Figure 2 caption bookmark")
    ext = inline.find("wp:extent", NS)
    blip = inline.find(".//a:blip", NS)
    rid = blip.get("{%s}embed" % NS["r"])
    return (int(ext.get("cx")) / EMU_PER_INCH, int(ext.get("cy")) / EMU_PER_INCH,
            "word/" + target[rid])


def pick_font():
    """Liberation Serif (metric-compatible with Times New Roman), else DejaVu Serif.

    matplotlib reads installed fonts from a cache that can predate the installation, so
    Liberation Serif may be on disk but missing from font_manager.fontManager. In that
    case every LiberationSerif-*.ttf found on the system is added for this run only.
    """
    def names():
        return {f.name for f in font_manager.fontManager.ttflist}
    if "Liberation Serif" not in names():
        for path in font_manager.findSystemFonts(fontext="ttf"):
            if os.path.basename(path).startswith("LiberationSerif-"):
                font_manager.fontManager.addfont(path)
    for name in ("Liberation Serif", "DejaVu Serif"):
        if name in names():
            return name
    return "serif"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--in-dir", default=DEFAULT_IN_DIR,
                    help="directory holding annual_comparison.csv (relative to the repo root)")
    ap.add_argument("--out",
                    help="output PNG (relative to the repo root); default <in-dir>/" + OUT_NAME)
    ap.add_argument("--docx", default=DEFAULT_DOCX,
                    help="manuscript whose Figure 2 drawing fixes the figure size")
    ap.add_argument("--size-in", nargs=2, type=float, metavar=("W", "H"),
                    help="figure size in inches; skips reading the docx")
    args = ap.parse_args()

    in_dir = args.in_dir if os.path.isabs(args.in_dir) else os.path.join(ROOT, args.in_dir)
    if args.out:
        out = args.out if os.path.isabs(args.out) else os.path.join(ROOT, args.out)
    else:
        out = os.path.join(in_dir, OUT_NAME)
    if os.path.exists(out):
        sys.exit("refusing to overwrite %s" % out)
    df = pd.read_csv(os.path.join(in_dir, "annual_comparison.csv"))
    need = {"year", "CBECI_TWh", "TWh_H_1day", "PctDiff_H_1day"}
    if not need <= set(df.columns):
        sys.exit("annual_comparison.csv lacks columns %s" % sorted(need - set(df.columns)))
    df = df.sort_values("year")
    if list(df["year"]) != list(range(2011, 2024)):
        sys.exit("expected exactly the years 2011-2023, got %s" % list(df["year"]))

    if args.size_in:
        width, height = args.size_in
        media = "(--size-in)"
    else:
        width, height, media = figure_size_from_docx(args.docx)
    font = pick_font()
    print("figure size %.4f x %.4f in (media part %s), font %s" % (width, height, media, font))

    fig = build_figure(df, width, height, font)
    fig.savefig(out, dpi=DPI)
    print("wrote", out)


def build_figure(df, width, height, font):
    """Draw both panels on a figure of width x height inches and return the figure.

    df holds the columns year, CBECI_TWh, TWh_H_1day and PctDiff_H_1day, sorted by year.
    """
    scale = width / NOTEBOOK_WIDTH_IN
    sz = {k: v * scale for k, v in NOTEBOOK_STYLE.items()}
    print("style scale %.4f (figure width %.4f in / notebook width %.1f in)"
          % (scale, width, NOTEBOOK_WIDTH_IN))
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": [font],
        "mathtext.fontset": "stix",
        "font.size": sz["font_size"],
        "axes.labelsize": sz["label_size"],
        "axes.titlesize": sz["title_size"],
        "legend.fontsize": sz["legend_size"],
        "xtick.labelsize": sz["tick_label_size"],
        "ytick.labelsize": sz["tick_label_size"],
        "axes.linewidth": sz["axes_linewidth"],
        "axes.spines.top": False,
        "axes.spines.right": False,
        "grid.color": GRID_COLOR,
        "grid.alpha": GRID_ALPHA,
        "grid.linewidth": sz["grid_linewidth"],
        "lines.linewidth": sz["line_width"],
        "xtick.major.size": sz["tick_length"],
        "ytick.major.size": sz["tick_length"],
        "xtick.major.width": sz["tick_width"],
        "ytick.major.width": sz["tick_width"],
        "xtick.major.pad": sz["tick_pad"],
        "ytick.major.pad": sz["tick_pad"],
        "axes.labelpad": sz["label_pad"],
        "text.color": "black",
        "axes.labelcolor": "black",
        "axes.edgecolor": "black",
        "xtick.color": "black",
        "ytick.color": "black",
    })

    fig, (ax_a, ax_b) = plt.subplots(2, 1, figsize=(width, height), dpi=DPI, sharex=True,
                                     gridspec_kw={"height_ratios": [0.62, 0.38]})
    years = df["year"].to_numpy()

    # ---- panel (a). CBECI (dashed, hollow squares) is drawn over the implementation
    # (solid, filled circles), so the implementation shows through the dash gaps and
    # inside the squares where the two series coincide.
    ax_a.plot(years, df["TWh_H_1day"], color=IMPL_COLOR, linestyle="-",
              marker="o", markersize=MARKER_CIRCLE * scale, markeredgewidth=0,
              label="Our implementation", zorder=2)
    ax_a.plot(years, df["CBECI_TWh"], color=CBECI_COLOR, linestyle="--",
              marker="s", markersize=MARKER_SQUARE * scale, markerfacecolor="none",
              markeredgewidth=MARKER_EDGE * scale, label="CBECI best guess", zorder=3)
    ax_a.set_yscale("log")
    ax_a.set_ylim(0.07, 220)
    ax_a.set_yticks([0.1, 1, 10, 100])
    ax_a.set_yticklabels(["0.1", "1", "10", "100"])
    ax_a.minorticks_off()
    ax_a.set_ylabel("Annual electricity\nconsumption (TWh)")
    ax_a.grid(True, which="major", axis="both")
    ax_a.tick_params(axis="x", labelbottom=False)

    # ---- panel (b). The grid is on the y axis only and sits behind the bars.
    pct = df["PctDiff_H_1day"].to_numpy()
    ax_b.bar(years, pct, width=0.6, color=IMPL_COLOR, zorder=3)
    ax_b.axhline(0, color=CBECI_COLOR, linewidth=sz["axes_linewidth"], zorder=4)
    ax_b.set_ylim(-5, 12)
    ax_b.set_yticks([-5, 0, 5, 10])
    ax_b.set_ylabel("Difference from\nCBECI (%)")
    peak = int(abs(pct).argmax())
    # The label sits on the y = 10 grid line, and no offset fits it between the bar top
    # and that line. A white box behind the label hides the grid line inside the label.
    ax_b.annotate("%+.1f%%" % pct[peak], (years[peak], pct[peak]),
                  xytext=(0, ANNOTATION_OFFSET * scale),
                  textcoords="offset points", ha="center", va="bottom",
                  fontsize=sz["tick_label_size"], zorder=5,
                  bbox=dict(facecolor="white", edgecolor="none",
                            pad=ANNOTATION_BOX_PAD * scale))
    ax_b.set_xticks(years)
    ax_b.set_xlim(years.min() - 0.7, years.max() + 0.7)
    ax_b.set_xlabel("Year")
    ax_b.grid(True, which="major", axis="y")
    ax_b.set_axisbelow(True)

    # Panel letters above the top-left corner of each axes, bold, as in Figure 3; the
    # size is Figure 3's 13 pt at the notebook width (the title size of Figures 4-9).
    for ax, letter in ((ax_a, "(a)"), (ax_b, "(b)")):
        ax.text(0.0, 1.02, letter, transform=ax.transAxes, ha="left", va="bottom",
                fontsize=sz["title_size"], fontweight="bold")

    # Legend above panel (a), as top_legend and layout_with_fig_legends in
    # scenarios/analyze_results.py: CBECI first, then the implementation.
    h, lab = ax_a.get_legend_handles_labels()
    order = [lab.index("CBECI best guess"), lab.index("Our implementation")]
    leg = fig.legend([h[i] for i in order], [lab[i] for i in order], loc="upper center",
                     ncol=2, frameon=False, bbox_to_anchor=(0.5, 1.0))
    fig.canvas.draw()
    hpx = fig.get_figheight() * fig.dpi
    t = leg.get_window_extent(fig.canvas.get_renderer()).height / hpx + 0.01
    fig.tight_layout(rect=[0, 0, 1, 1 - t])
    fig.align_ylabels([ax_a, ax_b])
    return fig


if __name__ == "__main__":
    main()
