#!/usr/bin/env python3
"""figstyle.py - one look for every diagram of the tutorials, made to be shown on a slide.

A figure is a 16:9 slide, 13.333 x 7.5 in: a point of type here is a point on a PowerPoint or Keynote slide of the
usual size. Nothing is set smaller than 14 pt. Each figure is saved twice: an SVG with its text as outlines (the same
on every machine) and a PNG 2560 pixels wide.

    import figstyle as fs
    plt = fs.setup()

    fig, ax = fs.chart("The headline says the finding", "the conditions, in one line", evidence="simulated")
    ax.plot(x, y, color=fs.BLUE); fs.end_label(ax, x[-1], y[-1], "3 x 3 grid")
    fs.refline(ax, 30, "needed: 30 dB")
    fs.footer(fig, "sim/concept/decision.py")
    fs.save(fig, "t1_decision")                       # docs/tutorials/img/t1_decision.svg and .png

A title, subtitle or footer that runs off the slide is reported on standard output ("figstyle: TITLE TOO LONG ..."):
shorten it. About 50 characters fit in a title beside its tag, 100 in a subtitle, 130 in a footer.

    fig, ax = fs.canvas("A drawing, not a plot", "its units are 160 x 90, y up", evidence="design")
    fs.box(ax, 10, 40, 30, 14, "LNA", "two stages"); fs.arrow(ax, (40, 47), (55, 47), label="1.3 ns")

Rules that every figure keeps (they are why the helpers are as they are):
  - the title states what the figure shows, the subtitle its conditions; the tag at the top right says what kind of
    number it is: MEASURED, SIMULATED, ESTIMATED, DATA SHEET or DESIGN. A simulated curve must say so on the slide;
  - one y axis; colours in the fixed order of SERIES and never reused for another thing within a figure;
    text is never in a series colour (a coloured mark beside it carries the identity);
  - lines 2.5 pt, markers 9 pt with a white ring, grid and axes hairlines; limits and targets are dashed grey lines
    that end in their name and number; labels at the ends of lines rather than a legend where they fit;
  - STATUS colours (GOOD, WARN, CRIT) only where the colour means good or bad, and always with a word.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "tutorials", "img")

W_IN, H_IN = 13.333, 7.5
SURFACE, INK, INK2, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e6e6e6", "#b3b3b3"
PANEL, PANEL_EDGE = "#f6f7f9", "#c9ccd1"
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
MAGENTA, GREEN, VIOLET, RED = "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"
SERIES = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED]
BLUE_RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]    # light to dark
BLUE_WASH, ORANGE_WASH, AQUA_WASH, YELLOW_WASH = "#e6f1fe", "#fdebe1", "#dff6f1", "#fdf2d6"
VIOLET_WASH, RED_WASH, GREEN_WASH = "#ece8fb", "#fde6e6", "#e0f1e3"
GOOD, WARN, SERIOUS, CRIT = "#0aac23", "#fbb315", "#f18a59", "#dc3c3d"

T_TITLE, T_SUB, T_BODY, T_SMALL, T_MIN = 27, 18, 17, 15, 14
EVIDENCE = {"measured": "MEASURED", "simulated": "SIMULATED", "estimated": "ESTIMATED", "datasheet": "DATA SHEET",
            "design": "DESIGN", "computed": "COMPUTED", "concept": "CONCEPT"}


def setup():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    have = {f.name for f in font_manager.fontManager.ttflist}
    family = [n for n in ("Inter", "DejaVu Sans") if n in have] or ["sans-serif"]
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "font.family": family + ["DejaVu Sans"], "font.size": T_BODY, "svg.fonttype": "path",
        "axes.edgecolor": AXIS, "axes.linewidth": 1.0, "axes.labelcolor": INK2, "axes.labelsize": T_BODY,
        "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 1.0, "grid.linestyle": "-",
        "xtick.color": AXIS, "ytick.color": AXIS, "xtick.labelcolor": INK2, "ytick.labelcolor": INK2,
        "xtick.labelsize": T_SMALL, "ytick.labelsize": T_SMALL, "xtick.major.size": 5, "ytick.major.size": 0,
        "lines.linewidth": 2.5, "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round",
        "lines.markersize": 9, "lines.markeredgecolor": SURFACE, "lines.markeredgewidth": 2,
        "legend.frameon": False, "legend.labelcolor": INK, "legend.fontsize": T_SMALL,
        "mathtext.fontset": "dejavusans", "axes.unicode_minus": True,
    })
    return plt


def _head(fig, title, subtitle, evidence):
    r = fig.canvas.get_renderer()
    inv = fig.transFigure.inverted()
    limit = 0.957
    if evidence:
        word = EVIDENCE.get(evidence, evidence.upper())
        t = fig.text(0.957, 0.945, word, fontsize=T_MIN, fontweight="bold", color=INK2, ha="right", va="center",
                     bbox=dict(boxstyle="round,pad=0.45,rounding_size=0.9", fc=PANEL, ec=PANEL_EDGE, lw=1.0))
        limit = t.get_window_extent(r).transformed(inv).x0 - 0.02
    t = fig.text(0.045, 0.945, title, fontsize=T_TITLE, fontweight="bold", color=INK, ha="left", va="center")
    if t.get_window_extent(r).transformed(inv).x1 > limit:
        print("figstyle: TITLE TOO LONG, it runs into the tag or off the slide: %r" % title)
    if subtitle:
        subtitle = subtitle[0].upper() + subtitle[1:]
        t = fig.text(0.045, 0.882, subtitle, fontsize=T_SUB, color=INK2, ha="left", va="center")
        if t.get_window_extent(r).transformed(inv).x1 > 0.965:
            print("figstyle: SUBTITLE TOO LONG, it runs off the slide: %r" % subtitle)


def chart(title, subtitle=None, evidence=None, rect=(0.085, 0.135, 0.865, 0.675), ncols=1, nrows=1, wspace=0.22,
          hspace=0.3, sharey=False, sharex=False):
    """A slide with a plot (or a grid of them). Returns (fig, ax) or (fig, array of axes)."""
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(W_IN, H_IN))
    _head(fig, title, subtitle, evidence)
    x0, y0, w, h = rect
    gs = fig.add_gridspec(nrows, ncols, left=x0, bottom=y0, right=x0 + w, top=y0 + h, wspace=wspace, hspace=hspace)
    if ncols == 1 and nrows == 1:
        return fig, fig.add_subplot(gs[0, 0])
    axs, first = [], None
    for r in range(nrows):
        for c in range(ncols):
            a = fig.add_subplot(gs[r, c], sharey=first if sharey else None, sharex=first if sharex else None)
            first = first or a
            axs.append(a)
    return fig, axs


def canvas(title=None, subtitle=None, evidence=None, w=160.0, h=90.0, top=None):
    """A slide to draw on: one axes over the whole slide, x 0..w, y 0..h (y up), no frame. With a title, keep the
    drawing below y = 0.84 h."""
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(W_IN, H_IN))
    if title:
        _head(fig, title, subtitle, evidence)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    ax.set_facecolor("none")
    return fig, ax


def panel_title(ax, text, sub=None):
    """A small title over one plot of a grid."""
    ax.text(0, 1.045 if not sub else 1.10, text, transform=ax.transAxes, fontsize=T_BODY, fontweight="bold",
            color=INK, ha="left", va="bottom")
    if sub:
        ax.text(0, 1.025, sub, transform=ax.transAxes, fontsize=T_MIN, color=INK2, ha="left", va="bottom")


def footer(fig, text, y=0.035):
    """Where the figure's numbers come from: a script, a data sheet, a measurement's file. One line."""
    t = fig.text(0.045, y, text, fontsize=T_MIN, color=INK2, ha="left", va="center")
    if t.get_window_extent(fig.canvas.get_renderer()).transformed(fig.transFigure.inverted()).x1 > 0.965:
        print("figstyle: FOOTER TOO LONG, it runs off the slide: %r" % text)


def refline(ax, value, text, axis="y", side="right", dy=0.012, color=INK2):
    """A limit, target or threshold: dashed, grey, ending in its name and number."""
    if axis == "y":
        ax.axhline(value, color=color, lw=1.5, ls=(0, (6, 4)), zorder=1.5)
        x = 0.995 if side == "right" else 0.005
        ax.annotate(text, (x, value), xycoords=ax.get_yaxis_transform(), xytext=(0, 4), textcoords="offset points",
                    fontsize=T_MIN, color=color, ha="right" if side == "right" else "left", va="bottom", zorder=2.5,
                    bbox=dict(boxstyle="square,pad=0.05", fc=SURFACE, ec="none"))
    else:
        ax.axvline(value, color=color, lw=1.5, ls=(0, (6, 4)), zorder=1.5)
        ax.text(value, 0.995 if side == "right" else 0.02, " " + text, transform=ax.get_xaxis_transform(),
                fontsize=T_MIN, color=color, ha="left", va="top" if side == "right" else "bottom")


def end_label(ax, x, y, text, dx=8, dy=0, ha="left", size=None, weight="normal"):
    """A line's name at its end, in ink (the line carries the colour)."""
    ax.annotate(text, (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=size or T_SMALL, color=INK,
                ha=ha, va="center", fontweight=weight, annotation_clip=False)


def dot(ax, x, y, color, size=9, **kw):
    ax.plot([x], [y], "o", color=color, ms=size, mec=SURFACE, mew=2, zorder=5, clip_on=False, **kw)


def legend_row(fig, items, x=0.045, y=0.83, gap=0.02, size=None):
    """A legend as one row of keys under the subtitle: items = [(colour, text)] or [(colour, text, 'line'|'box'|'dot')]."""
    from matplotlib.lines import Line2D
    from matplotlib.patches import Rectangle
    r = fig.canvas.get_renderer()
    for it in items:
        color, text, kind = (it + ("line",))[:3]
        if kind == "box":
            fig.add_artist(Rectangle((x, y - 0.011), 0.02, 0.022, transform=fig.transFigure, fc=color, ec="none"))
        elif kind == "dot":
            fig.add_artist(Line2D([x + 0.01], [y], transform=fig.transFigure, marker="o", ms=10, color=color,
                                  mec=SURFACE, mew=2, ls="none"))
        else:
            fig.add_artist(Line2D([x, x + 0.024], [y, y], transform=fig.transFigure, color=color, lw=3.2,
                                  solid_capstyle="round", ls="-" if kind == "line" else kind))
        t = fig.text(x + 0.031, y, text, fontsize=size or T_SMALL, color=INK, ha="left", va="center")
        x = t.get_window_extent(r).transformed(fig.transFigure.inverted()).x1 + gap + 0.012


# ---- drawing on a canvas -------------------------------------------------------------------------------------------
def box(ax, x, y, w, h, title=None, sub=None, fc=SURFACE, ec=PANEL_EDGE, lw=1.6, size=None, subsize=None, r=1.6,
        ink=INK, weight="bold", accent=None, zorder=3, align="center"):
    """A rounded box with a bold name and a grey second line. accent: a colour for a 1.2-unit bar on its left side."""
    from matplotlib.patches import FancyBboxPatch, Rectangle
    ax.add_patch(FancyBboxPatch((x + r, y + r), w - 2 * r, h - 2 * r, boxstyle="round,pad=%g,rounding_size=%g" % (r, r),
                                fc=fc, ec=ec, lw=lw, zorder=zorder, joinstyle="round"))
    if accent:
        ax.add_patch(Rectangle((x + 0.25, y + r), 1.1, h - 2 * r, fc=accent, ec="none", zorder=zorder + 0.1))
    cx = x + w / 2 if align == "center" else x + 2.6
    if title and sub:
        ax.text(cx, y + h * 0.62, title, fontsize=size or T_BODY, fontweight=weight, color=ink, ha=align,
                va="center", zorder=zorder + 1)
        ax.text(cx, y + h * 0.30, sub, fontsize=subsize or T_MIN, color=INK2 if ink == INK else ink, ha=align,
                va="center", zorder=zorder + 1, linespacing=1.15)
    elif title:
        ax.text(cx, y + h / 2, title, fontsize=size or T_BODY, fontweight=weight, color=ink, ha=align, va="center",
                zorder=zorder + 1, linespacing=1.15)


def arrow(ax, p0, p1, color=INK2, lw=2.5, label=None, label_dy=2.4, label_dx=0, size=None, head=14, style="-|>",
          ls="-", zorder=4, label_color=INK, weight="normal", rad=0.0):
    """An arrow from p0 to p1; its label sits beside the middle, in ink."""
    from matplotlib.patches import FancyArrowPatch
    ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle=style, mutation_scale=head, color=color, lw=lw, ls=ls,
                                 shrinkA=0, shrinkB=0, zorder=zorder, joinstyle="round", capstyle="round",
                                 connectionstyle="arc3,rad=%g" % rad))
    if label:
        ax.text((p0[0] + p1[0]) / 2 + label_dx, (p0[1] + p1[1]) / 2 + label_dy, label, fontsize=size or T_MIN,
                color=label_color, ha="center", va="center", fontweight=weight, zorder=zorder + 1)


def path(ax, pts, color=INK2, lw=2.5, head=True, ls="-", zorder=4, mut=14):
    """A line through pts with square corners, an arrow head at its end."""
    from matplotlib.patches import FancyArrowPatch
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    if head and len(pts) >= 2:
        ax.plot(xs[:-1], ys[:-1], color=color, lw=lw, ls=ls, zorder=zorder, solid_capstyle="round",
                solid_joinstyle="round")
        ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="-|>", mutation_scale=mut, color=color, lw=lw,
                                     ls=ls, shrinkA=0, shrinkB=0, zorder=zorder))
    else:
        ax.plot(xs, ys, color=color, lw=lw, ls=ls, zorder=zorder, solid_capstyle="round", solid_joinstyle="round")


def text(ax, x, y, s, size=None, color=INK, ha="center", va="center", weight="normal", **kw):
    return ax.text(x, y, s, fontsize=size or T_BODY, color=color, ha=ha, va=va, fontweight=weight, **kw)


def pill(ax, x, y, s, fc=PANEL, ec=PANEL_EDGE, ink=INK, size=None, weight="bold", ha="center"):
    """A short label in a rounded tag: a time, a level, a name."""
    return ax.text(x, y, s, fontsize=size or T_MIN, color=ink, ha=ha, va="center", fontweight=weight, zorder=6,
                   bbox=dict(boxstyle="round,pad=0.35,rounding_size=0.8", fc=fc, ec=ec, lw=1.0))


def save(fig, name, folder=None, dpi=192):
    """Write name.svg (text as outlines, the same bytes on every run) and name.png (2560 px wide)."""
    import matplotlib.pyplot as plt
    folder = folder or IMG
    os.makedirs(folder, exist_ok=True)
    plt.rcParams["svg.hashsalt"] = name
    fig.savefig(os.path.join(folder, name + ".svg"), format="svg", metadata={"Date": None})
    fig.savefig(os.path.join(folder, name + ".png"), dpi=dpi, metadata={"Software": None})
    plt.close(fig)
    print("wrote %s.svg and .png in %s" % (name, os.path.relpath(folder, os.path.dirname(HERE))))


if __name__ == "__main__":                                   # a specimen, to look at the style: build/figstyle_demo.png
    import numpy as np
    plt = setup()
    out = os.path.join(os.path.dirname(HERE), "build", "figstyle")
    fig, ax = chart("The headline says the finding", "the conditions, in one line", evidence="simulated")
    x = np.linspace(0, 10, 200)
    for i, n in enumerate(("first", "second", "third")):
        y = np.exp(-x / (3 + 2 * i)) * 40
        ax.plot(x, y, color=SERIES[i])
        end_label(ax, x[-1], y[-1], n)
    refline(ax, 10, "limit: 10 dB", side="left")
    ax.set_xlabel("time (ns)")
    ax.set_ylabel("level (dB)")
    footer(fig, "docs/figstyle.py: a specimen")
    save(fig, "demo_chart", out)
    fig, ax = canvas("A drawing on the same slide", "boxes, arrows and tags", evidence="design")
    box(ax, 10, 40, 32, 16, "LNA", "two stages", accent=BLUE)
    box(ax, 60, 40, 32, 16, "mixer", "ADL5380", fc=BLUE_WASH, ec=BLUE)
    arrow(ax, (42, 48), (60, 48), color=BLUE, label="1.3 ns")
    pill(ax, 110, 48, "9 to 10 ns")
    footer(fig, "docs/figstyle.py: a specimen")
    save(fig, "demo_canvas", out)
