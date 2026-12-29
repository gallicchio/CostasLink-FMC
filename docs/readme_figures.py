#!/usr/bin/env python3
"""The figures the top-level README shows (docs/images/readme_*), from the board, its simulations and its estimates.

    python3 docs/readme_figures.py                 everything
    python3 docs/readme_figures.py renders         the 3D renders only (KiCad)
    python3 docs/readme_figures.py charts          the charts and drawings only

The charts are written as SVG with the same bytes on every run (no date, fixed ids). What each one plots, and from
which file:
  readme_block.svg      how the module works, and the latency path's legs (docs/research/LATENCY_ESTIMATE.md)
  readme_latency.svg    rev A's turnaround against this board's, leg by leg (the same file's comparison table)
  readme_chains.svg     the receive and transmit chains as laid against the makers' circuits at the pins
                        (sim/aslaid/out/cascade.json, written by sim/aslaid/cascade.py on the routed copper)
  readme_launch.svg     the antenna jack's launch by 3D field solve (sim/field/launch_solved.npz, launch.py) against the
                        through-hole SMA's (sim/launch/antipad_2.6.log: its fitted 1.0 pF shunt)
  readme_field.png      |E| at 5.8 GHz in the end launch (build/el_field, endlaunch.py --dump)
  readme_fastpath.png   the latency path and the 50 ohm lines in the routed copper (hardware/CostasLink-FMC.kicad_pcb)
  readme_sch_cmp.png    a piece of the receiver's sheet: the amplifiers and the window comparators
  readme_render_*.png   KiCad's 3D renders. The edge SMA jacks are KiCad's library models changed to the makers'
                        drawings (tools/sma_models.py); a few parts with no model in KiCad's library are plain bodies
                        of their pads' size (tools/models3d.py); KiCad's Amphenol 132134 for the vertical SMAs.
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
IMG = os.path.join(HERE, "images")
EM = os.path.expanduser("~/.local/micromamba/envs/em/bin/python")
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "gen"))

# ---- the look: the data-viz reference palette's first three categorical slots (validated all-pairs on white:
# scripts/validate_palette.js, 2026-11-26; orange and aqua under 3:1, so every series is labelled directly)
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
SURFACE, INK, INK2, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SEQ = ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]   # blue, near zero to most


# =====================================================================================================================
# 3D renders (KiCad's python and kicad-cli)
RENDER_DIR = os.path.join(ROOT, "build", "render")
SHARE3D = None


def _has_model(fp):
    for m in fp.Models():
        p = m.m_Filename
        for var in ("${KICAD10_3DMODEL_DIR}", "${KICAD9_3DMODEL_DIR}", "${KICAD8_3DMODEL_DIR}"):
            p = p.replace(var, SHARE3D)
        p = p.replace("${KIPRJMOD}", os.path.join(ROOT, "hardware"))
        if os.path.exists(p):
            return True
    return False


def _wrl(shapes):
    """VRML 2.0 in KiCad's units (0.1 inch), x right, y up (the footprint's -y), z up from the board's face."""
    out = ["#VRML V2.0 utf8"]
    u = 1 / 2.54
    for kind, a, col in shapes:
        mat = "material Material { diffuseColor %.3f %.3f %.3f specularColor 0.25 0.25 0.25 shininess 0.35 }" % col
        if kind == "box":
            x0, y0, z0, x1, y1, z1 = a
            out.append("Transform { translation %.4f %.4f %.4f children [ Shape { appearance Appearance { %s } "
                       "geometry Box { size %.4f %.4f %.4f } } ] }" % (
                           (x0 + x1) / 2 * u, -(y0 + y1) / 2 * u, (z0 + z1) / 2 * u, mat,
                           abs(x1 - x0) * u, abs(y1 - y0) * u, abs(z1 - z0) * u))
        else:                       # a cylinder along x, as a 20-sided prism (KiCad's VRML reader draws no Cylinder)
            x0, x1, y, z, r = a
            n = 20
            ring = [(-(y + r * math.cos(2 * math.pi * i / n)), z + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
            pts = [(x0, yy, zz) for yy, zz in ring] + [(x1, yy, zz) for yy, zz in ring]
            faces = [[i, n + i, n + (i + 1) % n, (i + 1) % n] for i in range(n)]       # wound outward
            faces += [list(range(n)), list(range(n, 2 * n))[::-1]]
            out.append("Shape { appearance Appearance { %s } geometry IndexedFaceSet { solid FALSE creaseAngle 0.8 "
                       "coord Coordinate { point [ %s ] } coordIndex [ %s ] } }" % (
                           mat, ", ".join("%.4f %.4f %.4f" % (px * u, py * u, pz * u) for px, py, pz in pts),
                           ", ".join(" ".join(str(k) for k in f) + " -1" for f in faces)))
    return "\n".join(out) + "\n"


def _body(fp, pcbnew):
    """The plain body a part without a model is drawn as, from its pads in the footprint's own frame."""
    name = fp.GetFPIDAsString().split(":")[-1]
    if name.startswith("MountingHole"):
        return None
    xs, ys = [], []
    for p in fp.Pads():
        pos = p.GetFPRelativePosition()
        sz = p.GetSize(pcbnew.F_Cu) if hasattr(p, "GetSize") else p.GetSize()
        a = round(p.GetFPRelativeOrientation().AsDegrees()) % 180 if hasattr(p, "GetFPRelativeOrientation") else 0
        sx, sy = (sz.y, sz.x) if a == 90 else (sz.x, sz.y)
        x, y = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
        xs += [x - pcbnew.ToMM(sx) / 2, x + pcbnew.ToMM(sx) / 2]
        ys += [y - pcbnew.ToMM(sy) / 2, y + pcbnew.ToMM(sy) / 2]
    if not xs:
        return None
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    gold, black, steel, ceramic = (0.83, 0.69, 0.22), (0.11, 0.11, 0.12), (0.78, 0.78, 0.80), (0.90, 0.86, 0.76)
    if name.startswith("SMA_EndLaunch"):                        # flange at the board's edge (x = 0), barrel outward
        zc = 0.38
        return [("box", (0.0, -3.175, zc - 3.175, 1.0, 3.175, zc + 3.175), gold),
                ("cyl", (1.0, 9.52, 0.0, zc, 2.9), gold),
                ("cyl", (-3.81, 0.0, 0.0, zc, 0.38), gold),
                ("box", (-4.25, -3.175, 0.0, 0.0, -2.365, 0.3), gold),
                ("box", (-4.25, 2.365, 0.0, 0.0, 3.175, 0.3), gold)]
    if name.startswith("SMA_BWSMA"):                            # a right-angle jack, its barrel toward the edge (+x)
        return [("box", (-3.05, -3.05, 0.0, 3.05, 3.05, 6.4), gold), ("cyl", (3.05, 11.45, 0.0, 3.2, 3.1), gold)]
    if name.startswith("BarrelJack"):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        return [("box", (cx - 7.1, cy - 4.5, 0.0, cx + 7.1, cy + 4.5, 11.0), black)]
    if "FMC" in name:
        return [("box", (x0 - 2.5, y0 - 2.6, 0.0, x1 + 2.5, y1 + 2.6, 6.5), black)]
    if name.startswith("Oscillator"):
        return [("box", (x0 + 0.1, y0 + 0.1, 0.0, x1 - 0.1, y1 - 0.1, 1.0), steel)]
    if name.startswith("Balun"):
        return [("box", (x0 + 0.05, y0 + 0.05, 0.0, x1 - 0.05, y1 - 0.05, 0.65), ceramic)]
    i = 0.12                                                     # an IC's package: inside its pads' ends
    return [("box", (x0 + i, y0 + i, 0.0, x1 - i, y1 - i, 0.85), black)]


def renders_inside():
    """Runs in KiCad's python: a copy of the board with the stand-in bodies, then kicad-cli's three renders."""
    global SHARE3D
    import pcbnew
    import kienv
    SHARE3D = os.path.join(kienv.share(), "3dmodels")
    os.makedirs(os.path.join(RENDER_DIR, "bodies"), exist_ok=True)
    src = os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb")
    dst = os.path.join(RENDER_DIR, "CostasLink-FMC.kicad_pcb")
    board = pcbnew.LoadBoard(src)
    n_body = n_lib = 0
    for fp in board.GetFootprints():
        if _has_model(fp):
            # the copy is saved in build/render, where ${KIPRJMOD} would name build/render/lib: the project's own
            # models (the edge SMA jacks, the FMC connector, ...) were left out of every render until 2026-12-10
            # (Models() hands out copies: the list is cleared and filled again, as tools/models3d.py does)
            keep = [(m.m_Filename.replace("${KIPRJMOD}", os.path.join(ROOT, "hardware")), m.m_Scale, m.m_Rotation,
                     m.m_Offset) for m in fp.Models()]
            fp.Models().clear()
            for fn, sc, ro, of in keep:
                m = pcbnew.FP_3DMODEL()
                m.m_Filename, m.m_Scale, m.m_Rotation, m.m_Offset = fn, sc, ro, of
                fp.Add3DModel(m)
            continue
        name = fp.GetFPIDAsString().split(":")[-1]
        m = pcbnew.FP_3DMODEL()
        if name.startswith("SMA_Vertical"):
            m.m_Filename = os.path.join(SHARE3D, "Connector_Coaxial.3dshapes", "SMA_Amphenol_132134-10_Vertical.step")
            n_lib += 1
        else:
            shapes = _body(fp, pcbnew)
            if not shapes:
                continue
            path = os.path.join(RENDER_DIR, "bodies", "%s.wrl" % fp.GetReference())
            open(path, "w").write(_wrl(shapes))
            m.m_Filename = path
            n_body += 1
        fp.Add3DModel(m)
    board.Save(dst)
    if "${KIPRJMOD}" in open(dst).read():                       # it would resolve to build/render: the part not drawn
        raise SystemExit("renders: a model in the copy still names ${KIPRJMOD}")
    print("renders: %d plain bodies, %d library stand-ins -> %s" % (n_body, n_lib, os.path.relpath(dst, ROOT)))
    views = {
        "angle": ["--rotate", "-48,0,-28", "--perspective", "--zoom", "1.05"],
        # 1.33, not 1.5: the edge jacks' barrels stand 9.5 mm off the right edge and ran out of the frame
        "top": ["--side", "top", "--zoom", "1.33"],
        "bottom": ["--side", "bottom", "--zoom", "1.33"],
    }
    for name, extra in views.items():
        out = os.path.join(RENDER_DIR, "render_%s.png" % name)
        kienv.run_cli(["pcb", "render", "-o", out, "-w", "2400", "-h", "1500", "--quality", "high",
                       "--background", "transparent"] + extra + [dst])
        print("renders: %s" % os.path.relpath(out, ROOT))


def renders():
    import kienv
    env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
    env["DBUS_SESSION_BUS_ADDRESS"] = "/dev/null"
    subprocess.check_call(kienv.python() + [os.path.abspath(__file__), "--renders-inside"], cwd=ROOT, env=env)
    subprocess.check_call([EM, os.path.abspath(__file__), "--crop-renders"], cwd=ROOT)


def crop_renders():
    from PIL import Image
    for name in ("angle", "top", "bottom"):
        src = os.path.join(RENDER_DIR, "render_%s.png" % name)
        im = Image.open(src).convert("RGBA")
        box = im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
        im = im.crop((max(box[0] - 12, 0), max(box[1] - 12, 0), min(box[2] + 12, im.width), min(box[3] + 12, im.height)))
        out = os.path.join(IMG, "readme_render_%s.png" % name)
        im.save(out, optimize=True)
        print("wrote %s (%dx%d)" % (os.path.relpath(out, ROOT), im.width, im.height))
        if name == "top":                       # close-ups of the labelled connectors: the SMA grid, the right edge
            W, H = im.size
            # fractions of the cropped picture, which runs from the board's left edge to the T/R jacks' barrels
            # (rev C, 213 mm; 9.04 px a mm, the left edge at 60 px): 0.60 is 135 mm across the board, where the two
            # close-ups meet. (Rev B's 168 mm board had 0.12, 0.14, 0.72, 0.84 and 0.72.)
            for tag, (a, b, c, d) in (("jacks_grid", (0.13, 0.20, 0.60, 0.93)), ("jacks_edge", (0.60, 0.0, 1.0, 1.0))):
                crop = im.crop((int(a * W), int(b * H), int(c * W), int(d * H)))
                out = os.path.join(IMG, "readme_render_%s.png" % tag)
                crop.save(out, optimize=True)
                print("wrote %s (%dx%d)" % (os.path.relpath(out, ROOT), crop.width, crop.height))


# =====================================================================================================================
# charts (matplotlib)
def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "font.family": "DejaVu Sans", "font.size": 10.5, "svg.fonttype": "path",
        "axes.edgecolor": AXIS, "axes.linewidth": 0.8, "axes.labelcolor": INK2, "axes.titlecolor": INK,
        "axes.titlesize": 12.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 22,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
        "xtick.color": AXIS, "ytick.color": AXIS, "xtick.labelcolor": INK2, "ytick.labelcolor": INK2,
        "lines.linewidth": 2.0, "legend.frameon": False, "legend.labelcolor": INK2, "legend.fontsize": 9.5,
    })
    return plt


def _save(fig, name, png=False, dpi=150):
    import matplotlib.pyplot as plt
    if png:
        out = os.path.join(IMG, name + ".png")
        fig.savefig(out, dpi=dpi, bbox_inches="tight", pad_inches=0.12, metadata={"Software": None})
    else:
        plt.rcParams["svg.hashsalt"] = name                      # the same bytes on every run: no date, fixed ids
        out = os.path.join(IMG, name + ".svg")
        fig.savefig(out, format="svg", bbox_inches="tight", pad_inches=0.12, metadata={"Date": None})
    plt.close(fig)
    print("wrote %s" % os.path.relpath(out, ROOT))


def _subtitle(ax, text):
    ax.text(0, 1.012, text, transform=ax.transAxes, fontsize=9, color=INK2, va="bottom", ha="left")


def _source(fig, text, y=-0.02):
    fig.text(0.01, y, text, fontsize=7.8, color=INK2, ha="left", va="top")


# ---------------------------------------------------------------------------------------------------------------------
def block():
    """How the module works: the receive chain into the window comparators and the FMC, the FPGA's decision, the
    transmit drive into the modulator and out; the latency path's legs as LATENCY_ESTIMATE.md gives them."""
    plt = _plt()
    from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle
    W, H = 150, 66
    fig = plt.figure(figsize=(W * 0.084, H * 0.084))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")

    def box(x, y, w, h, title, sub=None, edge=AXIS, fill="#ffffff"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.9", facecolor=fill,
                                    edgecolor=edge, linewidth=1.0, zorder=2))
        if sub:
            ax.text(x + w / 2, y + h * 0.66, title, ha="center", va="center", fontsize=9.6, color=INK, fontweight="bold", zorder=3)
            ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=8.3, color=INK2, zorder=3)
        else:
            ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=9.6, color=INK, fontweight="bold", zorder=3)

    def arrow(p0, p1, color=INK2, lw=1.3):
        ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=10, color=color, linewidth=lw,
                                     shrinkA=0, shrinkB=0, zorder=4))

    def leg(x, y, text, ha="center"):
        ax.text(x, y, text, ha=ha, va="center", fontsize=8.6, color=BLUE, fontweight="bold", zorder=5)

    # the module's outline, and the carrier's FPGA beyond the connector
    ax.add_patch(Rectangle((22, 3), 126, 60, facecolor="#f9f9f9", edgecolor=AXIS, linewidth=0.9, zorder=0))
    ax.text(24, 60.6, "CostasLink-FMC: one radio link on an FMC LPC card", fontsize=10.5, color=INK, fontweight="bold", va="center")
    box(1, 20, 15, 26, "FPGA", "on the carrier\nZCU102, ZC706,\nZedBoard", edge=INK2)
    box(18.5, 12, 6, 42, "", edge=INK2, fill="#efefef")
    ax.text(21.5, 33, "FMC LPC", rotation=90, ha="center", va="center", fontsize=9, color=INK, fontweight="bold", zorder=3)
    # receive, top row, right to left
    yR, hR = 41, 11
    box(134, yR, 12, hR, "RX jack", "end launch")
    box(116, yR, 15.5, hR, "LNA, filter", "attenuator, gain")
    box(99, yR, 14.5, hR, "I/Q demod.", "ADL5380")
    box(82, yR, 14.5, hR, "amplifiers", "THS4541, I and Q")
    box(57, yR - 4, 22, hR + 8, "window comparators", "4 per axis, and the sign\nTLV3801")
    box(33, yR, 17, hR, "LVDS pairs", "to the FPGA")
    for (a, b) in ((134, 131.5), (116, 113.5), (99, 96.5), (82, 79), (57, 50)):
        arrow((a, yR + hR / 2), (b, yR + hR / 2), color=BLUE, lw=2.0)
    arrow((33, yR + hR / 2), (24.5, yR + hR / 2), color=BLUE, lw=2.0)
    arrow((18.5, 33), (16, 33), color=BLUE, lw=2.0)
    leg(124, yR + hR + 2.6, "1.3 ns")
    leg(89, yR + hR + 2.6, "edge 1 ns")
    leg(68, yR + hR + 6.6, "0.23 ns")
    leg(41.5, yR + hR + 2.6, "0.3 ns")
    leg(8.5, 48.6, "2.6-3.0 ns\npin to pin, clockless")
    # transmit, bottom row, left to right
    yT, hT = 14, 11
    box(33, yT, 17, hT, "LVDS pairs", "five levels an axis")
    box(57, yT, 22, hT, "drive network", "80 ohm, into the mod.")
    box(82, yT, 14.5, hT, "I/Q mod.", "ADL5375")
    box(99, yT, 14.5, hT, "attenuator", "and driver")
    box(116, yT, 15.5, hT, "PA, coupler", "PMA3-83MP+")
    box(134, yT, 12, hT, "TX jack", "end launch")
    arrow((16, 28), (18.5, 28), color=BLUE, lw=2.0)
    arrow((24.5, yT + hT / 2), (33, yT + hT / 2), color=BLUE, lw=2.0)
    for (a, b) in ((50, 57), (79, 82), (96.5, 99), (113.5, 116), (131.5, 134)):
        arrow((a, yT + hT / 2), (b, yT + hT / 2), color=BLUE, lw=2.0)
    leg(68, yT - 2.6, "0.3 ns")
    leg(115, yT - 2.6, "0.9 ns")
    # the slower things around the path
    # the LOs: up into the demodulator (x 99 to 113.5) and down into the modulator (x 82 to 96.5); the ADC under the
    # amplifiers it samples (2026-12-01: the down arrow had landed on the attenuator)
    box(94, 28, 19.5, 9, "2 synthesizers", "MAX2871, the LOs")
    arrow((106.2, 37), (106.2, yR), lw=1.0); arrow((95.5, 28), (95.5, yT + hT), lw=1.0)
    box(81.5, 28, 10.5, 9, "ADC", "AD9251")
    arrow((86.75, yR), (86.75, 37), lw=1.0)
    box(57, 28, 22, 6.5, "detectors in, triggers out", None)
    box(33, 28, 17, 6.5, "10 MHz, 1 pps in", None)
    box(116, 28, 15.5, 9, "self-test path", "TX into RX")
    ax.text(85, 6.2, "The latency path in blue: about 9 to 10 ns from the RX jack to the TX jack (estimate; rev A measured "
            "20.4 to 25). Loops, levels and thresholds run beside it, never in it.", ha="center", va="center",
            fontsize=8.6, color=INK2)
    _save(fig, "readme_block")


# ---------------------------------------------------------------------------------------------------------------------
LEGS = [  # (leg, rev A (lo, hi) ns, this board (lo, hi) ns): docs/research/LATENCY_ESTIMATE.md, the comparison table
    ("receive RF, jack to demodulator", (1.1, 1.1), (1.3, 1.3)),
    ("the edge reaching its threshold", (5.0, 10.0), (1.1, 1.1)),
    ("comparator", (2.5, 3.1), (0.23, 0.23)),
    ("comparator into the FPGA", (1.6, 1.6), (0.3, 0.3)),
    ("FPGA, pin to pin", (5.0, 6.25), (2.6, 3.0)),
    ("transmit drive into the modulator", (2.4, 2.4), (0.36, 0.36)),
    ("transmit RF, modulator to jack", (0.5, 0.5), (0.9, 0.9)),
    ("traces and connector", (1.0, 1.5), (1.7, 1.7)),     # the 168 mm board: 1.83 ns of copper as routed (D+2)
]


def latency():
    plt = _plt()
    import numpy as np
    fig, ax = plt.subplots(figsize=(9.6, 5.4))
    n = len(LEGS)
    y = np.arange(n)[::-1].astype(float)
    hb = 0.36
    for i, (name, a, b) in enumerate(LEGS):
        for (lo, hi), dy, col in ((a, hb / 2 + 0.02, ORANGE), (b, -hb / 2 - 0.02, BLUE)):
            mid = (lo + hi) / 2
            ax.barh(y[i] + dy, mid, height=hb, color=col, edgecolor=SURFACE, linewidth=0, zorder=3)
            if hi > lo:
                ax.plot([lo, hi], [y[i] + dy] * 2, color=INK, lw=1.0, zorder=4)
                ax.plot([lo, lo], [y[i] + dy - 0.08, y[i] + dy + 0.08], color=INK, lw=1.0, zorder=4)
                ax.plot([hi, hi], [y[i] + dy - 0.08, y[i] + dy + 0.08], color=INK, lw=1.0, zorder=4)
            lab = ("%.2g" % lo) if hi == lo else ("%.2g-%.3g" % (lo, hi))
            ax.text(max(hi, mid) + 0.12, y[i] + dy, lab + " ns", va="center", ha="left", fontsize=8.6, color=INK2, zorder=5)
    ax.set_yticks(y); ax.set_yticklabels([l[0] for l in LEGS], fontsize=9.6, color=INK)
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 15); ax.set_xlabel("ns")
    ax.grid(axis="y", visible=False)
    ax.set_title("Where the turnaround goes: RX jack to TX jack, leg by leg")
    _subtitle(ax, "rev A measured 20.4 to 25 ns in all; this board is estimated at about 9 to 10 ns")
    ax.text(11.6, y[1] + hb / 2 + 0.02, "rev A's edge was twice\nits model: its own wiring\n(sim/concept/edge.py)",
            fontsize=8.2, color=INK2, ha="left", va="center")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=ORANGE, label="rev A (CostasLink-PYNQ-Z2)"), Patch(color=BLUE, label="this board")],
              loc="lower right", fontsize=9.2)
    _source(fig, "Ranges drawn as whiskers. Source: docs/research/LATENCY_ESTIMATE.md (per-leg figures are estimates "
                 "and data-sheet values; the FPGA's are Vivado's, scaled to the bench).")
    _save(fig, "readme_latency")


# ---------------------------------------------------------------------------------------------------------------------
def chains():
    plt = _plt()
    import numpy as np
    d = json.load(open(os.path.join(ROOT, "sim", "aslaid", "out", "cascade.json")))
    fig, axs = plt.subplots(1, 2, figsize=(11.0, 4.4))
    for ax, key, title in ((axs[0], "rx", "Receive: RX jack to the demodulator's input"),
                           (axs[1], "tx", "Transmit: modulator's output to the TX jack")):
        r = d[key]
        f = np.array(r["f"]) / 1e9
        m = (f >= 4.5) & (f <= 6.6)
        ax.axvspan(4.9, 6.0, color="#f3f3f3", zorder=0)
        ax.plot(f[m], np.array(r["reference"])[m], color=ORANGE, lw=1.8, ls=(0, (5, 2)), zorder=3)
        ax.plot(f[m], np.array(r["aslaid"])[m], color=BLUE, lw=2.2, zorder=4)
        i = np.argmin(abs(f - 6.6))
        ax.text(f[i] + 0.04, r["aslaid"][i], "as laid", color=INK, fontsize=9, va="center")
        ax.text(f[i] + 0.04, r["reference"][i], "makers' circuit\nat the pins", color=INK2, fontsize=8.6, va="center")
        ax.set_xlim(4.5, 7.15); ax.set_ylim(28, 40)
        ax.set_xticks([4.5, 5.0, 5.5, 6.0, 6.5])
        ax.set_xlabel("GHz"); ax.set_ylabel("gain, dB")
        ax.set_title(title, fontsize=11)
        if key == "rx":
            ax.legend(handles=[plt.Line2D([], [], color=BLUE, lw=2.2, label="as laid, routed copper"),
                               plt.Line2D([], [], color=ORANGE, lw=1.8, ls=(0, (5, 2)),
                                          label="makers' circuits at the pins, less the line\n(without the 3 dB pad before the demodulator)")],
                      loc="lower left", fontsize=8.6)
        g58 = float(np.interp(5.8, f, r["aslaid"]))
        _subtitle(ax, "as laid %.1f dB at 5.8 GHz; band 4.9-6.0 GHz shaded" % g58)
    _source(fig, "Every passive from its maker's measured S-parameters, the amplifiers' measured files less their test "
                 "boards' parts, the copper extracted from the routed board, the end launches from the 3D field solve. "
                 "sim/aslaid/cascade.py", y=-0.01)
    fig.tight_layout(w_pad=3.0)
    _save(fig, "readme_chains")


# ---------------------------------------------------------------------------------------------------------------------
def launch():
    plt = _plt()
    import numpy as np
    # the eight-layer board's launch: all six inner planes voided 3.0 mm wide under the pad, the taper 0.25 mm, In1's
    # strip of ground across the void at the board's edge; and the same without the strip, as it was until 2026-12-24
    z = np.load(os.path.join(ROOT, "sim", "field", "launch_solved.npz"))
    f = z["f"] / 1e9
    s11, bare = (20 * np.log10(np.abs(z[k])) for k in ("strip_s11", "bare_s11"))
    log = open(os.path.join(ROOT, "sim", "launch", "antipad_2.6.log")).read()
    rep = json.loads(log[log.rindex("\n{") + 1:])                  # the run's closing report
    C = rep["C_pF"] * 1e-12
    wcz = 2 * np.pi * f * 1e9 * C * 50.0
    s11_th = 20 * np.log10(wcz / np.sqrt(4 + wcz ** 2))
    fig, ax = plt.subplots(figsize=(8.6, 4.6))
    m = (f >= 3.0) & (f <= 8.0)
    ax.axvspan(4.9, 6.0, color="#f3f3f3", zorder=0)
    ax.axhline(-15, color=AXIS, lw=1.0, ls=(0, (3, 3)), zorder=1)
    ax.text(3.05, -14.4, "15 dB return loss", fontsize=8.4, color=INK2)
    ax.plot(f[m], s11_th[m], color=ORANGE, lw=1.8, ls=(0, (5, 2)), zorder=3)
    ax.plot(f[m], bare[m], color=BLUE, lw=1.4, ls=(0, (1, 1.5)), zorder=3)
    ax.plot(f[m], s11[m], color=BLUE, lw=2.2, zorder=4)
    band = (f >= 4.9) & (f <= 6.0)
    worst = s11[band].max()
    ax.text(7.95, s11_th[np.argmin(abs(f - 7.95))] - 1.4, "through-hole SMA, as rev A:\nits stub, %.1f pF" % rep["C_pF"],
            fontsize=8.8, color=INK2, ha="right", va="top")
    ax.text(6.15, -30.0, "end launch, this board:\n%.1f dB at worst in 4.9-6.0 GHz" % worst,
            fontsize=8.8, color=INK, ha="left", va="top")
    ax.legend(handles=[plt.Line2D([], [], color=BLUE, lw=2.2, label="end launch (this board)"),
                       plt.Line2D([], [], color=BLUE, lw=1.4, ls=(0, (1, 1.5)),
                                  label="without layer 2's strip at the edge (%.1f dB)" % bare[band].max()),
                       plt.Line2D([], [], color=ORANGE, lw=1.8, ls=(0, (5, 2)), label="through-hole SMA (rev A's kind)")],
              loc="lower right", fontsize=9)
    ax.set_xlim(3, 8); ax.set_ylim(-40, 0)
    ax.set_xlabel("GHz"); ax.set_ylabel("S11, dB")
    ax.set_title("The antenna jack's launch, by 3D field solve")
    _subtitle(ax, "openEMS: the connector, the pad, the eight-layer stack and its vias; band shaded")
    _source(fig, "sim/field/launch.py (the end launch, solved); sim/launch/launch_fmc.py (the through-hole jack, "
                 "solved on the six-layer stack at -3.1 dB at 5.8 GHz and fitted by the shunt drawn)")
    _save(fig, "readme_launch")


# ---------------------------------------------------------------------------------------------------------------------
def _plane(path):
    """(the two in-plane coordinate arrays in mm, their names, |E| on them) from an openEMS frequency-domain dump."""
    import h5py
    import numpy as np
    with h5py.File(path, "r") as h:
        mesh = {k: np.array(h["Mesh"][k]) for k in ("x", "y", "z")}
        fd = h["FieldData/FD"]
        keys = sorted(fd.keys())
        if any(k.endswith("_real") for k in keys):
            c = np.array(fd[[k for k in keys if k.endswith("_real")][0]]) + 1j * np.array(fd[[k for k in keys if k.endswith("_imag")][0]])
        else:
            c = np.array(fd[keys[0]])                  # one complex array: (component, x, y, z)
    comp = [i for i, n in enumerate(c.shape) if n == 3][0]
    mag = np.sqrt((abs(c) ** 2).sum(axis=comp))
    scale = 1e3 if max(abs(mesh["x"]).max(), abs(mesh["z"]).max()) < 1 else 1.0
    lens = {k: len(v) for k, v in mesh.items()}
    axes = []                                  # which mesh axis each remaining array axis is
    for n in mag.shape:
        k = [k for k in ("x", "y", "z") if lens[k] == n and k not in axes]
        axes.append(k[0] if k else None)
    flat = [k for k in ("x", "y", "z") if lens[k] == 1]
    keep = [k for k in axes if k not in flat]
    sq = mag.squeeze()
    a0, a1 = keep[0], keep[1]
    return mesh[a0] * scale, mesh[a1] * scale, a0, a1, sq


def field():
    """|E| at 5.8 GHz in the end launch: the side cut through the pin's axis, and the plane just above the top copper,
    from endlaunch.py --dump (build/el_field). Metal is drawn grey over the field (there is none inside it)."""
    import numpy as np
    plt = _plt()
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import Rectangle, Polygon
    d = os.path.join(ROOT, "build", "el_field8")       # the eight-layer stack's solve (2026-11-27)
    if not os.path.exists(os.path.join(d, "E_xz.h5")):
        print("field: no dump yet in build/el_field8"); return
    sys.path.insert(0, os.path.join(ROOT, "sim", "launch"))
    sys.path.insert(0, os.path.join(ROOT, "gen"))
    import endlaunch as E
    import launch_geom as LG
    TAPER = LG.TAPER                           # the board's taper (0.25 mm on eight layers)
    cmap = LinearSegmentedColormap.from_list("blue", SEQ)
    METAL = dict(facecolor="#a9a9a9", edgecolor=INK, linewidth=0.7, zorder=3)
    X0, X1, ZL, YL = -3.0, 8.3, (-0.6, 3.9), (-3.6, 3.6)
    # equal aspect on both: heights in proportion to their spans, so that both panels are as wide as the figure allows
    fig, axs = plt.subplots(2, 1, figsize=(10.0, 9.2), gridspec_kw=dict(height_ratios=[ZL[1] - ZL[0], YL[1] - YL[0]]))
    fig.subplots_adjust(left=0.08, right=0.86, top=0.88, bottom=0.10, hspace=0.30)
    zc = E.Z_F + E.PIN_D / 2
    ri, ro = E.COAX["d_inner"] / 2, E.COAX["d_outer"] / 2
    g_pad = E.PITCH - (E.PAD_W + E.GPAD_W) / 2
    for ax, name, title in ((axs[0], "E_xz", "Side cut through the pin's axis"),
                            (axs[1], "E_xy", "Seen from above, 0.05 mm over the top copper")):
        u, v, an, bn, m = _plane(os.path.join(d, name + ".h5"))
        if m.shape != (len(u), len(v)):
            m = m.T
        db = 20 * np.log10(np.maximum(m / m.max(), 1e-6))
        U, V = np.meshgrid(u, v, indexing="ij")
        pc = ax.pcolormesh(U, V, db, cmap=cmap, vmin=-40, vmax=0, shading="gouraud", rasterized=True, zorder=1)
        ax.set_aspect("equal")
        ax.grid(False)
        ax.set_ylabel("%s, mm" % bn)
        ax.set_title(title, fontsize=11, pad=8)
        ax.axvline(0, color=INK2, lw=0.8, ls=(0, (3, 2)), zorder=2)
        if name == "E_xz":
            ax.add_patch(Rectangle((u.min(), zc - ri), -u.min(), 2 * ri, **METAL))              # coax centre conductor
            ax.add_patch(Rectangle((-0.05, E.Z_F), E.PIN_LEN + 0.05, E.PIN_D, **METAL))         # the pin on the pad
            for z0 in (zc + ro, zc - ro):                                                     # the coax's outer wall
                ax.plot([u.min(), 0], [z0, z0], color=INK, lw=0.9, zorder=3)
            for _, z in E.LF.PLANES:                   # at y = 0 the inner planes begin where their void ends
                ax.plot([E.PAD_LEN, u.max()], [z, z], color=INK, lw=0.9, zorder=3)
            ax.plot([0.0, u.max()], [E.Z_F, E.Z_F], color=INK, lw=1.4, zorder=3)          # the pad, taper and line
            ax.plot([0.3, u.max()], [E.Z_B, E.Z_B], color=INK, lw=0.9, zorder=3)          # the bottom pour
            lab = dict(fontsize=8.6, color=INK, zorder=4, bbox=dict(boxstyle="round,pad=0.15", facecolor="#ffffffc8",
                                                                     edgecolor="none"))
            ax.text(-1.6, zc, "SMA pin", ha="center", va="center", **lab)
            ax.text(1.9, zc, "pin on the pad", ha="center", va="center", **lab)
            ax.text(2.1, 0.55, "inner planes cut away", ha="center", va="center", **lab)
            ax.text(6.4, -0.32, "six inner planes and the bottom pour", ha="center", va="center", **lab)
            ax.set_ylim(*ZL)
        else:
            hw0, hw1 = E.PAD_W / 2 + g_pad, E.LINE_W / 2 + E.LINE_GAP
            x2, x3 = E.PAD_LEN, E.PAD_LEN + TAPER
            xe = u.max()
            ax.add_patch(Polygon([(0, -E.PAD_W / 2), (x2, -E.PAD_W / 2), (x3, -E.LINE_W / 2), (xe, -E.LINE_W / 2),
                                  (xe, E.LINE_W / 2), (x3, E.LINE_W / 2), (x2, E.PAD_W / 2), (0, E.PAD_W / 2)], **METAL))
            for sy in (-1, 1):                         # the top ground pour's edge beside the pad, the taper, the line
                ax.plot([0.3, x2, x3, xe], [sy * hw0, sy * hw0, sy * hw1, sy * hw1], color=INK, lw=0.9, zorder=3)
            lab = dict(fontsize=8.6, color=INK, zorder=4, bbox=dict(boxstyle="round,pad=0.15", facecolor="#ffffffc8",
                                                                     edgecolor="none"))
            ax.text(2.1, 0, "pad", ha="center", va="center", **lab)
            ax.text(6.6, -1.1, "50 ohm line in its ground gaps", ha="center", va="center", **lab)
            ax.text(2.1, 2.9, "top ground", ha="center", va="center", **lab)
            ax.set_ylim(*YL)
            ax.set_xlabel("x, mm   (0 is the board's edge: the connector to the left, the board to the right)")
    for ax in axs:
        ax.set_xlim(X0, X1)
    cax = fig.add_axes([0.885, 0.2, 0.018, 0.6])
    cb = fig.colorbar(pc, cax=cax)
    cb.set_label("|E| at 5.8 GHz, dB below its peak", color=INK2)
    cb.outline.set_edgecolor(AXIS)
    fig.text(0.08, 0.955, "The end launch's field at 5.8 GHz, by 3D solve", fontsize=12.5, fontweight="bold",
             color=INK, ha="left")
    fig.text(0.08, 0.925, "openEMS: the SMA, the pad, the taper, the vias and the eight-layer stack; metal grey",
             fontsize=9, color=INK2, ha="left")
    _source(fig, "sim/launch/endlaunch.py --dump (build/el_field8); drawn without layer 2's strip at the edge",
            y=0.045)
    _save(fig, "readme_field", png=True, dpi=150)


def iq_chain(fc=5.8e9):
    """The board's baseband-to-baseband response, axis by axis, for the trajectories: returns (f, H) where H maps the
    transmitted (I, Q) to the received (I, Q) at the comparators as a 2 x 2 matrix of complex responses per frequency.
    Stages, each from its source:
      the transmit drive: four LVDS pairs an axis (their edges and delays in iq_receive), then the lines, the drive network,
        the modulator's pin and its 750 MHz (sim/baseband.py, transmit());
      the TX and RX RF chains as laid, complex, from sim/aslaid/cascade.py on the routed copper (cascade.json):
        H_rf(fc + f), normalised at the carrier (the loop takes out its phase, the level loop its gain). An RF response
        not symmetric about the carrier turns part of I into Q and back: the curvature of the paths;
      ADL5380's baseband, 390 MHz (its sheet, ADJ open, as fitted), its 97 mm to the amplifiers and the arms, THS4541 at a
        gain of 1.81 (402 / (22 + 200) ohm) with 0.5 pF across each 402 ohm, as a loop fitted to its sheet, into the
        comparators' copper (sim/baseband.py, receive(); the 400 MHz filter's 2.2 pF is not fitted);
      each axis's receive copper as routed (fastpath_lengths.json)."""
    import numpy as np
    cj = json.load(open(os.path.join(ROOT, "sim", "aslaid", "out", "cascade.json")))
    fr = np.array(cj["rx"]["f"])
    hrf = (np.array(cj["tx"]["aslaid_re"]) + 1j * np.array(cj["tx"]["aslaid_im"])) * \
          (np.array(cj["rx"]["aslaid_re"]) + 1j * np.array(cj["rx"]["aslaid_im"]))
    mag, ph = np.abs(hrf), np.unwrap(np.angle(hrf))

    def rf(fx):                                         # interpolated in magnitude and unwrapped phase
        return np.interp(fx, fr, mag) * np.exp(1j * np.interp(fx, fr, ph))
    return rf, rf(fc)


# the noise of a demonstration across the lab as rev A's was (CostasLink-PYNQ-Z2, BRINGUP_LOG 4.59): each board on its
# own 10 m of foam coax (9.4 dB at 5.8 GHz, 4.42) to a dish, about 16 m of air; measured jack to jack 63.0-63.6 dB
# through rev A's two T/R switch arms (2.2 dB each), so 58.6-59.2 dB without them, as this board has none
LAB_PATH_DB = 59.0
TX_PEAK_DBM, IDLE_BELOW_DB = 20.0, 11.0                 # +20 dBm at the 5 x 5 corner; the idle 11 dB under it (PLAN)
NF_DB = 3.0                                             # the README's range budget's


def lab_snr_db():
    """the idle's signal to noise in 200 MHz across the lab: -50 dBm against -88 dBm, 38 dB"""
    import math
    return (TX_PEAK_DBM - IDLE_BELOW_DB - LAB_PATH_DB) - (-174.0 + 10 * math.log10(200e6) + NF_DB)


def iq_setup(fc=5.8e9):
    """The pieces of the board's chain that iq_trajectories and sim/lock share: the transmit pairs and the I and Q
    copper as routed, the drive network and the modulator, the RF chains as laid (complex, iq_chain), the demodulator
    and the arms. Times in ns on a 0.01 ns grid of 4096 points; the idle A in steps (step / idle = 0.98)."""
    import numpy as np
    d = json.load(open(os.path.join(ROOT, "hardware", "checks", "fastpath_lengths.json")))
    ps = {r["net"]: r["ps"] for g in d.values() for r in g}

    def pick(pat):
        v = [p for n, p in ps.items() if re.match(pat, n) and p > 0]
        return max(v) if v else 0.0
    S = dict(np=np)
    S["rxd"] = {ax: (pick(r"^DEM_%s(HI|LO)(_S)?$" % ax) + pick(r"^%s_AMP[PN]$" % ax) + pick(r"^%s_OUT[PN]$" % ax)) * 1e-3
                for ax in "IQ"}                                                                             # ns
    through = {r["net"]: r["ps"] for r in d.get("transmit pairs, connector to divider", [])}
    if len(through) == 8:
        # each pair followed from the connector through its resistor array and its node to the divider
        # (tools/fastpath_lengths.py transmit()); past the divider only the modulator pin's own node is left
        S["txd"] = {ax: pick(r"^BB%s[PN]$" % ax) * 1e-3 for ax in "IQ"}
        S["pairs"] = {ax: [through["TX%s%d" % (ax, k)] * 1e-3 for k in range(4)] for ax in "IQ"}
    else:
        # (until 2026-12-09 tools/fastpath_lengths.py wrote its file before these delays, and this ran silently)
        print("iq_setup: hardware/checks/fastpath_lengths.json has no transmit pairs' delays through to the divider; "
              "each pair's delay to its array and the longest node are used instead")
        S["txd"] = {ax: pick(r"^(BB%s[PN]|TX%s_J[PN])$" % (ax, ax)) * 1e-3 for ax in "IQ"}
        S["pairs"] = {ax: [np.mean([ps.get("TX%s%d_%s" % (ax, k, s_), 0) for s_ in "PN"]) * 1e-3 for k in range(4)]
                      for ax in "IQ"}
    rf, rf0 = iq_chain(fc)
    S["dt"], S["N"] = 0.01, 4096                         # ns
    S["t"] = np.arange(S["N"]) * S["dt"]
    f = S["f"] = np.fft.fftfreq(S["N"], S["dt"] * 1e-9)  # Hz
    if os.path.join(ROOT, "sim") not in sys.path:
        sys.path.insert(0, os.path.join(ROOT, "sim"))
    import baseband as BB                                # the drive and the arms (2026-12-28; plain poles before)
    S["tx_pole"] = BB.transmit(f)
    S["h_rf"] = rf(fc + f) / rf0
    S["rx_pole"] = BB.receive(f)
    S["enbw"] = BB.ENBW
    S["A"] = 1.0 / 0.98                                  # the idle, in steps
    S["T0"] = 1.0                                        # the first pair switches at 1 ns
    S["d0"] = min(min(S["pairs"]["I"]) + S["txd"]["I"], min(S["pairs"]["Q"]) + S["txd"]["Q"])
    return S


def iq_receive(S, i_move, j_move, hold, sigma=0.0, rng=None):
    """I and Q at the comparators for a message of (i_move, j_move) steps from the idle, held `hold` ns, then back."""
    np, t, f, A = S["np"], S["t"], S["f"], S["A"]

    def tx_axis(ax, move):
        u = np.zeros(S["N"])
        for dl in S["pairs"][ax]:
            e = S["T0"] + dl + S["txd"][ax] - S["d0"]
            u += move / 4.0 * (np.clip((t - e) / 0.3, 0, 1) - np.clip((t - e - hold) / 0.3, 0, 1))
        return u
    s_ = (A + tx_axis("I", i_move)) + 1j * tx_axis("Q", j_move)
    y = np.fft.ifft(np.fft.fft(s_ - A) * S["tx_pole"] * S["h_rf"]) + A   # the step through the RF chains, the idle's
    out = []                                                                # carrier at the loop's phase
    for part, ax in ((y.real, "I"), (y.imag, "Q")):
        base = A if ax == "I" else 0.0
        X = np.fft.fft(part - base) * S["rx_pole"] * np.exp(-2j * np.pi * f * S["rxd"][ax] * 1e-9)
        v = np.fft.ifft(X).real + base
        if sigma:
            n = np.fft.ifft(np.fft.fft(rng.standard_normal(S["N"])) * S["rx_pole"]).real
            v = v + n / n.std() * sigma
        out.append(v)
    return out


def iq_steps(fc=5.8e9):
    """The received steps, I + jQ less the idle, for one step on I and one on Q: (t in ns, s_I, s_Q), each settled to
    1 and j by t = T0 + 25 ns and held there after."""
    S = iq_setup(fc)
    np, t = S["np"], S["t"]
    out = []
    for i, j in ((1, 0), (0, 1)):
        I, Q = iq_receive(S, i, j, 25.0)
        s_ = (I - S["A"]) + 1j * Q
        k = t > S["T0"] + 24.0
        s_[k] = s_[np.argmax(k) - 1]
        out.append(s_)
    return t - S["T0"], out[0], out[1]


def iq_trajectories(fc=5.8e9, save=True, runs=16, seed=1):
    """The received I and Q from the idle to every message of the 3 x 3 and 5 x 5 grids, through iq_chain's stages,
    with the receiver's noise of a demonstration across the lab with rev A's dishes and cables (lab_snr_db: 38 dB in
    200 MHz; either grid needs 25 at the idle, sim/concept/NOTES.md). The idle is the carrier on +I, about one step out: PLAN.md's PA row puts the 5 x 5 corner 11 dB
    above it, so step / idle = 0.98. Windows at the idle +-0.5 and +-1.5 steps on I, 0 +-0.5 and +-1.5 on Q (PLAN.md
    3.4). Not modelled: the modulator's and demodulator's quadrature errors (a fraction of a degree by their sheets),
    the carrier loop's phase noise, the PA's compression."""
    import numpy as np
    from matplotlib.lines import Line2D
    plt = _plt()
    rng = np.random.default_rng(seed)
    S = iq_setup(fc)
    t, dt, N, enbw, A, T0 = S["t"], S["dt"], S["N"], S["enbw"], S["A"], S["T0"]
    HOLD = 20.0                                          # ns: a message is a brief step, then back to the idle (and
                                                         # the FFT's window then holds the whole pulse: no wrap)

    def receive(i_move, j_move, sigma):
        return iq_receive(S, i_move, j_move, HOLD, sigma, rng)
    cut = t < T0 + HOLD + 12.0
    out_ = t < T0 + HOLD
    fig, axs = plt.subplots(2, 2, figsize=(12.0, 10.4), gridspec_kw=dict(height_ratios=[1.6, 1.0]))
    summary = {}
    for col, (n, need, name) in enumerate(((1, 25.0, "3 x 3 grid: the idle and 1 of 8"),       # at the idle, as snr is
                                           (2, 25.0, "5 x 5 grid: the idle and 1 of 24"))):
        snr = lab_snr_db()
        sigma = A / np.sqrt(10 ** (snr / 10) * 200e6 / enbw)
        axp, axt = axs[0][col], axs[1][col]
        lim = (-n - 0.2 + A - 0.6, A + n + 0.6)
        for th in (-1.5, -0.5, 0.5, 1.5):
            if abs(th) < n + 0.6:
                axp.axvline(A + th, color=AXIS, lw=0.9, ls=(0, (3, 3)), zorder=1)
                axp.axhline(th, color=AXIS, lw=0.9, ls=(0, (3, 3)), zorder=1)
        axp.axhline(0, color=INK2, lw=0.6, zorder=1)
        axp.axvline(0, color=INK2, lw=0.6, zorder=1)
        times = []

        def cell(v):
            return np.where(v > 1.5, 2, np.where(v > 0.5, 1, np.where(v >= -0.5, 0, np.where(v >= -1.5, -1, -2))))
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                if i == 0 and j == 0:
                    continue
                for k in range(runs):
                    I, Q = receive(i, j, sigma)
                    axp.plot(I[cut], Q[cut], color=BLUE, lw=0.6, alpha=0.32, zorder=2)
                    if k < 4:
                        axt.plot(t[cut], I[cut] - A, color=BLUE, lw=0.4, alpha=0.25)
                        axt.plot(t[cut], Q[cut], color=ORANGE, lw=0.4, alpha=0.25)
                I, Q = receive(i, j, 0.0)
                axp.plot(I[cut], Q[cut], color=SEQ[5], lw=0.9, zorder=3)
                kk = np.arange(0, int((T0 + HOLD + 12) / dt), int(1.0 / dt))
                axp.plot(I[kk], Q[kk], ".", ms=4, color=INK, zorder=4)
                ok = (cell(I - A) == i) & (cell(Q) == j)
                bad = np.where(~ok & out_)[0]
                kd = bad[-1] + 1 if len(bad) else 0
                if kd < N:
                    axp.plot(I[kd], Q[kd], "D", ms=6, color=ORANGE, mec=SURFACE, mew=0.8, zorder=5)
                    times.append(t[kd] - T0)
                axp.plot(A + i, j, "o", ms=6, mfc=SURFACE, mec=INK, mew=1.2, zorder=6)
        axp.plot(A, 0, "o", ms=10, color=BLUE, mec=SURFACE, mew=1.5, zorder=7)
        axp.annotate("idle: the carrier\nthe loop locks to", (A, 0), xytext=(A + 0.55, -0.32) if n == 1 else (A + 0.22, -2.7),
                     fontsize=8.6, color=INK, zorder=8, arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6),
                     bbox=dict(boxstyle="round,pad=0.15", facecolor="#ffffffd8", edgecolor="none"))
        axp.annotate("zero carrier", (0, 0), xytext=(0.06, 0.08 if n == 1 else 2.45), fontsize=8, color=INK2)
        axp.set_xlim(*lim); axp.set_ylim(-n - 0.8, n + 0.8); axp.set_aspect("equal")
        axp.set_xlabel("I, steps"); axp.set_ylabel("Q, steps")
        axp.set_title(name, fontsize=11.5)
        axp.grid(False)
        summary[n] = (min(times), max(times))
        _subtitle(axp, "%.0f dB in 200 MHz (it needs %.0f); decided %.1f to %.1f ns after the edge reaches the far modulator" % (
            snr, need, min(times), max(times)))
        axt.set_xlim(0, T0 + HOLD + 12); axt.set_xlabel("ns"); axt.set_ylabel("steps from the idle")
        axt.set_title("I (blue), Q (orange): each message 20 ns, then back", fontsize=10)
    fig.legend(handles=[Line2D([], [], color=SEQ[5], lw=0.9, marker=".", mfc=INK, mec=INK, ms=6, label="without noise, a dot every 1 ns"),
                        Line2D([], [], color=BLUE, lw=0.8, alpha=0.5, label="%d runs with the receiver's noise" % runs),
                        Line2D([], [], color=ORANGE, lw=0, marker="D", ms=6, label="enters its own windows to stay"),
                        Line2D([], [], color=AXIS, lw=0.9, ls=(0, (3, 3)), label="the comparators' thresholds")],
               loc="lower center", ncol=4, fontsize=9, bbox_to_anchor=(0.5, -0.01))
    fig.suptitle("From the idle to every message, through the board's own chains (simulated)", x=0.06, ha="left",
                 fontsize=12.5, fontweight="bold", color=INK, y=0.995)
    fig.text(0.06, 0.968, "%.1f GHz carrier through the board's chains as laid and routed; the noise of a demonstration "
             "across the lab with rev A's dishes and 10 m cables: %.0f dB jack to jack, the idle at %.0f dBm into the RX jack"
             % (fc / 1e9, LAB_PATH_DB, TX_PEAK_DBM - IDLE_BELOW_DB - LAB_PATH_DB), fontsize=9, color=INK2, ha="left")
    fig.subplots_adjust(top=0.91, bottom=0.08, hspace=0.32, wspace=0.22)
    if save:
        _save(fig, "readme_iq", png=True, dpi=130)
    else:
        plt.close(fig)
    return summary


def schematic():
    """The first two window comparators, cropped from their sheet (kicad-cli's SVG through Inkscape at 14000 px), and
    the whole schematic as a PDF beside the images."""
    from PIL import Image
    import kienv
    Image.MAX_IMAGE_PIXELS = None
    sch = os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_sch")
    kienv.run_cli(["sch", "export", "pdf", "-o", os.path.join(IMG, "CostasLink-FMC_schematic.pdf"), sch])
    svgdir = os.path.join(ROOT, "build", "sch_svg")
    shutil.rmtree(svgdir, ignore_errors=True)
    kienv.run_cli(["sch", "export", "svg", "-o", svgdir, sch])
    # the receiver's sheet: the baseband amplifiers and the window comparators (gen/sheet_rx.py)
    svg = [os.path.join(svgdir, f) for f in os.listdir(svgdir) if "receiver" in f][0]
    big = os.path.join(ROOT, "build", "sch_cmp_big.png")
    env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
    env["DBUS_SESSION_BUS_ADDRESS"] = "/dev/null"
    subprocess.run(["inkscape", svg, "--export-type=png", "--export-width=14000", "--export-background=white",
                    "--export-filename=" + big], env=env, capture_output=True, timeout=900)
    im = Image.open(big).convert("RGB")
    W, H = im.size
    c = im.crop((int(0.55 * W), int(0.06 * H), int(0.80 * W), int(0.40 * H)))
    c = c.resize((c.width * 2 // 3, c.height * 2 // 3), Image.LANCZOS)
    out = os.path.join(IMG, "readme_sch_cmp.png")
    c.save(out, optimize=True)
    print("wrote %s (%dx%d); docs/images/CostasLink-FMC_schematic.pdf" % (os.path.relpath(out, ROOT), c.width, c.height))


# ---------------------------------------------------------------------------------------------------------------------
def _generator_frame():
    """A copy of the shipped board moved back to the generator's frame (its corner at 0, 0, as gen/floorplan.py's
    coordinates are): the shipped board stands 25 mm inside its page (tools/page_fit.py)."""
    dst_dir = os.path.join(ROOT, "build", "readme_frame")
    os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, "CostasLink-FMC.kicad_pcb")
    shutil.copy(os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb"), dst)
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "page_fit.py"), "--undo", dst], cwd=ROOT,
                   capture_output=True)
    return dst


def fastpath():
    """The routed copper, with the latency path's nets and the 50 ohm lines drawn over it."""
    plt = _plt()
    import numpy as np
    sys.path.insert(0, os.path.join(ROOT, "sim", "aslaid"))
    import geom as G
    import netclass as NC
    import floorplan as F
    from matplotlib.collections import LineCollection
    from matplotlib.patches import Rectangle, Polygon
    B = G.load(_generator_frame())
    rx_pat = re.compile(r"^DEM_[IQ](HI|LO)(_S)?$|^[IQ]_(IN|OUT|AMP)[PN]$|^[IQ]W\d_[PN]$|^SGN_I_[PN]$")
    tx_pat = re.compile(r"^TX[IQ]\d_[PN]$|^BB[IQ][PN]$|^TX[IQ]_J[PN]$")
    rf = set(NC.RF_NETS)
    fig, ax = plt.subplots(figsize=(12.0, 7.2))
    ax.add_patch(Rectangle((0, 0), F.L, F.W, facecolor="#f4f4f2", edgecolor=AXIS, lw=1.0, zorder=0))
    for p in B["pad"]:
        poly = G.pad_poly(p, n=8)
        ax.add_patch(Polygon(poly, closed=True, facecolor="#d6d6d6", edgecolor="none", zorder=1))
    other, blue, orange, aqua = [], [], [], []
    wo, wb, wor, wa = [], [], [], []
    for (x0, y0, x1, y1, w, L, n) in B["seg"]:
        seg = [(x0, y0), (x1, y1)]
        if rx_pat.match(n):
            blue.append(seg); wb.append(1.6)
        elif tx_pat.match(n):
            orange.append(seg); wor.append(1.6)
        elif n in rf:
            aqua.append(seg); wa.append(2.2)
        else:
            other.append(seg); wo.append(0.35)
    ax.add_collection(LineCollection(other, linewidths=wo, colors="#c9c9c9", zorder=2, capstyle="round"))
    ax.add_collection(LineCollection(aqua, linewidths=wa, colors=AQUA, zorder=3, capstyle="round"))
    ax.add_collection(LineCollection(blue, linewidths=wb, colors=BLUE, zorder=4, capstyle="round"))
    ax.add_collection(LineCollection(orange, linewidths=wor, colors=ORANGE, zorder=4, capstyle="round"))
    ax.set_xlim(-1, F.L + 1); ax.set_ylim(F.W + 1, -1); ax.set_aspect("equal")
    ax.axis("off")

    def lab(ref, text, dx=0, dy=-4.5, ha="center"):
        if ref in B["fp"]:
            fx, fy = B["fp"][ref][0], B["fp"][ref][1]
            ax.text(fx + dx, fy + dy, text, fontsize=8.8, color=INK, ha=ha, va="center", zorder=6,
                    bbox=dict(boxstyle="round,pad=0.2", facecolor="#ffffffd0", edgecolor="none"))
    lab("J101", "FMC connector\n(back face)", dx=0, dy=0)
    lab("U850", "demodulator", dy=-5.5)
    lab("U740", "modulator", dy=-5.0)
    lab("U860", "amplifiers", dy=-4.2)
    lab("U905", "window comparators", dy=6.0)
    lab("J1300", "TX jack", dx=-7.5, dy=0)
    lab("J1350", "RX jack", dx=-7.5, dy=0)
    ax.text(0, -2.6, "The latency path in the routed copper", fontsize=12.5, color=INK, fontweight="bold", ha="left")
    ax.legend(handles=[plt.Line2D([], [], color=BLUE, lw=2.4, label="receive: demodulator, amplifiers, comparators, FMC"),
                       plt.Line2D([], [], color=ORANGE, lw=2.4, label="transmit: FMC, drive network, modulator"),
                       plt.Line2D([], [], color=AQUA, lw=2.4, label="50 ohm RF lines")],
              loc="upper left", bbox_to_anchor=(0.0, 0.0), ncol=3, fontsize=9.2, labelcolor=INK)
    _save(fig, "readme_fastpath", png=True, dpi=170)


def charts():
    os.makedirs(IMG, exist_ok=True)
    block()
    latency()
    chains()
    launch()
    field()
    fastpath()
    schematic()
    print("iq trajectories:", iq_trajectories())


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--renders-inside" in a:
        renders_inside()
    elif "--crop-renders" in a:
        crop_renders()
    elif "--charts-inside" in a:
        charts()
    else:
        what = a[0] if a else "all"
        if what in ("all", "renders"):
            renders()
        if what in ("all", "charts"):
            subprocess.check_call([EM, os.path.abspath(__file__), "--charts-inside"], cwd=ROOT)
