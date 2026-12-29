#!/usr/bin/env python3
"""anims.py - the tutorials' animations: short loops, each teaching one idea, in the slides' style (docs/figstyle.py).

    ~/.local/micromamba/envs/em/bin/python docs/tutorials/anims.py [name ...]          all of them, or the ones named
    ~/.local/micromamba/envs/em/bin/python docs/tutorials/anims.py iq --frames 1,5,9   only stills at those seconds, into build/anim/
    ~/.local/micromamba/envs/em/bin/python docs/tutorials/anims.py --frames times      how long each clip runs

Each clip is written three times into docs/tutorials/anim/:
    <name>.mp4   1920 x 1080, for a slide
    <name>.gif   960 x 540, plays by itself on a web page
    <name>.png   one still, for print

They are drawings of ideas, not plots of data: every clip's tag says CONCEPT. The numbers written on them are this
board's, from the documents each clip's footer names. Carriers are drawn turning a few times a message; the real one
turns 116 times in 20 ns.
"""
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
import figstyle as fs                                                    # noqa: E402

plt = fs.setup()
import numpy as np                                                       # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle, Wedge   # noqa: E402,F401

OUT = os.path.join(HERE, "anim")
LOOK = os.path.join(ROOT, "build", "anim")
READ = 3.5                                                               # words a second that a caption gives a new reader
T_CAP, T_LAB, T_NOTE = 21, 17, 15                                        # caption, labels, notes (points on a full slide)
GREY = "#9aa1ab"
LEFT = 7.25                                                              # where the title starts: labels at the left start there too


# ---- time -----------------------------------------------------------------------------------------------------------
def ease(x):
    """0 to 1, starting and ending at rest"""
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ramp(t, t0, dur):
    return ease((t - t0) / dur)


def piecewise(t, keys, dur=0.6):
    """keys = [(time, value)], value a number or a tuple: holds each value from its time on, easing into it over dur"""
    v = np.asarray(keys[0][1], float)
    for t0, val in keys[1:]:
        v = v + (np.asarray(val, float) - v) * ramp(t, t0, dur)
    return v


def act(t, acts):
    """the text of the act that t is in: acts = [(start, text)]"""
    s = acts[0][1]
    for t0, text in acts:
        if t >= t0:
            s = text
    return s


def fade(t, acts, d=0.25):
    """1 inside an act, dipping to 0 at each change of act"""
    a = 1.0
    for t0, _ in acts[1:]:
        a = min(a, min(1.0, abs(t - t0) / d))
    return a


# ---- a clip ---------------------------------------------------------------------------------------------------------
class Clip:
    def __init__(self, name, title, subtitle, seconds, evidence="concept", fps=24, still=None, holds=()):
        """holds: (time, seconds) pairs, where the picture stands still for longer than its caption asks"""
        self.name, self.seconds, self.fps, self.holds, self.acts = name, seconds, fps, holds, None
        self.still = seconds * 0.5 if still is None else still
        self.fig, self.ax = fs.canvas(title, subtitle, evidence)
        self.fig.set_size_inches(13.334, 7.5)                              # 1920 x 1080 at 144 dots an inch: the coder wants even numbers
        self.cap = self.ax.text(80, 9.2, "", fontsize=T_CAP, color=fs.INK, ha="center", va="center", zorder=20)

    def caption(self, t, acts):
        self.acts = acts
        self.cap.set_text(act(t, acts))
        self.cap.set_alpha(fade(t, acts))

    def footer(self, text):
        fs.footer(self.fig, text)

    def times(self):
        """The clip's time at every frame. A caption stays up for as long as it takes to read (READ words a second, half a second to find it): where its act is over sooner, the picture
        stands still just before the act ends. Until 2026-12-29 more than half of the captions were gone before a new reader was through them."""
        ends = [t0 for t0, _ in self.acts[1:]] + [self.seconds]
        stop = list(self.holds)
        for (t0, text), t1 in zip(self.acts, ends):
            short = len([w for w in text.split() if any(ch.isalnum() for ch in w)]) / READ + 0.5 - (t1 - t0) - sum(h for u, h in self.holds if t0 <= u < t1)
            last = t1 == self.seconds
            if short > 0 or last:
                stop.append((t1 - (1.0 / self.fps if last else 0.27), max(short, 1.2 if last else 0.0)))
        out = []
        n = int(round(self.seconds * self.fps))
        for k in range(n):
            t = k / self.fps
            out.append(t)
            for u, h in stop:
                if t <= u + 1e-9 < t + 1.0 / self.fps:
                    out += [t] * int(round(h * self.fps))
        return out

    def wide(self):
        """the captions, and the lines at the frame's top and foot, that come nearer to its edge than the title does"""
        rend, w = self.fig.canvas.get_renderer(), self.fig.bbox.width
        out, was = [], self.cap.get_text()
        for _, text in self.acts:
            self.cap.set_text(text)
            b = self.cap.get_window_extent(rend)
            if b.x0 < 0.03 * w or b.x1 > 0.97 * w:
                out.append("%s: %.0f %% too wide: %s" % (self.name, 100 * (b.width / (0.94 * w) - 1), text))
        self.cap.set_text(was)
        for o in self.fig.texts:
            b = o.get_window_extent(rend)
            if b.x1 > 0.975 * w:
                out.append("%s: ends at %.1f %% of the width: %s" % (self.name, 100 * b.x1 / w, o.get_text()))
        return out

    def run(self, draw, frames=None):
        draw(0.0)                                                         # gives the captions
        if frames != "times" and self.wide():
            raise SystemExit("\n".join(self.wide()))
        if frames == "times":
            for text in self.wide():
                print("   " + text)
            print("%-12s %5.1f s as drawn, %5.1f s with the captions' reading time" % (self.name, self.seconds, len(self.times()) / self.fps))
            plt.close(self.fig)
            return
        if frames:
            os.makedirs(LOOK, exist_ok=True)
            for t in frames:
                draw(t)
                p = os.path.join(LOOK, "%s_%05.2f.png" % (self.name, t))
                self.fig.savefig(p, dpi=96)
                print("wrote", os.path.relpath(p, ROOT))
            plt.close(self.fig)
            return
        from matplotlib.animation import FFMpegWriter
        os.makedirs(OUT, exist_ok=True)
        mp4, gif, png = (os.path.join(OUT, self.name + e) for e in (".mp4", ".gif", ".png"))
        w = FFMpegWriter(fps=self.fps, codec="libx264", extra_args=["-pix_fmt", "yuv420p", "-crf", "17", "-preset", "slow", "-movflags", "+faststart"])
        times, before = self.times(), None
        with w.saving(self.fig, mp4, dpi=144):
            for t in times:
                if t != before:
                    draw(t)
                    before = t
                w.grab_frame()
        draw(self.still)
        self.fig.savefig(png, dpi=192, metadata={"Software": None})
        plt.close(self.fig)
        vf = "fps=12,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-vf", vf, "-loop", "0", gif], check=True)
        print("wrote %s: %s.mp4 %.0f s, %.1f MB, .gif %.1f MB, .png" % (os.path.relpath(OUT, ROOT), self.name, len(times) / self.fps, os.path.getsize(mp4) / 1e6, os.path.getsize(gif) / 1e6))


def arrow(ax, color, lw=3.5, head=20, z=6):
    a = FancyArrowPatch((0, 0), (1, 0), arrowstyle="-|>", mutation_scale=head, color=color, lw=lw, shrinkA=0, shrinkB=0, zorder=z,
                        joinstyle="round", capstyle="round")
    ax.add_patch(a)
    return a


def label(ax, x, y, s, size=T_LAB, ha="center", va="center", color=fs.INK, weight="normal", z=10, **kw):
    return ax.text(x, y, s, fontsize=size, color=color, ha=ha, va=va, fontweight=weight, zorder=z, linespacing=1.25, **kw)


# ---------------------------------------------------------------------------------------------------------------------
def iq(frames=None):
    """One wave, two numbers. Left: the carrier and the signal as two spinning arrows. Middle: what each looks like from the side, a wave. Right: the
    same two arrows with the spin taken out, which is the I/Q plane, where the signal is a point that stands still."""
    c = Clip("iq", "One wave, two numbers: I and Q",
             "A radio wave is a spinning arrow seen from the side. Take the spin away and a point is left.", 17.5, still=6.5)
    ax = c.ax
    U = 9.5                                                               # canvas units a grid step
    cx, cy = 30.0, 46.0                                                   # the spinning arrows
    wx0, wx1 = 60.0, 108.0                                                # the waves, newest at wx0
    px, py = 124.0, 46.0                                                  # the still plane's origin
    turn = 1.6                                                            # seconds a turn of the carrier
    keys = [(0.0, (1, 0)), (4.0, (1, 1)), (7.4, (1, 0)), (9.0, (2, 0)), (12.4, (1, 0)), (14.0, (0, 0))]
    acts = [(0.0, "The bare carrier. The receiver calls this the idle: I = 1, Q = 0."),
            (4.0, "One step up in Q: the wave grows 1.4 times and runs 45° ahead."),
            (7.4, "Back to the idle."),
            (9.0, "One step out in I: twice the idle's height, in step with it."),
            (12.4, "Back to the idle."),
            (14.0, "One step back in I: silence. That is a message too.")]

    def state(t):
        return piecewise(t, keys)

    # the spinning arrows
    ax.add_patch(Circle((cx, cy), U, fc="none", ec=fs.GRID, lw=1.5, zorder=1))
    ax.add_patch(Circle((cx, cy), 2 * U, fc="none", ec=fs.GRID, lw=1.5, zorder=1))
    ax.plot([cx - 2.5 * U, cx + 2.5 * U], [cy, cy], color=fs.GRID, lw=1.5, zorder=1)
    ax.plot([cx, cx], [cy - 2.5 * U, cy + 2.5 * U], color=fs.GRID, lw=1.5, zorder=1)
    ref = arrow(ax, GREY, lw=3.0, head=16, z=5)
    sig = arrow(ax, fs.BLUE)
    label(ax, cx, 73.0, "spinning at the carrier's rate", weight="bold", va="baseline")
    # the waves
    ax.plot([wx0, wx1], [cy, cy], color=fs.GRID, lw=1.5, zorder=1)
    wref, = ax.plot([], [], color=GREY, lw=2.5, zorder=4)
    wsig, = ax.plot([], [], color=fs.BLUE, lw=3.5, zorder=5)
    link, = ax.plot([], [], color=fs.BLUE, lw=1.2, ls=(0, (4, 3)), zorder=3)
    tip = ax.plot([], [], "o", ms=10, color=fs.BLUE, zorder=7)[0]
    label(ax, (wx0 + wx1) / 2, 73.0, "seen from the side: a wave", weight="bold", va="baseline")
    ax.annotate("", (wx1, 22.5), (wx0 + 14, 22.5), arrowprops=dict(arrowstyle="-|>", color=fs.INK2, lw=1.5, mutation_scale=14))
    label(ax, wx0, 22.5, "now", size=T_NOTE, color=fs.INK2, ha="left")
    label(ax, wx1, 19.3, "earlier", size=T_NOTE, color=fs.INK2, ha="right")
    # the still plane
    for i in range(0, 3):
        for q in range(-1, 2):
            ax.plot([px + i * U], [py + q * U], "o", ms=9, color=fs.GRID, mec=fs.SURFACE, mew=0, zorder=2)
    ax.annotate("", (px + 2.75 * U, py), (px - 0.6 * U, py), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    ax.annotate("", (px, py + 2.0 * U), (px, py - 2.0 * U), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    label(ax, px + 2.75 * U, py - 2.6, "I", size=T_LAB, color=fs.INK2)
    label(ax, px - 2.2, py + 2.0 * U, "Q", size=T_LAB, color=fs.INK2)
    ref2 = arrow(ax, GREY, lw=3.0, head=16, z=5)
    ref2.set_positions((px, py), (px + U, py))
    sig2 = arrow(ax, fs.BLUE)
    dot = ax.plot([], [], "o", ms=15, color=fs.BLUE, zorder=8)[0]
    label(ax, px + 1.1 * U, 73.0, "the spin taken out", weight="bold", va="baseline")
    read = label(ax, px + 1.1 * U, 21.0, "", size=T_LAB)
    # the key
    fs.legend_row(c.fig, [(GREY, "the carrier: what the receiver's own oscillator follows", "line"), (fs.BLUE, "the signal", "line")], x=0.045, y=0.168, size=T_NOTE)
    c.footer("On this board the carrier turns about 5.8 billion times a second, and a message is one step held for 20 ns: 116 turns. Drawn far slower.")

    def draw(t):
        ph = 2 * math.pi * t / turn
        I, Q = state(t)
        ref.set_positions((cx, cy), (cx + U * math.cos(ph), cy + U * math.sin(ph)))
        sx, sy = U * (I * math.cos(ph) - Q * math.sin(ph)), U * (I * math.sin(ph) + Q * math.cos(ph))
        sig.set_positions((cx, cy), (cx + sx, cy + sy))
        sig.set_visible(math.hypot(sx, sy) > 0.9)
        # the waves: a point x on the strip shows the arrows' height (x - wx0) / speed seconds ago
        xs = np.linspace(wx0, wx1, 400)
        speed = (wx1 - wx0) / (2.6 * turn)
        ts = t - (xs - wx0) / speed
        phs = 2 * math.pi * ts / turn
        st = np.array([state(max(0.0, u)) for u in ts])
        wref.set_data(xs, cy + U * np.sin(phs))
        wsig.set_data(xs, cy + U * (st[:, 0] * np.sin(phs) + st[:, 1] * np.cos(phs)))
        link.set_data([cx + sx, wx0], [cy + sy, cy + sy])
        tip.set_data([wx0], [cy + sy])
        sig2.set_positions((px, py), (px + U * I, py + U * Q))
        sig2.set_visible(math.hypot(I, Q) > 0.12)
        dot.set_data([px + U * I], [py + U * Q])
        read.set_text("I = %.1f   Q = %.1f" % (abs(I) < 0.05 and 0 or I, abs(Q) < 0.05 and 0 or Q))
        c.caption(t, acts)

    c.run(draw, frames)


def strip(ax, x0, x1, cy, color, lw=3.0, z=5):
    """a wave that scrolls from x0 (now) to x1 (earlier)"""
    ax.plot([x0, x1], [cy, cy], color=fs.GRID, lw=1.5, zorder=1)
    return ax.plot([], [], color=color, lw=lw, zorder=z)[0]


def modulate(frames=None):
    """Bits to a wave. Four wires an axis add up to a level; the level scales a copy of the carrier (the Q copy a quarter turn ahead); the two copies
    add. The wires and levels are PLAN.md 3.4's: four equal LVDS pairs an axis, five levels, an offset that puts the idle one step out on I."""
    c = Clip("modulate", "Eight wires set the wave",
             "Four wires add up to I, four to Q. Each sum scales its own copy of the carrier, and the copies add.", 16.0, still=4.3)
    ax = c.ax
    keys = [(0.0, (0, 0)), (2.5, (1, 1)), (5.5, (0, 0)), (7.5, (-1, 0)), (10.5, (0, 0)), (12.5, (0, -1))]
    acts = [(0.0, "Idle: two wires high on each axis. A fixed offset holds the carrier one step out on I."),
            (2.5, "A message: one more wire high on each axis, held for 20 ns."),
            (5.5, "Back to the idle."),
            (7.5, "One wire fewer on I cancels the offset: no wave at all. A message too."),
            (10.5, "Back to the idle."),
            (12.5, "One wire fewer on Q: 1.4 times the idle's height, and 45° behind it.")]
    turn, U, a = 1.6, 7.0, 4.6
    ox, oy = 42.0, 45.0                                                   # the plane's origin
    w0, w1, yi, yq = 72.0, 106.0, 59.0, 30.0                              # the two copies
    s0, s1, ys = 118.0, 154.0, 45.0                                       # their sum

    def wires(t):
        m = keys[0][1]
        for t0, v in keys:
            if t >= t0:
                m = v
        return m

    def level(t):
        m = piecewise(t, keys, dur=0.3)
        return 1 + m[0], m[1]

    lamps = {}
    for axis, y, name in (("I", 60.0, "the I wires"), ("Q", 31.0, "the Q wires")):
        label(ax, 16.0, y + 7.2, name, weight="bold", va="baseline")
        for k in range(4):
            r = FancyBboxPatch((7.0 + 4.9 * k, y - 2.0), 3.6, 4.0, boxstyle="round,pad=0,rounding_size=0.7", fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.2, zorder=3)
            ax.add_patch(r)
            lamps[(axis, k)] = (r, label(ax, 8.8 + 4.9 * k, y, "0", size=T_LAB, weight="bold"))
    said = {"I": label(ax, 16.0, 53.6, "", size=T_NOTE, color=fs.INK2), "Q": label(ax, 16.0, 24.6, "", size=T_NOTE, color=fs.INK2)}
    # the plane
    label(ax, ox + U, 73.0, "two levels", weight="bold", va="baseline")
    ax.annotate("", (ox + 2.8 * U, oy), (ox - 0.7 * U, oy), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    ax.annotate("", (ox, oy + 2.0 * U), (ox, oy - 2.0 * U), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    label(ax, ox + 2.8 * U, oy - 2.6, "I", color=fs.INK2)
    label(ax, ox - 2.2, oy + 2.0 * U, "Q", color=fs.INK2)
    for i in range(0, 3):
        for q in range(-1, 2):
            ax.plot([ox + i * U], [oy + q * U], "o", ms=9, color=fs.GRID, mew=0, zorder=2)
    ax.add_patch(Circle((ox + U, oy), 1.9, fc="none", ec=fs.INK2, lw=1.3, zorder=2))
    label(ax, ox + U, oy - 2.0 * U - 1.5, "ring: the idle", size=T_NOTE, color=fs.INK2)
    bi, = ax.plot([], [], color=fs.BLUE, lw=5, solid_capstyle="butt", zorder=4)
    bq, = ax.plot([], [], color=fs.ORANGE, lw=5, solid_capstyle="butt", zorder=4)
    dot = ax.plot([], [], "o", ms=15, color=fs.AQUA, zorder=8)[0]
    # the copies and the sum
    label(ax, (w0 + w1) / 2, 73.0, "I times the carrier", weight="bold", va="baseline")
    label(ax, (w0 + w1) / 2 + 1.0, 42.8, "Q times the carrier,\na quarter turn ahead", weight="bold")
    wi, wq = strip(ax, w0, w1, yi, fs.BLUE), strip(ax, w0, w1, yq, fs.ORANGE)
    label(ax, (s0 + s1) / 2, 73.0, "added: the wave sent", weight="bold", va="baseline")
    wr = strip(ax, s0, s1, ys, "#cfd3d8", lw=2.0, z=3)
    ws = strip(ax, s0, s1, ys, fs.AQUA, lw=3.5)
    for u0, u1, y in ((w0, w1, yq - 7.6), (s0, s1, ys - 13.4)):
        label(ax, u0, y, "now", size=T_NOTE, color=fs.INK2, ha="left"), label(ax, u1, y, "earlier", size=T_NOTE, color=fs.INK2, ha="right")
    for y in (yi, yq):
        ax.annotate("", (s0 - 2.0, ys + (2.5 if y > ys else -2.5)), (w1 + 1.5, y), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    for y, yl in ((yi, 60.0), (yq, 31.0)):
        ax.annotate("", (ox - 1.2 * U, y), (27.5, yl), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
        ax.annotate("", (w0 - 2.0, y), (ox + 3.2 * U, y), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    c.footer("Four equal LVDS pairs an axis, each through 68 ohm: five levels. The modulator is an ADL5375. The carrier is drawn far slower.")

    def draw(t):
        mi, mq = wires(t)
        for axis, n in (("I", 2 + mi), ("Q", 2 + mq)):
            for k in range(4):
                r, tx = lamps[(axis, k)]
                on = k < n
                r.set_facecolor((fs.BLUE if axis == "I" else fs.ORANGE) if on else fs.PANEL)
                tx.set_text("1" if on else "0")
                tx.set_color("#ffffff" if on else fs.INK2)
            said[axis].set_text("%d high: I = 1 %s %d = %d" % (n, "+−"[n < 2], abs(n - 2), n - 1) if axis == "I" else "%d high: Q = %s" % (n, ("%+d" % (n - 2)).replace("-", "−") if n != 2 else "0"))
        I, Q = level(t)
        bi.set_data([ox, ox + U * I], [oy, oy])
        bq.set_data([ox + U * I, ox + U * I], [oy, oy + U * Q])
        dot.set_data([ox + U * I], [oy + U * Q])
        for line, x0, x1, cy, kind in ((wi, w0, w1, yi, "i"), (wq, w0, w1, yq, "q"), (ws, s0, s1, ys, "s"), (wr, s0, s1, ys, "r")):
            xs = np.linspace(x0, x1, 300)
            ts = t - (xs - x0) / ((w1 - w0) / (2.2 * turn))
            ph = 2 * math.pi * ts / turn
            lv = np.array([level(max(0.0, u)) for u in ts])
            y = {"i": lv[:, 0] * np.sin(ph), "q": lv[:, 1] * np.cos(ph), "s": lv[:, 0] * np.sin(ph) + lv[:, 1] * np.cos(ph), "r": np.sin(ph)}[kind]
            line.set_data(xs, cy + a * y)
        c.caption(t, acts)

    c.run(draw, frames)


def dish(ax, x, y, face=1, r=6.5, mast=17.0):
    """a small dish on a mast, facing +x (face = 1) or -x"""
    th = np.radians(np.linspace(-52, 52, 40))
    ax.plot(x - face * r * (np.cos(th) - 1), y + r * np.sin(th), color=fs.INK, lw=3.5, zorder=6, solid_capstyle="round")
    ax.plot([x, x + face * 3.4], [y, y], color=fs.INK, lw=1.6, zorder=6)
    ax.plot([x + face * 3.4], [y], "o", ms=6, color=fs.INK, mew=0, zorder=6)
    ax.plot([x - face * 0.4, x - face * 0.4], [y, y - mast], color=fs.INK, lw=3.0, zorder=5)


def air(frames=None):
    """Over the air: a 20 ns message is 6 m of the wave, crossing a 30 m path at 30 cm a nanosecond. The carrier inside is drawn 30 times longer
    than its 5 cm. The comparators have answered 3.1 ns after the front's arrival, and the answer leaves after 11.9 (sim/concept/latency.json)."""
    c = Clip("air", "A message is six metres of the wave",
             "The step leaves the dish and crosses at the speed of light. Nothing can tell the receiver sooner.", 16.0, still=7.0)
    ax = c.ax
    x0, x1, cy = 24.0, 136.0, 50.0                                        # the path on the slide; 30 m between
    m = (x1 - x0) / 30.0                                                  # units a metre
    ns = 0.1                                                              # seconds a nanosecond
    v = 0.3 * m / ns                                                      # units a second: light
    ts, hold = 1.5, 20 * ns                                               # the step leaves; it lasts
    h, lam = 4.2, 1.5 * m
    acts = [(0.0, "The transmitter idles: a steady carrier fills the path."),
            (1.5, "A message leaves: 20 ns long, so 6 m of the wave is changed."),
            (4.6, "It crosses at the speed of light: 30 cm each nanosecond."),
            (11.5, "The front arrives. 3 ns later the receiver has decided, before the first metre is in."),
            (12.6, "12 ns after the front its answer leaves. The message's last 2.4 m are still on their way.")]
    dish(ax, x0 - 5.0, cy, 1)
    dish(ax, x1 + 5.0, cy, -1)
    ax.plot([6, 154], [cy - 17.0, cy - 17.0], color=fs.AXIS, lw=1.5, zorder=2)
    for d in (0, 10, 20, 30):
        ax.plot([x0 + d * m] * 2, [cy - 17.0, cy - 18.6], color=fs.AXIS, lw=1.5, zorder=2)
        label(ax, x0 + d * m, cy - 21.6, "%d m" % d, size=T_NOTE, color=fs.INK2)
    label(ax, x0 - 6.0, cy + 12.5, "transmitter", weight="bold")
    label(ax, x1 + 6.0, cy + 12.5, "receiver", weight="bold")
    wid, = ax.plot([], [], color=GREY, lw=2.2, zorder=4)
    wmsg, = ax.plot([], [], color=fs.BLUE, lw=3.2, zorder=5)
    band = ax.fill_between([x0, x1], [cy, cy], [cy, cy], color=fs.BLUE_WASH, lw=0, zorder=2)
    brk, = ax.plot([], [], color=fs.INK, lw=1.5, zorder=7)
    brt = label(ax, 0, cy + 13.0, "20 ns = 6 m", size=T_LAB)
    back, = ax.plot([], [], color=fs.AQUA, lw=3.0, zorder=5)
    bk_t = label(ax, 0, cy - 9.4, "the answer", size=T_NOTE)
    clock = label(ax, 80.0, 73.0, "", size=T_CAP, weight="bold", va="baseline")
    rx = label(ax, x1 + 6.0, cy - 26.5, "", size=T_LAB)
    tx = label(ax, x0 - 6.0, cy - 26.5, "", size=T_LAB)
    c.footer("1 km takes 3.3 µs and costs 108 dB at 5.8 GHz; two 24 dBi dishes win back 48. The 5 cm wavelength is drawn 30 times longer.")

    def amp(u):
        """the transmitter's height at its own time u (seconds of the clip)"""
        e = 0.12
        return 1 + 0.5 * (np.tanh((u - ts) / e * 2) - np.tanh((u - ts - hold) / e * 2))

    def draw(t):
        xs = np.linspace(x0, x1, 900)
        u = t - (xs - x0) / v
        A = amp(u)
        y = A * np.sin(2 * math.pi * (xs - x0 - v * t) / lam)
        inm = A > 1.5
        wid.set_data(xs, cy + h * np.where(inm, np.nan, y))
        wmsg.set_data(xs, cy + h * np.where(inm, y, np.nan))
        nonlocal band
        band.remove()
        band = ax.fill_between(xs, cy - h * A, cy + h * A, where=inm, color=fs.BLUE_WASH, lw=0, zorder=2)
        front, tail = x0 + v * (t - ts), x0 + v * (t - ts - hold)
        a, b = max(x0, min(x1, tail)), max(x0, min(x1, front))
        show = b - a > 6.0
        brk.set_data([a, a, b, b] if show else [], [cy + 9.2, cy + 10.4, cy + 10.4, cy + 9.2] if show else [])
        brt.set_position(((a + b) / 2, cy + 13.0))
        brt.set_visible(show and b - a > 0.8 * hold * v)
        t_ans = ts + 30.0 * m / v + 11.9 * ns                             # sim/concept/latency.json: the turnaround, typical
        xa_ = x1 - v * (t - t_ans)
        xb = np.linspace(xa_, min(x1, xa_ + 6.0 * m), 300) if t > t_ans else np.array([])
        back.set_data(xb, cy - 13.2 + 2.0 * np.sin(2 * math.pi * (xb - xa_) / lam))
        bk_t.set_position((xa_ - 1.5, cy - 13.2)), bk_t.set_ha("right"), bk_t.set_visible(t > t_ans + 0.1)
        since = (t - ts) / ns
        clock.set_text("%d ns after the step left" % since if 0 <= since < 137 else "")
        tx.set_text("sending a message" if ts <= t < ts + hold else "idling")
        arr = ts + 30.0 * m / v
        rx.set_text("hears the idle" if t < arr else ("answers" if t >= t_ans else "decided" if t >= arr + 3 * ns else "front is in") if t < arr + hold + 0.3 else "hears the idle")
        rx.set_fontweight("bold" if arr + 3 * ns <= t < arr + hold + 0.3 else "normal")
        c.caption(t, acts)

    c.run(draw, frames)


def plane(ax, ox, oy, U, imax=2.8, qmax=2.0, imin=-0.7):
    """the I/Q axes with the 3 x 3 grid's nine points, faint"""
    ax.annotate("", (ox + imax * U, oy), (ox + imin * U, oy), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    ax.annotate("", (ox, oy + qmax * U), (ox, oy - qmax * U), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    label(ax, ox + imax * U, oy - 2.6, "I", color=fs.INK2)
    label(ax, ox - 2.2, oy + qmax * U, "Q", color=fs.INK2)
    for i in range(0, 3):
        for q in range(-1, 2):
            ax.plot([ox + i * U], [oy + q * U], "o", ms=9, color=fs.GRID, mew=0, zorder=2)


def demodulate(frames=None):
    """A wave back to two levels: multiply by the receiver's own copy of the carrier and smooth, and I is left; by a copy a quarter turn ahead, Q.
    2 s sin = I (1 - cos 2wt) + Q sin 2wt, 2 s cos = Q (1 + cos 2wt) + I sin 2wt: each product rides on its level and ripples at twice the carrier."""
    c = Clip("demodulate", "The receiver multiplies by its own carrier",
             "Multiply the wave by a copy of the carrier and smooth: I is left. With a copy a quarter turn ahead: Q.", 16.0, still=4.4)
    ax = c.ax
    keys = [(0.0, (1, 0)), (2.5, (2, 1)), (5.5, (1, 0)), (7.5, (0, 0)), (10.5, (1, 0)), (12.5, (1, -1))]
    acts = [(0.0, "Idle: wave and copy are in step, so their product never goes negative. Its average is I = 1."),
            (2.5, "A message arrives, and both averages move: I = 2, Q = 1."),
            (5.5, "Back to the idle."),
            (7.5, "Silence: nothing to multiply, so I = 0."),
            (10.5, "Back to the idle."),
            (12.5, "A wave that runs behind: the quarter-turned product averages below zero. Q = −1.")]
    turn, a = 0.8, 2.9
    i0, i1, yin = 10.0, 42.0, 45.0                                        # the wave coming in
    w0, w1, yi, yq = 56.0, 100.0, 54.0, 31.0                              # the two products: their zero lines
    ox, oy, U = 122.0, 45.0, 8.0

    def level(t):
        return piecewise(max(0.0, t), keys, dur=0.3)

    def smooth(t):
        return np.mean([level(t - d) for d in np.linspace(0, 0.4, 9)], axis=0)

    label(ax, (i0 + i1) / 2, 73.0, "the wave from the antenna", weight="bold", va="baseline")
    win = strip(ax, i0, i1, yin, fs.AQUA, lw=3.2)
    for u0, u1, y in ((i0, i1, yin - 13.0), (w0, w1, yq - 9.4)):
        label(ax, u0, y, "now", size=T_NOTE, color=fs.INK2, ha="left"), label(ax, u1, y, "earlier", size=T_NOTE, color=fs.INK2, ha="right")
    label(ax, (w0 + w1) / 2, 73.0, "times the receiver's copy", weight="bold", va="baseline")
    label(ax, (w0 + w1) / 2, 46.6, "times a copy a quarter turn ahead", weight="bold")
    pi_, pq_ = strip(ax, w0, w1, yi, fs.BLUE, lw=2.0, z=4), strip(ax, w0, w1, yq, fs.ORANGE, lw=2.0, z=4)
    mi, = ax.plot([], [], color=fs.BLUE, lw=4.5, zorder=6, solid_capstyle="butt")
    mq, = ax.plot([], [], color=fs.ORANGE, lw=4.5, zorder=6, solid_capstyle="butt")
    fill = [ax.fill_between([w0, w1], [yi, yi], [yi, yi], color=fs.BLUE_WASH, lw=0, zorder=2), ax.fill_between([w0, w1], [yq, yq], [yq, yq], color=fs.ORANGE_WASH, lw=0, zorder=2)]
    label(ax, ox + U, 73.0, "smoothed: two levels", weight="bold", va="baseline")
    plane(ax, ox, oy, U)
    bi, = ax.plot([], [], color=fs.BLUE, lw=5, solid_capstyle="butt", zorder=4)
    bq, = ax.plot([], [], color=fs.ORANGE, lw=5, solid_capstyle="butt", zorder=4)
    dot = ax.plot([], [], "o", ms=15, color=fs.AQUA, zorder=8)[0]
    read = label(ax, ox + U, 22.0, "", size=T_LAB)
    for y in (yi + 3.0, yq):
        ax.annotate("", (w0 - 2.0, y), (i1 + 2.0, yin + (2.5 if y > yin else -2.5)), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
        ax.annotate("", (ox - 1.3 * U, y), (w1 + 2.0, y), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    fs.legend_row(c.fig, [(fs.BLUE, "the product", "line"), (fs.BLUE, "its average, which the smoothing keeps", "box")], x=0.045, y=0.185, size=T_NOTE)
    c.footer("The demodulator is an ADL5380. Its smoothing still follows an edge of about a nanosecond: a message is decided on its edge.")

    def draw(t):
        speed = (w1 - w0) / (3.2 * turn)
        xs = np.linspace(i0, i1, 260)
        ts = t - (xs - i0) / speed
        lv = np.array([level(u) for u in ts])
        ph = 2 * math.pi * ts / turn
        win.set_data(xs, yin + a * (lv[:, 0] * np.sin(ph) + lv[:, 1] * np.cos(ph)))
        xs = np.linspace(w0, w1, 360)
        ts = t - (xs - w0) / speed
        lv = np.array([level(u) for u in ts])
        ph = 2 * math.pi * ts / turn
        sgl = lv[:, 0] * np.sin(ph) + lv[:, 1] * np.cos(ph)
        for k, (line, cy, copy, col) in enumerate(((pi_, yi, np.sin(ph), fs.BLUE_WASH), (pq_, yq, np.cos(ph), fs.ORANGE_WASH))):
            y = cy + a * 2 * sgl * copy
            line.set_data(xs, y)
            fill[k].remove()
            fill[k] = ax.fill_between(xs, cy, y, color=col, lw=0, zorder=2)
        I, Q = smooth(t)
        mi.set_data([w0, w0 + 7.0], [yi + a * I, yi + a * I])
        mq.set_data([w0, w0 + 7.0], [yq + a * Q, yq + a * Q])
        bi.set_data([ox, ox + U * I], [oy, oy])
        bq.set_data([ox + U * I, ox + U * I], [oy, oy + U * Q])
        dot.set_data([ox + U * I], [oy + U * Q])
        read.set_text(("I = %.1f   Q = %.1f" % (abs(I) < 0.05 and 0 or I, abs(Q) < 0.05 and 0 or Q)).replace("-", "−"))
        c.caption(t, acts)

    c.run(draw, frames)


def lock(frames=None):
    """Carrier lock. The far oscillator and the receiver's differ, so the received grid turns about the origin. A loop steers the receiver's
    oscillator on the average's Q until the average (the idle: the grid is centred on it) rests on +I. A second-order loop, drawn slowed."""
    c = Clip("lock", "Lock: stop the picture turning",
             "Two oscillators never agree exactly, so the received grid turns. A loop steers one until it stops.", 16.0, still=11.5)
    ax = c.ax
    ox, oy, U = 46.0, 46.0, 10.0
    acts = [(0.0, "No lock: the oscillators differ by a few parts in a million, and the whole grid turns."),
            (4.0, "The loop watches the average. Above the I axis: speed up. Below: slow down."),
            (8.5, "Locked. The average rests on +I, and each message lands in its own window.")]
    # the loop, solved once: phase error th, the receiver's rate offset w (rad/s of the clip)
    dt, wn, z = 0.002, 3.0, 0.75
    n = int(16.0 / dt) + 1
    th, w = np.zeros(n), np.zeros(n)
    th[0], w[0] = 0.9, 2 * math.pi * 0.32
    integ = 0.0
    for k in range(1, n):
        on = k * dt >= 4.0
        e = math.sin(th[k - 1]) if on else 0.0
        integ += wn * wn * e * dt
        w[k] = w[0] - (integ + 2 * z * wn * e)
        th[k] = th[k - 1] + w[k] * dt
    msgs = [(9.6, (1, 1)), (11.0, (0, 0)), (11.8, (-1, 0)), (13.2, (0, 0)), (14.0, (0, -1)), (15.3, (0, 0))]

    for v in (0.5, 1.5):
        ax.plot([ox + v * U] * 2, [oy - 1.9 * U, oy + 1.9 * U], color=fs.INK2, lw=1.3, ls=(0, (6, 4)), zorder=1.5)
    for v in (-0.5, 0.5):
        ax.plot([ox - 0.6 * U, ox + 2.7 * U], [oy + v * U] * 2, color=fs.INK2, lw=1.3, ls=(0, (6, 4)), zorder=1.5)
    ax.annotate("", (ox + 2.9 * U, oy), (ox - 2.4 * U, oy), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    ax.annotate("", (ox, oy + 2.4 * U), (ox, oy - 2.4 * U), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    label(ax, ox + 2.9 * U, oy - 2.6, "I", color=fs.INK2)
    label(ax, ox - 2.2, oy + 2.4 * U, "Q", color=fs.INK2)
    pts = ax.plot([], [], "o", ms=11, color=fs.ORANGE, zorder=4, alpha=0.55)[0]
    idle = ax.plot([], [], "o", ms=16, color=fs.BLUE, zorder=6)[0]
    now = ax.plot([], [], "o", ms=22, mfc="none", mec=fs.INK, mew=2.2, zorder=7)[0]
    arm, = ax.plot([], [], color=fs.BLUE, lw=2.5, zorder=3)
    # the error against time
    ex0, ex1, ey = 100.0, 152.0, 52.0
    label(ax, (ex0 + ex1) / 2, 73.0, "the average's Q: what the loop sees", weight="bold", va="baseline")
    ax.plot([ex0, ex1], [ey, ey], color=fs.AXIS, lw=1.5, zorder=1)
    ax.plot([ex0, ex0], [ey - 11, ey + 11], color=fs.AXIS, lw=1.5, zorder=1)
    label(ax, ex0 - 1.5, ey, "0", size=T_NOTE, color=fs.INK2, ha="right")
    label(ax, ex1, ey - 13.5, "time", size=T_NOTE, color=fs.INK2, ha="right")
    err, = ax.plot([], [], color=fs.BLUE, lw=3.0, zorder=5)
    rate = label(ax, (ex0 + ex1) / 2, 30.5, "", size=T_LAB)
    onl = ax.plot([ex0 + (ex1 - ex0) * 4.0 / 16.0] * 2, [ey - 11, ey + 11], color=fs.INK2, lw=1.2, ls=(0, (3, 3)), zorder=2)[0]
    label(ax, ex0 + (ex1 - ex0) * 4.0 / 16.0 + 1.0, ey + 12.5, "loop on", size=T_NOTE, color=fs.INK2, ha="left")
    fs.legend_row(c.fig, [(fs.BLUE, "the idle, which is also the average", "dot"), (fs.ORANGE, "the 8 messages; ring: the signal now", "dot"),
                          (fs.INK2, "decision lines", (0, (3, 2)))], x=0.045, y=0.185, size=T_NOTE)
    c.footer("At 5.8 GHz one part in a million is 5.8 kHz: thousands of turns a second. Drawn far slower. This board locks in about 1 ms (simulated).")

    def draw(t):
        k = min(n - 1, int(t / dt))
        cs, sn = math.cos(th[k]), math.sin(th[k])
        grid = [(1 + i, q) for i in (-1, 0, 1) for q in (-1, 0, 1) if (i, q) != (0, 0)]
        pts.set_data([ox + U * (I * cs - Q * sn) for I, Q in grid], [oy + U * (I * sn + Q * cs) for I, Q in grid])
        idle.set_data([ox + U * cs], [oy + U * sn])
        arm.set_data([ox, ox + U * cs], [oy, oy + U * sn])
        m = (0, 0)
        for t0, v in msgs:
            if t >= t0:
                m = v
        I, Q = 1 + m[0], m[1]
        now.set_data([ox + U * (I * cs - Q * sn)], [oy + U * (I * sn + Q * cs)])
        kk = np.arange(0, k + 1, 10)
        err.set_data(ex0 + (ex1 - ex0) * kk * dt / 16.0, ey + 9.0 * np.sin(th[kk]))
        rate.set_text("free: the grid turns" if t < 4.0 else "pulling in" if t < 7.0 else "locked: the grid stands still")
        c.caption(t, acts)

    c.run(draw, frames)


def tenth(x):
    """x to one decimal, halves up (8.55 is 8.6, as the documents round it)"""
    return "%.1f" % (math.floor(x * 10 + 0.5 + 1e-9) / 10)


def edge(x, rise=1.3):
    """0 to 1 around x = 0, with that 10 to 90 % rise"""
    return 0.5 * (1 + np.tanh(np.asarray(x, float) * 2.197 / rise))


def windows(frames=None):
    """Deciding with comparators. Thresholds cut the I/Q plane into windows; each comparator flips 0.23 ns after the signal crosses its line; the
    pattern of the four is the message. One second of the clip is one nanosecond on the edges; the 20 ns hold is cut short."""
    c = Clip("windows", "The pattern of comparators is the message",
             "Thresholds cut the plane into windows. A comparator flips as the signal crosses its line.", 20.0, still=4.6)
    ax = c.ax
    ox, oy, U = 26.0, 46.0, 11.0
    steps = [(3.0, (1, 1)), (6.5, (-1, -1)), (9.5, (-1, 0)), (12.5, (1, 0)), (15.5, (0, -1)), (18.5, (0, 1))]     # edge centres and what each adds
    acts = [(0.0, "Idle: the signal rests in the middle window. Two of the four comparators are high."),
            (2.0, "A step arrives. Each comparator flips 0.2 ns after the signal crosses its line. No clock."),
            (4.3, "The new pattern is the message. A look-up table turns it into the answer's wires."),
            (6.0, "The signal steps back, and the pattern with it."),
            (8.6, "Another message: only I moves, so one comparator flips."),
            (12.0, "Back."),
            (14.6, "And another: only Q moves."),
            (18.0, "Back to the idle.")]
    names = {(1, 0): "idle", (2, 1): "message: I up, Q up", (0, 0): "message: I down", (1, -1): "message: Q down"}

    def sig(t, lag=0.0):
        I = 1 + sum(m[0] * edge(t - lag - tc) for tc, m in steps)
        Q = sum(m[1] * edge(t - lag - tc - 0.08) for tc, m in steps)
        return float(I), float(Q)

    plane(ax, ox, oy, U, imax=2.75, qmax=1.85, imin=-0.55)
    for v in (0.5, 1.5):
        ax.plot([ox + v * U] * 2, [oy - 1.7 * U, oy + 1.7 * U], color=fs.INK2, lw=1.5, ls=(0, (6, 4)), zorder=3)
    for v in (-0.5, 0.5):
        ax.plot([ox - 0.5 * U, ox + 2.6 * U], [oy + v * U] * 2, color=fs.INK2, lw=1.5, ls=(0, (6, 4)), zorder=3)
    cell = Rectangle((0, 0), U, U, fc=fs.BLUE_WASH, ec="none", zorder=0.5)
    ax.add_patch(cell)
    trail, = ax.plot([], [], color=fs.AQUA, lw=2.5, zorder=5, alpha=0.6)
    dot = ax.plot([], [], "o", ms=17, color=fs.AQUA, zorder=8)[0]
    label(ax, ox + U, 73.0, "the signal on the I/Q plane", weight="bold", va="baseline")
    # the comparators
    cx = 84.0
    label(ax, cx + 9.0, 73.0, "four comparators", weight="bold", va="baseline")
    rows = [("I above 1.5", "I", 1.5, 62.5), ("I above 0.5", "I", 0.5, 54.5), ("Q above +0.5", "Q", 0.5, 43.5), ("Q above −0.5", "Q", -0.5, 35.5)]
    lamps = []
    for text, axis, thr, y in rows:
        label(ax, cx - 2.0, y, text, ha="left")
        r = FancyBboxPatch((cx + 21.0, y - 2.6), 5.2, 5.2, boxstyle="round,pad=0,rounding_size=0.9", fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.2, zorder=3)
        ax.add_patch(r)
        lamps.append((r, label(ax, cx + 23.6, y, "0", size=T_LAB, weight="bold"), axis, thr))
    # the table and what it says
    tb = FancyBboxPatch((122.0, 41.0), 30.0, 16.0, boxstyle="round,pad=0,rounding_size=1.6", fc=fs.SURFACE, ec=fs.PANEL_EDGE, lw=1.6, zorder=3)
    ax.add_patch(tb)
    label(ax, 137.0, 52.0, "look-up table", weight="bold")
    label(ax, 137.0, 46.3, "in the FPGA", size=T_NOTE, color=fs.INK2)
    label(ax, 137.0, 73.0, "the pattern, read at once", weight="bold", va="baseline")
    ax.annotate("", (121.0, 49.0), (112.5, 49.0), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    ax.annotate("", (137.0, 34.5), (137.0, 40.0), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    pat = label(ax, 137.0, 62.5, "", size=T_CAP, weight="bold")
    said = label(ax, 137.0, 30.5, "", size=T_LAB)
    c.footer("Nine TLV3801 comparators (225 ps), 10 mm from the FPGA's connector; four lines an axis are fitted. Slowed a billion times.")

    def draw(t):
        I, Q = sig(t)
        dot.set_data([ox + U * I], [oy + U * Q])
        tt = np.linspace(max(0.0, t - 1.2), t, 40)
        tr = np.array([sig(u) for u in tt])
        trail.set_data(ox + U * tr[:, 0], oy + U * tr[:, 1])
        Il, Ql = sig(t, lag=0.23)                                         # what the comparators have answered to
        bits = []
        for r, tx, axis, thr in lamps:
            on = (Il if axis == "I" else Ql) > thr
            bits.append(on)
            r.set_facecolor((fs.BLUE if axis == "I" else fs.ORANGE) if on else fs.PANEL)
            tx.set_text("1" if on else "0")
            tx.set_color("#ffffff" if on else fs.INK2)
        ci, cq = int(bits[0]) + int(bits[1]), int(bits[2]) + int(bits[3]) - 1
        cell.set_xy((ox + (ci - 0.5) * U, oy + (cq - 0.5) * U))
        pat.set_text(" ".join("1" if b else "0" for b in bits))
        said.set_text(names.get((ci, cq), "passing through"))
        said.set_fontweight("bold" if (ci, cq) != (1, 0) and (ci, cq) in names else "normal")
        c.caption(t, acts)

    c.run(draw, frames)


def clockless(frames=None):
    """Why no clock. The same step at a comparator (1.13 ns for the edge to reach its line and 0.23 ns: 1.4 ns) and at a sampling converter (this card's AD9251 at
    80 MS/s: the next clock, then 9 clocks of pipeline, its data sheet: 112.5 ns). Light's distance meanwhile is the doubt in position."""
    c = Clip("clockless", "A sampler waits for its clock; a comparator does not",
             "The same step arrives at both. One answers as the signal crosses a line; the other waits for its clock.", 20.5, still=19.5)
    ax = c.ax
    x0, k = 30.0, 0.93                                                    # the slide's x of 0 ns; units a nanosecond

    def X(ns):
        return x0 + k * ns

    arrive, tick = 5.0, 12.5
    acts = [(0.0, "The same step arrives at a comparator and at a sampling converter."),
            (3.6, "The comparator has answered: 1.4 ns after the step."),
            (5.6, "The converter just missed a tick of its clock. It waits 7.5 ns for the next one."),
            (9.0, "Then it hands the sample down nine stages, one at each tick."),
            (17.8, "Its answer comes 120 ns after the step. Light has gone 36 m: the doubt a clock adds.")]
    ya, yb, yl = 62.0, 42.5, 23.0
    label(ax, LEFT, ya, "comparator", ha="left", weight="bold")
    label(ax, LEFT, yb + 1.6, "sampling", ha="left", weight="bold")
    label(ax, LEFT, yb - 2.4, "converter", ha="left", weight="bold")
    label(ax, LEFT, yl + 1.6, "light,", ha="left", weight="bold")
    label(ax, LEFT, yl - 2.4, "meanwhile", ha="left", weight="bold")
    for y in (ya, yb):
        ax.plot([X(0), X(130)], [y, y], color=fs.GRID, lw=1.5, zorder=1)
    ax.plot([X(arrive)] * 2, [yl - 2.2, ya + 7.0], color=fs.INK2, lw=1.3, ls=(0, (4, 3)), zorder=2)
    label(ax, X(arrive) + 1.0, ya + 8.2, "the step arrives", size=T_NOTE, color=fs.INK2, ha="left")
    # the comparator's lane
    ca, = ax.plot([], [], color=fs.BLUE, lw=9, solid_capstyle="butt", zorder=4)
    cdot = ax.plot([], [], "o", ms=15, color=fs.BLUE, zorder=6)[0]
    clab = label(ax, X(arrive + 1.4) + 2.5, ya + 3.4, "", ha="left", bbox=dict(fc=fs.SURFACE, ec="none", pad=1.5))
    # the converter's lane: its clock's ticks, nine stages
    for n in range(0, 11):
        ax.plot([X(n * tick)] * 2, [yb - 6.0, yb - 3.6], color=fs.AXIS, lw=1.5, zorder=2)
    label(ax, X(tick) + 0.5, yb - 8.8, "its clock: a tick every 12.5 ns", size=T_NOTE, color=fs.INK2, ha="left", bbox=dict(fc=fs.SURFACE, ec="none", pad=1.5))
    wait, = ax.plot([], [], color=fs.ORANGE_WASH, lw=9, solid_capstyle="butt", zorder=3)
    stages = []
    for n in range(9):
        r = FancyBboxPatch((X(tick * (n + 1)) + 0.5, yb - 2.7), k * tick - 1.0, 5.4, boxstyle="round,pad=0,rounding_size=0.8", fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.2, zorder=3)
        ax.add_patch(r)
        stages.append((r, label(ax, X(tick * (n + 1.5)), yb, str(n + 1), size=T_NOTE, color=fs.INK2)))
    sdot = ax.plot([], [], "o", ms=15, color=fs.ORANGE, zorder=6)[0]
    slab = label(ax, X(125.0) - 1.6, yb + 6.0, "", ha="right")
    # light
    ax.plot([X(arrive), X(130)], [yl, yl], color=fs.GRID, lw=1.5, zorder=1)
    for d in range(0, 40, 6):
        ax.plot([X(arrive + d / 0.3)] * 2, [yl - 1.6, yl], color=fs.AXIS, lw=1.5, zorder=2)
        label(ax, X(arrive + d / 0.3), yl - 4.2, "%d m" % d, size=T_NOTE, color=fs.INK2)
    lray, = ax.plot([], [], color=fs.AQUA, lw=5, solid_capstyle="butt", zorder=4)
    ldot = ax.plot([], [], "o", ms=13, color=fs.AQUA, zorder=6)[0]
    head, = ax.plot([], [], color=fs.INK, lw=1.5, zorder=7)
    clock = label(ax, 0, ya + 13.0, "", size=T_LAB, weight="bold")
    c.footer("The converter is this card's own AD9251 at 80 MS/s: 9 clocks of delay (its data sheet). It serves the slow loops, beside the path.")

    def draw(t):
        ns = float(np.interp(t, [0.0, 2.0, 3.4, 5.6, 8.0, 9.0, 17.6], [0.0, arrive, arrive + 1.4, 8.0, tick, tick, arrive + 120.0]))
        head.set_data([X(ns)] * 2, [yl - 1.6, ya + 10.0])
        clock.set_position((min(X(ns), 146.0), ya + 12.6))
        clock.set_text("%d ns" % max(0.0, ns - arrive))
        a = min(ns, arrive + 1.4)
        ca.set_data([X(arrive), X(a)] if ns > arrive else [], [ya, ya] if ns > arrive else [])
        done = ns >= arrive + 1.4
        cdot.set_data([X(arrive + 1.4)] if done else [], [ya] if done else [])
        clab.set_text("answered after 1.4 ns" if done else "")
        wait.set_data([X(arrive), X(min(ns, tick))] if ns > arrive else [], [yb, yb] if ns > arrive else [])
        for n, (r, tx) in enumerate(stages):
            st = ns >= tick * (n + 1)
            now = st and ns < tick * (n + 2)
            r.set_facecolor(fs.ORANGE if now else fs.ORANGE_WASH if st else fs.PANEL)
            tx.set_color("#ffffff" if now else fs.INK2)
        out = ns >= 125.0
        sdot.set_data([X(125.0)] if out else [], [yb] if out else [])
        slab.set_text("answered after 120 ns" if out else "")
        b = max(arrive, ns)
        lray.set_data([X(arrive), X(b)], [yl, yl])
        ldot.set_data([X(b)], [yl])
        c.caption(t, acts)

    c.run(draw, frames)


def turnaround(frames=None):
    """The card's turnaround leg by leg, typical values of sim/concept/latency.json, in the path's order, with the distance light
    covers meanwhile. One nanosecond is a second of the clip."""
    import json
    J = json.load(open(os.path.join(ROOT, "sim", "concept", "latency.json")))
    L = {r[0]: r[2] for r in J["legs"]}
    con = L["connector and the carrier's traces, in and out"] / 2
    legs = [("radio\nin", L["receive RF, jack to demodulator"], 0, 0), ("copper", L["copper, demodulator to connector"], 0, 0),
            ("rise to\nits line", L["edge to its threshold"], 0, 0), ("comparator", L["comparator"], 0, 2), ("FPGA\nboard's wire", con, 0, 0),
            ("FPGA: one\nlook-up table", L["FPGA, pin to pin"], 1, 0),
            ("FPGA\nboard's wire", con, 2, 0), ("copper", L["copper, connector to modulator"], 2, 0), ("modulator", L["drive network and modulator's baseband"], 2, 2),
            ("radio\nout", L["transmit RF, modulator to jack"], 2, 0)]
    total = sum(r[1] for r in legs)
    assert round(total) == 12                                              # the title's
    c = Clip("turnaround", "Twelve nanoseconds, leg by leg",
             "From the receive jack to the transmit jack. Every leg is a delay; none of them waits for a clock.", 16.0, evidence="estimated", still=14.5)
    ax = c.ax
    x0, x1, yb, hb = 12.0, 148.0, 46.0, 9.0
    k = (x1 - x0) / total
    rate = 1.0                                                             # seconds a nanosecond
    cols, wash = [fs.BLUE, fs.ORANGE, fs.AQUA], [fs.BLUE_WASH, fs.ORANGE_WASH, fs.AQUA_WASH]
    acts = [(0.0, "A step reaches the receive jack. Amplifiers, mixer and copper each take their time."),
            (4.7, "The largest leg is the FPGA: in at its pins, through one look-up table, out at its pins."),
            (8.2, "Out again: copper on both boards, the modulator, the transmit amplifiers."),
            (total * rate, "%s ns in all. Light has gone %.1f m: the doubt this card adds to a position." % (tenth(total), 0.2998 * total))]
    segs, x = [], x0
    for name, d, g, row in legs:
        w = k * d
        back = Rectangle((x + 0.25, yb), w - 0.5, hb, fc=wash[g], ec="none", zorder=2)
        front = Rectangle((x + 0.25, yb), 0.0, hb, fc=cols[g], ec="none", zorder=3)
        ax.add_patch(back), ax.add_patch(front)
        yl = yb + hb + (3.2, 8.6, 14.0)[row]
        ax.plot([x + w / 2] * 2, [yb + hb + 0.6, yl - 0.8], color=fs.AXIS, lw=1.2, zorder=1)
        label(ax, x + w / 2, yl, name + (" %.2f" % d if row else ""), size=T_NOTE, va="bottom")
        label(ax, x + w / 2, yb - 2.8, "" if row else "%.2f" % d, size=T_NOTE, color=fs.INK2, bbox=dict(fc=fs.SURFACE, ec="none", pad=1.0) if not row else None)
        segs.append((front, x + 0.25, w - 0.5, x, x + w))
        x += w
    label(ax, x0 - 1.0, yb + hb / 2, "RX", size=T_NOTE, color=fs.INK2, ha="right", weight="bold")
    label(ax, x1 + 1.0, yb + hb / 2, "TX", size=T_NOTE, color=fs.INK2, ha="left", weight="bold")
    label(ax, x0, yb - 6.6, "nanoseconds in each leg", size=T_NOTE, color=fs.INK2, ha="left", bbox=dict(fc=fs.SURFACE, ec="none", pad=1.0))
    head, = ax.plot([], [], color=fs.INK, lw=1.8, zorder=7)
    # light, meanwhile
    yl0 = 25.0
    count = label(ax, 0, yl0 + 4.6, "", size=T_CAP, weight="bold", ha="right", bbox=dict(fc=fs.SURFACE, ec="none", pad=2.0))
    ax.plot([x0, x1], [yl0, yl0], color=fs.GRID, lw=1.5, zorder=1)
    for mtr in (0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5):
        xx = x0 + k * mtr / 0.2998
        ax.plot([xx, xx], [yl0 - 1.6, yl0], color=fs.AXIS, lw=1.5, zorder=2)
        label(ax, xx, yl0 - 4.2, "%g m" % mtr, size=T_NOTE, color=fs.INK2)
    label(ax, x0, yl0 + 9.4, "light, meanwhile", size=T_NOTE, color=fs.INK2, ha="left", bbox=dict(fc=fs.SURFACE, ec="none", pad=1.5))
    ray, = ax.plot([], [], color=fs.INK, lw=4, solid_capstyle="butt", zorder=4)
    ph = ax.plot([], [], "o", ms=13, color=fs.INK, zorder=6)[0]
    fs.legend_row(c.fig, [(fs.BLUE, "receive: jack to the FPGA", "box"), (fs.ORANGE, "the FPGA", "box"), (fs.AQUA, "transmit: FPGA to the jack", "box")],
                  x=0.045, y=0.18, size=T_NOTE)
    c.footer("Typical; %.1f to %.1f in all conditions. Measured: the FPGA board's wires. The rest: data sheets, routed copper, timing tools." % (J["total_ns"][0], J["total_ns"][2]))

    def draw(t):
        ns = min(total, t / rate)
        xh = x0 + k * ns
        for front, xa, w, a, b in segs:
            front.set_width(max(0.0, min(w, xh - xa)))
        head.set_data([xh, xh], [yl0, yb + hb + 1.0])
        count.set_position((max(xh - 1.5, x0 + 44.0), yl0 + 4.6))
        count.set_text("%s ns: %.2f m" % (tenth(ns), 0.2998 * ns))
        ray.set_data([x0, xh], [yl0, yl0])
        ph.set_data([xh], [yl0])
        c.caption(t, acts)

    c.run(draw, frames)


def race(frames=None):
    """Position verification on a line, three times over: a prover that answers at once; one whose electronics take tau (25 ns: rev A's measured
    turnaround); an impostor c tau / 2 nearer one verifier, with no delay at all, whose answers are no later. Verifiers 30 m either side."""
    c = Clip("race", "Proving where you are: a race against light",
             "Two verifiers time the answers to challenges that meet at one place.", 23.0, still=14.6)
    ax = c.ax
    xv1, xp, xv2, ys = 22.0, 80.0, 138.0, 22.5                            # the line of space, below the diagram
    m = (xp - xv1) / 30.0                                                 # units a metre
    y0, kt = 27.5, -0.172                                                 # the diagram: t = 0 at y0, units a nanosecond; y is y0 - kt t, so time runs up
    cu = 0.2998 * m                                                       # units of x a nanosecond
    tau = 25.0
    acts3 = [(0.3, 0.0, 0.0), (7.7, 0.0, tau), (15.3, cu * tau / 2, 0.0)]   # start of each run, where the answerer stands (from the place), its delay
    speed = 40.0                                                          # nanoseconds a second
    acts = [(0.0, "Each verifier sends a challenge. An honest prover answers the moment both have arrived."),
            (7.7, "A real prover's electronics take time: here 25 ns. Both answers come 25 ns late."),
            (13.6, "The verifiers must allow those 25 ns, and light crosses 7.5 m in them."),
            (15.3, "So an impostor 3.75 m off, with no delay, answers no later. The stretch is the doubt."),
            (21.3, "30 cm of doubt for every nanosecond of electronics: this card's 12 ns leave 3.6 m.")]
    ax.plot([xv1 - 8, xv2 + 8], [ys, ys], color=fs.AXIS, lw=1.5, zorder=1)
    for x, name in ((xv1, "verifier 1"), (xv2, "verifier 2")):
        ax.plot([x], [ys], "s", ms=15, color=fs.INK, zorder=6)
        label(ax, x, ys - 5.6, name, weight="bold")
    ax.plot([xp], [ys], "D", ms=13, color=fs.INK, zorder=6)
    label(ax, xp, ys - 5.6, "the place to prove", weight="bold")
    ax.annotate("", (xp - 14.0, ys - 5.6), (xv1 + 8.0, ys - 5.6), arrowprops=dict(arrowstyle="<->", color=fs.INK2, lw=1.2, mutation_scale=12))
    ax.text((xv1 + xp) / 2 - 3.0, ys - 5.6, "30 m: 100 ns", size=T_NOTE, color=fs.INK2, ha="center", va="center", zorder=9,
            bbox=dict(fc=fs.SURFACE, ec="none", pad=3))
    # the diagram's frame
    ax.annotate("", (10.0, y0 - kt * 250), (10.0, y0 - 1.0), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    label(ax, 8.0, y0 - kt * 125, "time", size=T_NOTE, color=fs.INK2, rotation=90)
    for tn in (0, 100, 200):
        ax.plot([10.0, 11.4], [y0 - kt * tn] * 2, color=fs.AXIS, lw=1.5, zorder=1)
        label(ax, 12.2, y0 - kt * tn, "%d ns" % tn, size=T_NOTE, color=fs.INK2, ha="left")
    for x in (xv1, xp, xv2):
        ax.plot([x, x], [y0, y0 - kt * 245], color=fs.GRID, lw=1.5, zorder=1)
    stretch = Rectangle((xp - cu * tau / 2, ys - 1.6), cu * tau, 3.2, fc=fs.YELLOW_WASH, ec=fs.WARN, lw=1.5, zorder=3, visible=False)
    ax.add_patch(stretch)
    band = Rectangle((xp - cu * tau / 2, y0 - kt * 245), cu * tau, kt * 245, fc=fs.YELLOW_WASH, ec="none", zorder=0.5, visible=False)
    ax.add_patch(band)
    slab = ax.text(xp, y0 + 5.0, "", size=T_NOTE, color=fs.INK, ha="center", va="center", linespacing=1.25, zorder=9,
                   bbox=dict(fc=fs.YELLOW_WASH, ec="none", pad=2))
    imp = ax.plot([], [], "D", ms=11, mfc=fs.SURFACE, mec=fs.INK, mew=2.2, zorder=7)[0]
    old = [ax.plot([], [], color="#cfd3d8", lw=2.0, zorder=2)[0] for _ in range(8)]
    lines = [ax.plot([], [], color=col, lw=3.2, zorder=4)[0] for col in (fs.BLUE, fs.ORANGE, fs.AQUA, fs.AQUA)]
    dots = [ax.plot([], [], "o", ms=13, color=col, zorder=8)[0] for col in (fs.BLUE, fs.ORANGE, fs.AQUA, fs.AQUA)]
    now, = ax.plot([], [], color=fs.INK2, lw=1.2, ls=(0, (4, 3)), zorder=5)
    read = [label(ax, xv1 + 1.5, 0, "", size=T_NOTE, ha="left"), label(ax, xv2 - 1.5, 0, "", size=T_NOTE, ha="right")]
    fs.legend_row(c.fig, [(fs.BLUE, "verifier 1's challenge", "line"), (fs.ORANGE, "verifier 2's challenge", "line"), (fs.AQUA, "the answers", "line")],
                  x=0.045, y=0.815, size=T_NOTE)
    swatch, = ax.plot([], [], color="#cfd3d8", lw=2.8)
    before = label(ax, 106.6, 73.4, "", size=T_NOTE, ha="left")
    c.footer("A line of space, the verifiers 30 m either side. 25 ns is what the predecessor of this card was measured at; this card is estimated at 12.")

    def run(dx, delay):
        """the four legs of one run: (x at start, x at end, time at start, time at end)"""
        xa = xp + dx
        t1, t2 = (xa - xv1) / cu, (xv2 - xa) / cu
        ans = max(t1, t2) + delay
        return [(xv1, xa, 0.0, t1), (xv2, xa, 0.0, t2), (xa, xv1, ans, ans + t1), (xa, xv2, ans, ans + t2)]

    def draw(t):
        k = max(i for i, a in enumerate(acts3) if t >= a[0] or i == 0)
        start, dx, delay = acts3[k]
        tn = max(0.0, (t - start) * speed)
        legs = run(dx, delay)
        for ln, dt, (xa, xb, ta, tb) in zip(lines, dots, legs):
            f = min(1.0, max(0.0, (tn - ta) / (tb - ta)))
            xn = xa + (xb - xa) * f
            ln.set_data([xa, xn] if tn > ta else [], [y0 - kt * ta, y0 - kt * (ta + (tb - ta) * f)] if tn > ta else [])
            fly = ta < tn < tb
            dt.set_data([xn] if fly else [], [ys] if fly else [])
        prev = run(*acts3[k - 1][1:]) if k else []
        before.set_text(("", "before: the instant answer", "before: the slow prover")[k])
        swatch.set_data([101.4, 105.4] if k else [], [73.4, 73.4] if k else [])
        for i, ln in enumerate(old):
            if i < len(prev):
                xa, xb, ta, tb = prev[i]
                ln.set_data([xa, xb], [y0 - kt * ta, y0 - kt * tb])
            else:
                ln.set_data([], [])
        now.set_data([xv1 - 6, xv2 + 6] if tn < 240 else [], [y0 - kt * min(tn, 240)] * 2 if tn < 240 else [])
        for r, leg in zip(read, legs[2:]):
            r.set_text("answer in at %d ns" % round(leg[3]) if tn >= leg[3] else "")
            r.set_y(y0 - kt * leg[3] + 2.4)
        show = t >= 13.6
        stretch.set_visible(show), band.set_visible(show)
        slab.set_text("7.5 m\nof doubt" if show else "")
        imp.set_data([xp + acts3[2][1]] if t >= 15.3 else [], [ys] if t >= 15.3 else [])
        c.caption(t, acts)

    c.run(draw, frames)


def twoway(frames=None):
    """Two-way time transfer. B's clock is 12 ns ahead of A's; the path takes 100 ns. Each sends a mark when its own clock reads 0 and reads its
    clock when the other's mark arrives: 112 and 88. Half the difference is the offset, half the sum the path."""
    c = Clip("twoway", "Two clocks compared through an unknown delay",
             "Each station sends a mark on its own tick and times the other's. The path drops out.", 17.0, still=13.5)
    ax = c.ax
    xa, xb, ys = 26.0, 134.0, 52.0
    off, path = 12.0, 100.0
    speed, t0 = 16.0, -24.0                                               # nanoseconds a second; the true time at the clip's start
    acts = [(0.0, "Two stations, each with its own clock. B's runs 12 ns ahead, and nobody knows it yet."),
            (0.8, "Each sends a mark when its own clock reads zero."),
            (4.5, "The marks cross. The path delays both by the same unknown time."),
            (8.2, "Each reads its own clock as the other's mark arrives: 88 and 112."),
            (11.0, "Half the difference is the clocks' offset; half the sum is the path.")]
    for x, name in ((xa, "station A"), (xb, "station B")):
        ax.add_patch(FancyBboxPatch((x - 13.0, ys - 7.0), 26.0, 14.0, boxstyle="round,pad=0,rounding_size=1.6", fc=fs.SURFACE, ec=fs.PANEL_EDGE, lw=1.6, zorder=3))
        label(ax, x, ys + 11.0, name, weight="bold")
        label(ax, x, ys + 3.4, "its clock reads", size=T_NOTE, color=fs.INK2)
    ca, cb = label(ax, xa, ys - 2.2, "", size=T_CAP, weight="bold"), label(ax, xb, ys - 2.2, "", size=T_CAP, weight="bold")
    ax.plot([xa + 14.5, xb - 14.5], [ys + 2.5, ys + 2.5], color=fs.GRID, lw=1.5, zorder=1)
    ax.plot([xa + 14.5, xb - 14.5], [ys - 2.5, ys - 2.5], color=fs.GRID, lw=1.5, zorder=1)
    label(ax, 80.0, ys + 11.0, "the path: an unknown delay", size=T_NOTE, color=fs.INK2)
    da = ax.plot([], [], "o", ms=15, color=fs.BLUE, zorder=8)[0]
    db = ax.plot([], [], "o", ms=15, color=fs.ORANGE, zorder=8)[0]
    ta_, = ax.plot([], [], color=fs.BLUE, lw=3.0, zorder=4)
    tb_, = ax.plot([], [], color=fs.ORANGE, lw=3.0, zorder=4)
    ra, rb = label(ax, xa, ys - 12.0, "", size=T_LAB), label(ax, xb, ys - 12.0, "", size=T_LAB)
    m1, m2 = label(ax, 80.0, 30.5, "", size=T_CAP), label(ax, 80.0, 23.0, "", size=T_CAP)
    fs.legend_row(c.fig, [(fs.BLUE, "A's mark", "dot"), (fs.ORANGE, "B's mark", "dot")], x=0.045, y=0.80, size=T_NOTE)
    c.footer("An edge is stamped to 5 ps (measured on a bare ZCU102). One exchange: about 10 ps. A millisecond of them: under 2 ps (computed).")

    def draw(t):
        tt = t0 + speed * t                                               # true time, ns
        ca.set_text(("%d ns" % math.floor(tt)).replace("-", "−"))
        cb.set_text(("%d ns" % math.floor(tt + off)).replace("-", "−"))
        x_a, x_b = xa + 14.5, xb - 14.5
        fa = (tt - 0.0) / path                                            # A's mark left at true time 0
        fb = (tt + off) / path                                            # B's at true time -12, when its own clock read 0
        da.set_data([x_a + (x_b - x_a) * fa] if 0 <= fa <= 1 else [], [ys + 2.5] if 0 <= fa <= 1 else [])
        db.set_data([x_b - (x_b - x_a) * fb] if 0 <= fb <= 1 else [], [ys - 2.5] if 0 <= fb <= 1 else [])
        ta_.set_data([x_a, x_a + (x_b - x_a) * min(1, fa)] if fa > 0 else [], [ys + 2.5] * 2 if fa > 0 else [])
        tb_.set_data([x_b, x_b - (x_b - x_a) * min(1, fb)] if fb > 0 else [], [ys - 2.5] * 2 if fb > 0 else [])
        ra.set_text("B's mark arrived at 88 ns" if fb >= 1 else "sent its mark at 0 ns" if fa >= 0 else "")
        rb.set_text("A's mark arrived at 112 ns" if fa >= 1 else "sent its mark at 0 ns" if fb >= 0 else "")
        m1.set_text("(112 − 88) / 2 = 12 ns: B's clock is ahead by this" if t >= 11.0 else "")
        m2.set_text("(112 + 88) / 2 = 100 ns: the path" if t >= 12.6 else "")
        c.caption(t, acts)

    c.run(draw, frames)


def through(frames=None):
    """One message through the card, as its signals against time: the wave at the receive jack, I at the comparators, a comparator's output, a
    transmit wire at the FPGA's pin, the wave at the transmit jack. The times are the typical legs of sim/concept/latency.json; the carrier is
    drawn to scale, 5.8 turns a nanosecond. One nanosecond is 1.15 s of the clip."""
    import json
    J = json.load(open(os.path.join(ROOT, "sim", "concept", "latency.json")))
    L = {r[0]: r[2] for r in J["legs"]}
    con = L["connector and the carrier's traces, in and out"] / 2
    t_cross = L["receive RF, jack to demodulator"] + J["copper_ns"]["rx"] + L["edge to its threshold"]
    t_cmp = t_cross + L["comparator"]
    t_in = t_cmp + J["copper_ns"]["cmp"] + con
    t_out = t_in + L["FPGA, pin to pin"]
    t_tx = t_out + con + L["copper, connector to modulator"] + L["drive network and modulator's baseband"] + L["transmit RF, modulator to jack"]
    assert abs(t_tx - sum(L.values())) < 0.02, (t_tx, sum(L.values()))
    c = Clip("through", "One message through the card: wave, bits, wave",
             "What a probe would show at five places on the board, from the receive jack to the transmit jack.", 20.5, evidence="estimated", still=19.0)
    ax = c.ax
    xa, xb, ta, tb = 46.0, 153.0, -1.0, 13.0
    k = (xb - xa) / (tb - ta)
    X = lambda t: xa + (np.asarray(t, float) - ta) * k                   # noqa: E731
    r1, r2, r3, r4, r5, yax = 66.5, 55.5, 45.5, 36.0, 25.0, 18.6
    rate, t0 = 1.15, 0.8
    acts = [(0.0, "A challenge arrives: a step in the wave at the receive jack."),
            (2.9, "Amplified and mixed down, it is a level, I, rising towards its threshold."),
            (5.2, "It crosses, and the comparator flips: the wave has become a bit."),
            (7.4, "1.7 ns of wire later it is at the FPGA. Its table takes 3.2 ns, the longest leg."),
            (11.1, "The transmit wires set the modulator, and the wave is amplified on its way out."),
            (t0 + (t_tx - ta) * rate, "The answer leaves %s ns after the challenge came in. Nothing waited for a clock." % tenth(t_tx))]
    for y, text in ((r1, "the wave at the\nreceive jack"), (r2, "I, at the\ncomparators"), (r3, "a comparator's\noutput"),
                    (r4, "a transmit wire,\nat the FPGA's pin"), (r5, "the wave at the\ntransmit jack")):
        label(ax, LEFT, y, text, ha="left")
        ax.plot([xa, xb], [y, y], color=fs.GRID, lw=1.2, zorder=1)
    ax.plot([xa, xb], [yax, yax], color=fs.AXIS, lw=1.5, zorder=1)
    for tn in range(0, 13, 2):
        ax.plot([X(tn)] * 2, [yax, yax - 1.1], color=fs.AXIS, lw=1.5, zorder=1)
        label(ax, X(tn), yax - 3.0, "%d ns" % tn, size=T_NOTE, color=fs.INK2)
    ax.plot([xa, xb], [r2, r2], color=fs.INK2, lw=1.3, ls=(0, (5, 4)), zorder=2)
    label(ax, xa + 0.6, r2 + 1.7, "its threshold", size=T_NOTE, color=fs.INK2, ha="left")
    span = Rectangle((X(t_in), r4 - 2.9), X(t_out) - X(t_in), 5.8, fc=fs.ORANGE_WASH, ec="none", zorder=0.6, visible=False)
    ax.add_patch(span)
    slab = label(ax, (X(t_in) + X(t_out)) / 2, r4 + 0.9, "", size=T_NOTE)
    tt = np.linspace(ta, tb, 2600)
    f = 5.8
    amp = lambda t, tc: 1.0 + edge(t - tc, J["edge_10_90_ns"]["rx_jack"])   # noqa: E731
    rows = [(r1, fs.BLUE, 2.4, 1.9 * amp(tt, 0.0) * np.sin(2 * np.pi * f * tt)),
            (r2, fs.BLUE, 3.2, -2.6 + 5.2 * edge(tt - t_cross, J["edge_10_90_ns"]["at_comparators"])),
            (r3, fs.BLUE, 3.2, -1.8 + 3.6 * edge(tt - t_cmp, 0.12)),
            (r4, fs.ORANGE, 3.2, -1.8 + 3.6 * edge(tt - t_out, 0.12)),
            (r5, fs.AQUA, 2.4, 1.9 * amp(tt, t_tx) * np.sin(2 * np.pi * f * tt + 1.0))]
    lines = [ax.plot([], [], color=col, lw=lw, zorder=5, solid_joinstyle="round")[0] for _, col, lw, _ in rows]
    head, = ax.plot([], [], color=fs.INK, lw=1.4, zorder=7)
    marks = [(0.0, r1, 5.6, "right", "the step arrives", fs.BLUE, None),
             (t_cross, r2, -4.3, "left", "%s ns: I crosses" % tenth(t_cross), fs.BLUE, r2),
             (t_cmp, r3, -4.0, "left", "%s ns: it flips" % tenth(t_cmp), fs.BLUE, None),
             (t_out, r4, 4.4, "left", "%s ns: it flips" % tenth(t_out), fs.ORANGE, None),
             (t_tx, r5, 5.6, "right", "%s ns: the answer leaves" % tenth(t_tx), fs.AQUA, None)]
    mk = []
    for tm, y, dy, ha, text, col, ydot in marks:
        d = ax.plot([], [], "o", ms=11, color=col, mec=fs.SURFACE, mew=2, zorder=9)[0]
        mk.append((tm, d, label(ax, X(tm) + (1.3 if ha == "left" else -1.3), y + dy, "", size=T_NOTE, ha=ha), text, ydot))
    c.footer("Typical values, estimated (sim/concept/latency.json): %.1f to %.1f ns in all conditions. The carrier is drawn to scale." % (J["total_ns"][0], J["total_ns"][2]))

    def draw(t):
        tn = min(tb, max(ta, ta + (t - t0) / rate))
        m = tt <= tn
        for ln, (y, _, _, v) in zip(lines, rows):
            ln.set_data(X(tt[m]), y + v[m])
        head.set_data([X(tn)] * 2, [yax, r1 + 5.0] if tn < tb else [yax, yax])
        for tm, d, tx, text, ydot in mk:
            on = tn >= tm
            d.set_data([X(tm)] if on and ydot is not None else [], [ydot] if on and ydot is not None else [])
            tx.set_text(text if on else "")
        span.set_visible(tn >= t_in)
        span.set_width((X(min(tn, t_out)) - X(t_in)) if tn >= t_in else 0.0)
        slab.set_text("in the FPGA: %s ns" % tenth(L["FPGA, pin to pin"]) if tn >= t_out else "")
        c.caption(t, acts)

    c.run(draw, frames)


def noise(frames=None):
    """Why the link needs 32 dB. I at a comparator while the link idles, with Gaussian noise through two poles (390 and 320 MHz), at
    four signal-to-noise ratios (peak, as the range budget counts it). Half a step is 7.65 rms at 32.1 dB, the documents' figure (sim/concept/NOTES.md,
    section 1; with the arms as built, sim/baseband.py, it holds from 0.6 ns of settling delay);
    the rate of false crossings is Rice's, 4 thresholds x 353 MHz x exp(-u^2 / 2). 5 ns of signal pass in a second of the clip."""
    from scipy.signal import lfilter
    c = Clip("noise", "Why 32 dB: a peak of noise is a false message",
             "A comparator answers whenever its line is crossed. 32 dB: the signal has 1600 times the noise's power.", 19.0, evidence="computed", still=17.5)
    ax = c.ax
    u_of = lambda db: 7.65 * 10 ** ((db - 32.1) / 20)                    # noqa: E731   half a step, in rms noise
    rate_of = lambda db: 4 * 353e6 * math.exp(-u_of(db) ** 2 / 2)        # noqa: E731   false crossings a second
    assert 2.2e8 < rate_of(20) < 2.4e8 and 0.9e6 < rate_of(26) < 1.2e6 and 700 < rate_of(29) < 900 and 0.8 < rate_of(32.1) * 3600 < 1.2
    stages = [(0.0, 20.0, "230 million a second"), (5.2, 26.0, "a million a second"),
              (9.8, 29.0, "800 a second"), (14.0, 32.1, "once an hour")]
    acts = [(0.0, "The link idles, with noise on it. At 20 dB, peaks cross the lines all the time."),
            (5.2, "At 26 dB it looks clean. But a second is a billion nanoseconds: a million peaks still cross."),
            (9.8, "At 29 dB: 800 a second. The tail of the noise falls away faster and faster."),
            (14.0, "At 32 dB: once an hour. That is the least this link can work with.")]
    v, win, dt = 5.0, 40.0, 0.02                                          # ns of signal a second; ns shown; ns a sample
    n = int((c.seconds * v + win) / dt) + 10
    rng = np.random.default_rng(11)
    w = rng.standard_normal(n + 4000)
    for fc in (0.390, 0.320):
        a = 1 - math.exp(-2 * math.pi * fc * dt)
        w = lfilter([a], [1, a - 1], w)
    w = w[4000:] / w[4000:].std()
    s = np.arange(n) * dt - win                                           # the signal's own time, ns; the clip shows s up to v t
    sig = np.zeros(n)
    for (t0, db, _), nxt in zip(stages, stages[1:] + [(1e9, 0, "")]):
        m = (s >= v * t0) & (s < v * nxt[0])
        sig[m] = 0.5 / u_of(db)
    sig[s < 0] = 0.5 / u_of(stages[0][1])
    I = 1 + sig * w
    out = (I > 1.5) | (I < 0.5)
    hits = s[1:][out[1:] & ~out[:-1]]                                     # where the trace leaves the idle's window
    assert not len(hits[hits > v * stages[1][0]]), "choose another seed: a crossing shows after the first stage"
    x0, x1, yc, U = 33.0, 91.0, 47.0, 15.0
    kx = (x1 - x0) / win
    ax.add_patch(Rectangle((x0, yc - U / 2), x1 - x0, U, fc=fs.BLUE_WASH, ec="none", zorder=0.5))
    for sgn in (1, -1):
        ax.plot([x0, x1], [yc + sgn * U / 2] * 2, color=fs.INK2, lw=1.5, ls=(0, (6, 4)), zorder=3)
    label(ax, LEFT, yc + U * 0.95, "beyond this line:\na message", ha="left")
    label(ax, LEFT, yc, "the idle's\nwindow", ha="left")
    label(ax, LEFT, yc - U * 0.95, "beyond this one:\nanother", ha="left")
    label(ax, (x0 + x1) / 2, 73.0, "I at a comparator, while the link idles", weight="bold", va="baseline")
    ax.annotate("", (x1, 25.0), (x1 - 10 * kx, 25.0), arrowprops=dict(arrowstyle="<->", color=fs.INK2, lw=1.2, mutation_scale=12))
    label(ax, x1 - 5 * kx, 22.4, "10 ns", size=T_NOTE, color=fs.INK2)
    trace, = ax.plot([], [], color=fs.BLUE, lw=2.2, zorder=5, solid_joinstyle="round")
    flags, = ax.plot([], [], "o", ms=15, mfc="none", mec=fs.CRIT, mew=2.6, zorder=8)
    ax.plot([x0 + 1.2], [23.6], "o", ms=15, mfc="none", mec=fs.CRIT, mew=2.6, zorder=8)
    count = label(ax, x0 + 4.0, 23.6, "", ha="left")
    # the table
    tx0, tx1 = 98.0, 119.0
    label(ax, tx0, 73.0, "signal to noise", weight="bold", ha="left", va="baseline")
    label(ax, tx1 + 2.0, 73.0, "false messages", weight="bold", ha="left", va="baseline")
    ax.plot([tx0, 156.0], [70.6, 70.6], color=fs.AXIS, lw=1.2, zorder=1)
    cells = []
    for i, (t0, db, text) in enumerate(stages):
        y = 65.0 - 8.5 * i
        cells.append((t0, label(ax, tx0, y, "", ha="left"), label(ax, tx1 + 2.0, y, "", ha="left"), "%d dB" % round(db), text))
    c.footer("Computed for Gaussian noise. Signal to noise: the grid's peak over the noise in 200 MHz. The 5 x 5 grid needs 36 dB.")

    def draw(t):
        now = v * t
        m = (s >= now - win) & (s <= now)
        sg = float(piecewise(t, [(t0, 0.5 / u_of(db)) for t0, db, _ in stages]))     # the whole trace is drawn at the stage's noise
        sm, Im = s[m], 1 + sg * w[m]
        trace.set_data(x1 - (now - sm) * kx, yc + (Im - 1) * U)
        o = (Im > 1.5) | (Im < 0.5)
        k = np.nonzero(o[1:] & ~o[:-1])[0] + 1
        flags.set_data(x1 - (now - sm[k]) * kx, yc + (Im[k] - 1) * U)
        count.set_text("false messages so far: %d" % int((hits <= now).sum()))
        cur = max(i for i, st in enumerate(stages) if t >= st[0])
        for i, (t0, a, b, da, db_) in enumerate(cells):
            a.set_text(da if t >= t0 else "")
            b.set_text(db_ if t >= t0 else "")
            a.set_fontweight("bold" if i == cur else "normal")
            b.set_fontweight("bold" if i == cur else "normal")
        c.caption(t, acts)

    c.run(draw, frames)


def settle(frames=None):
    """Why the decision waits, and how without a clock. The path is the concept model's for the 5 x 5 grid's far corner (sim/concept/model.py, message
    (2, 2), no noise): it stands in the windows of other messages for 0.7 ns. The timer is gateware/fastpath/settle.v's chain of gates, 8 of 0.15 ns here; it
    starts when the signal leaves the idle's window and clears when it comes back. The short peak of noise at the end is made up."""
    sys.path.insert(0, os.path.join(ROOT, "sim", "concept"))
    import model as M
    I_, Q_ = M.mean_tracks(2)[(2, 2)]
    tn = M.S["t"] - M.T0
    N, G = 8, 0.15
    lev = lambda v: int(np.clip(np.floor(v + 0.5), -2, 2))                # noqa: E731
    ns = np.arange(3.0, 5.6, 0.005)
    cells = [(lev(np.interp(u, tn, I_)), lev(np.interp(u, tn, Q_))) for u in ns]
    t_out = ns[next(k for k, c_ in enumerate(cells) if c_ != (0, 0))]
    t_in = ns[next(k for k, c_ in enumerate(cells) if c_ == (2, 2))]
    assert 0.65 < t_in - t_out < 0.75 and t_out + N * G > t_in + 0.2
    c = Clip("settle", "The pattern on the way is not the message",
             "On the way to a far point the signal crosses other messages' windows. So the answer has to wait.", 26.0, evidence="simulated", still=18.9)
    ax = c.ax
    acts = [(0.0, "A message to the far corner of the 25 points, slowed down 3 billion times."),
            (2.6, "Half way there, the comparators show another message, and the logic believes them."),
            (5.9, "Its answer is right in the end, but wrong for 0.7 ns: long enough to be sent."),
            (10.6, "So let a timer start when the signal leaves the idle's window, and hold the answer back."),
            (15.6, "When the timer ends, the signal is in the right window to stay. Out goes the answer."),
            (19.6, "A peak of noise leaves the window too. But it is back at once, and the timer clears."),
            (23.2, "The timer is a chain of gates, 0.15 ns each: no clock. The price is 1 to 1.7 ns.")]
    ox, oy, U = 24.5, 45.0, 9.4                                           # the plane's I = 0, Q = 0; the idle stands at I = 1
    label(ax, ox + U, 73.0, "the signal on the I/Q plane", weight="bold", va="baseline")
    ax.annotate("", (ox + 3.75 * U, oy), (ox - 1.6 * U, oy), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    ax.annotate("", (ox, oy + 2.75 * U), (ox, oy - 2.6 * U), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    label(ax, ox + 3.75 * U, oy - 2.6, "I", color=fs.INK2), label(ax, ox - 2.2, oy + 2.72 * U, "Q", color=fs.INK2)
    for i in range(-1, 4):
        for q in range(-2, 3):
            ax.plot([ox + i * U], [oy + q * U], "o", ms=9, color=fs.GRID, mew=0, zorder=2)
    for v in (-0.5, 0.5, 1.5, 2.5):
        ax.plot([ox + v * U] * 2, [oy - 2.5 * U, oy + 2.5 * U], color=fs.AXIS, lw=1.4, ls=(0, (6, 4)), zorder=1)
    for v in (-1.5, -0.5, 0.5, 1.5):
        ax.plot([ox - 1.5 * U, ox + 3.5 * U], [oy + v * U] * 2, color=fs.AXIS, lw=1.4, ls=(0, (6, 4)), zorder=1)
    cell = Rectangle((0, 0), U, U, fc=fs.PANEL, ec="none", zorder=0.5)
    ax.add_patch(cell)
    trail, = ax.plot([], [], color=fs.BLUE, lw=3.0, zorder=5, alpha=0.7)
    dot = ax.plot([], [], "o", ms=17, color=fs.BLUE, zorder=8)[0]
    # the three rows, on one axis of nanoseconds
    x0, x1 = 88.0, 153.0
    X = lambda u: x0 + (x1 - x0) * (u - 3.0) / 2.6                        # noqa: E731
    h = 6.0
    rows = [(57.5, "what the logic would answer"), (40.0, "the timer: a chain of gates"), (22.5, "what is let out")]
    for y, w in rows:
        label(ax, x0, y + h + 2.8, w, ha="left", weight="bold")
    fills = {"idle": fs.PANEL, "wrong": fs.ORANGE, "right": fs.AQUA}
    bars = {}
    for r in (0, 2):
        for k in ("idle", "wrong", "right"):
            b = Rectangle((x0, rows[r][0]), 0, h, fc=fills[k], ec=fs.PANEL_EDGE if k == "idle" else "none", lw=1.2, zorder=3)
            ax.add_patch(b)
            tx = label(ax, 0, rows[r][0] + h / 2 - (0.0 if k == "idle" else 0.35), {"idle": "idle", "wrong": "wrong", "right": "the message"}[k], size=T_NOTE, weight="normal" if k == "idle" else "bold",
                       color=fs.INK2 if k == "idle" else "#ffffff", z=6)
            bars[(r, k)] = (b, tx)
    gw = N * G / 2.6 * (x1 - x0) / N
    gates = []
    for k in range(N):
        g = FancyBboxPatch((X(t_out) + gw * k + 0.45, rows[1][0]), gw - 0.9, h, boxstyle="round,pad=0,rounding_size=0.8", fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.4, zorder=3)
        ax.add_patch(g), gates.append(g)
    now = [ax.plot([], [], color=fs.INK, lw=2.5, zorder=7)[0] for _ in rows]
    n_txt = label(ax, 0, 18.6, "", size=T_NOTE, color=fs.INK2)
    c.footer("5 \u00d7 5 grid, this board's own chains, simulated without noise; the noise peak is made up. The timer: gateware/fastpath/settle.v.")
    runs = [(0.6, 9.8, "plain"), (10.8, 19.0, "wait"), (19.8, 25.4, "peak")]
    p0, p1 = 3.95, 4.27                                                   # the peak leaves the window and comes back

    def at(t):
        """the run, and its nanosecond"""
        k = 0 if t < 10.4 else 1 if t < 19.4 else 2
        a, b, kind = runs[k]
        u = min(1.0, max(0.0, (t - a) / {"plain": 8.4, "wait": 7.0, "peak": 4.2}[kind]))
        return kind, 3.0 + 2.55 * u

    def pos(kind, u):
        if kind == "peak":
            z = 0.86 * math.exp(-((u - (p0 + p1) / 2) / 0.153) ** 2)
            return 1 + 0.35 * z, 0.93 * z
        return 1 + float(np.interp(u, tn, I_)), float(np.interp(u, tn, Q_))

    def draw(t):
        kind, u = at(t)
        i, q = pos(kind, u)
        dot.set_data([ox + U * i], [oy + U * q])
        tr = np.array([pos(kind, v) for v in np.linspace(3.0, u, 80)])
        trail.set_data(ox + U * tr[:, 0], oy + U * tr[:, 1])
        ci, cq = lev(i - 1) + 1, lev(q)
        cell.set_xy((ox + (ci - 0.5) * U, oy + (cq - 0.5) * U))
        what = "idle" if (ci, cq) == (1, 0) else "right" if (ci, cq) == (3, 2) else "wrong"
        cell.set_facecolor({"idle": "#e3e6ea", "wrong": fs.ORANGE_WASH, "right": fs.AQUA_WASH}[what])
        # the first row: idle, wrong, right (or idle, wrong, idle again in the peak)
        a, b = (t_out, t_in) if kind != "peak" else (4.0, 4.22)
        spans = {(0, "idle"): (3.0, min(u, a)), (0, "wrong"): (a, min(u, b)), (0, "right"): (b, u if kind != "peak" else b),
                 (2, "idle"): (3.0, min(u, t_out + N * G) if kind == "wait" else u if kind == "peak" else 3.0), (2, "wrong"): (3.0, 3.0),
                 (2, "right"): (t_out + N * G, u if kind == "wait" else 0.0)}
        for key, (v0, v1) in spans.items():
            r, tx = bars[key]
            on = v1 > v0 + 1e-6 and not (key[0] == 2 and kind == "plain")
            r.set_visible(on), tx.set_visible(on and X(v1) - X(v0) > {"idle": 6.0, "wrong": 10.0, "right": 18.0}[key[1]])
            r.set_x(X(v0)), r.set_width(max(0.0, X(v1) - X(v0))), tx.set_x((X(v0) + X(v1)) / 2)
        if kind == "peak" and u > b:                                      # the rest of the first row: the idle again
            r, tx = bars[(0, "right")]
            r.set_visible(True), r.set_facecolor(fills["idle"]), r.set_edgecolor(fs.PANEL_EDGE), r.set_x(X(b)), r.set_width(X(u) - X(b)), tx.set_visible(False)
        else:
            bars[(0, "right")][0].set_facecolor(fills["right"]), bars[(0, "right")][0].set_edgecolor("none")
        seen = 1.0 if kind != "plain" else 0.0
        start = t_out if kind == "wait" else a
        for k, g in enumerate(gates):
            lit = kind != "plain" and u >= start + G * (k + 1) and not (kind == "peak" and u > b)
            g.set_x(X(start) + gw * k + 0.45) if kind != "plain" else None
            g.set_facecolor(fs.BLUE if lit else fs.PANEL), g.set_alpha(seen)
        later[0].set_alpha(seen), later[1].set_alpha(seen)
        for (y, _), ln in zip(rows, now):
            ln.set_data([X(u)] * 2, [y - 1.0, y + h + 1.0]), ln.set_visible(kind != "plain" or y == rows[0][0])
        n_txt.set_position((min(X(u), 139.0), 53.8 if kind == "plain" else 18.9)), n_txt.set_text("%.1f ns after leaving the idle" % (u - t_out) if u > t_out and kind != "peak" else "")
        c.caption(t, acts)

    later = [o for o in ax.texts if o.get_text() in (rows[1][1], rows[2][1])]
    c.run(draw, frames)


def pll(frames=None):
    """A synthesizer: the fast oscillator's turns are counted, every 232nd is set against a tick of the 25 MHz crystal, and the difference steers
    the oscillator. Drawn as a scope locked to the crystal would show it: the crystal's ticks stand still, the counted ticks slide, then lock."""
    c = Clip("pll", "5.8 GHz from a 25 MHz crystal",
             "A fast oscillator is counted down by 232 and steered until its ticks fall on the crystal's.", 18.0, still=8.4)
    ax = c.ax
    xa, xb, per = 46.0, 150.0, 20.8                                       # the scope's span, and one crystal period (40 ns) in units
    ya, yb, yd = 63.0, 48.5, 34.0
    ticks = [xa + 6.0 + per * i for i in range(5)]
    acts = [(0.0, "A crystal is steady but slow: a tick every 40 ns. A fast oscillator is tunable, but it wanders."),
            (3.4, "Count the oscillator's turns. Every 232nd is a tick to set against the crystal's."),
            (6.6, "A detector measures how late each tick is, and steers the oscillator by that."),
            (11.2, "The ticks fall together: 232 turns every 40 ns. That is 5.8 GHz, as steady as the crystal."),
            (14.8, "Pull the crystal by two parts in a million, and the 5.8 GHz follows by as much.")]
    on = 6.6                                                              # the loop is switched on here
    dtm, e, fq = 0.002, 0.59, 0.115                                       # the counted tick's lateness (crystal periods) and its drift a second
    E, F, T = [], [], []
    for i in range(int(c.seconds / dtm) + 2):
        tm = i * dtm
        T.append(tm), E.append(e), F.append(fq)
        if tm >= on:
            fq += (-2 * 0.62 * 2.4 * fq - 2.4 ** 2 * (e - round(e))) * dtm
        e += fq * dtm
    T, E, F = np.array(T), np.array(E), np.array(F)
    for y, text in ((ya, "the crystal:\na tick every 40 ns"), (yb, "the oscillator,\ncounted down by 232"), (yd, "the detector:\nhow late")):
        label(ax, LEFT, y, text, ha="left")
        ax.plot([xa, xb], [y - 3.0, y - 3.0], color=fs.GRID, lw=1.5, zorder=1)
    for x in ticks:
        ax.plot([x, x], [ya - 3.0, ya + 3.6], color=fs.BLUE, lw=4.0, zorder=5, solid_capstyle="butt")
        ax.plot([x, x], [yd - 5.0, ya - 3.0], color=fs.GRID, lw=1.2, ls=(0, (3, 3)), zorder=0.8)
    cnt = [ax.plot([], [], color=fs.ORANGE, lw=4.0, zorder=5, solid_capstyle="butt")[0] for _ in range(6)]
    pulses = [Rectangle((0, yd - 3.0), 0, 5.0, fc=fs.AQUA, ec="none", zorder=4) for _ in range(6)]
    for r in pulses:
        ax.add_patch(r)
    wig, = ax.plot([], [], color=fs.ORANGE, lw=1.3, zorder=3, alpha=0.75)
    brace = label(ax, 0, yb + 6.6, "", size=T_NOTE, color=fs.INK2)
    say = label(ax, (xa + xb) / 2, yd - 8.6, "", size=T_LAB)
    read = label(ax, (xa + xb) / 2, 73.0, "", weight="bold", va="baseline")
    pulled = label(ax, xb, ya + 6.6, "", size=T_NOTE, ha="right")
    c.footer("The receive synthesizer is a MAX2871 on a 25 MHz crystal oscillator; its loop is 58 to 151 kHz wide (simulated). Drawn far slower.")

    def draw(t):
        i = min(len(T) - 1, int(t / dtm))
        ee, ff = E[i], F[i]
        late = ee - math.floor(ee)                                        # 0 to 1 of a period after the crystal's tick
        if late > 0.5 and t >= on:
            late -= 1.0
        k = 0
        for j, x in enumerate([ticks[0] - per] + ticks):
            xt = x + late * per
            vis = xa <= xt <= xb and t >= 3.4
            cnt[j].set_data([xt, xt] if vis else [], [yb - 3.0, yb + 3.6] if vis else [])
            show = vis and t >= on and xa <= x
            pulses[j].set_xy((min(x, xt), yd - 3.0))
            pulses[j].set_width(abs(xt - x) if show else 0.0)
            k += vis
        # the oscillator's own turns between two counted ticks, drawn far too few: 232 will not fit
        x_l = ticks[1] + late * per
        xs = np.linspace(x_l, x_l + per, 400)
        wig.set_data(xs if t >= 3.4 else [], yb + 0.3 + 1.6 * np.sin(2 * np.pi * 14 * (xs - x_l) / per) if t >= 3.4 else [])
        brace.set_position((x_l + per / 2, yb + 6.6))
        brace.set_text("232 turns (14 drawn)" if t >= 3.4 else "")
        mhz = 5800.0 * (1 - 0.02 * ff)
        locked = t >= on and abs(late) < 0.012 and abs(ff) < 0.01
        read.set_text("the oscillator: %s MHz%s" % ("{:,.0f}".format(mhz).replace(",", " "), " = 232 x 25 MHz" if locked else ""))
        if t >= 14.8:
            q = 2.0 * ramp(t, 15.3, 1.6)
            read.set_text("the oscillator: 5 800 MHz + %.1f kHz" % (5.8 * q)), pulled.set_text("pulled by %.1f millionths" % q)
        else:
            pulled.set_text("")
        say.set_text("" if t < on else "ticks on time: hold" if locked else "ticks late: speed up" if late > 0 else "ticks early: slow down")
        c.caption(t, acts)

    c.run(draw, frames)


def line(frames=None):
    """Why a fast trace has one impedance all the way. A pulse on a 50 ohm trace arrives whole; where the trace's shape changes (here to 25 ohm),
    the part (Z2 - Z1) / (Z2 + Z1) of its voltage turns back: a third, upside down, which is 11 % of its power."""
    c = Clip("line", "Why every fast trace is 50 ohm",
             "A trace's shape gives it an impedance. Where that changes, part of the wave turns back.", 17.0, still=9.4)
    ax = c.ax
    xa, xb, xm = 34.0, 126.0, 84.0
    y1, y2 = 60.0, 36.0
    z1, z2 = 50.0, 25.0
    g = (z2 - z1) / (z2 + z1)
    assert abs(g + 1 / 3) < 1e-9
    acts = [(0.0, "A pulse on a trace is a wave between the copper and the ground plane under it."),
            (2.6, "With one shape all the way, the trace has one impedance, and the whole pulse arrives."),
            (6.2, "Where the trace widens, its impedance drops: here from 50 ohm to 25."),
            (8.6, "A third of the pulse's voltage turns back, upside down: 11 % of its power never arrives."),
            (13.0, "So every fast trace keeps one impedance all the way. This board's jack returns 0.13 %.")]
    for y, wide, text in ((y1, False, "one width:\n50 ohm"), (y2, True, "a wider part:\n50, then 25")):
        label(ax, LEFT, y, text, ha="left")
        ax.add_patch(Rectangle((xa, y - 1.3), (xm if wide else xb) - xa, 2.6, fc="#e9c9a0", ec="none", zorder=2))
        if wide:
            ax.add_patch(Rectangle((xm, y - 3.2), xb - xm, 6.4, fc="#e9c9a0", ec="none", zorder=2))
        ax.plot([xa - 1.2], [y], "s", ms=13, color=fs.INK, zorder=6)
        ax.plot([xb + 1.2], [y], "s", ms=13, color=fs.INK, zorder=6)
        label(ax, xa - 1.2, y - 6.6, "from", size=T_NOTE, color=fs.INK2)
        label(ax, xb + 1.2, y - 6.6, "to", size=T_NOTE, color=fs.INK2)
    label(ax, (xa + xm) / 2, y2 - 6.6, "50 ohm", size=T_NOTE, color=fs.INK2)
    label(ax, (xm + xb) / 2, y2 - 6.6, "25 ohm", size=T_NOTE, color=fs.INK2)
    label(ax, (xa + xb) / 2, y1 - 6.6, "50 ohm", size=T_NOTE, color=fs.INK2)
    fwd = [ax.plot([], [], color=fs.BLUE, lw=3.2, zorder=5)[0] for _ in range(2)]
    back, = ax.plot([], [], color=fs.ORANGE, lw=3.2, zorder=5)
    got = [label(ax, xb + 6.0, y, "", ha="left") for y in (y1, y2)]
    ret = label(ax, xa - 1.2, y2 + 9.0, "", ha="center", size=T_NOTE)
    fs.legend_row(c.fig, [(fs.BLUE, "the pulse, going on", "line"), (fs.ORANGE, "the part that turns back", "line")], x=0.045, y=0.80, size=T_NOTE)
    c.footer("At 5.8 GHz a wave on this board is 28 mm long. Its antenna jack, solved in 3D: 2 % returned as first drawn, 0.13 % as it is now.")
    H, wd, sp = 7.0, 3.6, 26.0                                            # the pulse's height and width (units), its speed (units a second)
    xs = np.linspace(xa, xb, 700)
    bump = lambda x0: np.exp(-((xs - x0) / wd) ** 2)                      # noqa: E731

    def draw(t):
        # the first trace: a pulse every loop of the two acts
        p1 = xa - 6.0 + sp * (t - 2.6)
        v1 = H * bump(p1) if t >= 2.4 else 0 * xs
        fwd[0].set_data(xs, y1 + np.where(np.abs(v1) > 0.012 * H, v1, np.nan))
        got[0].set_text("all of it\narrives" if p1 > xb + 2.0 else "")
        p2 = xa - 6.0 + sp * (t - 6.6)
        if t < 6.4:
            f2, b2 = 0 * xs, 0 * xs
        else:
            inc = bump(p2)
            f2 = H * np.where(xs <= xm, inc, (1 + g) * inc)               # past the step the pulse goes on, smaller
            mirror = np.exp(-((2 * xm - xs - p2) / wd) ** 2)              # and its image comes back
            b2 = H * g * np.where(xs <= xm, mirror, 0.0)
        fwd[1].set_data(xs, y2 + np.where(np.abs(f2) > 0.012 * H, f2, np.nan))
        back.set_data(xs, y2 + np.where(np.abs(b2) > 0.012 * H, b2, np.nan))
        got[1].set_text("89 % of its\npower arrives" if p2 > xb + 2.0 else "")
        ret.set_text("11 % comes back" if 2 * xm - p2 < xa + 2.0 else "")
        c.caption(t, acts)

    c.run(draw, frames)


def fillwire(frames=None):
    """A wire over its ground plane is a capacitor, and the resistance that drives it sets how fast it fills. The two nodes are real: rev A's transmit
    ladder (240 ohm into 133 mm of track) and this board's at the modulator's pin (71 ohm into 12 mm), with the capacitances of sim/concept/edge.py."""
    sys.path.insert(0, os.path.join(ROOT, "sim", "concept"))
    import edge as ED
    R1, C1, L1 = 240.0, ED.REVA_PF["I"] + 2.0, 133.0
    R2, C2, L2 = 1 / (1 / 109.1 + 1 / (174.0 + 29.5)), ED.BB.PIN, 12.0
    tau1, tau2 = R1 * C1 * 1e-3, R2 * C2 * 1e-3                             # ns
    r1, r2 = 2.197 * tau1, 2.197 * tau2
    assert 8.0 < r1 < 9.5 and 0.5 < r2 < 0.7, (r1, r2)
    c = Clip("fillwire", "A long wire is slow to fill",
             "A wire over a ground plane holds charge. What drives it has to fill it before its voltage has changed.", 21.0, evidence="computed", still=15.0)
    ax = c.ax
    acts = [(0.0, "Every millimetre of a wire on a board is a small capacitor: about 0.1 pF."),
            (3.6, "To change the wire's voltage, charge has to come in through whatever drives it."),
            (7.0, "The last board: 240 ohm into 133 mm of wire. It takes 9 ns to fill."),
            (11.4, "This board: 70 ohm into 12 mm. It is full in 0.6 ns."),
            (15.6, "The last board's edges measured 12 to 16 ns. Its model had left these wires out, and said 7."),
            (18.4, "With the wires in it, the same model says 14: among the measured edges.")]
    T_ON = 4.6                                                              # s: both are switched on; 1 s of the clip is 1 ns
    sc, x0, H = 0.42, 32.0, 7.0                                             # units a mm, the wires' left end, the height of a full wire
    rows = [(57.0, "the last board", "240 ohm", "133 mm of wire", L1, fs.ORANGE, tau1), (33.0, "this board", "70 ohm", "12 mm", L2, fs.BLUE, tau2)]
    fills = []
    for y, who, res, mm, L, col, tau in rows:
        label(ax, LEFT, y + H + 4.6, who, ha="left", weight="bold")
        ax.plot([LEFT + 1.0, x0], [y + H / 2] * 2, color=fs.INK2, lw=2.5, zorder=1)
        ax.add_patch(Rectangle((LEFT + 6.0, y + H / 2 - 2.0), 11.0, 4.0, fc=fs.SURFACE, ec=fs.INK2, lw=2.0, zorder=3))
        label(ax, LEFT + 11.5, y + H / 2 - 5.4, res, size=T_NOTE, color=fs.INK2)
        ax.plot([LEFT + 1.0], [y + H / 2], "s", ms=13, color=fs.INK, zorder=4)
        b = Rectangle((x0, y), L * sc, 0.0, fc=col, ec="none", zorder=3)
        ax.add_patch(b), fills.append(b)
        ax.add_patch(Rectangle((x0, y), L * sc, H, fc="none", ec=fs.INK2, lw=2.0, zorder=5))
        ax.plot([x0, x0 + L * sc], [y - 1.6] * 2, color=fs.GRID, lw=6, solid_capstyle="butt", zorder=2)
        label(ax, x0 + max(L * sc / 2, 0.0), y - 5.0, mm, size=T_NOTE, color=fs.INK2)
    label(ax, x0 + L1 * sc, 57.0 + H + 4.6, "how full: its voltage", size=T_NOTE, color=fs.INK2, ha="right")
    # the voltages against time
    gx, gy, gw, gh, span = 101.0, 28.0, 50.0, 36.0, 12.0
    ax.plot([gx, gx, gx + gw], [gy + gh + 2.0, gy, gy], color=fs.AXIS, lw=1.5, zorder=1)
    ax.plot([gx, gx + gw], [gy + gh] * 2, color=fs.GRID, lw=1.5, ls=(0, (6, 4)), zorder=1)
    label(ax, gx, 73.0, "the wire's voltage", ha="left", weight="bold", va="baseline")
    for v in (0, 4, 8, 12):
        label(ax, gx + gw * v / span, gy - 3.0, "%d" % v if v < 12 else "12 ns", size=T_NOTE, color=fs.INK2)
    lines = [ax.plot([], [], color=col, lw=3.5, zorder=4)[0] for *_, col, _ in rows]
    said = [label(ax, gx + gw * 0.50, gy + gh * 0.52, "", ha="left", size=T_LAB), label(ax, gx + gw * 0.12, gy + gh + 3.6, "", ha="left", size=T_LAB)]
    c.footer("Rise from 10 to 90 %%: %.1f and %.1f ns. Capacitance of the copper and the chips' pins: %.0f and %.0f pF (sim/concept/edge.py)." % (r1, r2, C1, C2))

    def draw(t):
        ns = max(0.0, t - T_ON)
        u = np.linspace(0, min(ns, span), 400)
        for (y, *_, tau), b, ln in zip(rows, fills, lines):
            b.set_height(H * (1 - math.exp(-ns / tau)))
            ln.set_data(gx + gw * u / span, gy + gh * (1 - np.exp(-u / tau)) if ns > 0 else np.full_like(u, np.nan))
        said[0].set_text("the last board: 9 ns" if ns > 6.0 else "")
        said[1].set_text("this board: 0.6 ns" if ns > 1.4 else "")
        c.caption(t, acts)

    c.run(draw, frames)


def overshoot(frames=None):
    """An amplifier that corrects itself is a little late, so it goes past its mark and comes back; 0.5 pF tells it earlier. Left the loop, right I at the
    comparators coming back from a message two steps out (sim/baseband.py and sim/concept/model.py): with the four places of this board empty, and with
    the 0.5 pF fitted. No noise. One nanosecond is 1.1 s of the clip."""
    sys.path.insert(0, os.path.join(ROOT, "sim", "concept"))
    import model as M
    S, BB = M.S, M.BB
    tn = S["t"] - M.T0 - M.HOLD
    tr = {}
    for fitted in (0.0, BB.CF_FITTED):
        keep = S["rx_pole"]
        S["rx_pole"] = BB.receive(S["f"], fitted)
        try:
            tr[fitted] = M.mean_tracks(2)[(2, 0)][0]
        finally:
            S["rx_pole"] = keep
    empty, fit = tr[0.0], tr[BB.CF_FITTED]
    far = lambda v: float(-v[(tn > 0) & (tn < 12)].min())                 # noqa: E731
    assert 0.55 < far(empty) < 0.66 and 0.30 < far(fit) < 0.38, (far(empty), far(fit))
    wrong = tn[(tn > 0) & (tn < 12) & (empty < -0.5)]
    c = Clip("overshoot", "Too quick to stop: why an amplifier overshoots",
             "An amplifier watches its own output and corrects it. But it hears of its output a moment late.", 28.0, evidence="simulated", still=22.5)
    ax = c.ax
    acts = [(0.0, "An amplifier compares its output with its goal, and pushes until the two agree."),
            (4.6, "The news of its output comes back late. It is still pushing when it has arrived."),
            (9.0, "Here a message ends: the signal returns from two steps out to its resting place, 0."),
            (13.4, "It goes too far, past the line on the other side. For a moment that is another message."),
            (17.2, "The cure costs a cent: a tiny capacitor that passes quick changes back ahead of the rest."),
            (21.0, "Now it goes a third of a step past its goal. The line is at a half."),
            (24.4, "Not a bigger one: fed back too fast, this amplifier would ring by itself.")]
    # the loop
    lx, ly = 12.0, 52.0
    label(ax, LEFT, 73.0, "the amplifier and its feedback", ha="left", weight="bold", va="baseline")
    tri = Polygon([(26, ly - 9), (26, ly + 9), (43, ly)], closed=True, fc=fs.BLUE_WASH, ec=fs.BLUE, lw=2.2, zorder=3)
    ax.add_patch(tri)
    label(ax, 31.6, ly, "push", size=T_NOTE)
    ax.plot([lx, 26], [ly + 4, ly + 4], color=fs.INK2, lw=2.5, zorder=2)
    label(ax, lx - 1.0, ly + 7.0, "goal", size=T_NOTE, color=fs.INK2, ha="left")
    ax.plot([43, 58], [ly, ly], color=fs.INK2, lw=2.5, zorder=2)
    label(ax, 58.6, ly + 3.0, "output", size=T_NOTE, color=fs.INK2, ha="right")
    fb = [(51.0, ly), (51.0, ly - 17.0), (20.0, ly - 17.0), (20.0, ly - 4.0), (26.0, ly - 4.0)]
    ax.plot(*zip(*fb), color=fs.INK2, lw=2.5, zorder=2)
    ax.add_patch(Rectangle((30.0, ly - 19.0), 11.0, 4.0, fc=fs.SURFACE, ec=fs.INK2, lw=2.0, zorder=3))
    label(ax, 35.5, ly - 22.4, "402 ohm: brings the output back, late", size=T_NOTE, color=fs.INK2)
    cap = [ax.plot([], [], color=fs.AQUA, lw=3.0, zorder=3, solid_capstyle="butt")[0] for _ in range(4)]
    capt = label(ax, 35.5, ly - 6.6 - 25.4, "", size=T_NOTE, weight="bold")
    ball = ax.plot([], [], "o", ms=13, color=fs.ORANGE, zorder=8)[0]
    seg = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(fb, fb[1:])]
    # the step
    gx, gw, gy, gh, t0, t1, v0, v1 = 80.0, 71.0, 25.0, 45.0, 1.5, 10.5, -1.0, 2.35
    X = lambda t: gx + gw * (np.asarray(t, float) - t0) / (t1 - t0)       # noqa: E731
    Y = lambda v: gy + gh * (np.asarray(v, float) - v0) / (v1 - v0)       # noqa: E731
    label(ax, gx, 73.0, "the signal at the comparators, in steps", ha="left", weight="bold", va="baseline")
    for v in (0, 1, 2):
        ax.plot([gx, gx + gw], [Y(v)] * 2, color=fs.GRID, lw=1.2, zorder=1)
        label(ax, gx - 1.4, Y(v), "%d" % v, size=T_NOTE, color=fs.INK2, ha="right")
    ax.add_patch(Rectangle((gx, Y(v0)), gw, Y(-0.5) - Y(v0), fc=fs.ORANGE_WASH, ec="none", zorder=0.6))
    ax.plot([gx, gx + gw], [Y(-0.5)] * 2, color=fs.INK2, lw=1.6, ls=(0, (6, 4)), zorder=2)
    label(ax, gx + gw - 1.0, Y(-0.76), "below this line: another message", size=T_NOTE, ha="right")
    for n in (2, 4, 6, 8, 10):
        label(ax, X(n), gy - 3.0, "%d ns" % n if n == 10 else "%d" % n, size=T_NOTE, color=fs.INK2)
    ln = [ax.plot([], [], color=col, lw=3.6, zorder=5)[0] for col in (fs.ORANGE, fs.BLUE)]
    hd = [ax.plot([], [], "o", ms=13, color=col, mec=fs.SURFACE, mew=2, zorder=7)[0] for col in (fs.ORANGE, fs.BLUE)]
    tag = [label(ax, X(7.05), Y(1.35), "", ha="left"), label(ax, X(7.05), Y(0.78), "", ha="left")]
    miss = label(ax, X(float(wrong.mean())) + 3.0, Y(0.42), "", ha="left", size=T_NOTE, weight="bold")
    fs.legend_row(c.fig, [(fs.ORANGE, "without the capacitor", "line"), (fs.BLUE, "with it, as this board is", "line")], x=0.50, y=0.18, size=T_NOTE)
    c.footer("This board's own chain, simulated without noise: %.2f of a step past 0 without the capacitor, %.2f with 0.5 pF (sim/baseband.py)." % (far(empty), far(fit)))
    rate = 1.1

    def draw(t):
        # the news running round the loop, slowly at first; with the capacitor by the short way too
        if t < 9.0:
            u = (t % 3.0) / 3.0 * sum(seg)
            k = 0
            while k < len(seg) - 1 and u > seg[k]:
                u, k = u - seg[k], k + 1
            a, b = fb[k], fb[k + 1]
            q = min(1.0, u / seg[k])
            ball.set_data([a[0] + q * (b[0] - a[0])], [a[1] + q * (b[1] - a[1])])
        else:
            ball.set_data([], [])
        on = t >= 17.2
        yc = ly - 11.0
        for p, xy in zip(cap, ([(20.0, 34.6), (yc, yc)], [(34.6, 34.6), (yc - 2.6, yc + 2.6)], [(36.4, 36.4), (yc - 2.6, yc + 2.6)], [(36.4, 51.0), (yc, yc)])):
            p.set_data(*(xy if on else ([], [])))
        capt.set_position((45.5, yc + 2.6))
        capt.set_text("0.5 pF" if on else "")
        for k, (v, s0, s1) in enumerate(((empty, 9.6, 17.2), (fit, 18.2, 99.0))):
            now = t0 + max(0.0, t - s0) * (rate * (1.0 if k == 0 else 2.0))
            if t < s0:
                ln[k].set_data([], []), hd[k].set_data([], [])
                continue
            now = min(now, t1)
            m = (tn >= t0) & (tn <= now)
            ln[k].set_data(X(tn[m]), Y(v[m]))
            if now < t1:
                hd[k].set_data([X(now)], [Y(np.interp(now, tn, v))])
            else:
                hd[k].set_data([], [])
            ln[k].set_alpha(1.0 if k or t < 17.2 else 0.45)
        miss.set_text("too far: a wrong message" if 13.4 <= t < 17.2 else "")
        c.caption(t, acts)

    c.run(draw, frames)


def stamper(frames=None):
    """Timing an edge finer than the clock. The edge runs down a chain of fast logic cells; the next clock tick freezes the chain, and how far the
    edge got is how long before the tick it came. The real chain (gateware/timing/nocard/BOARD_TEST.md, measured on a ZCU102): 257 counts in
    2 ns. 40 cells are drawn, laid along the time axis from where the edge arrived."""
    c = Clip("stamper", "Timing an edge finer than the clock ticks",
             "The edge runs down a chain of fast logic. The next tick freezes it: how far it got is the time.", 18.0, still=7.6)
    ax = c.ax
    x0, k = 39.0, 27.0                                                    # tick n is at x0; units a nanosecond
    X = lambda t: x0 + k * t                                              # noqa: E731
    ya, yb, yc = 64.0, 51.0, 35.0
    ncell, real = 40, 257
    runs = [(0.8, 2.2, 0.73), (9.2, 1.6, 1.60)]                           # starts at this second, seconds a nanosecond, the edge comes this long after tick n
    t_end = [t0 + (2.0 + 0.3) * r for t0, r, _ in runs]                   # when each run's tick comes
    acts = [(0.0, "A clock that ticks every 2 ns can only say between which two ticks an edge came."),
            (runs[0][0] + (runs[0][2] + 0.3) * runs[0][1], "So the edge is sent down a chain of fast logic cells, and runs."),
            (t_end[0], "The tick freezes the chain. The edge got 163 cells far: it came 1.27 ns before the tick."),
            (runs[1][0], "An edge that comes later gets less far before the tick freezes it."),
            (t_end[1], "51 cells: 0.40 ns before the tick. The stamp is the tick's number, less what the chain says."),
            (15.2, "The cells are unequal, so the chain is calibrated with random edges. Left over: 5 ps.")]
    for y, text in ((ya, "the clock:\na tick every 2 ns"), (yb, "an edge\nto be timed"), (yc, "a chain of\nfast cells")):
        label(ax, LEFT, y, text, ha="left")
    ax.plot([X(-0.3), X(4.2)], [ya - 3.0, ya - 3.0], color=fs.GRID, lw=1.5, zorder=1)
    for n, name in ((0, "tick n"), (1, "tick n + 1"), (2, "tick n + 2")):
        ax.plot([X(2 * n)] * 2, [ya - 3.0, ya + 3.6], color=fs.BLUE, lw=4.0, zorder=5, solid_capstyle="butt")
        label(ax, X(2 * n), ya + 6.0, name, size=T_NOTE, color=fs.INK2)
    sig, = ax.plot([], [], color=fs.ORANGE, lw=3.2, zorder=5, solid_joinstyle="round")
    head, = ax.plot([], [], color=fs.INK, lw=1.4, zorder=7)
    frz, = ax.plot([], [], color=fs.INK2, lw=1.4, ls=(0, (4, 3)), zorder=2)
    cw = 2.0 * k / ncell
    cells = [Rectangle((0, yc - 2.6), cw, 5.2, fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=0.8, zorder=3) for _ in range(ncell)]
    for r in cells:
        ax.add_patch(r)
    said = label(ax, 0, yc - 6.4, "", ha="center")
    c.footer("The real chain: 257 counts in 2 ns, 7.8 ps each on average. Measured on a ZCU102 with no card fitted: 5.0 ps rms. 40 cells drawn.")

    def draw(t):
        i = 1 if t >= runs[1][0] else 0
        t0, r, ta = runs[i]
        tn = min(2.0, -0.3 + max(0.0, t - t0) / r)                         # nanoseconds after tick n; it stops at tick n + 1
        frozen = tn >= 2.0
        head.set_data([X(tn)] * 2 if not frozen else [], [yb - 4.0, ya + 4.4] if not frozen else [])
        xs = [X(-0.3), X(ta), X(ta), X(max(tn, ta))] if tn >= ta else [X(-0.3), X(tn)]
        sig.set_data(xs, [yb - 2.0, yb - 2.0, yb + 2.0, yb + 2.0][:len(xs)])
        got = max(0.0, tn - ta) / 2.0                                     # the share of the chain the edge has passed
        for j, rc in enumerate(cells):
            rc.set_x(X(ta) + j * cw)
            rc.set_facecolor(fs.ORANGE if (j + 1) / ncell <= got else fs.PANEL)
            rc.set_visible(tn >= ta - 0.25)
        frz.set_data([X(2.0)] * 2 if frozen else [], [yc - 3.6, ya - 3.0] if frozen else [])
        said.set_position(((X(ta) + X(2.0)) / 2, yc - 6.6))
        said.set_text("%d of %d cells: %.2f ns before the tick" % (round(got * real), real, 2.0 - ta) if frozen else "")
        c.caption(t, acts)

    c.run(draw, frames)


def qpv(frames=None):
    """The quantum version of the race (a BB84-type position verification, sketched): verifier 1 sends a single photon, verifier 2 says by radio
    how to measure it, the prover measures and radios the result to both. Two rounds. Not drawn: losses, and attackers who share entanglement."""
    c = Clip("qpv", "The quantum version: one challenge is a photon",
             "A photon cannot be copied and kept: the answer needs photon and radio message in one place.", 21.0, still=6.6)
    ax = c.ax
    xv1, xp, xv2, ys = 20.0, 80.0, 140.0, 47.0
    bw, bh = 34.0, 17.0
    rounds = [(0.8, "+", "A"), (10.6, "x", "B")]                          # starts, the setting the radio names, the detector that clicks
    fly, think, rate2 = 3.0, 1.5, 1.0
    acts = [(0.0, "Verifier 1 sends one photon, polarised in a way only the verifiers know."),
            (2.0, "Verifier 2 sends by radio how to measure it, timed so that the photon comes just after."),
            (3.8, "The radio message sets the prover's optics, and the photon is measured: detector A or B."),
            (5.4, "The prover radios the result to both verifiers."),
            (8.4, "Each verifier checks two things: is the answer right, and did it come in time?"),
            (10.6, "Again, with another photon and another setting. And again, many thousands of times."),
            (17.6, "An impostor elsewhere never has both in time. It must guess, and many rounds catch it.")]
    ax.plot([xv1 - 8, xv2 + 8], [ys, ys], color=fs.AXIS, lw=1.5, zorder=1)
    for x, name in ((xv1, "verifier 1"), (xv2, "verifier 2")):
        ax.plot([x], [ys], "s", ms=15, color=fs.INK, zorder=6)
        label(ax, x, ys + 12.5, name, weight="bold")
    ax.add_patch(FancyBboxPatch((xp - bw / 2, ys - bh / 2), bw, bh, boxstyle="round,pad=0,rounding_size=1.6", fc=fs.SURFACE, ec=fs.PANEL_EDGE,
                                lw=1.6, zorder=4))
    label(ax, xp, ys + 12.5, "the prover", weight="bold")
    label(ax, xp - 8.0, ys + 4.6, "optics set to", size=T_NOTE, color=fs.INK2, z=11)
    label(ax, xp + 8.0, ys + 4.6, "detector", size=T_NOTE, color=fs.INK2, z=11)
    ax.plot([xp, xp], [ys - bh / 2 + 1.5, ys + bh / 2 - 1.5], color=fs.GRID, lw=1.2, zorder=5)
    setting = label(ax, xp - 8.0, ys - 2.0, "", size=T_CAP + 6, weight="bold", z=11)
    click = label(ax, xp + 8.0, ys - 2.0, "", size=T_CAP + 6, weight="bold", z=11)
    xs = np.linspace(xv1 - 8, xv2 + 8, 1400)
    photon, = ax.plot([], [], color=fs.ORANGE, lw=3.0, zorder=5)
    radio, = ax.plot([], [], color=fs.BLUE, lw=3.0, zorder=5)
    ans = [ax.plot([], [], color=fs.AQUA, lw=3.0, zorder=5)[0] for _ in range(2)]
    tag_p, tag_r = label(ax, 0, ys + 5.6, "", size=T_NOTE), label(ax, 0, ys + 5.6, "", size=T_NOTE)
    tag_a = [label(ax, 0, ys + 5.6, "", size=T_NOTE) for _ in range(2)]
    verdict = [label(ax, x, ys - 9.0, "", size=T_NOTE) for x in (xv1, xv2)]
    rnd = label(ax, LEFT, 73.0, "", ha="left", va="baseline", weight="bold")
    tally = label(ax, 153.6, 73.0, "", ha="right", va="baseline")
    fs.legend_row(c.fig, [(fs.ORANGE, "a single photon", "line"), (fs.BLUE, "radio: how to measure", "line"), (fs.AQUA, "radio: the result", "line")],
                  x=0.045, y=0.235, size=T_NOTE)
    c.footer("A sketch of BB84-type quantum position verification. Not drawn: lost photons, and attackers who share entanglement beforehand.")

    def packet(xc, width, wave):
        e = np.exp(-((xs - xc) / width) ** 2)
        y = ys + 2.6 * e * np.sin(2 * np.pi * (xs - xc) / wave)
        return xs[e > 0.02], y[e > 0.02]

    def draw(t):
        i = 1 if t >= rounds[1][0] else 0
        t0, st, ck = rounds[i]
        u = t - t0                                                        # seconds into this round
        edge_l, edge_r = xp - bw / 2 - 1.5, xp + bw / 2 + 1.5
        f, fp = min(1.0, max(0.0, u / fly)), min(1.0, max(0.0, (u - 0.5) / fly))
        going, flies = 0.0 < u < fly, 0.5 < u < fly + 0.5
        xph, xr = xv1 + 3 + (edge_l - xv1 - 3) * fp, xv2 - 3 - (xv2 - 3 - edge_r) * f
        photon.set_data(*packet(xph, 1.6, 1.3) if flies else ([], []))
        radio.set_data(*packet(xr, 4.2, 2.6) if going else ([], []))
        tag_p.set_position((xph, ys + 5.6)), tag_p.set_text("photon" if flies else "")
        tag_r.set_position((xr, ys + 5.6)), tag_r.set_text("measure %s" % st if going else "")
        setting.set_text(st if u >= fly else "")
        click.set_text(ck if u >= fly + 0.9 else "")
        ua = u - fly - think
        fa = min(1.0, max(0.0, ua / fly))
        out = 0.0 < ua < fly
        for k, (ln, tg, xa, xb) in enumerate(zip(ans, tag_a, (edge_l, edge_r), (xv1 + 3, xv2 - 3))):
            xq = xa + (xb - xa) * fa
            ln.set_data(*packet(xq, 4.2, 2.6) if out else ([], []))
            tg.set_position((xq, ys + 5.6)), tg.set_text("result %s" % ck if out else "")
        done = ua >= fly
        for v in verdict:
            v.set_text("%s: right, and in time" % ck if done else "")
        rnd.set_text("round %d" % (i + 1) if t >= t0 else "")
        n_ok = (1 if t >= rounds[0][0] + 2 * fly + think else 0) + (1 if t >= rounds[1][0] + 2 * fly + think else 0)
        tally.set_text("rounds passed: %d" % n_ok if n_ok else "")
        c.caption(t, acts)

    c.run(draw, frames)


def rulers(frames=None):
    """Three rulers for the difference of two clocks, each naming the tick of the next (Tutorial 2, slide 2): GPS reads to about 15 ns and so
    names one of the marks' repeats, 10 us apart; the marks read to about 20 ps and name one carrier cycle, 190 ps apart; the carrier's phase reads
    a fraction of a picosecond. Each row is the row above, enlarged."""
    c = Clip("rulers", "Three rulers: each tells the next which tick",
             "No one ruler is both long and fine. The coarse one says which tick of the finer one is meant.", 19.0, still=17.5)
    ax = c.ax
    xa, xb, xm = 44.0, 150.0, 97.0
    rows = [(63.0, fs.BLUE, "GPS", "the marks repeat\nevery 10 µs", 10.0, 20.0, "µs", 0.015, "GPS: to 15 ns", 1.0),
            (44.0, fs.ORANGE, "marks", "the carrier repeats\nevery 190 ps", 190.0, 500.0, "ps", 20.0, "the marks: to 20 ps", 6.0),
            (25.0, fs.AQUA, "phase", "one cycle,\nenlarged", None, 2.0, "ps", 0.3, "the carrier's phase: to about 0.3 ps", 12.6)]
    acts = [(0.0, "How far apart are two clocks? A mark sent every 10 µs cannot say which mark was which."),
            (2.6, "GPS can: it is good to about 15 ns, far finer than 10 µs. It picks one mark."),
            (6.0, "Enlarged 40 000 times. The marks are good to 20 ps: fine, but the carrier can do better."),
            (9.6, "The carrier's phase repeats every 190 ps. The marks, good to 20 ps, pick one cycle."),
            (12.6, "Enlarged again. Within that cycle the phase reads a fraction of a picosecond."),
            (16.0, "GPS names the mark, the mark names the cycle, the phase gives the picoseconds.")]
    art = []
    for y, col, name, text, per, span, unit, half, said, t_on in rows:
        k = (xb - xa) / (2 * span)
        its = dict(t_on=t_on, y=y, items=[], ticks=[], band=None, said=None)
        its["items"].append(label(ax, LEFT, y, text, ha="left"))
        its["items"].append(ax.plot([xa, xb], [y - 3.0, y - 3.0], color=fs.AXIS, lw=1.5, zorder=1)[0])
        for v in (-span, 0.0, span):
            its["items"].append(ax.plot([xm + v * k] * 2, [y - 3.0, y - 4.0], color=fs.AXIS, lw=1.5, zorder=1)[0])
            its["items"].append(label(ax, xm + v * k, y - 6.0, ("%+g %s" % (v, unit)).replace("-", "−") if v else "0", size=T_NOTE, color=fs.INK2))
        if per:
            n = int(span // per)
            for j in range(-n, n + 1):
                its["ticks"].append((j, ax.plot([xm + j * per * k] * 2, [y - 3.0, y + 3.4], color=fs.INK2, lw=3.0, zorder=4, solid_capstyle="butt")[0]))
        w = max(2 * half * k, 0.9)
        its["band"] = Rectangle((xm - w / 2, y - 3.0), w, 6.4, fc=col, ec="none", zorder=5, alpha=0.9)
        ax.add_patch(its["band"])
        its["said"] = label(ax, xm + w / 2 + 2.0, y + 5.4, said, size=T_NOTE, ha="left")
        art.append(its)
    zoom = []
    for a, b in ((art[0], art[1]), (art[1], art[2])):
        zoom.append([ax.plot([xm, x], [a["y"] - 7.6, b["y"] + 8.2], color=fs.GRID, lw=1.5, zorder=0.5)[0] for x in (xa, xb)])

    def draw(t):
        for n, its in enumerate(art):
            on = t >= its["t_on"] - (1.0 if n == 0 else 0.0)
            for it in its["items"]:
                it.set_visible(on)
            picked = t >= its["t_on"] + (1.6 if n == 0 else 3.6)
            for j, ln in its["ticks"]:
                ln.set_visible(on)
                ln.set_color(fs.INK if (j == 0 or not picked) else "#cfd3d8")
            band_on = t >= its["t_on"] + (1.6 if n == 0 else 3.6 if n == 1 else 0.8)
            its["band"].set_visible(band_on)
            its["said"].set_visible(band_on)
        for z, t_on in zip(zoom, (6.0, 12.6)):
            for ln in z:
                ln.set_visible(t >= t_on)
        c.caption(t, acts)

    c.footer("5.25 GHz: one cycle is 190 ps, so the marks must be good to half of that, 95 ps. Radio astronomers: the group delay names the fringe.")
    c.run(draw, frames)


def comb(frames=None):
    """The calibration comb. The 250 MHz station clock, given 50 ps edges by a fast gate, has a line every 250 MHz; the 21st and 23rd are the two
    carriers. The wave drawn is the sum of the lines drawn, so the two panels always agree: a trapezoid, high 49 % of the time (the gate's
    typical figure, Tutorial 2 slide 9), whose lines are sin(n pi d) / n times the edges' roll-off."""
    c = Clip("comb", "A clock with sharp edges is a comb of tones",
             "Two of its teeth fall exactly on the two carriers, and time the receiver's own delay.", 19.0, still=10.5)
    ax = c.ax
    f0, duty, rise, nmax = 0.25, 0.49, 0.05, 26                           # GHz, share of the time high, ns, lines drawn (to 6.5 GHz)
    n = np.arange(1, nmax + 1)
    coef = (2 / (n * np.pi)) * np.sin(n * np.pi * duty) * np.sinc(n * f0 * rise)   # signed: what the wave is summed from
    amp = np.abs(coef)                                                    # what a spectrum analyser shows
    db = 20 * np.log10(amp / amp[0])
    assert -32 < db[20] < -27 and -33 < db[22] < -27, (db[20], db[22])
    acts = [(0.0, "The station's clock: a smooth wave at 250 MHz. Its spectrum is one line."),
            (3.0, "Sharpen its edges to 50 ps, and the spectrum fills with lines, one every 250 MHz."),
            (8.0, "The 21st and 23rd lines fall exactly on the two carriers: 5.25 and 5.75 GHz."),
            (12.0, "Fed into the receiver's input, each is a tone whose timing is the clock's own."),
            (15.2, "At the far end its phase follows the receiver's delay. Astronomers call this phase cal.")]
    # the wave, 12 ns of it
    xa, xb, yw, hw = 44.0, 150.0, 60.5, 5.2
    label(ax, LEFT, yw, "the clock,\nagainst time", ha="left")
    ax.plot([xa, xb], [yw - hw - 1.6] * 2, color=fs.AXIS, lw=1.5, zorder=1)
    for tn in range(0, 13, 4):
        x = xa + (xb - xa) * tn / 12.0
        ax.plot([x, x], [yw - hw - 1.6, yw - hw - 2.6], color=fs.AXIS, lw=1.5, zorder=1)
        label(ax, x, yw - hw - 4.6, "%d ns" % tn, size=T_NOTE, color=fs.INK2)
    tt = np.linspace(0, 12, 1500)
    ph = -np.pi * n * duty                                                # the trapezoid's own phases: an edge at t = 0
    basis = np.cos(2 * np.pi * np.outer(n * f0, tt) + ph[:, None])
    wave, = ax.plot([], [], color=fs.BLUE, lw=3.0, zorder=5, solid_joinstyle="round")
    # the spectrum
    ys, hs = 20.5, 21.0                                                   # 0 dB is at ys + hs, -40 dB at ys
    label(ax, LEFT, ys + hs / 2, "its spectrum:\nthe tones\nit is made of", ha="left")
    ax.plot([xa, xb], [ys, ys], color=fs.AXIS, lw=1.5, zorder=1)
    F = lambda f: xa + (xb - xa) * f / 6.5                                # noqa: E731
    for f in range(0, 7):
        ax.plot([F(f), F(f)], [ys, ys - 1.0], color=fs.AXIS, lw=1.5, zorder=1)
        label(ax, F(f), ys - 3.0, "%d GHz" % f if f else "0", size=T_NOTE, color=fs.INK2)
    for d in (0, -20, -40):
        y = ys + hs * (1 + d / 40.0)
        ax.plot([xa - 1.0, xa], [y, y], color=fs.AXIS, lw=1.5, zorder=1)
        label(ax, xa - 1.8, y, "%d dB" % d if d else "0 dB", size=T_NOTE, color=fs.INK2, ha="right")
    stems = [ax.plot([], [], color=fs.BLUE, lw=3.4, zorder=5, solid_capstyle="butt")[0] for _ in n]
    marks = []
    for k, text, side in ((21, "5.25 GHz", "right"), (23, "5.75 GHz", "left")):
        y = ys + hs * (1 + db[k - 1] / 40.0)
        marks.append((k, label(ax, F(k * f0) + (1.2 if side == "right" else -1.2), y + 6.0, "", size=T_NOTE, weight="bold", ha=side),
                      ax.plot([], [], color=fs.INK, lw=1.2, zorder=4)[0], text, y))
    c.footer("Drawn for a clock high 49 % of the time. At the receiver's input the two lines are −86 and −88 dBm (computed).")

    def draw(t):
        sharp = ramp(t, 3.0, 4.2)                                         # 0: only the first line; 1: all of them
        w = amp * np.where(n == 1, 1.0, sharp)
        v = ((coef * np.where(n == 1, 1.0, sharp))[:, None] * basis).sum(axis=0)
        wave.set_data(xa + (xb - xa) * tt / 12.0, yw + hw * v / 0.55)
        hot = t >= 8.0
        for k, ln in zip(n, stems):
            lvl = 1 + (20 * math.log10(max(w[k - 1], 1e-9) / amp[0])) / 40.0
            ln.set_data([F(k * f0)] * 2 if lvl > 0.01 else [], [ys, ys + hs * lvl] if lvl > 0.01 else [])
            ln.set_color(fs.ORANGE if hot and k in (21, 23) else fs.BLUE)
            ln.set_alpha(0.35 if hot and k not in (21, 23) else 1.0)
        for k, tx, ld, text, y in marks:
            tx.set_text(text if hot else "")
            ld.set_data([F(k * f0)] * 2 if hot else [], [y + 0.8, y + 4.4] if hot else [])
        c.caption(t, acts)

    c.run(draw, frames)


def firstamp(frames=None):
    """Friis's sum as a bar that grows: the noise each part of the receive chain adds, counted at the antenna jack in units of the antenna's own
    noise. The numbers are sim/circuit/rx_noise.json's at 5.8 GHz; the case of 20 dB of attenuation is worked out here from its gains and checked
    against its noise figure."""
    import json
    N = json.load(open(os.path.join(ROOT, "sim", "circuit", "rx_noise.json")))
    R = N["f"]["5.80"]
    rows, g0, g20 = dict(R["rows"]), R["gains_dB"], R["gains_dB_20"]
    un = lambda d: 10 ** (d / 10.0)                                       # noqa: E731
    before, first = rows["jack, bias tee, block, tap, copper"], rows["first amplifier"]
    later0 = sum(v for k, v in rows.items() if k not in ("the source's own noise", "jack, bias tee, block, tap, copper", "first amplifier"))
    later20 = rows["copper to the attenuator"] + (un(g20["U820 in"] - g20["U820 out"]) - 1) / un(g20["U820 in"]) \
        + rows["copper to the second amplifier"] * un(g0["U820 out"] - g20["U820 out"]) + rows["second amplifier"] * un(g0["U830 in"] - g20["U830 in"]) \
        + rows["copper, 3 dB pad and balun"] * un(g0["U830 out"] - g20["U830 out"]) \
        + (rows["demodulator"] + rows["baseband amplifier"]) * un(g0["U850 in"] - g20["U850 in"])
    db = lambda x: 10 * math.log10(x)                                     # noqa: E731
    nf = dict(zip(N["attenuation"], R["nf"]))
    tot0, tot20 = 1 + before + first + later0, 1 + before + first + later20
    assert abs(db(tot0) - nf[0]) < 0.02 and abs(db(tot20) - nf[20]) < 0.05, (db(tot0), nf[0], db(tot20), nf[20])
    gain1 = un(g0["U810 out"] - g0["U810 in"])
    assert 80 < gain1 < 130 and 9.5 < R["cross_3dB"] < 10.5, (gain1, R["cross_3dB"])

    c = Clip("firstamp", "Noise: the first amplifier decides",
             "Each stage adds noise of its own. The more gain stands before a stage, the less its noise counts.", 20.5, "computed", still=11.8)
    ax = c.ax
    acts = [(0.0, "An antenna hands the receiver a signal, and some noise of its own. Call that noise 1."),
            (3.2, "Copper and parts before the first amplifier lose some signal: that counts as %.2f more." % before),
            (6.4, "The first amplifier adds %.2f, and makes signal and noise about 100 times larger." % first),
            (10.0, "So the noise of every later stage counts for little: %.2f in all. Total %.2f, or %.1f dB." % (later0, tot0, db(tot0))),
            (13.6, "Now turn the attenuator up by 20 dB. The later stages' noise counts 100 times more."),
            (17.2, "Now %.1f dB. The attenuator is for strong signals; its first 10 dB cost only 1 dB." % db(tot20))]
    # the chain
    yc, bw, bh = 62.0, 19.0, 10.5
    stages = [("antenna", 19.0, GREY), ("copper\nand parts", 41.0, fs.BLUE), ("first\namplifier", 63.0, fs.ORANGE), ("attenuator", 85.0, fs.AQUA),
              ("second\namplifier", 107.0, fs.AQUA), ("demodulator,\nbaseband", 131.0, fs.AQUA)]
    ax.plot([stages[0][1], stages[-1][1]], [yc, yc], color=fs.AXIS, lw=2.0, zorder=1)
    boxes = []
    for name, x, col in stages:
        w = bw + (4.0 if "demod" in name else 0.0)
        b = FancyBboxPatch((x - w / 2, yc - bh / 2), w, bh, boxstyle="round,pad=0,rounding_size=1.4", fc=fs.SURFACE, ec=fs.PANEL_EDGE, lw=1.6, zorder=4)
        ax.add_patch(b)
        boxes.append((b, col))
        label(ax, x, yc, name, size=T_NOTE)
    for x in (63.0, 107.0):
        label(ax, x, yc - bh / 2 - 2.6, "about × 100", size=T_NOTE, color=fs.INK2)
    att = label(ax, 85.0, yc - bh / 2 - 2.6, "", size=T_NOTE, color=fs.INK2)
    # the bar
    x0, k, yb, hb = 24.0, 17.0, 32.0, 9.0                                 # canvas units for one antenna's worth of noise
    label(ax, x0, yb + hb / 2 + 4.0, "noise, counted at the antenna jack in units of the antenna's own", size=T_NOTE, ha="left", color=fs.INK2)
    ax.plot([x0, x0 + 7.4 * k], [yb - hb / 2 - 0.6] * 2, color=fs.AXIS, lw=1.5, zorder=1)
    for v in range(0, 8):
        ax.plot([x0 + v * k] * 2, [yb - hb / 2 - 0.6, yb - hb / 2 - 1.6], color=fs.AXIS, lw=1.5, zorder=1)
        label(ax, x0 + v * k, yb - hb / 2 - 3.6, "%d" % v, size=T_NOTE, color=fs.INK2)
    segs = [Rectangle((x0, yb - hb / 2), 0, hb, fc=col, ec=fs.SURFACE, lw=1.5, zorder=5) for col in (GREY, fs.BLUE, fs.ORANGE, fs.AQUA)]
    for r in segs:
        ax.add_patch(r)
    ax.plot([x0 + 2 * k] * 2, [yb - hb / 2 - 0.6, yb + hb / 2 + 1.2], color=fs.INK, lw=1.5, ls=(0, (3, 3)), zorder=6)
    label(ax, x0 + 2 * k + 1.0, yb - hb / 2 - 7.2, "twice the antenna's noise: 3 dB, what the link budget allows", size=T_NOTE, ha="left", color=fs.INK2)
    ax.plot([x0 + 2 * k] * 2, [yb - hb / 2 - 6.0, yb - hb / 2 - 4.9], color=fs.INK2, lw=1.2, zorder=1)
    total = label(ax, x0 + 7.4 * k, yb + hb / 2 + 4.0, "", ha="right", weight="bold")
    fs.legend_row(c.fig, [(GREY, "the antenna's own", "box"), (fs.BLUE, "lost before the first amplifier", "box"), (fs.ORANGE, "the first amplifier", "box"),
                          (fs.AQUA, "every later stage", "box")], x=0.045, y=0.815, size=T_NOTE)
    c.footer("5.8 GHz, typical data-sheet noise, the chain as laid: sim/circuit/rx_noise.py. Friis's formula, drawn.")

    def draw(t):
        w = [ramp(t, 0.5, 1.0), before * ramp(t, 3.5, 1.0), first * ramp(t, 6.7, 1.0),
             later0 * ramp(t, 10.3, 1.0) + (later20 - later0) * ramp(t, 14.0, 2.6)]
        x = x0
        for r, v in zip(segs, w):
            r.set_x(x), r.set_width(v * k)
            x += v * k
        tot = sum(w)
        total.set_text("%.2f: a noise figure of %.1f dB" % (tot, db(tot)) if tot >= 0.999 else "")
        now = 0 if t < 3.2 else 1 if t < 6.4 else 2 if t < 10.0 else (3, 4, 5)
        for i, (b, col) in enumerate(boxes):
            on = (i == now) if isinstance(now, int) else (i in now)
            b.set_edgecolor(col if on else fs.PANEL_EDGE), b.set_linewidth(3.2 if on else 1.6)
        a20 = t >= 13.6
        att.set_text("20 dB" if a20 else "0 dB")
        att.set_color(fs.INK if a20 else fs.INK2), att.set_fontweight("bold" if a20 else "normal")
        c.caption(t, acts)

    c.run(draw, frames)


def levels(frames=None):
    """Gain staging on the receive chain's own numbers (sim/circuit/rx_levels.json and the slide t3_rx_levels's data): the weakest useful signal
    walks up the chain and ends 32 dB over the noise; the strongest clips the second amplifier unless the attenuator is turned up first."""
    import json
    L = json.load(open(os.path.join(ROOT, "sim", "circuit", "rx_levels.json")))
    D = json.load(open(os.path.join(ROOT, "sim", "circuit", "fig_t3_rx_levels.json")))
    weak, strong, noise, limit = D["weakest_dBm"], D["strongest_dBm"], D["noise_dBm"], D["limit_dBm"]
    gd, ga = 5.8, 20 * math.log10(402 / 222.0)                           # the demodulator's and the baseband amplifier's gain, as sim/circuit/figures.py

    def walk(pw, A):
        g = L["gains_dB"]["5.80"]["%g" % A]
        d = pw + g["U850 in"]
        return [pw, pw + g["U810 out"], pw + g["U820 out"], pw + g["U830 out"], d, d + gd, d + gd + ga]
    bad = walk(strong[0], 0)                                              # the strongest with the attenuator left at 0 dB
    assert max(abs(a - b) for a, b in zip(walk(weak[0], 0), weak)) < 0.01 and max(abs(a - b) for a, b in zip(walk(strong[0], 31.75), strong)) < 0.01
    assert bad[3] > limit[3] + 5 and all(v < lim for v, lim in zip(strong, limit)) and bad[1] < limit[1], (bad, limit)
    snr = weak[6] - noise[6]
    span = strong[0] - weak[0]

    c = Clip("levels", "Gain staging: between the noise and the ceiling",
             "Every stage has a level at which it clips. The attenuator keeps a strong signal under each of them.", 20.5, "computed", still=13.6)
    ax = c.ax
    assert 1.9e-6 < 10 ** (weak[0] / 10) < 2.4e-6 and abs(snr - 32.1) < 0.1      # "two millionths of a milliwatt"; the 3 x 3 grid's need
    acts = [(0.0, "The weakest useful signal: −%.0f dBm at the jack, two millionths of a milliwatt." % -weak[0]),
            (4.4, "Two amplifiers lift it. At the comparators it stands %.0f dB over the noise: just enough." % snr),
            (8.0, "A strong signal, −%.0f dBm, the same way: the second amplifier would have to give %.0f dBm." % (-strong[0], bad[3])),
            (11.6, "It cannot. It clips, and a clipped signal's levels mean nothing to the comparators."),
            (14.4, "So the attenuator is turned up first, by 32 dB. The signal passes under every ceiling."),
            (18.0, "Between the two: %.0f dB of input level, a factor of %s in power." % (span, "{:,}".format(int(round(10 ** (round(span) / 10), -4))).replace(",", " ")))]
    xa, xb = 34.0, 132.0
    X = lambda i: xa + (xb - xa) * i / 6.0                                # noqa: E731
    Y = lambda d: 21.5 + (d + 100.0) * (46.0 / 140.0)                     # noqa: E731
    names = ["antenna\njack", "first\namplifier", "attenuator", "second\namplifier", "pad and\nbalun", "demodulator", "comparators"]
    for i, nm in enumerate(names):
        label(ax, X(i), 17.2, nm, size=T_NOTE - 1, color=fs.INK2)
    for d in (-80, -40, 0, 40):
        ax.plot([xa - 4, xb + 4], [Y(d)] * 2, color=fs.GRID, lw=1.0, zorder=0.5)
        label(ax, xa - 5.2, Y(d), ("%+d dBm" % d).replace("-", "−") if d else "0 dBm", size=T_NOTE, color=fs.INK2, ha="right")
    for i, v in enumerate(limit):
        ax.plot([X(i) - 3.6, X(i) + 3.6], [Y(v)] * 2, color=fs.INK, lw=3.2, zorder=6, solid_capstyle="butt")
    ax.plot([X(i) for i in range(7)], [Y(v) for v in noise], color=GREY, lw=2.5, zorder=3)
    label(ax, X(6) + 3.0, Y(noise[6]), "noise", size=T_NOTE, ha="left")
    paths = {k: ax.plot([], [], color=col, lw=3.2, zorder=5, solid_joinstyle="round", solid_capstyle="round")[0]
             for k, col in (("weak", fs.BLUE), ("bad", fs.ORANGE), ("strong", fs.ORANGE))}
    paths["bad"].set_linestyle((0, (2.2, 1.6)))
    heads = {k: ax.plot([], [], "o", ms=11, color=col, mec=fs.SURFACE, mew=2, zorder=7)[0] for k, col in (("weak", fs.BLUE), ("bad", fs.ORANGE), ("strong", fs.ORANGE))}
    ends = {k: label(ax, X(6) + 3.0, 0, "", size=T_NOTE, ha="left") for k in ("weak", "strong")}
    clip_ring, = ax.plot([], [], "o", ms=26, mfc="none", mec=fs.CRIT, mew=3, zorder=8)
    clip_txt = label(ax, X(3) + 4.6, Y(limit[3]) + 4.4, "", size=T_NOTE, ha="left", weight="bold")
    att = label(ax, X(2), Y(-94), "", size=T_NOTE, weight="bold")
    need = ax.annotate("", (X(6) - 2.2, Y(noise[6]) + 0.6), (X(6) - 2.2, Y(weak[6]) - 0.6), arrowprops=dict(arrowstyle="<->", color=fs.INK, lw=1.6, shrinkA=0, shrinkB=0), zorder=8)
    need_txt = label(ax, X(6) - 3.4, Y((noise[6] + weak[6]) / 2), "", size=T_NOTE, ha="right")
    rng = ax.annotate("", (X(0) - 2.4, Y(weak[0]) + 0.6), (X(0) - 2.4, Y(strong[0]) - 0.6), arrowprops=dict(arrowstyle="<->", color=fs.INK, lw=1.6, shrinkA=0, shrinkB=0), zorder=8)
    rng_txt = label(ax, X(0) + 1.6, Y((weak[0] + strong[0]) / 2), "", size=T_NOTE, ha="left", weight="bold")
    fs.legend_row(c.fig, [(fs.INK, "where a stage clips, or its limit", "line"), (fs.BLUE, "the weakest signal", "line"), (fs.ORANGE, "the strongest", "line"),
                          (GREY, "noise", "line")], x=0.045, y=0.815, size=T_NOTE)
    c.footer("Peak levels at 5.8 GHz, the chain as laid; noise in the link budget's 200 MHz. sim/circuit/rx_levels.py, rx_noise.py")

    def part(vals, f):
        """the path up to fraction f of the way along the six steps"""
        f = min(1.0, max(0.0, f)) * 6.0
        n = int(f)
        xs, ys = [X(i) for i in range(n + 1)], [Y(vals[i]) for i in range(n + 1)]
        if n < 6:
            xs.append(X(f)), ys.append(Y(vals[n] + (vals[n + 1] - vals[n]) * (f - n)))
        return xs, ys

    def draw(t):
        fw = (t - 0.8) / 5.2
        xs, ys = part(weak, fw) if t >= 0.8 else ([], [])
        paths["weak"].set_data(xs, ys), heads["weak"].set_data(xs[-1:], ys[-1:])
        ends["weak"].set_position((X(6) + 3.0, Y(weak[6]))), ends["weak"].set_text("weakest" if fw >= 1 else "")
        need.set_visible(fw >= 1), need_txt.set_text("%.0f dB" % snr if fw >= 1 else "")
        fb = (t - 8.4) / 3.0 * 0.5                                       # as far as the second amplifier: half the way
        show_bad = 8.4 <= t < 14.4
        xs, ys = part(bad, min(fb, 0.5)) if show_bad else ([], [])
        paths["bad"].set_data(xs, ys), heads["bad"].set_data(xs[-1:], ys[-1:])
        hit = show_bad and fb >= 0.5
        clip_ring.set_data([X(3)] if hit else [], [Y(limit[3])] if hit else [])
        clip_txt.set_text("clips here" if hit else "")
        fg = (t - 14.9) / 2.6
        xs, ys = part(strong, fg) if t >= 14.9 else ([], [])
        paths["strong"].set_data(xs, ys), heads["strong"].set_data(xs[-1:], ys[-1:])
        ends["strong"].set_position((X(6) + 3.0, Y(strong[6]))), ends["strong"].set_text("strongest" if fg >= 1 else "")
        att.set_text("" if t < 8.0 else "at 0 dB" if t < 14.4 else "turned up by 32 dB")
        both = t >= 18.0
        rng.set_visible(both), rng_txt.set_text("%.0f dB" % span if both else "")
        c.caption(t, acts)

    c.run(draw, frames)


def cancel(frames=None):
    """How a match is made: a second small reflection, as tall as the first and upside down, so that nothing goes back. A steady wave, so phasors do: the pad sends
    back r1 of the wave, the second part r2 from a little further on, and what runs up the cable is their sum. The numbers at the end are the 3D solves of this
    card's receive front with the parts it had (100 pF, 18 nH) and has (1.5 pF, 2.7 nH), sim/field/chain_check_result.json at 5.8 GHz."""
    import json
    sec = json.load(open(os.path.join(ROOT, "sim", "field", "chain_check_result.json")))["sections"]
    was, now = (100.0 * 10 ** (np.interp(5.8, sec[k]["f_ghz"], sec[k][q]["s11_db"]) / 10.0) for k, q in (("rx_100p", "field_90_100p"), ("rx", "field_90")))
    assert was > 3.0 * now, (was, now)
    assert 9.5 < was < 10.5 and 1.5 < now < 2.5, (was, now)                # the caption says 10 and 2
    c = Clip("cancel", "One reflection can cancel another",
             "A part on a line sends some of the wave back. A second one, chosen well, sends back the opposite.", 30.0, still=17.6)
    ax = c.ax
    xa, xb, x1, x2, lam = 40.0, 122.0, 74.0, 90.0, 24.0
    y0, yr = 60.0, (44.0, 33.5, 21.0)
    A, B = 4.2, 3.0                                                       # heights on the picture: the wave, and what the pad sends back (the same scale would be 1.1)
    acts = [(0.0, "A wave comes in from the antenna's cable. At a pad that is too wide, some of it turns back."),
            (5.0, "A second small part, a little further on, sends some back too. On the way out the two add."),
            (10.0, "Now choose the second part so that its echo is as tall as the first, but crest on trough."),
            (15.6, "Together they are nothing. No wave goes back up the cable, and all of it goes on."),
            (20.2, "On this card several echoes made 10 %. New values for two parts leave 2 %."),
            (25.0, "The coating on a camera lens does this to light: its echo cancels the echo of the glass.")]
    ax.add_patch(Rectangle((xa, y0 - 1.3), xb - xa, 2.6, fc="#e9c9a0", ec="none", zorder=2))
    ax.add_patch(Rectangle((x1 - 1.6, y0 - 3.4), 3.2, 6.8, fc="#d9a765", ec="none", zorder=3))
    second = Rectangle((x2 - 1.6, y0 - 3.4), 3.2, 6.8, fc=fs.VIOLET, ec="none", zorder=3, alpha=0)
    ax.add_patch(second)
    label(ax, LEFT, y0, "on the line", ha="left", weight="bold")
    label(ax, xa - 1.5, y0, "from the\nantenna", size=T_NOTE, ha="right", color=fs.INK2)
    label(ax, xb + 1.5, y0, "to the\namplifier", size=T_NOTE, ha="left", color=fs.INK2)
    label(ax, x1, y0 - 6.6, "a pad", size=T_NOTE)
    sec_txt = label(ax, x2, y0 - 6.6, "", size=T_NOTE)
    right = label(ax, 112.0, y0 + 7.4, "", size=T_NOTE)
    names = [label(ax, LEFT, y, "", size=T_LAB, ha="left") for y in yr]
    ins, = ax.plot([], [], color=fs.BLUE, lw=3.0, zorder=5)
    outs = [ax.plot([], [], color=q, lw=3.0, zorder=5)[0] for q in (fs.ORANGE, fs.VIOLET, fs.INK)]
    base = [ax.plot([xa, x1], [y, y], color=fs.AXIS, lw=1.2, zorder=1, alpha=0)[0] for y in yr]
    arrows = [ax.annotate("", (xa - 5.0, y), (xa - 0.8, y), arrowprops=dict(arrowstyle="-|>", lw=2.0, color=fs.INK2), alpha=0) for y in yr]
    bars = [label(ax, LEFT, 45.0, "sent back by this card's receive input, of the power that comes in", size=T_LAB, ha="left", weight="bold")]
    for y, name, x, col, t0 in ((36.0, "100 pF and 18 nH", was, fs.ORANGE, 0.0), (24.5, "1.5 pF and 2.7 nH", now, fs.BLUE, 0.0)):
        bars += [label(ax, LEFT, y, name, size=T_LAB, ha="left"), ax.add_patch(Rectangle((48.0, y - 3.0), 7.5 * x, 6.0, fc=col, ec="none", zorder=3)), label(ax, 48.0 + 7.5 * x + 2.0, y, "%.0f %%" % x, size=28, ha="left", weight="bold")]
    c.footer("The echoes are drawn larger than they are. Percentages: 3D field solves of this card's receive input at 5.8 GHz.")
    xs, xr = np.linspace(xa, xb, 900), np.linspace(xa, x1 - 1.6, 420)
    k, w = 2 * np.pi / lam, 2 * np.pi / 1.5                               # a crest passes every second and a half

    def draw(t):
        two = ramp(t, 5.4, 1.2)
        tune = ramp(t, 10.6, 3.6)
        lost = 0.22 * (1.0 - tune)                                       # what turned back is missing further on (drawn larger than it is, as the echoes are)
        past = np.clip((xs - x1 + 1.6) / 3.2, 0.0, 1.0)
        ins.set_data(xs, y0 + A * (1.0 - lost * past) * np.sin(w * t - k * (xs - xa)))
        right.set_text("" if t < 2.0 else "some is missing" if tune < 0.05 else "" if tune < 0.98 or t > 20.2 else "all of it")
        second.set_alpha(two)
        sec_txt.set_text("" if t < 5.4 else "a second part, any size" if t < 10.6 else "being chosen" if t < 14.2 else "the right one")
        sec_txt.set_position((x2 + (6.0 if t < 10.6 and t >= 5.4 else 3.0 if t >= 10.6 else 0.0), y0 - 6.6))
        ph1 = np.pi * 0.5                                                 # a capacitance to ground sends back a wave a quarter turn late
        path = lambda xp: w * t - k * (xp - xa) - k * (xp - xr)           # noqa: E731  there, and back to xr
        e1 = B * np.sin(path(x1) - ph1)
        want = ph1 + np.pi - 2 * k * (x2 - x1)                            # crest on trough: its own phase makes up for the longer way
        ph2 = want + (1.0 - tune) * 1.9
        a2 = B * (0.45 + 0.55 * tune) * two
        e2 = a2 * np.sin(path(x2) - ph2)
        gone = 1.0 - ramp(t, 20.0, 0.5)                                   # the echoes of the idea make room for the numbers of the card
        on = (ramp(t, 1.2, 1.2) * gone, two * gone, ramp(t, 7.2, 1.0) * gone)
        for ln, y, e, o in zip(outs, yr, (e1, e2, e1 + e2), on):
            ln.set_data(xr, y + e), ln.set_alpha(o)
        for b, a, o in zip(base, arrows, on):
            b.set_alpha(o), a.set_alpha(o), a.arrow_patch.set_alpha(o)
        for n, s, o in zip(names, ("sent back by\nthe pad", "sent back by\nthe second", "both together"), on):
            n.set_text(s), n.set_alpha(o)
        for k_, o in enumerate(bars):
            o.set_alpha(ramp(t, 22.4 if k_ > 3 else 20.5, 0.6))
        c.caption(t, acts)

    c.run(draw, frames)


def launchwave(frames=None):
    """The 3D field solve of the antenna jack, set moving: the electric field at 5.8 GHz in the two planes of slide t3_07_field (the side cut through
    the pin, and the plane just over the top copper), drawn at each instant as the solve's complex field times exp(j w t). Shown is the field's
    part that points away from the centre conductor, so one colour is one half of the wave's cycle wherever it is. The field is
    sim/launch/el_field8_5p8GHz.npz, kept from the solve's own dump (sim/launch/endlaunch.py --dump, the launch without In1's strip at the edge)."""
    from matplotlib.colors import LinearSegmentedColormap
    sys.path.insert(0, os.path.join(ROOT, "sim", "launch"))
    sys.path.insert(0, os.path.join(ROOT, "gen"))
    import endlaunch as E
    import launch_geom as LG
    d = np.load(os.path.join(ROOT, "sim", "launch", "el_field8_5p8GHz.npz"))
    c = Clip("launchwave", "The wave leaves the cable and takes to the board",
             "The antenna jack at 5.8 GHz, solved in 3D. The picture is 11 mm long; a wavelength is 28 mm.", 25.0, "simulated", still=1.0)
    fig = c.fig
    period = 5.0                                                          # seconds of film for one cycle of 172 ps: the clip loops whole
    acts = [(0.0, "A 5.8 GHz wave comes down the cable, in the insulation between its pin and its shell."),
            (6.2, "The pin lies soldered on a pad at the board's edge. The field moves over into the board."),
            (12.4, "Under the pad the inner layers are cut away: a wide pad close to ground is a capacitor."),
            (18.7, "A 0.30 mm line carries it on. 98 % of the power crosses here; 99.9 % in the final version.")]
    cmap = LinearSegmentedColormap.from_list("away", [fs.BLUE, "#ffffff", fs.ORANGE])
    METAL = dict(facecolor="#b4b8be", edgecolor=fs.INK, linewidth=1.0, zorder=3)
    X0, X1, ZL, YL = -3.0, 8.3, (-0.6, 3.9), (-3.0, 3.0)
    zc = E.Z_F + E.PIN_D / 2
    ri, ro = E.COAX["d_inner"] / 2, E.COAX["d_outer"] / 2
    g_pad = E.PITCH - (E.PAD_W + E.GPAD_W) / 2
    wide = 0.43
    lab = dict(fontsize=fs.T_MIN, color=fs.INK, zorder=4, bbox=dict(boxstyle="round,pad=0.18", facecolor="#ffffffd8", edgecolor="none"))
    # the part of the field that points away from the centre conductor: up above it and down below it in the side cut, outward in the plan
    u, v = d["E_xz_u"], d["E_xz_v"]
    side = d["E_xz_ez"] * np.sign(v[None, :] - np.where(u[:, None] < E.PIN_LEN, zc, E.Z_F + 0.02))
    u2, v2 = d["E_xy_u"], d["E_xy_v"]
    plan = d["E_xy_ey"] * np.sign(v2[None, :])
    step = np.unwrap(np.angle(d["E_xz_ez"][:, int(np.argmin(abs(v - (E.Z_F - 0.1))))]))
    i5, i8 = int(np.argmin(abs(u - 5.0))), int(np.argmin(abs(u - 8.0)))
    lam = 360.0 * (u[i8] - u[i5]) / -np.degrees(step[i8] - step[i5])
    assert 26.0 < lam < 31.0, lam                                         # the wave runs toward +x, 28 mm a cycle on the line
    meshes = []
    for i, (title, uu, vv, f, lim) in enumerate((("From the side, through the pin", u, v, side, ZL), ("From above, just over the top copper", u2, v2, plan, YL))):
        h = wide * (lim[1] - lim[0]) / (X1 - X0) * 16 / 9
        ax = fig.add_axes([0.06 + i * 0.485, 0.725 - h, wide, h])
        U, V = np.meshgrid(uu, vv, indexing="ij")
        f = f / np.percentile(abs(f), 99)
        pc = ax.pcolormesh(U, V, np.zeros(U.shape), cmap=cmap, vmin=-1, vmax=1, shading="gouraud", rasterized=True, zorder=1)
        meshes.append((pc, f))
        ax.set_aspect("equal"), ax.grid(False)
        ax.set_xlim(X0, X1), ax.set_ylim(*lim)
        ax.set_xticks([-2, 0, 2, 4, 6, 8]), ax.set_xlabel("mm from the board's edge")
        ax.set_yticks([0, 2] if i == 0 else [-2, 0, 2]), ax.set_ylabel("mm")
        ax.axvline(0, color=fs.INK2, lw=1.2, ls=(0, (4, 3)), zorder=2)
        ax.text(0.0, 1.03, title, transform=ax.transAxes, fontsize=fs.T_BODY, fontweight="bold", color=fs.INK, ha="left", va="bottom")
        if i == 0:                                                        # the metal, as on slide t3_07_field
            ax.add_patch(Rectangle((uu.min(), zc - ri), -uu.min(), 2 * ri, **METAL))
            ax.add_patch(Rectangle((-0.05, E.Z_F), E.PIN_LEN + 0.05, E.PIN_D, **METAL))
            for z0 in (zc + ro, zc - ro):
                ax.plot([uu.min(), 0], [z0, z0], color=fs.INK, lw=1.2, zorder=3)
            for _, z in E.LF.PLANES:
                ax.plot([E.PAD_LEN, uu.max()], [z, z], color=fs.INK, lw=1.0, zorder=3)
            ax.plot([0.0, uu.max()], [E.Z_F, E.Z_F], color=fs.INK, lw=1.8, zorder=3)
            ax.plot([0.3, uu.max()], [E.Z_B, E.Z_B], color=fs.INK, lw=1.2, zorder=3)
            ax.text(-1.5, zc, "cable's pin", ha="center", va="center", **lab)
            ax.text(1.9, zc, "pin on its pad", ha="center", va="center", **lab)
            ax.text(2.1, 0.62, "inner planes cut away", ha="center", va="center", **lab)
            ax.text(6.3, 3.2, "the board's line", ha="center", va="center", **lab)
            ax.annotate("", (6.3, E.Z_F + 0.12), (6.3, 2.85), arrowprops=dict(arrowstyle="-", color=fs.INK2, lw=1.2), zorder=4)
        else:
            hw0, hw1 = E.PAD_W / 2 + g_pad, E.LINE_W / 2 + E.LINE_GAP
            x2, x3, xe = E.PAD_LEN, E.PAD_LEN + LG.TAPER, uu.max()
            ax.add_patch(Polygon([(0, -E.PAD_W / 2), (x2, -E.PAD_W / 2), (x3, -E.LINE_W / 2), (xe, -E.LINE_W / 2),
                                  (xe, E.LINE_W / 2), (x3, E.LINE_W / 2), (x2, E.PAD_W / 2), (0, E.PAD_W / 2)], **METAL))
            for sy in (-1, 1):
                ax.plot([0.3, x2, x3, xe], [sy * hw0, sy * hw0, sy * hw1, sy * hw1], color=fs.INK, lw=1.2, zorder=3)
            ax.add_patch(Rectangle((X0, YL[0]), -X0, YL[1] - YL[0], facecolor=fs.PANEL, edgecolor="none", zorder=1.5))   # the solve kept 1.2 mm of it only
            ax.text(X0 / 2, 0, "jack\nand cable", ha="center", va="center", fontsize=fs.T_MIN, color=fs.INK, zorder=4)
            ax.text(2.1, 0, "pad", ha="center", va="center", **lab)
            ax.text(6.3, -1.35, "50 ohm line", ha="center", va="center", **lab)
            ax.text(2.1, 2.52, "ground on the top layer", ha="center", va="center", **lab)
    fs.legend_row(fig, [(fs.ORANGE, "field pointing away from the centre conductor", "box"), (fs.BLUE, "pointing toward it", "box")], x=0.045, y=0.835, size=T_NOTE)
    c.footer("Shown: the first version, where 2 % of the power returns. The final one has a strip of ground on layer 2: 0.13 %.")

    def draw(t):
        w = np.exp(2j * np.pi * t / period)
        for pc, f in meshes:
            a = np.real(f * w)
            pc.set_array((np.sign(a) * np.sqrt(np.minimum(abs(a), 1.0))).ravel())
        c.caption(t, acts)

    c.run(draw, frames)


def turns(frames=None):
    """One antenna each and one carrier: the stations take turns (Tutorial 2, section 11: sim/twtt/revc/figures.json's t2_tdd_slots, 1 km and 20 us).
    A sends for its turn; its front needs 3.3 us to reach B and its tail as long again after A has stopped; then B's switch and modulator take
    0.27 us and B answers, on the same carrier, over the same path. To scale in time: a second of film is 2.4 us. The ripples are not to scale
    (at 5.25 GHz the carrier turns 105 000 times in a turn)."""
    import json
    d = json.load(open(os.path.join(ROOT, "sim", "twtt", "revc", "figures.json")))["t2_tdd_slots"]
    slot, fly, gap = d["slot_us"], d["flight_us"], d["guard_us"]          # microseconds; the gap is the flight and the settling
    sw = gap - fly
    assert abs(sw - 0.27) < 0.005 and abs(fly - 3.3356) < 0.001 and d["distance_m"] == 1000
    b0 = slot + gap                                                       # B's turn starts here
    end = b0 + slot + gap                                                 # and A's next one here
    c = Clip("turns", "One antenna, one carrier: the stations take turns",
             "Both directions then cross the same antennas, cables and air: what delays one delays the other.", 20.5, still=15.0)
    ax = c.ax
    rate = 2.4                                                            # microseconds a second of film
    xa, xb, yw = 28.0, 132.0, 56.0
    acts = [(0.0, "Two stations a kilometre apart, one antenna each, one carrier. A sends; B listens."),
            (2.6, "For the rest of A's turn of 20 µs, its marks and messages arrive at B, 3.3 µs after they left."),
            (slot / rate, "A stops. The last of its wave is still in the air, so B goes on listening for 3.3 µs."),
            (b0 / rate + 0.1, "B's switch and modulator settle in 0.27 µs, and B answers. The same way back."),
            (13.2, "Because the path is the same both ways, its delay drops out of the clocks' comparison."),
            ((b0 + slot) / rate, "And over again. Each change of turns costs one flight time.")]
    dish(ax, xa - 5.0, yw, 1)
    dish(ax, xb + 5.0, yw, -1)
    label(ax, xa - 9.0, yw + 11.5, "station A", weight="bold")
    label(ax, xb + 9.0, yw + 11.5, "station B", weight="bold")
    sa, sb = label(ax, xa - 9.0, yw - 20.5, "", size=T_NOTE), label(ax, xb + 9.0, yw - 20.5, "", size=T_NOTE)
    wa, = ax.plot([], [], color=fs.BLUE, lw=2.6, zorder=5)
    wb, = ax.plot([], [], color=fs.ORANGE, lw=2.6, zorder=5)
    label(ax, (xa + xb) / 2, yw + 9.0, "1 km: 3.3 µs at the speed of light", size=T_NOTE, color=fs.INK2)
    ax.annotate("", (xb - 1, yw + 6.4), (xa + 1, yw + 6.4), arrowprops=dict(arrowstyle="<->", color=fs.INK2, lw=1.4, shrinkA=0, shrinkB=0), zorder=2)
    # the two turns on a time line
    x0, x1, yt, ht = 24.0, 136.0, 24.5, 5.0
    T = lambda u: x0 + (x1 - x0) * u / end                                # noqa: E731
    for u0, col, who in ((0.0, fs.BLUE_WASH, "A sends"), (b0, fs.ORANGE_WASH, "B sends")):
        ax.add_patch(Rectangle((T(u0), yt - ht / 2), T(slot) - T(0), ht, fc=col, ec="none", zorder=1))
        ax.add_patch(Rectangle((T(u0 + slot), yt - ht / 2), T(gap) - T(0), ht, fc="#c9ced6", ec="none", zorder=2))
        label(ax, T(u0 + slot / 2), yt, who, size=T_NOTE)
        label(ax, T(u0 + slot + gap / 2), yt + ht / 2 + 2.6, "%.1f µs" % gap, size=T_NOTE, color=fs.INK2)
    for u in (0, 10, 20, 30, 40):
        ax.plot([T(u)] * 2, [yt - ht / 2, yt - ht / 2 - 1.0], color=fs.AXIS, lw=1.5, zorder=1)
        label(ax, T(u), yt - ht / 2 - 3.0, "%d µs" % u if u else "0", size=T_NOTE, color=fs.INK2)
    head, = ax.plot([], [], color=fs.INK, lw=2.4, zorder=6)
    xs = np.linspace(xa, xb, 900)
    k_path = (xb - xa) / fly                                              # canvas units a microsecond of flight

    def wave(t_us, start, stop, sense, phase):
        """the part of a burst sent from `start` to `stop` (microseconds) that is in the air at t_us, going in +x (sense 1) or -x"""
        d = (xs - xa) if sense > 0 else (xb - xs)                         # distance from the sender, canvas units
        sent = t_us - d / k_path                                          # when this piece of the wave left the antenna
        on = (sent >= start) & (sent <= stop)
        y = yw + 2.6 * np.sin(2 * np.pi * (d - k_path * t_us * 0.35) / 3.2 + phase)
        return xs[on], y[on]

    def draw(t):
        u = t * rate
        wa.set_data(*wave(u, 0.0, slot, 1, 0.0) if u < end else wave(u, end, end + slot, 1, 0.0))
        wb.set_data(*wave(u, b0, b0 + slot, -1, 1.0))
        a_on, b_on = u < slot or u >= end, b0 <= u < b0 + slot
        a_hears, b_hears = b0 + fly <= u < b0 + slot + fly, fly <= u < slot + fly
        sa.set_text("sending" if a_on else "listening" if a_hears else "nothing arrives yet" if u < b0 + slot else "settling")
        sb.set_text("sending" if b_on else "listening" if b_hears else "settling" if slot + fly <= u < b0 else "nothing arrives yet")
        head.set_data([T(min(u, end))] * 2, [yt - ht / 2 - 1.2, yt + ht / 2 + 1.2])
        c.caption(t, acts)

    c.footer("Drawn for 1 km and turns of 20 µs, to scale in time. The ripples are not: the carrier turns 105 000 times in one turn.")
    c.run(draw, frames)


def table(frames=None):
    """What the FPGA does on the fast path: a look-up table and nothing else. Four wires from the comparators (the 3 x 3 grid: two thresholds an
    axis) address one of nine cells; the cell says how many of the four transmit wires an axis are high (idle: two and two, as in the modulate clip;
    here the table sends back the point it heard). The outputs follow 3.2 ns after the inputs, the FPGA leg of sim/concept/latency.json; one second
    of the clip is one nanosecond while that runs."""
    import json
    legs = {r[0]: r[2] for r in json.load(open(os.path.join(ROOT, "sim", "concept", "latency.json")))["legs"]}
    t_fpga = [v for k, v in legs.items() if "FPGA" in k]
    assert len(t_fpga) == 1 and abs(t_fpga[0] - 3.2) < 0.05, legs
    t_fpga = t_fpga[0]
    c = Clip("table", "Inside the FPGA: a table, not a program",
             "Each output wire is a fixed function of the input wires. No clock: the inputs flip, the outputs follow.", 19.0, still=11.6)
    ax = c.ax
    t_in, t_back = 7.4, 14.0                                              # the message's edges at the input pins
    acts = [(0.0, "Four wires come in from the comparators. Their pattern says which window the signal is in."),
            (3.6, "The FPGA holds a table: for each pattern, how many transmit wires to set high."),
            (7.2, "A message arrives. Two input wires flip, and another cell of the table is addressed."),
            (10.4, "%s ns later the output wires have followed. Nothing was clocked, so nothing waited." % tenth(t_fpga)),
            (14.0, "The message ends, and the wires go back the same way."),
            (16.9, "A new protocol is a new table. The board, and its nanoseconds, stay as they are.")]
    # inputs
    xi, ys_in = 14.0, [62.0, 55.0, 43.0, 36.0]
    names = ["I above ½", "I above 1½", "Q above −½", "Q above +½"]
    label(ax, LEFT, 69.5, "in: four comparators", ha="left", weight="bold")
    lamps_in = []
    for y, nm in zip(ys_in, names):
        lamps_in.append(ax.plot([xi], [y], "o", ms=17, mfc=fs.SURFACE, mec=fs.BLUE if nm[0] == "I" else fs.ORANGE, mew=2.6, zorder=6)[0])
        label(ax, xi + 3.6, y, nm, size=T_NOTE, ha="left")
        ax.plot([xi + 22.0, 43.5], [y, y], color=fs.AXIS, lw=1.5, zorder=1)
    ax.plot([43.5, 43.5], [ys_in[-1], ys_in[0]], color=fs.AXIS, lw=1.5, zorder=1)          # all four together choose the cell
    ax.annotate("", (49.8, 51.0), (43.5, 51.0), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    # the table: columns are I's window, rows Q's
    x0, y0, cw, ch = 60.0, 30.0, 16.0, 10.5
    label(ax, x0 + 1.5 * cw, 69.5, "the table: wires to set high, on I and on Q", weight="bold")
    cells = {}
    for i in range(3):
        label(ax, x0 + (i + 0.5) * cw, y0 + 3 * ch + 2.4, "I = %d" % i, size=T_NOTE, color=fs.INK2)
        for q in (-1, 0, 1):
            r = Rectangle((x0 + i * cw, y0 + (q + 1) * ch), cw, ch, fc=fs.SURFACE, ec=fs.PANEL_EDGE, lw=1.5, zorder=3)
            ax.add_patch(r)
            cells[(i, q)] = (r, label(ax, x0 + (i + 0.5) * cw, y0 + (q + 1.5) * ch, "%d and %d" % (i + 1, q + 2), size=T_NOTE))
    for q in (-1, 0, 1):
        label(ax, x0 - 1.6, y0 + (q + 1.5) * ch, "Q = %s" % ("+1" if q > 0 else "−1" if q < 0 else "0"), size=T_NOTE, color=fs.INK2, ha="right")
    # outputs
    label(ax, 153.0, 69.5, "out: eight wires", ha="right", weight="bold")
    lamps_out = {}
    for k, (ax_name, x) in enumerate((("I", 128.0), ("Q", 143.0))):
        label(ax, x, y0 + 3 * ch + 2.4, "to %s" % ax_name, size=T_NOTE, color=fs.INK2)
        lamps_out[ax_name] = [ax.plot([x], [y0 + 4.0 + 7.8 * j], "o", ms=17, mfc=fs.SURFACE, mec=fs.BLUE if ax_name == "I" else fs.ORANGE, mew=2.6, zorder=6)[0] for j in range(4)]
    for y in (y0 + 0.9 * ch, y0 + 2.1 * ch):
        ax.plot([x0 + 3 * cw + 2.0, 121.0], [y, y], color=fs.AXIS, lw=1.5, zorder=1)
    # the time through the FPGA
    xb0, xb1, yb = x0, x0 + 3 * cw, 21.5
    ax.add_patch(Rectangle((xb0, yb - 1.1), xb1 - xb0, 2.2, fc=fs.PANEL, ec="none", zorder=1))
    bar = Rectangle((xb0, yb - 1.1), 0, 2.2, fc=fs.INK2, ec="none", zorder=2)
    ax.add_patch(bar)
    bar_txt = label(ax, xb1 + 2.0, yb, "", size=T_NOTE, ha="left")
    label(ax, xb0 - 1.6, yb, "pin to pin", size=T_NOTE, ha="right", color=fs.INK2)
    c.footer("3 x 3 grid: two thresholds an axis, nine cells; the 5 x 5: four and 25. The %s ns is an estimate (sim/concept/latency.json)." % tenth(t_fpga))

    def draw(t):
        msg_in = t_in <= t < t_back                                       # at the input pins
        msg_out = t_in + t_fpga <= t < t_back + t_fpga                    # at the output pins
        i, q = (2, 1) if msg_in else (1, 0)
        for lamp, on in zip(lamps_in, (i >= 1, i >= 2, q >= 0, q >= 1)):
            lamp.set_markerfacecolor(lamp.get_markeredgecolor() if on else fs.SURFACE)
        for key, (r, txt) in cells.items():
            hot = key == (i, q) and t >= 3.6
            r.set_facecolor(fs.YELLOW_WASH if hot else fs.SURFACE), r.set_edgecolor(fs.INK if hot else fs.PANEL_EDGE), r.set_linewidth(2.6 if hot else 1.5)
            r.set_zorder(4 if hot else 3), txt.set_fontweight("bold" if hot else "normal")
        oi, oq = (3, 3) if msg_out else (2, 2)
        for name, n in (("I", oi), ("Q", oq)):
            for j, lamp in enumerate(lamps_out[name]):
                lamp.set_markerfacecolor(lamp.get_markeredgecolor() if j < n else fs.SURFACE)
        since = min(t - t_in, t - t_back if t >= t_back else 9e9)
        f = min(1.0, max(0.0, since / t_fpga)) if t >= t_in else 0.0
        bar.set_width((xb1 - xb0) * f)
        bar_txt.set_text("" if t < t_in else "%s ns" % tenth(min(since, t_fpga)))
        c.caption(t, acts)

    c.run(draw, frames)


def average(frames=None):
    """Why noise is not what limits a clock comparison. Each mark is read with 14 ps of noise (sim/twtt/revc, 38 dB); the mean of N marks is good to
    14 ps / sqrt(N): 1.4 ps after a millisecond (100 marks), 0.05 ps after a second. A fixed error, the same in every mark, is not touched: the
    pile is drawn 8 ps from the truth, inside the 5 to 15 ps that reflections give when each direction has its own carrier (the slide's band)."""
    import json
    d = json.load(open(os.path.join(ROOT, "sim", "twtt", "revc", "figures.json")))["t2_precision_vs_averaging"]
    one, rate, fixed = d["one_mark_ps"], 1e5, 8.0
    assert abs(d["marks_ps"][0] - one / math.sqrt(rate * d["T_s"][0])) < 1e-3 and d["reflections_two_carriers_indoors_ps"][0] < fixed < d["reflections_two_carriers_indoors_ps"][1]
    assert round(one) == 14
    c = Clip("average", "Noise averages away; a fixed error does not",
             "100 000 marks a second, each read to 14 ps. Their mean improves as the square root of their number.", 21.0, evidence="simulated", still=16.6)
    ax = c.ax
    acts = [(0.0, "Each mark's arrival is read with noise: 14 ps. One mark alone is only that good."),
            (2.6, "Marks pile up. The pile stays 14 ps wide, but its middle is known better and better."),
            (7.2, "100 marks, one millisecond: good to 1.4 ps. A hundred times the marks, ten times better."),
            (10.0, "And so on down the line: every hundredfold in time buys a factor of ten."),
            (12.8, "100 000 marks, one second: 0.05 ps. Noise alone would go on shrinking."),
            (15.2, "But the middle is not the truth. An echo delays every mark alike, here by 8 ps."),
            (17.9, "No amount of averaging sees that. Such errors must be designed out, or measured.")]
    rng = np.random.default_rng(7)
    draws = fixed + one * rng.standard_normal(100000)
    csum = np.cumsum(draws)
    # the pile
    x0, x1, yb, lim = 11.0, 73.0, 27.0, 50.0
    X = lambda v: x0 + (x1 - x0) * (v + lim) / (2 * lim)                  # noqa: E731
    edges = np.linspace(-lim, lim, 41)
    bars = [Rectangle((X(e) + 0.12, yb), X(edges[1]) - X(edges[0]) - 0.24, 0.0, fc=fs.BLUE, ec="none", zorder=3) for e in edges[:-1]]
    for b in bars:
        ax.add_patch(b)
    ax.plot([x0, x1], [yb, yb], color=fs.AXIS, lw=1.5, zorder=2)
    for v in (-40, -20, 0, 20, 40):
        ax.plot([X(v)] * 2, [yb, yb - 1.0], color=fs.AXIS, lw=1.5, zorder=2)
        label(ax, X(v), yb - 3.0, "%+d" % v if v else "0", size=T_NOTE, color=fs.INK2)
    label(ax, (x0 + x1) / 2, yb - 7.0, "error of one mark's time, picoseconds", size=T_NOTE, color=fs.INK2)
    label(ax, LEFT, 71.0, "the marks", ha="left", weight="bold")
    count = label(ax, x1, 71.0, "", size=T_NOTE, ha="right")
    mean_line, = ax.plot([], [], color=fs.INK, lw=2.4, zorder=6)
    brack, = ax.plot([], [], color=fs.INK, lw=2.4, zorder=6, solid_capstyle="butt")
    mean_txt = label(ax, 0, 66.3, "", size=T_NOTE)
    truth, = ax.plot([X(0)] * 2, [yb, 61.5], color=fs.INK2, lw=1.8, ls=(0, (5, 4)), zorder=5, alpha=0)
    truth_txt = label(ax, X(0) - 1.4, 60.0, "the truth", size=T_NOTE, ha="right", color=fs.INK2)
    # the mean's error against the time spent
    px0, px1, py0, py1 = 96.0, 150.0, 27.0, 64.0
    NX = lambda n: px0 + (px1 - px0) * math.log10(n) / 5.0               # noqa: E731
    EY = lambda e: py0 + (py1 - py0) * (math.log10(e) + 2.0) / 3.5        # noqa: E731   0.01 to 31.6 ps
    label(ax, px0 - 9.0, 71.0, "how well the middle is known", ha="left", weight="bold")
    for (lo, hi), col, txt in ((d["reflections_two_carriers_indoors_ps"], fs.VIOLET_WASH, "echoes, two carriers"), (d["one_degree_one_module_ps"], fs.YELLOW_WASH, "1 °C in one card")):
        ax.add_patch(Rectangle((px0, EY(lo)), px1 - px0, EY(hi) - EY(lo), fc=col, ec="none", zorder=1))
        label(ax, px1 - 1.0, (EY(lo) + EY(hi)) / 2, txt, size=T_NOTE, ha="right")
    ax.plot([px0, px0, px1], [py1, py0, py0], color=fs.AXIS, lw=1.5, zorder=2)
    for e, txt in ((10, "10 ps"), (1, "1 ps"), (0.1, "0.1 ps"), (0.01, "0.01 ps")):
        ax.plot([px0 - 1.0, px0], [EY(e)] * 2, color=fs.AXIS, lw=1.5, zorder=2)
        label(ax, px0 - 1.8, EY(e), txt, size=T_NOTE, ha="right", color=fs.INK2)
    for n, txt in ((1, "10 µs"), (100, "1 ms"), (1e4, "0.1 s"), (1e5, "1 s")):
        ax.plot([NX(n)] * 2, [py0, py0 - 1.0], color=fs.AXIS, lw=1.5, zorder=2)
        label(ax, NX(n), py0 - 3.0, txt, size=T_NOTE, color=fs.INK2)
    label(ax, (px0 + px1) / 2, py0 - 7.0, "time spent averaging", size=T_NOTE, color=fs.INK2)
    trace, = ax.plot([], [], color=fs.BLUE, lw=3.0, zorder=4, solid_capstyle="round")
    dot, = ax.plot([], [], "o", ms=13, mfc=fs.BLUE, mec=fs.SURFACE, mew=2.0, zorder=6)
    c.footer("One mark's 14 ps: simulated at 38 dB of signal to noise. The bands: estimates of two errors that do not average.")
    keys = [(0.0, 0.0), (1.2, 0.0), (4.8, 1.0), (7.2, 2.0), (9.8, 2.0), (12.7, 5.0), (30.0, 5.0)]     # log10 of the number of marks, against the film's time

    def draw(t):
        g = np.interp(t, [k[0] for k in keys], [k[1] for k in keys])
        n = int(min(100000, max(1, round(10 ** g))))
        h, _ = np.histogram(draws[:n], bins=edges)
        unit = min(1.7, 31.0 / max(1, h.max()))
        for b, k in zip(bars, h):
            b.set_height(unit * k)
        m, err = csum[n - 1] / n, one / math.sqrt(n)
        count.set_text("%s mark%s" % ("{:,}".format(n).replace(",", " "), "" if n == 1 else "s"))
        mean_line.set_data([X(m)] * 2, [yb, 62.5])
        brack.set_data([X(m - err), X(m + err)], [62.5, 62.5])
        mean_txt.set_position((X(m), 66.3))
        mean_txt.set_text("middle: good to %s ps" % ("%.0f" % err if err >= 9.5 else "%.1f" % err if err >= 0.95 else "%.2f" % err))
        k = ramp(t, 15.2, 0.6)
        truth.set_alpha(k), truth_txt.set_alpha(k)
        ns = np.logspace(0, math.log10(n), 60)
        trace.set_data([NX(v) for v in ns], [EY(one / math.sqrt(v)) for v in ns])
        dot.set_data([NX(n)], [EY(err)])
        c.caption(t, acts)

    c.run(draw, frames)


def cancels(frames=None):
    """What a two-way exchange cancels and what it cannot (Tutorial 2, slide 4). Each mark crosses a transmitter, the path and the other card's
    receiver. The method takes the two trips to be equally long: a longer path lengthens both and changes nothing; a delay in one card's
    transmitter lengthens one trip, and half of it appears as error in the clocks' comparison. Numbers are for the drawing only (nanoseconds
    where a real card moves by picoseconds); the path is the twoway clip's 100 ns."""
    c = Clip("cancels", "The one assumption: both trips take equally long",
             "What both marks cross drops out. A delay in one direction shows up, halved, as an error of the clocks.", 20.5, still=15.6)
    ax = c.ax
    acts = [(0.0, "A mark each way. Each crosses a transmitter, the path, and the other card's receiver."),
            (3.6, "Two-way transfer assumes one thing: that the two trips take equally long."),
            (6.4, "Lengthen the path: a swaying mast, warmer air. Both trips grow alike. Nothing changes."),
            (10.6, "Now slow one transmitter, as when A's card warms. Only the trip from A grows."),
            (14.2, "The trips differ by 2 ns, and the clocks' comparison is wrong by half of that."),
            (17.4, "So each card must measure its own transmitter and receiver. The path it can forget.")]
    T0, R0, P0 = 3.0, 2.0, 100.0

    def state(t):
        path = P0 + 3.0 * (ramp(t, 6.6, 1.6) - ramp(t, 9.0, 1.2))
        ta = T0 + 2.0 * ramp(t, 10.9, 1.8)
        return path, ta

    # the two stations
    ya, yT, yR = 62.5, 67.2, 57.8
    card = dict(A=(8.0, 40.0), B=(120.0, 152.0))
    boxes, words = {}, {}
    for who, (cx0, cx1) in card.items():
        ax.add_patch(FancyBboxPatch((cx0, 53.0), cx1 - cx0, 19.0, boxstyle="round,pad=0,rounding_size=1.2", fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.5, zorder=1))
        label(ax, (cx0 + cx1) / 2, 74.6, "card %s" % who, weight="bold")
        for nm, y in (("transmitter", yT), ("receiver", yR)):
            r = FancyBboxPatch((cx0 + 3.0, y - 3.1), cx1 - cx0 - 6.0, 6.2, boxstyle="round,pad=0,rounding_size=0.8", fc=fs.SURFACE, ec=fs.INK2, lw=1.5, zorder=2)
            ax.add_patch(r)
            boxes[(who, nm)] = r
            words[(who, nm)] = label(ax, (cx0 + cx1) / 2, y, nm, size=T_NOTE)
    dish(ax, 49.0, ya, 1, r=5.0, mast=9.5)
    dish(ax, 111.0, ya, -1, r=5.0, mast=9.5)
    for xe, xd in ((card["A"][1] - 3.0, 48.6), (card["B"][0] + 3.0, 111.4)):
        for y in (yT, yR):
            ax.plot([xe, xd], [y, ya], color=fs.INK2, lw=1.5, zorder=3)
    ax.plot([54.0, 106.0], [ya, ya], color=fs.AXIS, lw=1.5, ls=(0, (2, 4)), zorder=1)
    path_txt = label(ax, 80.0, ya + 5.6, "", size=T_NOTE, color=fs.INK2)
    route = {"ab": [(24.0, yT), (37.0, yT), (48.6, ya + 1.2), (111.4, ya + 1.2), (123.0, yR), (136.0, yR)],
             "ba": [(136.0, yT), (123.0, yT), (111.4, ya - 1.2), (48.6, ya - 1.2), (37.0, yR), (24.0, yR)]}
    pulse = {"ab": ax.plot([], [], "o", ms=14, mfc=fs.BLUE, mec=fs.SURFACE, mew=2.0, zorder=8)[0],
             "ba": ax.plot([], [], "o", ms=14, mfc=fs.ORANGE, mec=fs.SURFACE, mew=2.0, zorder=8)[0]}

    def along(pts, f):
        """the point a fraction f of the way along a polyline"""
        pts = np.asarray(pts, float)
        d = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
        u = min(1.0, max(0.0, f)) * d[-1]
        return np.interp(u, d, pts[:, 0]), np.interp(u, d, pts[:, 1])

    # the two trips as bars: 4 units a nanosecond for the cards' parts and for what the path gains; the path's 100 ns is cut short
    bx, k, cut = 40.0, 4.0, 52.0
    rows = {"ab": (40.5, fs.BLUE, "A to B"), "ba": (30.5, fs.ORANGE, "B to A")}
    seg, seg_txt, tot = {}, {}, {}
    for key, (y, col, name) in rows.items():
        label(ax, bx - 2.5, y, name, ha="right", weight="bold")
        for part, fc in (("t", col), ("p", "#c9ced6"), ("r", col)):
            seg[(key, part)] = Rectangle((0, y - 3.3), 1.0, 6.6, fc=fc, ec=fs.SURFACE, lw=2.0, zorder=3)
            ax.add_patch(seg[(key, part)])
        seg_txt[key] = label(ax, 0, y, "the path", size=T_NOTE)
        tot[key] = label(ax, 0, y, "", size=T_NOTE, ha="left")
    label(ax, bx + T0 * k / 2, 46.4, "transmitter", size=T_NOTE, color=fs.INK2)
    rec_txt = label(ax, 0, 46.4, "receiver", size=T_NOTE, color=fs.INK2)
    verdict = label(ax, 80.0, 21.4, "", weight="bold")
    c.footer("Drawn large: on a real card these delays move by picoseconds. The path's 100 ns is cut short in the bars.")

    def draw(t):
        path, ta = state(t)
        trip = {"ab": ta + path + R0, "ba": T0 + path + R0}
        for key, tsend in (("ab", ta), ("ba", T0)):
            y = rows[key][0]
            w = [tsend * k, cut + (path - P0) * k, R0 * k]
            x = bx
            for part, wi in zip("tpr", w):
                seg[(key, part)].set_x(x), seg[(key, part)].set_width(wi)
                if part == "p":
                    seg_txt[key].set_position((x + wi / 2, y))
                x += wi
            tot[key].set_position((x + 2.0, y))
            tot[key].set_text("%s ns" % tenth(trip[key]))
        rec_txt.set_position((bx + ta * k + cut + (path - P0) * k + R0 * k / 2, 46.4))
        path_txt.set_text("the path: %s ns" % tenth(path))
        hot = ta > T0 + 0.05
        boxes[("A", "transmitter")].set_facecolor(fs.YELLOW_WASH if hot else fs.SURFACE)
        words[("A", "transmitter")].set_text("transmitter, +%s ns" % tenth(ta - T0) if hot else "transmitter")
        diff = trip["ab"] - trip["ba"]
        verdict.set_text("" if t < 3.6 else "the trips differ by %.2f ns: the clocks' comparison is %s" % (abs(diff), "exact" if abs(diff) < 0.005 else "wrong by %.2f ns" % (abs(diff) / 2)))
        # the marks, to the same clock: a trip of 105 ns takes 2.4 s of film
        tau = t % 3.6
        for key in ("ab", "ba"):
            f = (tau - 0.3) / (2.4 * trip[key] / (T0 + P0 + R0) + (trip[key] - (T0 + P0 + R0)) * 0.22)
            pulse[key].set_data(*[[v] for v in along(route[key], f)])
            pulse[key].set_alpha(1.0 if 0.0 <= f <= 1.0 else 0.0)
        c.caption(t, acts)

    c.run(draw, frames)


def relief(frames=None):
    """Why a ground window is cut under the pads of the parts on a 50 ohm line. Cross-section to scale (gen/copper.py rf_relief: an 0402's pad is
    0.62 mm across the line against the trace's 0.30 mm; layer 2 is 0.21 mm down and layer 3 0.61 mm; the top layer's own
    ground keeps 0.25 mm from both, gen/netclass.py RF_GAP, and belongs to the 50 ohm). The numbers are the 3D solve of one part,
    sim/field/chain_check_result.json: 19.9 dB of return loss over a solid plane (1 % of the power), 33.2 dB over the windows (0.05 %); the
    impedances are sqrt(L / 2C) of that solve's series inductance and pad capacitance. The field lines are a sketch."""
    import json
    d = json.load(open(os.path.join(ROOT, "sim", "field", "chain_check_result.json")))["part"]
    i58 = json.load(open(os.path.join(ROOT, "sim", "field", "chain_check_result.json")))["f_ghz"].index(5.8)
    num = {}
    for k, key in (("solid", "solid_field_70"), ("relief", "relief_field_50")):
        z = math.sqrt(d[key]["l_series_nh"] * 1e-9 / (sum(d[key]["c_pad_pf"]) * 1e-12))
        num[k] = (z, 100.0 * 10 ** (d[key]["s11_db"][i58] / 10.0))
    assert 36.5 < num["solid"][0] < 37.9 and 45.5 < num["relief"][0] < 46.9 and 0.95 < num["solid"][1] < 1.1 and 0.043 < num["relief"][1] < 0.055, num
    c = Clip("relief", "A pad is wider than its trace: open the plane under it",
             "More copper over the same ground is a lower impedance. Farther from ground, it rises again.", 21.0, evidence="simulated", still=16.4)
    ax = c.ax
    acts = [(0.0, "Cut across: a trace with ground under and beside it. Its width and the gaps set 50 ohm."),
            (3.8, "A part needs pads twice as wide. More copper over the same ground: a lower impedance."),
            (7.6, "The part on its pads acts as 1.5 mm of 37 ohm line. At each such part, 1 % turns back."),
            (11.4, "The cure: open a window in layer 2 under each pad. The field must now reach to layer 3."),
            (15.0, "Farther from ground, the part is 46 ohm, nearly the line's own. 0.05 % turns back."),
            (18.2, "This board has a hundred such windows, cut by a script and checked in its copper.")]
    U, xc, yc = 44.0, 39.0, 60.0                                          # units a millimetre; the conductor's middle and underside
    y1, y2, th = yc - 0.21 * U, yc - 0.61 * U, 1.6
    ax.add_patch(Rectangle((8.0, y2 - th), 62.0, yc - y2 + th, fc=fs.PANEL, ec="none", zorder=0))
    cond = Rectangle((0, yc), 1.0, 2.0, fc=fs.INK2, ec="none", zorder=5)
    in1 = [Rectangle((8.0, y1 - th), 1.0, th, fc=fs.AXIS, ec="none", zorder=4) for _ in range(2)]
    for r in [cond] + in1 + [Rectangle((8.0, y2 - th), 62.0, th, fc=fs.AXIS, ec="none", zorder=4)]:
        ax.add_patch(r)
    top = [Rectangle((8.0, yc), 1.0, 2.0, fc=fs.AXIS, ec="none", zorder=5) for _ in range(2)]
    for r in top:
        ax.add_patch(r)
    cond_txt = label(ax, xc, yc + 5.0, "", size=T_NOTE)
    label(ax, 71.5, yc + 1.0, "layer 1: ground,\n0.25 mm beside", size=T_NOTE, ha="left")
    label(ax, 71.5, y1 - th / 2, "layer 2: ground,\n0.21 mm down", size=T_NOTE, ha="left")
    label(ax, 71.5, y2 - th / 2, "layer 3: ground,\n0.61 mm down", size=T_NOTE, ha="left")
    label(ax, LEFT, 70.8, "cut across the line", ha="left", weight="bold")
    lines = [ax.plot([], [], color=fs.BLUE, lw=2.0, zorder=3, solid_capstyle="round")[0] for _ in range(24)]
    # from above
    px, py, V = 100.0, 58.0, 14.0                                         # units a millimetre
    label(ax, px, 70.8, "from above", ha="left", weight="bold")
    padx = [px + 20.0, px + 20.0 + 1.0 * V]
    for xa_, xb_ in ((px, padx[0]), (padx[1], px + 52.0)):
        ax.add_patch(Rectangle((xa_, py - 0.15 * V), xb_ - xa_, 0.30 * V, fc=fs.INK2, ec="none", zorder=3))
    for x in padx:
        ax.add_patch(Rectangle((x - 0.28 * V, py - 0.31 * V), 0.56 * V, 0.62 * V, fc=fs.INK2, ec="none", zorder=3))
    ax.add_patch(Rectangle((padx[0] - 0.02 * V, py - 0.25 * V), 1.04 * V, 0.5 * V, fc=fs.SURFACE, ec=fs.INK, lw=1.5, zorder=4))
    label(ax, padx[1] + 1.0, py - 9.6, "a part", size=T_NOTE, z=11)
    wins = [Rectangle((x - 0.38 * V, py - 0.41 * V), 0.76 * V, 0.82 * V, fc="none", ec=fs.BLUE, lw=2.0, ls=(0, (3, 2)), zorder=5, alpha=0) for x in padx]
    for w in wins:
        ax.add_patch(w)
    cutl, = ax.plot([], [], color=fs.INK, lw=1.8, ls=(0, (4, 3)), zorder=6)
    cut_txt = label(ax, 0, py - 9.6, "the cut", size=T_NOTE)
    win_txt = label(ax, px + 26.0, py + 9.0, "windows in layer 2", size=T_NOTE, alpha=0)
    # the read-outs
    label(ax, px, 41.0, "this 1.5 mm of the line", size=T_NOTE, ha="left", color=fs.INK2)
    z_txt = label(ax, px, 35.5, "", size=27, ha="left", weight="bold")
    label(ax, px, 28.5, "power that turns back here", size=T_NOTE, ha="left", color=fs.INK2)
    r_txt = label(ax, px, 23.0, "", size=27, ha="left", weight="bold")
    c.footer("Numbers: a 3D field solve of one 0402 part on this board's layers (sim/field/chain_check.py). Field lines: a sketch.")

    def draw(t):
        wide, opened = ramp(t, 4.0, 2.2), ramp(t, 11.7, 2.4)
        w = (0.30 + 0.32 * wide) * U
        g = (0.62 + 0.20) * U * opened                                    # the window: the pad and 0.1 mm a side
        cond.set_x(xc - w / 2), cond.set_width(w)
        cond_txt.set_text("the trace, 0.30 mm" if wide < 0.5 else "a pad, 0.62 mm")
        side = w / 2 + 0.25 * U                                           # where the top layer's ground begins
        top[0].set_width(xc - side - 8.0)
        top[1].set_x(xc + side), top[1].set_width(70.0 - xc - side)
        in1[0].set_width(xc - g / 2 - 8.0)
        in1[1].set_x(xc + g / 2), in1[1].set_width(70.0 - xc - g / 2)
        k = 0
        n = int(w / 3.3) + 1
        for i in range(n):                                                # straight down from the copper's underside
            x = xc + (i - (n - 1) / 2.0) * (w - 1.2) / max(1, n - 1)
            inside = abs(x - xc) < g / 2
            if inside and (i % 3 != n // 2 % 3):                          # over the window, two lines in three are gone: the plane is three times as far
                if opened < 1.0:
                    lines[k].set_data([x, x], [yc - 0.5, y1 + 0.5 - (y1 - y2) * opened * 0])
                    lines[k].set_alpha(1.0 - opened), lines[k].set_visible(True)
                    k += 1
                continue
            lines[k].set_data([x, x], [yc - 0.5, (y2 if inside else y1) + 0.5 + (y1 - y2) * (1 - opened) * (1 if inside else 0)])
            lines[k].set_alpha(1.0), lines[k].set_visible(True)
            k += 1
        for sgn in (-1, 1):                                               # from the copper's edges: across to the ground beside it, and down
            u = np.linspace(0, 1, 20)
            for bow in (1.6, -1.8):                                       # through the air over the gap, and through the laminate under it
                lines[k].set_data(xc + sgn * (w / 2 + 0.25 * U * u), yc + (1.0 if bow > 0 else 0.0) + bow * 4 * u * (1 - u))
                lines[k].set_alpha(1.0), lines[k].set_visible(True)
                k += 1
            xe = xc + sgn * max(w / 2 + 3.0, g / 2 + 0.9)
            lines[k].set_data(xc + sgn * w / 2 + (xe - xc - sgn * w / 2) * u ** 0.75, yc - 0.3 - (yc - 0.3 - y1 - 0.5) * u ** 1.4)
            lines[k].set_alpha(1.0), lines[k].set_visible(True)
            k += 1
        for ln in lines[k:]:
            ln.set_visible(False)
        xcut = px + 8.0 + (padx[0] - px - 8.0) * wide
        cutl.set_data([xcut, xcut], [py - 7.4, py + 7.4])
        cut_txt.set_position((xcut, py - 9.6))
        for wn in wins:
            wn.set_alpha(opened)
        win_txt.set_alpha(opened)
        z_txt.set_text("50 ohm" if wide < 0.02 else "" if wide < 0.98 else "%.0f ohm" % num["solid"][0] if opened < 0.02 else "" if opened < 0.98 else "%.0f ohm" % num["relief"][0])
        r_txt.set_text("none" if wide < 0.02 else "" if wide < 0.98 or t < 7.6 else "%.0f %%" % num["solid"][1] if opened < 0.02 else "" if opened < 0.98 else "%.2f %%" % num["relief"][1])
        c.caption(t, acts)

    c.run(draw, frames)


def steer(frames=None):
    """Two imperfect clocks make one good one. Left: a toy loop (a quartz's wander, a link's noisy readings, a second-order steering at three
    speeds). Right: the card's numbers against the loop's speed: the wander it leaves (sim/twtt/revc/station_clock.json, -30 dB a decade) and the
    marks' noise it lets in (sim/twtt/out/servo.json, 38 dB); their sum of squares has its least near 20 Hz."""
    import json
    w = {b["loop_hz"]: b["left_ps"] for b in json.load(open(os.path.join(ROOT, "sim", "twtt", "revc", "station_clock.json")))["steered_pair"] if b["slope_db_decade"] == -30.0}
    nz = {b["fs"]: b["rms_ps"] for b in json.load(open(os.path.join(ROOT, "sim", "twtt", "out", "servo.json")))["bandwidth"] if b["snr"] == 38.0}
    hz = np.logspace(0, 2, 81)
    wan = 10 ** np.interp(np.log10(hz), np.log10(sorted(w)), [math.log10(w[k]) for k in sorted(w)])
    noi = 10 ** np.interp(np.log10(hz), np.log10(sorted(nz)), [math.log10(nz[k]) for k in sorted(nz)])
    tot = np.hypot(wan, noi)
    left = lambda f: float(10 ** np.interp(math.log10(f), np.log10(hz), np.log10(tot)))       # noqa: E731
    assert 6.5 < left(1) < 7.5 and 0.5 < left(20) < 0.62 and 0.82 < left(100) < 1.0
    c = Clip("steer", "Two imperfect clocks make one good one",
             "Quartz is smooth but wanders. The radio link is noisy but stays put. Steering joins the two.", 23.0, evidence="computed", still=21.0)
    ax = c.ax
    acts = [(0.0, "Station B's quartz clock: smooth from one moment to the next, but it wanders off."),
            (4.2, "The link shows B what A's clock says. Each reading is noisy; their middle stays put."),
            (8.2, "So steer: turn the quartz a little, again and again, toward what the link says."),
            (11.6, "Too gently, reacting about once a second, and the quartz's wander gets through."),
            (15.0, "Too eagerly, and B copies the link's noise."),
            (18.4, "In between, the best of both: smooth in the short run, right in the long run.")]
    # the toy: the quartz's time error, the link's readings, three loops
    n = 900
    rng = np.random.default_rng(11)
    s = np.arange(n) / n
    q = 9.5 * s ** 1.5 + 1.7 * np.sin(2 * np.pi * 1.25 * s) + 0.9 * np.sin(2 * np.pi * 3.1 * s + 0.6) - 0.9 * math.sin(0.6)
    reads = 1.5 * rng.standard_normal(n)

    def loop(wn, z=0.9):
        x, corr, rate = np.zeros(n), 0.0, 0.0
        for k in range(n):
            x[k] = q[k] - corr
            m = x[k] + reads[k]
            rate += wn * wn * m
            corr += 2 * z * wn * m + rate
        return x
    three = {1: loop(0.006), 100: loop(0.24), 20: loop(0.055)}
    x0, x1, ym, uy = 12.0, 92.0, 42.0, 2.45
    X, Y = lambda v: x0 + (x1 - x0) * v, lambda v: ym + uy * v           # noqa: E731
    label(ax, LEFT, 73.0, "B's time against A's", ha="left", weight="bold")
    ax.plot([x0, x1], [ym, ym], color=fs.INK2, lw=1.8, ls=(0, (5, 4)), zorder=2)
    label(ax, x0 + 0.5, Y(-6.2), "dashed: A's time", size=T_NOTE, ha="left", color=fs.INK2)
    ax.annotate("", (x1 + 1.5, 21.0), (x0, 21.0), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    label(ax, x1 + 1.0, 18.0, "time", size=T_NOTE, ha="right", color=fs.INK2)
    dots, = ax.plot([], [], "o", ms=4.5, mfc=fs.AQUA, mec="none", zorder=3)
    quartz, = ax.plot([], [], color=fs.ORANGE, lw=4.0, zorder=4, solid_capstyle="round")
    steered, = ax.plot([], [], color=fs.BLUE, lw=4.0, zorder=5, solid_capstyle="round")
    q_txt = label(ax, X(0.87), Y(10.4), "the quartz, left alone", size=T_NOTE, ha="right")
    d_txt = label(ax, X(0.985), Y(-6.2), "dots: A's time as the link shows it", size=T_NOTE, ha="right")
    s_txt = label(ax, X(0.02), Y(8.6), "", size=T_LAB, ha="left", weight="bold")
    # the card's numbers
    px0, px1, py0, py1 = 112.0, 151.0, 27.0, 66.0
    PX, PY = lambda f: px0 + (px1 - px0) * math.log10(f) / 2.0, lambda e: py0 + (py1 - py0) * (math.log10(e) + 1.0) / 2.0     # noqa: E731
    before = set(ax.get_children())
    label(ax, px0 - 9.5, 73.0, "what is left, on this card", ha="left", weight="bold")
    ax.plot([px0, px0, px1], [py1, py0, py0], color=fs.AXIS, lw=1.5, zorder=2)
    for e, txt in ((10, "10 ps"), (1, "1 ps"), (0.1, "0.1 ps")):
        ax.plot([px0 - 1.0, px0], [PY(e)] * 2, color=fs.AXIS, lw=1.5, zorder=2)
        label(ax, px0 - 1.8, PY(e), txt, size=T_NOTE, ha="right", color=fs.INK2)
    for f, txt in ((1, "1"), (10, "10"), (100, "100 Hz")):
        ax.plot([PX(f)] * 2, [py0, py0 - 1.0], color=fs.AXIS, lw=1.5, zorder=2)
        label(ax, PX(f), py0 - 3.0, txt, size=T_NOTE, color=fs.INK2)
    label(ax, (px0 + px1) / 2, py0 - 7.0, "how fast the steering reacts", size=T_NOTE, color=fs.INK2)
    ax.plot([PX(f) for f in hz], [PY(e) for e in wan], color=fs.ORANGE, lw=2.2, ls=(0, (4, 2.5)), zorder=3)
    ax.plot([PX(f) for f in hz], [PY(e) for e in noi], color=fs.AQUA, lw=2.2, ls=(0, (4, 2.5)), zorder=3)
    ax.plot([PX(f) for f in hz], [PY(e) for e in tot], color=fs.BLUE, lw=4.0, zorder=4)
    label(ax, PX(1.1), PY(0.155), "the link's noise", size=T_NOTE, ha="left")
    label(ax, PX(100), PY(0.125), "the wander", size=T_NOTE, ha="right")
    right = [o for o in ax.get_children() if o not in before]
    dot, = ax.plot([], [], "o", ms=16, mfc=fs.BLUE, mec=fs.SURFACE, mew=2.5, zorder=7)
    d_ps = label(ax, 0, 0, "", weight="bold")
    c.footer("Left: a drawing. Right: computed from the oscillator's data sheet and the simulated marks at 38 dB, for speeds of 1 to 100 Hz.")
    names = {1: "too gentle: 1 Hz", 100: "too eager: 100 Hz", 20: "about right: 20 Hz"}

    def draw(t):
        a = ramp(t, 0.4, 3.2)
        k = int(a * (n - 1)) + 1
        quartz.set_data(X(s[:k]), Y(q[:k]))
        fq = 1.0 - 0.68 * ramp(t, 8.2, 0.8)
        quartz.set_alpha(fq), q_txt.set_alpha(ramp(t, 2.8, 0.5) * (1.0 if fq > 0.99 else 0.75))
        k = int(ramp(t, 4.4, 3.0) * n)
        dots.set_data(X(s[:k:3]), Y(reads[:k:3]))
        dots.set_alpha(0.75 - 0.4 * ramp(t, 8.2, 0.8)), d_txt.set_alpha(ramp(t, 5.4, 0.5))
        which, t0 = (20, 18.6) if t >= 18.4 else (100, 15.2) if t >= 15.0 else (1, 11.8) if t >= 11.6 else (20, 8.6)
        k = int(ramp(t, t0, 2.2) * n)
        steered.set_data(X(s[:k]), Y(three[which][:k])), steered.set_linewidth(2.2 if which == 100 else 4.0)
        s_txt.set_text("" if t < 8.4 else "steered" if t < 11.6 else names[which])
        on = ramp(t, 11.0, 0.6)
        for o in right:
            o.set_alpha(on)
        f = 10 ** float(piecewise(t, [(0.0, 0.0), (15.0, 2.0), (18.4, math.log10(20.0))], 1.0))
        dot.set_data([PX(f)], [PY(left(f))]), dot.set_alpha(on)
        d_ps.set_position((PX(f) + (5.0 if f < 3 else -1.0), PY(left(f)) + (1.0 if f < 3 else 4.6)))
        still_ = 11.7 <= t < 15.0 or 16.1 <= t < 18.4 or t >= 19.5           # only while the dot stands
        d_ps.set_text("" if not still_ else "%.0f ps" % left(f) if left(f) > 2 else "%.1f ps" % left(f))
        c.caption(t, acts)

    c.run(draw, frames)


def selfcal(frames=None):
    """Measure your own delay: send a tone whose time you know down the same path. The tone lies on the carrier, so it follows the receiver's radio part and
    the carrier's phase, not the comparators that time the marks. The radio part's delay moves with temperature by 0.2 to 0.5 ps a
    degree (an estimate, sim/twtt/revc/audit.json); 0.5 is drawn. The tone is a line of the station clock's comb, 5.25 GHz: 1 ps is
    1.9 degrees of its turn. Tutorial 2 section 8, sim/twtt/revc/NOTES.md (ii)."""
    import json
    lo, hi = json.load(open(os.path.join(ROOT, "sim", "twtt", "revc", "audit.json")))["temperature"]["carrier_only_rx"]
    per, dT, deg = 0.5, 10.0, 360 * 5.25e9 * 1e-12
    assert lo <= per <= hi and abs(deg - 1.89) < 0.001
    c = Clip("selfcal", "The card times itself: a known tone down the same path",
             "A receiver's own delay changes as it warms. In the carrier's phase that looks like a later arrival.", 24.0, still=22.0)
    ax = c.ax
    acts = [(0.0, "The far station's carrier arrives. Its phase is its time, plus the receiver's own delay."),
            (3.6, "For a moment the card switches in a tone of its own instead, timed by its own clock."),
            (7.6, "Then the receiver warms by 10 °C. Its delay grows: every reading comes out later."),
            (11.6, "Did the far clock move, or did my receiver? From these readings, nobody can tell."),
            (14.8, "So: the tone again. It takes the same path, and comes out late by the same amount."),
            (19.0, "Subtract the two. What the receiver's radio part added is gone, however warm it is.")]
    yw = 63.0
    ax.plot([19.0, 118.0], [yw, yw], color=fs.INK, lw=2.5, zorder=2)
    ax.plot([13.0, 16.0, 19.0], [yw + 6.0, yw, yw + 6.0], color=fs.INK, lw=2.5, zorder=3), ax.plot([16.0, 16.0, 19.0], [yw + 6.0, yw, yw], color=fs.INK, lw=2.5, zorder=3)
    label(ax, 22.0, yw + 8.2, "from the far station", size=T_NOTE, ha="left", color=fs.INK2)
    rec = FancyBboxPatch((62, yw - 7), 38, 14, boxstyle="round,pad=0,rounding_size=1.6", fc=fs.PANEL, ec=fs.INK2, lw=2.0, zorder=4)
    ax.add_patch(rec)
    label(ax, 81, yw + 4.0, "the receiver", weight="bold")
    temp = label(ax, 81, yw - 4.2, "", size=T_NOTE)
    ax.add_patch(FancyBboxPatch((118, yw - 7), 34, 14, boxstyle="round,pad=0,rounding_size=1.6", fc=fs.BLUE_WASH, ec=fs.BLUE, lw=2.0, zorder=4))
    label(ax, 135, yw + 2.4, "the phase", weight="bold")
    label(ax, 135, yw - 2.8, "read by the station clock", size=T_NOTE)
    ax.add_patch(FancyBboxPatch((8, yw - 19.5), 38, 9.0, boxstyle="round,pad=0,rounding_size=1.6", fc=fs.AQUA_WASH, ec=fs.AQUA, lw=2.0, zorder=4))
    label(ax, 27, yw - 15.0, "a tone, from the station clock", size=T_NOTE)
    ax.plot([46.0, 53.0, 53.0], [yw - 15.0, yw - 15.0, yw - 6.2], color=fs.AQUA, lw=2.5, zorder=3)
    sw, = ax.plot([], [], color=fs.AQUA, lw=3.5, zorder=5, solid_capstyle="round")
    ax.plot([53.0, 53.0], [yw - 6.2, yw], "o", ms=7, mfc=fs.SURFACE, mec=fs.INK, mew=1.8, zorder=6)
    mk = [ax.plot([], [], "o", ms=15, mfc=fs.ORANGE, mec=fs.SURFACE, mew=2.0, zorder=7)[0] for _ in range(4)]
    tn = [ax.plot([], [], "o", ms=15, mfc=fs.AQUA, mec=fs.SURFACE, mew=2.0, zorder=7)[0] for _ in range(4)]
    # the stamps
    x0, x1, y0, uy = 24.0, 104.0, 20.6, 2.84
    T0, T1 = 0.0, 24.0
    X, Y = lambda t: x0 + (x1 - x0) * (t - T0) / (T1 - T0), lambda v: y0 + uy * v           # noqa: E731
    ax.plot([x0, x0, x1], [Y(6.0), Y(-0.75), Y(-0.75)], color=fs.AXIS, lw=1.5, zorder=1)
    for v in (0, 2.5, 5):
        ax.plot([x0 - 1.0, x0], [Y(v)] * 2, color=fs.AXIS, lw=1.5, zorder=1)
        label(ax, x0 - 1.8, Y(v), "%g ps" % v, size=T_NOTE, ha="right", color=fs.INK2)
    label(ax, x0 - 9.0, Y(6.0) + 1.9, "later than at the start", size=T_NOTE, ha="left", color=fs.INK2)
    label(ax, x1, Y(-0.75) - 2.6, "time", size=T_NOTE, ha="right", color=fs.INK2)
    pm, = ax.plot([], [], "o", ms=9, mfc=fs.ORANGE, mec="none", zorder=4)
    pt, = ax.plot([], [], "o", ms=15, mfc="none", mec=fs.AQUA, mew=3.0, zorder=5)
    pd, = ax.plot([], [], "o", ms=7, mfc=fs.INK, mec="none", zorder=6)
    pl, = ax.plot([], [], color=fs.INK, lw=1.8, ls=(0, (4, 3)), zorder=3)
    pm_txt = label(ax, X(9.6), Y(4.9), "the carrier", size=T_NOTE, ha="right")
    pt_txt = label(ax, X(16.9), Y(3.45), "the tone", size=T_NOTE)
    pd_txt = label(ax, X(23.7), Y(0.95), "carrier less tone: no change", size=T_NOTE, ha="right", weight="bold")
    # the tone's phase
    dx, dy, r = 134.0, 33.0, 9.5
    dial = [ax.add_patch(Circle((dx, dy), r, fc=fs.SURFACE, ec=fs.AXIS, lw=2.0, zorder=2)), ax.plot([dx, dx + r], [dy, dy], color=fs.INK2, lw=2.0, ls=(0, (4, 3)), zorder=3)[0], label(ax, dx + r + 1.2, dy, "at 40 °C", size=T_NOTE, ha="left", color=fs.INK2)]
    hand, = ax.plot([], [], color=fs.AQUA, lw=5.0, zorder=5, solid_capstyle="round")
    d_txt = label(ax, dx, dy - r - 3.6, "", size=T_NOTE)
    dial += [label(ax, dx, dy + r + 3.0, "the tone's phase, 5.25 GHz", size=T_NOTE)]
    c.footer("Drawn at 0.5 ps for each °C; the estimate is 0.2 to 0.5. The comparators and the FPGA are not in it: the marks' own check covers those.")
    warm = lambda t: dT * ramp(t, 7.8, 3.4)                              # noqa: E731
    rng = np.random.default_rng(3)
    tm = np.arange(0.9, 23.8, 0.42)
    nm = 0.14 * rng.standard_normal(len(tm))
    tt = np.array([5.3, 6.1, 6.9, 16.1, 16.9, 17.7, 18.5])

    def pulses(objs, t, t0, t1, xs, yoff):
        """dots going down the wire: slower in the warm receiver"""
        for k, o in enumerate(objs):
            u = ((t - t0) / 2.4 + k / len(objs)) % 1.0
            born = t - u * 2.4
            if t < t0 or born < t0 - 1e-9 or born > t1:
                o.set_data([], [])
                continue
            x = xs + (117.0 - xs) * u
            o.set_data([x], [yw]), o.set_alpha(0.25 if 62 < x < 100 else 1.0)

    def draw(t):
        d = warm(t)
        k = ramp(t, 7.8, 3.4)
        rec.set_facecolor(tuple(np.array(plt.matplotlib.colors.to_rgb(fs.PANEL)) * (1 - k) + np.array(plt.matplotlib.colors.to_rgb(fs.ORANGE_WASH)) * k))
        temp.set_text("%.0f °C" % (40 + d))
        inj = 3.8 <= t < 7.0 or 15.0 <= t < 18.6
        sw.set_data([53.0, 53.0] if inj else [53.0, 57.0], [yw - 6.2, yw] if inj else [yw - 6.2, yw - 1.4])
        first = t < 9.0
        pulses(mk, t, *((0.2, 3.4) if t < 5.8 else (7.2, 14.6) if t < 17.0 else (18.9, 99.0)), 20.0, 0.0)
        pulses(tn, t, *((3.9, 6.8) if t < 12.0 else (15.1, 18.4)), 53.0, 0.0)
        on = [(a, b) for a, b in zip(tm, nm) if a <= t and not 4.9 < a < 7.7 and not 15.6 < a < 19.2]
        pm.set_data([X(a) for a, _ in on], [Y(warm(a) * per + b) for a, b in on])
        ot = [a for a in tt if a <= t]
        pt.set_data([X(a) for a in ot], [Y(warm(a) * per) for a in ot])
        pm_txt.set_alpha(ramp(t, 9.8, 0.5)), pt_txt.set_alpha(ramp(t, 16.6, 0.5))
        n_d = int(round(len(tt) * ramp(t, 19.3, 1.6)))                     # the difference, at each moment the tone was read
        pd.set_data([X(a) for a in tt[:n_d]], [Y(0)] * n_d), pl.set_data([X(a) for a in tt[:n_d]], [Y(0)] * n_d)
        pd_txt.set_alpha(ramp(t, 20.6, 0.5))
        a = ramp(t, 4.4, 0.6)
        for o in dial:
            o.set_alpha(a)
        turn = 0.0 if first else dT * per * deg * ramp(t, 15.8, 1.6)
        th = -math.radians(turn)
        hand.set_data([dx, dx + r * math.cos(th)], [dy, dy + r * math.sin(th)]), hand.set_alpha(a)
        d_txt.set_text("" if t < 17.4 else "%.0f° behind: %.0f ps late" % (dT * per * deg, dT * per)), d_txt.set_alpha(ramp(t, 17.4, 0.5))
        c.caption(t, acts)

    c.run(draw, frames)


def planted(frames=None):
    """Test the test. The two faults shown are true lines of the sweep's list (gateware/bringup/tb/test_faults.py on rev C): IN1's pin open
    at the connector, which the program names, and R1605 of twice its value, which it cannot see. Then all of them, as the slide t3_02_faults counts them."""
    F = json.load(open(os.path.join(ROOT, "gateware", "bringup", "tb", "faults_revC.json")))
    groups = [(F["stopped"], "the program stops and names it", fs.BLUE), (F["model_only"], "only the simulator complains", fs.BLUE_RAMP[1]),
              (F["known"], "not seen, for a written reason", fs.AXIS)]
    tot = sum(g[0] for g in groups)
    assert tot == F["faults"] and F["unknown"] == 0 and 0.73 < F["stopped"] / tot < 0.77, F
    c = Clip("planted", "Test the test: break the board on purpose",
             "A test that has never failed has proved nothing. So plant a fault, and see whether it notices.", 24.5, evidence="simulated", still=23.0)
    ax = c.ax
    acts = [(0.0, "A program checks each new board, step by step. On a good board every step passes."),
            (4.0, "Would it notice a bad one? In the simulated board, open one pin, and run it again."),
            (8.0, "It stops, and says where to look. This fault would be found on the first day."),
            (11.0, "Another fault, another run: one resistor of twice its value. This one gets through."),
            (16.0, "Now pins open, neighbours exchanged, resistors wrong, one at a time: %d boards." % tot),
            (20.2, "Three in four are caught. The rest are blind spots, known before any board exists.")]
    A = []                                                               # the first scene

    def keep(*o):
        A.extend(o)
        return o[0]
    keep(label(ax, LEFT, 72.0, "the simulated board", ha="left", va="baseline", weight="bold"), label(ax, 92.0, 72.0, "the program that checks it", ha="left", va="baseline", weight="bold"))
    keep(ax.add_patch(FancyBboxPatch((10, 24), 72, 44, boxstyle="round,pad=0,rounding_size=1.6", fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.6, zorder=1)))
    keep(ax.add_patch(FancyBboxPatch((14, 28), 18, 36, boxstyle="round,pad=0,rounding_size=1.2", fc=fs.SURFACE, ec=fs.INK2, lw=2.0, zorder=3)), label(ax, 23, 46, "FPGA"))
    rows = [(59.0, "IN0"), (50.0, "IN1"), (41.0, "IN2")]
    wires = {}
    for y, name in rows:
        keep(ax.add_patch(Polygon([(70, y - 3.4), (70, y + 3.4), (62, y)], closed=True, fc=fs.SURFACE, ec=fs.INK2, lw=2.0, zorder=3)))
        keep(ax.plot([70, 74], [y, y], color=fs.INK2, lw=2.0, zorder=2)[0], label(ax, 78, y, name, size=T_NOTE))
        wires[name] = (keep(ax.plot([32, 45], [y, y], color=fs.INK2, lw=2.5, zorder=2)[0]), keep(ax.plot([45, 62], [y, y], color=fs.INK2, lw=2.5, zorder=2)[0]))
    keep(ax.plot([32, 47], [32, 32], color=fs.INK2, lw=2.5, zorder=2)[0], ax.plot([57, 64, 64], [32, 32, 29.5], color=fs.INK2, lw=2.5, zorder=2)[0],
         ax.plot([61.8, 66.2], [29.5, 29.5], color=fs.INK2, lw=2.5, zorder=2)[0], ax.plot([63.0, 65.0], [28.4, 28.4], color=fs.INK2, lw=2.5, zorder=2)[0])
    res = keep(ax.add_patch(Rectangle((47, 30.4), 10, 3.2, fc=fs.SURFACE, ec=fs.INK2, lw=2.0, zorder=3)))
    r_txt = keep(label(ax, 52, 36.4, "", size=T_NOTE))
    cross = [ax.plot([], [], color=fs.ORANGE, lw=5.0, zorder=8, solid_capstyle="round")[0] for _ in range(2)]
    f_txt = label(ax, 46.5, 54.2, "pin open", size=T_NOTE, weight="bold")
    steps = ["supplies", "clocks", "IN0 follows its input", "IN1 follows its input", "IN2 follows its input", "radio, out and back in"]
    ys = [66.0 - 5.6 * k for k in range(len(steps))]
    lines = [keep(label(ax, 97.0, y - 1.0, s, size=T_LAB, ha="left", va="baseline")) for y, s in zip(ys, steps)]
    marks = [keep(label(ax, 151.0, y - 1.0, "", size=T_LAB, ha="right", va="baseline", weight="bold")) for y in ys]
    pill = keep(ax.add_patch(FancyBboxPatch((92, 24), 60, 9.4, boxstyle="round,pad=0,rounding_size=1.6", fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=2.0, zorder=3)))
    verdict = keep(label(ax, 122, 28.7, "", size=T_NOTE))
    # all of them: a dot a fault
    rows_n, p = 25, 1.62
    xg, where, order = 7.5, [], np.random.default_rng(5)
    scat, heads = [], []
    for k, (n, name, col) in enumerate(groups):
        cols = int(math.ceil(n / rows_n))
        xy = np.array([(xg + p * (i // rows_n) + p / 2, 64.5 - p * (i % rows_n)) for i in range(n)])
        where.append(xy)
        scat.append(ax.plot([], [], "o", ms=5.4, mfc=col, mec="none", zorder=5)[0])
        cx = xg + p * cols / 2
        if n > 300:
            heads += [(label(ax, cx, 73.4, "", size=24, weight="bold"), k, label(ax, cx, 68.6, name, size=T_NOTE))]
        else:
            lx = 74.0
            ln, = ax.plot([cx, cx, lx], [22.6, 20.4, 20.4], color=fs.INK2, lw=1.2, zorder=2)
            heads += [(label(ax, lx - 1.0, 16.4, "", size=T_LAB, ha="right", va="baseline", weight="bold"), k, label(ax, lx, 16.4, name, size=T_NOTE, ha="left", va="baseline")), (None, k, ln)]
        xg += p * cols + 3.2
    assert xg - 3.2 < 154.5, xg
    c.footer("Rev C's simulated board, " + F["date"] + ". Chip models and program come from the same data sheets: one misread there passes both.")

    def program(t, t0, stop=None):
        """the steps' marks, one every 0.45 s from t0; stop: the step that fails"""
        for k, m in enumerate(marks):
            done = t >= t0 + 0.45 * (k + 1)
            if stop is not None and k > stop:
                m.set_text("")
            elif stop == k:
                m.set_text("STOP" if done else "")
            else:
                m.set_text("passed" if done else "")
        return t >= t0 + 0.45 * ((len(marks) if stop is None else stop + 1) + 0.6)

    def draw(t):
        first = 1.0 - ramp(t, 15.7, 0.5)
        run = 0 if t < 4.0 else 1 if t < 11.0 else 2
        ended = program(t, (0.6, 5.4, 11.9)[run], (None, 3, None)[run])
        opened = ramp(t, 4.4, 0.5) if run == 1 else 0.0
        wires["IN1"][0].set_data([32, 45 - 1.6 * opened], [50, 50]), wires["IN1"][1].set_data([45 + 1.6 * opened, 62], [50, 50])
        for sgn, o in zip((1, -1), cross):
            o.set_data([45 - 1.5, 45 + 1.5], [50 - 1.9 * sgn, 50 + 1.9 * sgn]), o.set_alpha(opened * first)
        f_txt.set_alpha(opened * first)
        two = run == 2 and t > 11.4
        res.set_edgecolor(fs.ORANGE if two else fs.INK2), res.set_linewidth(4.0 if two else 2.0)
        r_txt.set_text("9400 ohm" if two else "4700 ohm"), r_txt.set_fontweight("bold" if two else "normal")
        verdict.set_text("" if not ended else ("PASS", "IN1 does not follow. Look at its comparator,\nand at its pair on the connector.", "PASS. The fault went unseen.")[run])
        verdict.set_fontweight("bold" if run != 1 else "normal")
        pill.set_facecolor(fs.PANEL if not ended or run == 0 else fs.BLUE_WASH if run == 1 else fs.ORANGE_WASH)
        for o in A:
            o.set_alpha(first)
        g = ramp(t, 16.4, 3.6)
        a = ramp(t, 16.2, 0.5)
        for o, xy in zip(scat, where):
            m = int(round(g * len(xy)))
            o.set_data(xy[:m, 0], xy[:m, 1])
        for num, k, other in heads:
            if num is not None:
                num.set_text("%d" % round(g * groups[k][0])), num.set_alpha(a)
            other.set_alpha(a)
        c.caption(t, acts)

    c.run(draw, frames)


def eye(frames=None):
    """How an eye diagram is made and read: a stream of levels, cut a message at a time, laid over itself; then what noise and slow edges do to
    the opening. The stream is a toy: three levels, an edge of a fifth of a message; the card's own simulated eye is the slide after it."""
    c = Clip("eye", "Lay every message over the last: an eye diagram",
             "One picture shows whether a threshold can tell the levels apart, and for how long its answer is right.", 23.0, still=12.6)
    ax = c.ax
    acts = [(0.0, "What a receiver sees: a level for each message, soft edges, and some noise."),
            (3.8, "Take a piece two messages long, step along by one, and lay each over the last."),
            (9.6, "The holes that no trace enters are the eyes. A threshold belongs in the middle of one."),
            (14.0, "More noise: the eyes close from above and below, and some traces cross by mistake."),
            (18.4, "Slower electronics: the eyes close from the sides, and the answer is right for a shorter time.")]
    n, m = 46, 60                                                         # messages, points a message
    rng = np.random.default_rng(5)
    lev = rng.integers(0, 3, n + 4).astype(float)
    for a, b in ((0, 1), (3, 2), (6, 0), (7, 2)):                         # the visible start shows every level
        lev[a] = b
    raw = np.repeat(lev, m)

    def soft(x, w):                                                       # an edge from 10 to 90 % in about w messages
        g = np.exp(-0.5 * (np.arange(-3 * m, 3 * m + 1) / (w * m / 2.56)) ** 2)
        return np.convolve(np.pad(x, 3 * m, mode="edge"), g / g.sum(), mode="valid")
    fast, slow = soft(raw, 0.22), soft(raw, 0.72)
    noise = soft(rng.standard_normal(len(raw)), 0.12)
    noise /= noise.std()
    # the stream
    sx0, sx1, sy, su, shown = 27.0, 153.0, 55.5, 6.2, 9.0                 # nine messages across
    k = (sx1 - sx0) / shown
    for v in range(3):
        ax.plot([sx0, sx1], [sy + su * v] * 2, color=fs.GRID, lw=1.5, zorder=1)
        label(ax, sx0 - 2.0, sy + su * v, "level %d" % v, size=T_NOTE, ha="right", color=fs.INK2)
    stream, = ax.plot([], [], color=fs.BLUE, lw=3.0, zorder=4)
    box = Rectangle((0, sy - 3.0), 2 * k, 2 * su + 6.0, fc=fs.ORANGE_WASH, ec=fs.ORANGE, lw=2.0, zorder=2)
    ax.add_patch(box)
    # the pile
    ex0, ex1, ey, eu = 46.0, 118.0, 21.0, 11.0
    ex = np.linspace(ex0, ex1, 2 * m + 1)
    for v in range(3):
        ax.plot([ex0, ex1], [ey + eu * v] * 2, color=fs.GRID, lw=1.5, zorder=1)
    label(ax, LEFT, 45.5, "the pieces,", ha="left", weight="bold"), label(ax, LEFT, 41.5, "one over another", ha="left", weight="bold")
    pile = [ax.plot([], [], color=fs.BLUE, lw=1.6, zorder=4)[0] for _ in range(n - 2)]
    ths = [ax.plot([ex0 - 1.5, ex1 + 1.5], [ey + eu * (v + 0.5)] * 2, color=fs.ORANGE, lw=2.4, ls=(0, (5, 3)), zorder=6)[0] for v in (0, 1)]
    t_txt = [label(ax, ex1 + 3.0, ey + eu * (v + 0.5), "a threshold", size=T_NOTE, ha="left") for v in (0, 1)]
    holes = [Polygon([(ex0 + 18.0 + 5.0 + 13.0 * (1 - math.cos(a)), ey + eu * (v + 0.5) + 3.7 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 40)], closed=True, fc=fs.AQUA, ec="none", alpha=0.0, zorder=3) for v in (0, 1)]
    for h in holes:
        ax.add_patch(h)
    ax.annotate("", (ex1, 16.0), (ex0, 16.0), arrowprops=dict(arrowstyle="<|-|>", color=fs.INK2, lw=1.5, mutation_scale=13), zorder=2)
    label(ax, ex1 + 3.0, 16.0, "two messages long", size=T_NOTE, ha="left", color=fs.INK2)
    c.footer("A toy signal. On this card a message lasts 20 ns and each axis has three or five levels. A comparator never picks a moment to look.")

    def draw(t):
        loud = 0.045 + 0.155 * ramp(t, 14.2, 2.2) - 0.15 * ramp(t, 18.4, 1.2)
        sl = ramp(t, 18.8, 2.2)
        x = fast * (1 - sl) + slow * sl + loud * noise
        # the box walks over the stream, then the stream slides under it, faster and faster
        done = float(np.interp(t, [3.8, 6.4, 9.2], [0.0, 5.0, n - 3.0])) if t < 9.2 else n - 3.0
        lead = max(0.0, min(done - 4.0, n - 2.0 - shown + 1))
        i0 = int(round(lead * m))
        seg = np.arange(i0, min(len(x), i0 + int(shown * m) + 1))
        stream.set_data(sx0 + k * (seg - i0) / m, sy + su * x[seg])
        stream.set_alpha(ramp(t, 0.1, 0.6))
        box.set_x(sx0 + k * (min(done, n - 3.0) + 0.5 - lead))
        box.set_visible(3.8 <= t < 9.4)
        for j, ln in enumerate(pile):
            on = j < done if t < 9.2 else True
            if on:
                a = j * m + m // 2
                ln.set_data(ex, ey + eu * x[a:a + 2 * m + 1])
                new_ = max(0.0, 1.0 - 1.6 * (done - j)) if t < 9.2 else 0.0
                ln.set_alpha(0.42 + 0.5 * new_), ln.set_linewidth(1.6 + 2.0 * new_)
            else:
                ln.set_data([], [])
        th = ramp(t, 10.4, 0.6)
        for a, b in zip(ths, t_txt):
            a.set_alpha(th), b.set_alpha(th)
        for h in holes:
            h.set_alpha(0.32 * ramp(t, 9.7, 0.6) * (1 - ramp(t, 14.0, 0.5)))
        c.caption(t, acts)

    c.run(draw, frames)


def fringe(frames=None):
    """Why radio astronomers share time. Left: a star's crests between the rays to two dishes, and the extra path to the far one. Right: the two
    signals, and their product averaged as the star moves: cos(2 pi times the extra path in waves). A slip of one clock shifts it."""
    c = Clip("fringe", "Two dishes, one star: why astronomers share time",
             "Multiply what two dishes hear, and average. The answer tells the star's direction, if their clocks agree.", 26.0, still=21.5)
    ax = c.ax
    acts = [(0.0, "A star's wave reaches one dish first, and the other after an extra stretch of path."),
            (5.0, "Multiply the two signals and average: in step gives plus, out of step gives minus."),
            (10.4, "The Earth turns, the extra path shrinks, and the product rises and falls: fringes."),
            (16.4, "Now the clock at dish 1 slips. The fringes shift, just as if the star had moved."),
            (21.0, "1 ps of slip turns the fringe by 2°. So each dish needs a clock that holds still to picoseconds.")]
    d1, d2, lam = np.array([22.0, 25.5]), np.array([66.0, 25.5]), 4.6
    B = d2[0] - d1[0]
    sin0, sin1 = 0.50, 0.20
    slip = 0.30                                                           # of a wave

    def sine(t):
        return sin0 + (sin1 - sin0) * min(1.0, max(0.0, (t - 10.6) / 5.4))
    ax.plot([11.0, 78.0], [18.0, 18.0], color=fs.AXIS, lw=2.0, zorder=1)
    hands, dishes = [], []
    for d, name in ((d1, "dish 1"), (d2, "dish 2")):
        ax.plot([d[0], d[0]], [18.0, d[1] - 2.2], color=fs.INK2, lw=4.0, zorder=3)
        bowl = Polygon([(0, 0)], closed=True, fc=fs.PANEL, ec=fs.INK2, lw=2.2, zorder=4)
        ax.add_patch(bowl), dishes.append((d, bowl))
        ax.add_patch(Circle((d[0] + 8.0, 21.6), 2.5, fc=fs.SURFACE, ec=fs.INK2, lw=2.0, zorder=5))
        hands.append((d, ax.plot([], [], color=fs.INK, lw=2.4, zorder=6, solid_capstyle="round")[0]))
        label(ax, d[0], 15.2, name, size=T_NOTE)
    crests = [ax.plot([], [], color=fs.BLUE, lw=2.2, zorder=2)[0] for _ in range(16)]
    rays = [ax.plot([], [], color=fs.GRID, lw=1.5, zorder=1)[0] for _ in range(2)]
    extra, = ax.plot([], [], color=fs.ORANGE, lw=6.0, zorder=5, solid_capstyle="butt")
    square, = ax.plot([], [], color=fs.INK2, lw=1.4, zorder=5)
    e_txt = label(ax, 0, 0, "the extra\npath", ha="right")
    s_txt = label(ax, 0, 0, "from the star", size=T_NOTE, color=fs.INK2, ha="left")
    # the two signals
    gx0, gx1, gy = 97.0, 152.0, 61.0
    label(ax, gx0, 73.0, "what the two dishes hear", ha="left", weight="bold")
    label(ax, gx0, 69.3, "earlier", size=T_NOTE, color=fs.INK2, ha="left"), label(ax, gx1, 69.3, "now", size=T_NOTE, color=fs.INK2, ha="right")
    ax.plot([gx0, gx1], [gy, gy], color=fs.GRID, lw=1.5, zorder=1)
    w1, = ax.plot([], [], color=fs.BLUE, lw=3.2, zorder=4)
    w2, = ax.plot([], [], color=fs.AQUA, lw=3.2, zorder=5)
    fs.legend_row(c.fig, [(fs.BLUE, "dish 1", "line"), (fs.AQUA, "dish 2", "line")], x=(gx0 + 26.0) / 160.0, y=0.572, size=T_NOTE)
    # the fringe
    fy, fu = 31.5, 8.6
    before = set(ax.get_children())
    label(ax, gx0, 45.0, "their product, averaged", ha="left", weight="bold")
    ax.plot([gx0, gx1], [fy, fy], color=fs.GRID, lw=1.5, zorder=1)
    label(ax, gx0 - 1.5, fy + fu, "+", size=T_LAB, ha="right", color=fs.INK2), label(ax, gx0 - 1.5, fy - fu, "\u2212", size=T_LAB, ha="right", color=fs.INK2)
    ax.annotate("", (gx1 + 1.0, 19.0), (gx0, 19.0), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    label(ax, gx1, 16.2, "the star's direction, as the Earth turns", size=T_NOTE, ha="right", color=fs.INK2)
    low = [o for o in ax.get_children() if o not in before]
    old, = ax.plot([], [], color=GREY, lw=2.4, ls=(0, (4, 3)), zorder=3)
    o_txt = label(ax, gx1, 45.0, "dashed: before", size=T_NOTE, ha="right", color=fs.INK2)
    fr, = ax.plot([], [], color=fs.ORANGE, lw=4.0, zorder=4, solid_capstyle="round")
    dot, = ax.plot([], [], "o", ms=16, mfc=fs.ORANGE, mec=fs.SURFACE, mew=2.5, zorder=7)
    grid = np.linspace(0, 1, 500)
    FX = lambda u: gx0 + (gx1 - gx0) * u                                  # noqa: E731
    waves = lambda sn: B * sn / lam                                       # noqa: E731
    c.footer("Drawn with waves far too long: at 5.8 GHz one is 5.2 cm, and lasts 172 ps. One turn of the fringe is one wave of extra path.")

    def draw(t):
        sn = sine(t)
        cs = math.sqrt(1 - sn * sn)
        u, v = np.array([sn, cs]), np.array([cs, -sn])                    # toward the star; along a crest, from ray 1 to ray 2
        off = slip * ramp(t, 16.8, 2.4)
        run = 0.55 * t                                                    # waves that have gone by
        top = (69.5 - d1[1]) / cs
        for r, d in zip(rays, (d1, d2)):
            e = d + u * top
            r.set_data([d[0], e[0]], [d[1], e[1]])
        for j, ln in enumerate(crests):
            a = (j + 1 - run % 1.0) * lam
            if a < 0.6 or a > top:
                ln.set_data([], [])
                continue
            q = min(B * cs, a * cs / sn)
            p0, p1 = d1 + u * a, d1 + u * a + v * q
            ln.set_data([p0[0], p1[0]], [p0[1], p1[1]])
        foot = d1 + u * B * sn
        on = ramp(t, 1.8, 0.8)
        extra.set_data([d1[0], foot[0]], [d1[1], foot[1]]), extra.set_alpha(on)
        a, b, q = foot - u * 2.4, foot - u * 2.4 + v * 2.4, foot + v * 2.4
        square.set_data([a[0], b[0], q[0]], [a[1], b[1], q[1]]), square.set_alpha(on)
        mid = d1 + u * B * sn * 0.62
        e_txt.set_position((mid[0] - 2.6, mid[1] + 1.4)), e_txt.set_alpha(on)
        s_ = d2 + u * top
        s_txt.set_position((s_[0] - 21.0, 72.6))
        for d, bowl in dishes:
            w = v * 5.2
            pts = [d + w * x + u * (2.6 * x * x - 1.6) for x in np.linspace(-1, 1, 21)]
            bowl.set_xy(pts)
        for k_, (d, h) in enumerate(hands):
            a = 2 * math.pi * (0.04 * t + (0.0 if k_ else off * 0.55))    # dish 1's clock gains: it writes each crest later, and dish 2's lead grows
            h.set_data([d[0] + 8.0, d[0] + 8.0 + 1.9 * math.sin(a)], [21.6, 21.6 + 1.9 * math.cos(a)])
        # the signals as each station writes them down by its own clock
        xs = np.linspace(0, 1, 400)
        ph = 2 * math.pi * (3.0 * xs - run)
        lag = waves(sn) + off
        w1.set_data(gx1 - (gx1 - gx0) * xs, gy + 6.0 * np.cos(ph))
        w2.set_data(gx1 - (gx1 - gx0) * xs, gy + 6.0 * np.cos(ph - 2 * math.pi * lag))      # newest at the right: dish 2 has each crest first
        # the fringe
        f_on = ramp(t, 5.0, 0.7)
        for o in low:
            o.set_alpha(f_on), o.set_visible(f_on > 0.02)
        sg = sin0 + (sin1 - sin0) * grid
        g = np.cos(2 * np.pi * (waves(sg) + off))
        at = (sn - sin0) / (sin1 - sin0)
        k_ = int(at * 499) + 1
        fr.set_data(FX(grid[:k_]), fy + fu * g[:k_]), fr.set_alpha(f_on)
        old.set_data(FX(grid), fy + fu * np.cos(2 * np.pi * waves(sg))), old.set_alpha(ramp(t, 16.6, 0.5)), o_txt.set_alpha(ramp(t, 16.6, 0.5))
        dot.set_data([FX(at)], [fy + fu * math.cos(2 * math.pi * (waves(sn) + off))]), dot.set_alpha(f_on)
        c.caption(t, acts)

    c.run(draw, frames)


def echo(frames=None):
    """A message that comes twice: straight, and by the ground. 30 m apart and 6.9 m up, the way by the ground is 33 m: 10 ns late. The copy is drawn at 0.6 of the direct wave's height
    (smooth or wet ground sends back about 0.8 of it, grass 0.3, and the antennas favour the straight way). The silence is gateware/fastpath/quiet.v's: from 14 ns after the answer for about 0.1 us."""
    c = Clip("echo", "The same message, twice",
             "A wave takes every way there is. A copy by a longer way comes late, and can look like news.", 34.0, still=17.6)
    ax = c.ax
    A, D, H = 0.6, 30.0, 6.9                                              # the copy's height; metres between the dishes, and up
    late = (math.hypot(D, 2 * H) - D) / 0.3
    assert abs(late - 10.0) < 0.3
    late, hold, wait = 10.0, 20.0, 1.5
    x0, x1, yd, yg = 30.0, 130.0, 67.0, 45.5                              # the dishes and the ground on the slide
    k = (x1 - x0) / D
    acts = [(0.0, "Most of the wave goes straight across. Some of it goes by the ground, a little farther."),
            (2.6, "A message leaves, 20 ns long. It has 30 m to go, and its copy by the ground has 33."),
            (7.6, "The message arrives, and the card answers. All is well."),
            (10.6, "10 ns later the copy arrives too, and while the message lasts the two add up."),
            (13.6, "Then the message is over, but its copy is not. What is left is past the threshold!"),
            (18.4, "To the comparators that is a new message, and the card answers what nobody sent."),
            (21.6, "The cure: once a message has been answered, keep silent until its copies are over."),
            (28.4, "That takes a clock, but the clock only ends an answer. It never makes one wait.")]
    ax.add_patch(Rectangle((8, yg - 2.2), 144, 2.2, fc="#e3e6ea", ec="none", zorder=1))
    label(ax, 10, yg + 2.0, "the ground", size=T_NOTE, color=fs.INK2, ha="left")
    dish(ax, x0 - 5.0, yd, 1, mast=yd - yg), dish(ax, x1 + 5.0, yd, -1, mast=yd - yg)
    label(ax, x0 - 9.5, yd, "sender", ha="right", size=T_NOTE), label(ax, x1 + 9.5, yd, "receiver", ha="left", size=T_NOTE)
    xm = (x0 + x1) / 2
    ax.plot([x0, x1], [yd, yd], color=fs.GRID, lw=2.0, zorder=2)
    ax.plot([x0, xm, x1], [yd, yg, yd], color=fs.GRID, lw=2.0, zorder=2)
    label(ax, xm, yd + 2.7, "straight: 30 m", size=T_NOTE, color=fs.INK2), label(ax, xm, yg + 13.0, "by the ground: 33 m, 10 ns later", size=T_NOTE, color=fs.INK2)
    d1 = ax.plot([], [], color=fs.BLUE, lw=9, solid_capstyle="butt", zorder=4)[0]
    d2 = ax.plot([], [], color=fs.BLUE, lw=9 * A, solid_capstyle="butt", alpha=0.55, zorder=4)[0]
    # what the receiver sees, against time from the front's arrival
    X = lambda u: 38.0 + (152.0 - 38.0) * (u + 4.0) / 46.0                # noqa: E731
    yb, U = 25.6, 8.2                                                     # the idle's height; units a step
    ax.plot([X(-4), X(42)], [yb, yb], color=fs.AXIS, lw=1.3, zorder=1)
    ax.plot([X(-4), X(42)], [yb + 0.5 * U] * 2, color=fs.INK2, lw=1.5, ls=(0, (6, 4)), zorder=2)
    label(ax, 36.0, yb + 0.5 * U, "threshold", size=T_NOTE, color=fs.INK2, ha="right")
    label(ax, 36.0, yb, "the idle", size=T_NOTE, color=fs.INK2, ha="right")
    label(ax, 36.0, yb + 1.45 * U, "what arrives", ha="right", weight="bold")
    label(ax, 36.0, 17.6, "what the card says", ha="right", weight="bold")
    tr, = ax.plot([], [], color=fs.BLUE, lw=3.5, zorder=6)
    ghost_fill = [None]
    bars = []
    for col in (fs.AQUA, fs.RED):
        b = Rectangle((0, 15.6), 0, 4.2, fc=col, ec="none", zorder=5)
        ax.add_patch(b)
        bars.append((b, label(ax, 0, 17.5, "the answer" if col == fs.AQUA else "a false answer", size=T_NOTE, color="#ffffff", weight="bold")))
    hush = Rectangle((0, 15.6), 0, 4.2, fc="#d5d9de", ec=fs.AXIS, lw=1.2, zorder=4)
    ax.add_patch(hush)
    hush_t = label(ax, 0, 17.5, "silent, for 0.1 µs", size=T_NOTE, weight="bold")
    over = label(ax, X(25.0), yb + 1.25 * U, "only the copy", size=T_NOTE)
    c.footer("Drawn for wet ground: the copy has 0.6 of the wave's height. The silence: gateware/fastpath/quiet.v. In a room the walls do the same.")

    def step(u):
        return 0.5 * (1 + np.tanh(u / 0.55))

    def level(u):
        return step(u) - step(u - hold) + A * (step(u - late) - step(u - late - hold))

    def when(t):
        """(which run, nanoseconds since the front arrived at the receiver)"""
        if t < 21.6:
            return 1, float(np.interp(t, [2.6, 7.6, 10.6, 13.6, 18.4, 21.0], [-100.0, 0.0, 9.6, 19.6, 27.0, 41.0]))
        return 2, float(np.interp(t, [21.6, 22.4, 24.6, 27.6, 31.0], [-60.0, -20.0, 0.0, 19.6, 41.0]))

    def along(pts, s0, s1):
        """the part of a broken line between two lengths along it, in metres"""
        P = np.array(pts, float)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        s0, s1 = max(s0, 0.0), min(s1, L[-1])
        if s1 <= s0:
            return [], []
        s = np.r_[s0, [v for v in L[1:-1] if s0 < v < s1], s1]
        return np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])

    def draw(t):
        run_, u = when(t)
        if t < 2.6:
            u = -1000.0
        front = (u + 100.0) * 0.3 * k                                     # slide units along the straight way
        d1.set_data(*along([(x0, yd), (x1, yd)], front - 6.0 * k, front))
        L2 = 2 * math.hypot(xm - x0, yd - yg)                             # the ground's way is drawn longer than it is: scaled to its 33 m
        f2 = (u + 100.0) / (100.0 + late) * L2
        d2.set_data(*along([(x0, yd), (xm, yg), (x1, yd)], f2 - hold / (100.0 + late) * L2, f2))
        us = np.linspace(-4.0, max(-4.0, min(u, 42.0)), 500)
        tr.set_data([X(v) for v in us], yb + U * level(us)) if u > -4 else tr.set_data([], [])
        if ghost_fill[0] is not None:
            ghost_fill[0].remove()
            ghost_fill[0] = None
        if u > hold + 1.0:
            g = np.linspace(hold + 0.9, min(u, late + hold + 0.5), 120)
            ghost_fill[0] = ax.fill_between([X(v) for v in g], yb, yb + U * level(g), color=fs.RED_WASH if run_ == 1 else "#eef0f2", lw=0, zorder=1.5)
        over.set_visible(u > 26.0)
        cut = 14.0
        spans = [(wait, min(u, hold + 0.3 if run_ == 1 else cut + wait)), (hold + 0.3, min(u, late + hold + 0.2)) if run_ == 1 else (0, 0)]
        for (b, tx), (a, e) in zip(bars, spans):
            on = e > a and u > a
            b.set_visible(on), b.set_x(X(a)), b.set_width(max(0.0, X(e) - X(a)))
            tx.set_visible(on and X(e) - X(a) > (15 if tx is bars[0][1] else 20)), tx.set_x((X(a) + X(e)) / 2)
        on = run_ == 2 and u > cut + wait
        hush.set_visible(on), hush.set_x(X(cut + wait)), hush.set_width(max(0.0, X(min(u, 42.0)) - X(cut + wait)))
        hush_t.set_visible(on and u > 24.0), hush_t.set_x((X(cut + wait) + X(min(u, 42.0))) / 2)
        c.caption(t, acts)

    c.run(draw, frames)


def window(frames=None):
    """Speed costs bandwidth. A step of rise time tr needs a band of 0.7 / tr round the carrier: 35 ns for a channel of 20 MHz, 1.08 ns for this card's 0.67 GHz (sim/baseband.py: 336 MHz a side).
    Everyone in that band is heard. Sizes from sim/concept/over_the_air.json: half a step at the comparators is the other wave's peak 6 dB under the idle."""
    c = Clip("window", "The price of speed: an open window",
             "A quick edge is a wide signal. A receiver that is to catch it must let in all that stands beside it.", 30.0, still=22.6)
    ax = c.ax
    acts = [(0.0, "Each user of a band has a channel. An ordinary receiver opens a window as wide as one."),
            (4.6, "It hears nobody else. But through a narrow window an edge comes in slowly: 35 ns."),
            (9.4, "For an edge of 1 ns the window must be 0.7 GHz wide. Now many others are inside."),
            (14.6, "Another's wave pushes the signal about. A weak one stays inside the lines: no harm."),
            (19.4, "A strong one gets there, and the card answers a message that nobody sent."),
            (24.4, "So aim the dishes, keep away from access points, and listen only when a message is due.")]
    # the band
    f0, f1 = 5.15, 6.35
    X = lambda f: 10.0 + 140.0 * (f - f0) / (f1 - f0)                     # noqa: E731
    y0 = 50.0
    ax.plot([X(f0), X(f1)], [y0, y0], color=fs.AXIS, lw=1.6, zorder=3)
    for f in (5.2, 5.4, 5.6, 5.8, 6.0, 6.2):
        ax.plot([X(f)] * 2, [y0, y0 - 1.2], color=fs.AXIS, lw=1.6, zorder=3)
        label(ax, X(f), y0 - 3.6, "%.1f" % f + (" GHz" if f == 6.2 else ""), size=T_NOTE, color=fs.INK2)
    others = [(5.18, 0.02, 7.5), (5.22, 0.02, 4.5), (5.29, 0.08, 6.0), (5.50, 0.02, 9.0), (5.58, 0.04, 5.0), (5.67, 0.04, 7.5), (5.745, 0.02, 10.5), (5.825, 0.02, 6.5), (5.985, 0.08, 6.0), (6.105, 0.08, 9.0), (6.225, 0.08, 5.0)]
    boxes = []
    for f, w, h in others:
        r = Rectangle((X(f - w / 2), y0), X(f + w / 2) - X(f - w / 2), h, fc=GREY, ec="none", zorder=4)
        ax.add_patch(r), boxes.append((f, r))
    fc = 5.785
    ax.plot([X(fc)] * 2, [y0, y0 + 14.0], color=fs.BLUE, lw=4.0, zorder=6)
    label(ax, X(fc) + 2.4, y0 + 13.2, "our carrier", size=T_NOTE, weight="bold", ha="left")
    win = Rectangle((0, y0), 0, 20.5, fc=fs.BLUE_WASH, ec=fs.BLUE, lw=2.0, zorder=2)
    ax.add_patch(win)
    wt = label(ax, 0, y0 + 22.7, "", size=T_NOTE, weight="bold")
    label(ax, 12.0, y0 + 14.0, "other people's channels", size=T_NOTE, color=fs.INK2, ha="left")
    # what comes out: an edge, then the idle with company
    x0, x1, yb, U = 34.0, 150.0, 25.5, 8.4
    ax.plot([x0, x1], [yb, yb], color=fs.AXIS, lw=1.3, zorder=1)
    ax.plot([x0, x1], [yb + 0.5 * U] * 2, color=fs.INK2, lw=1.5, ls=(0, (6, 4)), zorder=2)
    ax.plot([x0, x1], [yb - 0.5 * U] * 2, color=fs.INK2, lw=1.5, ls=(0, (6, 4)), zorder=2)
    label(ax, x0 - 2.0, yb + 0.5 * U, "threshold", size=T_NOTE, color=fs.INK2, ha="right"), label(ax, x0 - 2.0, yb - 0.5 * U, "threshold", size=T_NOTE, color=fs.INK2, ha="right")
    label(ax, x0 - 2.0, yb + 1.45 * U, "at the comparators", size=T_NOTE, ha="right", weight="bold")
    tr, = ax.plot([], [], color=fs.BLUE, lw=3.2, zorder=6)
    note = label(ax, x1, yb + 1.45 * U, "", size=T_LAB, ha="right", weight="bold")
    hits = [ax.plot([], [], "o", ms=13, color=fs.RED, zorder=8)[0] for _ in range(8)]
    wide_ = label(ax, (x0 + x1) / 2, 15.4, "", size=T_NOTE, color=fs.INK2)
    c.footer("The channels are examples. Window = 0.7 / the edge's 10 to 90 % time; this card's is 0.67 GHz. sim/concept/over_the_air.py")
    xs = np.linspace(x0, x1, 1400)

    def draw(t):
        wd = float(np.interp(t, [9.4, 11.4], [0.02, 0.67]))
        a, b = max(f0, fc - wd / 2), min(f1, fc + wd / 2)
        win.set_x(X(a)), win.set_width(X(b) - X(a))
        wt.set_position((X(fc), y0 + 22.7)), wt.set_text("the window: %s" % ("20 MHz" if wd < 0.03 else "%.2f GHz" % wd if wd < 0.66 else "0.7 GHz"))
        for f, r in boxes:
            inside = a < f < b and abs(f - fc) > 0.001
            r.set_facecolor(fs.ORANGE if inside else GREY)
        for h in hits:
            h.set_data([], [])
        if t < 14.6:                                                      # an edge through the window, 80 ns wide
            rise = 0.7 / wd
            u = np.linspace(-15, 85, len(xs))
            show = float(np.interp(t, [0.0, 0.8, 4.0], [0, 0, 1])) if t < 4.6 else float(np.interp(t, [4.6, 8.8], [0, 1])) if t < 9.4 else 1.0 if t < 11.4 else float(np.interp(t, [11.4, 13.6], [0, 1]))
            n = max(2, int(len(xs) * show))
            tau = rise / 1.7
            y = 0.5 * (1 + np.tanh((u - 10 - 0.9 * tau) / tau * 1.0))
            tr.set_data(xs[:n], yb + U * y[:n])
            note.set_text("the edge: %s" % ("35 ns" if wd < 0.03 else "%.0f ns" % rise if rise > 1.5 else "1 ns"))
            wide_.set_text("0.1 µs from end to end")
        else:
            size = 0.28 if t < 19.4 else 0.64
            u = np.linspace(0, 1, len(xs)) * 100.0 + (t - 14.6) * 9.0     # ns; it runs by
            burst = np.clip(np.sin(2 * np.pi * u / 74.0) * 3.0 + 1.2, 0, 1)
            y = size * burst * (0.72 * np.sin(2 * np.pi * 0.11 * u) + 0.28 * np.sin(2 * np.pi * 0.083 * u + 1.0))
            tr.set_data(xs, yb + U * y)
            over = np.abs(y) > 0.5
            starts = np.flatnonzero(over[1:] & ~over[:-1])
            for h, i in zip(hits, starts[:8]):
                h.set_data([xs[i + 1]], [yb + U * 0.5 * np.sign(y[i + 1])])
            note.set_text("a weak neighbour" if size < 0.5 else "a strong neighbour: false messages")
            wide_.set_text("the idle, 0.1 µs from end to end")
        c.caption(t, acts)

    c.run(draw, frames)


def forms(frames=None):
    """What a message is at each place on its way: bits, a point, a wave, a point, a pattern, bits. The 3 x 3 grid round the idle (I = 1, Q = 0) and its four thresholds as on this board; which bits mean
    which point is made up here. The wave in the air is drawn with 5 turns where there would be hundreds."""
    c = Clip("forms", "One message, five forms",
             "Bits, a point, a wave, a point, a pattern. Each names the same one of eight messages.", 37.0, still=20.5)
    ax = c.ax
    acts = [(0.0, "There are eight messages, so three bits name one. This one is 101."),
            (4.0, "To send it, its bits choose a point: here one step right and one up from the idle."),
            (8.4, "The point sets the wave: how tall it is, and how far its crests are shifted."),
            (12.6, "So a changed stretch of wave crosses the air. This is all that ever leaves the station."),
            (17.0, "At the other end the wave is turned back into a point, a little blurred by noise."),
            (21.4, "Four comparators each ask one question: past my line? Their answers are a pattern."),
            (25.8, "The pattern belongs to one message only: 101 again."),
            (29.0, "The next message, 010, takes the same way: another point, wave, pattern."),
            (34.2, "Nothing here needs a clock. Each form follows as soon as the one before it is there.")]
    msgs = [((1, 0, 1), (2, 1)), ((0, 1, 0), (1, -1))]
    # when each form changes: idle, message 1, idle, message 2
    T1, T2 = dict(bits=0.8, point=4.6, wave=8.8, rx=17.3, pat=22.0, out=26.0), dict(bits=28.9, point=29.6, wave=30.0, rx=32.4, pat=32.9, out=33.4)
    end1 = 28.6
    U, yc = 7.2, 45.5
    cols = [(13.5, 21.0, "bits"), (40.5, 25.0, "a point"), (78.0, 42.0, "a wave, in the air"), (115.5, 25.0, "a point again"), (144.5, 25.0, "a pattern, and bits")]
    boxes = []
    for x, w, name in cols:
        b = FancyBboxPatch((x - w / 2, 24.0), w, 42.0, boxstyle="round,pad=0,rounding_size=1.6", fc=fs.SURFACE, ec=fs.PANEL_EDGE, lw=1.6, zorder=0.5)
        ax.add_patch(b), boxes.append(b)
        label(ax, x, 69.6, name, weight="bold")
    for k in range(4):
        xa, xb = cols[k][0] + cols[k][1] / 2 + 0.5, cols[k + 1][0] - cols[k + 1][1] / 2 - 0.5
        ax.annotate("", (xb + 0.4, yc), (xa - 0.4, yc), arrowprops=dict(arrowstyle="-|>", color=fs.INK2, lw=2.0, mutation_scale=13, shrinkA=0, shrinkB=0), zorder=6)
    def digits(x, y, n, gap=5.6, size=21):
        out = []
        for i in range(n):
            r = FancyBboxPatch((x + (i - (n - 1) / 2) * gap - 2.3, y - 3.1), 4.6, 6.2, boxstyle="round,pad=0,rounding_size=0.8", fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.4, zorder=4)
            ax.add_patch(r)
            out.append((r, label(ax, x + (i - (n - 1) / 2) * gap, y - 0.35, "", size=size, weight="bold")))
        return out
    d_in = digits(cols[0][0], yc, 3)
    label(ax, cols[0][0], yc - 9.0, "one of eight", size=T_NOTE, color=fs.INK2)
    planes = []
    for x in (cols[1][0], cols[3][0]):
        for i in (0, 1, 2):
            for q in (-1, 0, 1):
                ax.plot([x + (i - 1) * U], [yc + q * U], "o", ms=9, color=fs.GRID, mew=0, zorder=2)
        planes.append(ax.plot([], [], "o", ms=17, color=fs.BLUE, zorder=8)[0])
        label(ax, x, 27.2, "I: across.  Q: up", size=T_NOTE, color=fs.INK2)
    label(ax, cols[1][0] + 0.0, yc - 3.4, "idle", size=T_NOTE, color=fs.INK2)
    xr = cols[3][0]
    lines = []
    for n, (p, q) in enumerate((((xr - U / 2, yc - 1.55 * U), (xr - U / 2, yc + 1.55 * U)), ((xr + U / 2, yc - 1.55 * U), (xr + U / 2, yc + 1.55 * U)),
                                ((xr - 1.25 * U, yc - U / 2), (xr + 1.55 * U, yc - U / 2)), ((xr - 1.25 * U, yc + U / 2), (xr + 1.55 * U, yc + U / 2)))):
        lines.append(ax.plot([p[0], q[0]], [p[1], q[1]], color=fs.INK2, lw=1.6, ls=(0, (6, 4)), zorder=3)[0])
        label(ax, *((q[0], q[1] + 2.0) if n < 2 else (p[0] - 1.5, p[1] - 0.2)), str(n + 1), size=T_NOTE, weight="bold")
    xw = cols[4][0]
    lamps = []
    for n in range(4):
        y = 61.2 - 5.6 * n
        label(ax, xw - 9.8, y, "past %d?" % (n + 1), size=T_NOTE, ha="left")
        o = Circle((xw + 7.2, y), 2.3, fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.4, zorder=4)
        ax.add_patch(o)
        lamps.append((o, label(ax, xw + 7.2, y - 0.25, "", size=T_NOTE, weight="bold")))
    ax.annotate("", (xw, 36.6), (xw, 40.2), arrowprops=dict(arrowstyle="-|>", color=fs.INK2, lw=2.0, mutation_scale=13, shrinkA=0, shrinkB=0), zorder=6)
    d_out = digits(xw, 31.0, 3)
    # the air
    x0, x1 = cols[2][0] - 19.5, cols[2][0] + 19.5
    xs = np.linspace(x0, x1, 900)
    w1, = ax.plot([], [], color=GREY, lw=2.4, zorder=4)
    w2, = ax.plot([], [], color=fs.BLUE, lw=3.0, zorder=5)
    label(ax, cols[2][0], 27.2, "grey: the idle's wave", size=T_NOTE, color=fs.INK2)
    c.footer("This board's 3 \u00d7 3 grid. Which bits mean which point is an example, and the wave is drawn with few of its turns.")
    rng = np.random.default_rng(4)
    shake = rng.normal(0, 0.055, (2, 400))
    span = 3.4                                                            # seconds that a step takes across the picture

    def of(t, key, soft=0.5):
        """the grid point that this form shows at t: (I, Q)"""
        a, b = ramp(t, T1[key], soft) - ramp(t, end1, 0.35), ramp(t, T2[key], min(soft, 0.35))
        p, q = msgs[0][1], msgs[1][1]
        return 1 + a * (p[0] - 1) + b * (q[0] - 1), a * p[1] + b * q[1]

    def put(ds, bits, on):
        for (r, tx), v in zip(ds, bits):
            tx.set_text(str(v) if on else "")
            r.set_facecolor(fs.BLUE_WASH if on else fs.PANEL), r.set_edgecolor(fs.BLUE if on else fs.PANEL_EDGE)

    def draw(t):
        now = T1 if t < end1 else T2
        m = msgs[0 if t < end1 else 1]
        put(d_in, m[0], t >= now["bits"]), put(d_out, m[0], t >= now["out"])
        i, q = of(t, "point")
        planes[0].set_data([cols[1][0] + (i - 1) * U], [yc + q * U])
        i, q = of(t, "rx")
        k = int(t * 12) % 400
        i, q = i + shake[0][k], q + shake[1][k]
        planes[1].set_data([xr + (i - 1) * U], [yc + q * U])
        # the wave: at x it is what the sender's point was (x - x0) / speed ago
        sp = span if t < end1 + 0.1 else 2.0
        A, P = np.empty(len(xs)), np.empty(len(xs))
        for n, x in enumerate(xs):
            a, b = of(t - sp * (x - x0) / (x1 - x0), "wave", 0.25)
            A[n], P[n] = math.hypot(a, b), math.atan2(b, a)
        y = yc + 4.4 * A * np.sin(2 * math.pi * (5 * (x1 - xs) / (x1 - x0) + t * 0.55) + P)
        other = (np.abs(A - 1) > 0.05) | (np.abs(P) > 0.05)
        w1.set_data(xs, np.where(other, np.nan, y)), w2.set_data(xs, np.where(other, y, np.nan))
        on = t >= now["pat"]
        pat = [m[1][0] > 0.5, m[1][0] > 1.5, m[1][1] > -0.5, m[1][1] > 0.5]
        for n, (o, tx) in enumerate(lamps):
            lit = on and (t - now["pat"]) >= (0.7 * n if now is T1 else 0.08 * n)
            tx.set_text(("1" if pat[n] else "0") if lit else ""), tx.set_color("#ffffff" if pat[n] else fs.INK)
            o.set_facecolor(fs.BLUE if lit and pat[n] else fs.SURFACE if lit else fs.PANEL), o.set_edgecolor(fs.BLUE if lit else fs.PANEL_EDGE)
            hot = now is T1 and lit and (t - now["pat"]) < 0.7 * (n + 1)
            lines[n].set_color(fs.BLUE if hot else fs.INK2), lines[n].set_linewidth(3.2 if hot else 1.6)
        at = [now[k_] for k_ in ("bits", "point", "wave", "rx", "pat")]
        cur = max([n for n, a in enumerate(at) if t >= a], default=-1)
        for n, b in enumerate(boxes):
            here = n == cur and t < 34.2
            b.set_edgecolor(fs.BLUE if here else fs.PANEL_EDGE), b.set_linewidth(3.0 if here else 1.6)
        c.caption(t, acts)

    c.run(draw, frames)


def sampler(frames=None):
    """How a clock of 4 ns draws a picture in steps of 12 ps: the signal is sent over and over, and looked at once a turn, a little later each time. The waveform is measured (gateware/fastpath/chip on a
    ZU9EG, 2026-12-29, measured.json): the plain table's output while a message passes a wrong window. The steps in the first half are drawn larger than they are."""
    m = json.load(open(os.path.join(ROOT, "gateware", "fastpath", "chip", "measured.json")))["waves"]
    tn, v = np.array(m["t_ps"]) / 1000.0, np.array(m["stays_0"])
    a, b = -0.5, 1.9                                                      # ns, what one window shows
    c = Clip("sampler", "A slow clock that sees a fast edge", "A register can look once every 4 ns. This picture has a point every 0.012 ns.", 35.0, evidence="measured", still=33.0)
    ax = c.ax
    acts = [(0.0, "Something happens on this wire, and half a nanosecond later it is over."),
            (3.8, "The chip's clock ticks every 4 ns. It gets one look, and may miss it all."),
            (8.0, "But the same thing can be made to happen again and again."),
            (11.6, "So look once each time, and each time a little later."),
            (18.4, "Side by side, the looks of many turns draw one event."),
            (24.2, "Each look says only 0 or 1. So look 256 times at each place, and count the ones."),
            (29.6, "This is a real wire inside an FPGA: a wrong answer, half a nanosecond long.")]
    W, G0, X0 = 25.0, 3.6, 10.4                                           # a turn's width, the gap between turns
    top, h = 53.0, 12.0
    X = lambda k, u: X0 + k * (W + G0) + W * (np.asarray(u) - a) / (b - a)    # noqa: E731
    show = (tn >= a) & (tn <= b)
    label(ax, X0, top + h + 5.4, "the wire", ha="left", weight="bold")
    turns = []
    for k in range(5):
        base, = ax.plot([], [], color=GREY, lw=3.0, zorder=3)
        look, = ax.plot([], [], color=fs.ORANGE, lw=2.2, zorder=4)
        dot, = ax.plot([], [], "o", ms=13, color=fs.ORANGE, mec=fs.SURFACE, mew=2, zorder=6)
        word = label(ax, X0 + k * (W + G0) + W / 2, top - 4.4, "", size=T_NOTE, color=fs.INK2)
        turns.append((base, look, dot, word))
    # the picture
    bx, by, bw, bh = 34.0, 20.0, 92.0, 21.0
    PX, PY = lambda u: bx + bw * (np.asarray(u) - a) / (b - a), lambda q: by + 2.0 + (bh - 5.0) * np.asarray(q)      # noqa: E731
    ax.plot([bx, bx + bw], [by, by], color=fs.AXIS, lw=1.5, zorder=2)
    for u in (0.0, 0.5, 1.0, 1.5):
        ax.plot([PX(u)] * 2, [by, by - 1.0], color=fs.AXIS, lw=1.5, zorder=2)
        label(ax, PX(u), by - 3.2, "%g ns" % u, size=T_NOTE, color=fs.INK2)
    label(ax, bx - 2.0, float(PY(1)), "1", size=T_NOTE, ha="right", color=fs.INK2), label(ax, bx - 2.0, float(PY(0)), "0", size=T_NOTE, ha="right", color=fs.INK2)
    label(ax, bx - 7.0, float(PY(0.5)), "the looks,\nside by side", weight="bold", ha="right")
    pts, = ax.plot([], [], "o", ms=10, color=fs.ORANGE, mec=fs.SURFACE, mew=1.5, zorder=6)
    line, = ax.plot([], [], color=fs.BLUE, lw=3.2, zorder=7)
    n_ = label(ax, bx + bw + 4.0, float(PY(0.5)), "", size=T_NOTE, ha="left", color=fs.INK2)
    c.footer("Measured inside a ZU9EG FPGA, 2026-12-29 (gateware/fastpath/chip). A turn is 256 ns, and most of it is left out here.")
    coarse = a + (np.arange(40) + 0.5) * (b - a) / 40
    val = np.interp(coarse, tn, v) > 0.5

    def draw(t):
        k_on = 1 if t < 8.0 else min(5, 1 + int((t - 8.0) / 0.5))
        # how many looks have been taken
        n = 0 if t < 4.6 else 1 if t < 11.8 else min(5, 1 + int((t - 11.8) / 1.25)) if t < 18.4 else min(40, 5 + int((t - 18.4) / 0.13))
        for k, (base, look, dot, word) in enumerate(turns):
            if k >= k_on:
                base.set_data([], []), look.set_data([], []), dot.set_data([], []), word.set_text("")
                continue
            base.set_data(X(k, tn[show]), top + h * v[show])
            word.set_text("once" if k == 0 else "again")
            # turn k holds the newest look whose number is k modulo 5; the first look, alone, comes too late
            i = None
            if t < 11.8:
                i = 38 if (n and k == 0) else None
            else:
                mine = [j for j in range(n) if j % 5 == k]
                i = mine[-1] * (3 if n <= 5 else 1) + (3 if n <= 5 else 0) if mine else None
            if i is None or t > 24.2:
                look.set_data([], []), dot.set_data([], [])
            else:
                x = float(X(k, coarse[i]))
                look.set_data([x, x], [top - 1.6, top + h + 1.6]), dot.set_data([x], [top + h * val[i]])
        if t < 11.8:
            pts.set_data([], [])
        elif n <= 5:
            j = [3 * i + 3 for i in range(n)]
            pts.set_data(PX(coarse[j]), PY(val[j]))
        else:
            pts.set_data(PX(coarse[:n]), PY(val[:n]))
        u = np.clip((t - 24.8) / 3.6, 0, 1)
        if u > 0:
            pts.set_data([], []) if u >= 1 else pts.set_data(PX(coarse), PY(val))
            s_ = show & (tn <= a + (b - a) * u)
            line.set_data(PX(tn[s_]), PY(v[s_]))
        else:
            line.set_data([], [])
        n_.set_text("%d looks" % n if 11.8 <= t < 24.8 else "" if t < 11.8 else "%d places,\n256 looks each" % show.sum())
        c.caption(t, acts)

    c.run(draw, frames)


def budget(frames=None):
    """Follow the power across the link, in decibels: a waterfall from the transmitter to the receiver's noise. The numbers are the README's link
    budget: +20 dBm, two 24 dBi dishes, 107.7 dB at 1 km, 4 dB allowed for cables, pointing and connectors, -88 dBm of noise in 200 MHz at 3 dB of noise figure."""
    lam = 299792458.0 / 5.8e9
    air = 20 * math.log10(4 * math.pi * 1000.0 / lam)
    floor = -174 + 10 * math.log10(200e6) + 3.0
    lost, snr = 4.0, 20 + 24 - air + 24 - floor - 4.0
    assert 107.6 < air < 107.8 and -88.1 < floor < -87.9 and 44.2 < snr < 44.4 and 5.5e10 < 10 ** (air / 10) < 6.5e10
    c = Clip("budget", "Follow the power: 100 mW leaves, 40 nW is plenty",
             "In decibels a chain of multiplications is a staircase: ten times more is up 10, a tenth is down 10.", 27.0, evidence="estimated", still=19.5)
    ax = c.ax
    acts = [(0.0, "The transmitter sends 100 milliwatts. Its name in decibels is +20 dBm."),
            (4.0, "A dish aims it: along the beam the wave is 250 times stronger. Times 250 is up 24."),
            (8.0, "Over 1 km the wave spreads. A plain antenna would catch one part in 60 billion: down 108."),
            (12.4, "The other dish gathers, up 24. Cables and pointing take 4. What arrives is 40 nanowatts."),
            (17.0, "The receiver's noise lies 44 lower. The 3 \u00d7 3 grid needs 32 of that; 6 are held back."),
            (22.0, "Twice as far costs 6 more, and then nothing is left over. So the reach is 2 km.")]
    x0, y0, k = 30.0, 18.0, 0.352                                         # the slide's x of the first bar; y of -100 dBm; units a dB
    Y = lambda d: y0 + k * (d + 100.0)                                    # noqa: E731
    for d, w in ((40, "10 W"), (20, "100 mW"), (0, "1 mW"), (-20, "10 \u00b5W"), (-40, "100 nW"), (-60, "1 nW"), (-80, "10 pW")):
        ax.plot([x0 - 3.0, 153.0], [Y(d)] * 2, color=fs.GRID, lw=1.3, zorder=1)
        label(ax, x0 - 4.0, Y(d), w, size=T_NOTE, ha="right", color=fs.INK2)
    label(ax, LEFT, 73.5, "power", ha="left", weight="bold")
    lev = [None, 20.0, 44.0, 44.0 - air, 68.0 - air, 68.0 - air - lost]
    names = ["transmitter", "dish", "1 km", "dish", "cables"]
    says = ["+20 dBm", "+24", "\u2212108", "+24", "\u22124"]
    t_on = [0.5, 4.4, 8.4, 12.8, 14.6]
    pitch, wide = 17.0, 10.0
    bars, joins, txt, nm = [], [], [], []
    for j in range(5):
        x = x0 + pitch * j
        r = Rectangle((x, 0), wide, 0, fc=fs.BLUE if j == 0 else fs.AQUA if says[j][0] == "+" else fs.ORANGE, ec="none", zorder=4)
        ax.add_patch(r), bars.append(r)
        joins.append(ax.plot([], [], color=fs.INK2, lw=1.6, ls=(0, (4, 3)), zorder=3)[0])
        txt.append(label(ax, x + wide / 2, 0, says[j], weight="bold", z=11))
        nm.append(label(ax, x + wide / 2, 14.4, names[j], size=T_NOTE, color=fs.INK2))
    nx0, nx1 = x0 + pitch * 5 - 3.5, 153.0
    here, = ax.plot([], [], color=fs.BLUE, lw=5.0, zorder=6, solid_capstyle="butt")
    h_txt = label(ax, nx0 + 12.0, 0, "", ha="left", weight="bold")
    band = Rectangle((nx0, y0), nx1 - nx0, Y(floor) - y0, fc=GREY, ec="none", alpha=0.0, zorder=2)
    ax.add_patch(band)
    n_txt = label(ax, (nx0 + nx1) / 2, 14.4, "the receiver's noise", size=T_NOTE, color=fs.INK2)
    parts = []
    for a, b, col, word in ((0.0, 32.1, "#bcd9fb", "32 needed"), (32.1, 38.1, "#f9cdb4", "6 held back"), (38.1, snr, "#b4e8dc", "6 to spare")):
        r = Rectangle((nx0 + 2.0, Y(floor + a)), 8.0, k * (b - a), fc=col, ec=fs.SURFACE, lw=1.5, zorder=4)
        ax.add_patch(r)
        parts.append((r, label(ax, nx0 + 12.0, Y(floor + (a + b) / 2) + {"6": -0.5, "7": 0.15}.get(word[0] if a < 38 else "7", 0.0), word, size=T_NOTE, ha="left"), a, b))
    c.footer("Free space, 5.8 GHz, two 24 dBi dishes, 200 MHz, 3 dB noise figure; 4 dB allowed for cables, pointing and connectors.")

    def draw(t):
        far = 20 * math.log10(2.0) * ramp(t, 22.4, 1.6)                   # the second kilometre
        L = [lev[1], lev[2], lev[3] - far, lev[4] - far, lev[5] - far]
        prev = [-100.0, L[0], L[1], L[2], L[3]]
        for j in range(5):
            a = ramp(t, t_on[j], 1.4 if j == 2 else 0.9)
            b0, b1 = prev[j], prev[j] + (L[j] - prev[j]) * a
            bars[j].set_y(Y(min(b0, b1))), bars[j].set_height(k * abs(b1 - b0))
            on = 1.0 if a > 0.95 else 0.0
            x = x0 + pitch * j
            if j == 2:
                yt = Y((b0 + b1) / 2)
                txt[j].set_color("#ffffff"), txt[j].set_fontsize(T_NOTE)
            else:
                yt = Y(max(b0, b1)) + 2.8
            txt[j].set_position((x + wide / 2, yt)), txt[j].set_alpha(on)
            nm[j].set_alpha(ramp(t, t_on[j] - 0.3, 0.5))
            if j < 4:
                q = ramp(t, t_on[j + 1] - 0.4, 0.4)
                joins[j].set_data([x + wide, x + wide + (pitch - wide) * q], [Y(L[j])] * 2), joins[j].set_visible(q > 0)
        txt[2].set_text("\u2212108" if far < 3 else "\u2212114")
        nm[2].set_text("1 km" if far < 3 else "2 km")
        q = ramp(t, 15.6, 0.7)
        xb = x0 + pitch * 4 + wide
        here.set_data([xb, xb + (nx0 + 11.0 - xb) * q], [Y(L[4])] * 2), here.set_visible(q > 0)
        h_txt.set_position((nx0 + 12.0, Y(L[4]) + 2.9)), h_txt.set_alpha(ramp(t, 16.2, 0.4))
        h_txt.set_text("%.0f nW arrive" % (10 ** (L[4] / 10) * 1e6 if far > 0.3 else 40))
        o = ramp(t, 17.2, 0.6)
        band.set_alpha(0.55 * o), n_txt.set_alpha(o)
        for i, (r, tx, a, b) in enumerate(parts):
            o = ramp(t, 17.8 + 1.1 * i, 0.5)
            top = min(b, snr - far)
            h = max(0.0, top - a)
            r.set_height(k * h), r.set_alpha(o)
            tx.set_alpha(o * (1.0 if i < 2 else 1.0 - ramp(t, 22.4, 0.6)))
        c.caption(t, acts)

    c.run(draw, frames)


def howl(frames=None):
    """Two amplifiers on one supply: a little of the second one's output climbs its coil, runs along the supply and comes down at its own input. Larger each lap: a howl. A
    capacitor of the right size where each coil meets the supply sends it to ground instead."""
    c = Clip("howl", "Two amplifiers, one supply: how a circuit howls",
             "The second amplifier can hear itself through the wire that feeds both.", 27.0, still=13.6)
    ax = c.ax
    y, top = 38.0, 66.0                                                   # the signal's line, the supply's
    xa, xb, n1, n2, out = 24.0, 74.0, 52.0, 99.0, 110.0                   # the amplifiers, the two nodes, the end
    acts = [(0.0, "Two amplifiers in a row lift a faint signal. One supply line feeds both, through a coil each."),
            (5.0, "A little of the second one's output climbs its coil, runs along the supply..."),
            (8.2, "...and comes down at its own input. It is amplified again, and goes round again."),
            (12.0, "Back larger than it left: it grows on its own, like a microphone near its loudspeaker."),
            (17.0, "The capacitor where each coil meets the supply was too small. One 100 times larger..."),
            (20.6, "...and the leak runs through it to ground. Each lap comes back smaller, and all is quiet.")]
    ax.plot([9, xa], [y, y], color=fs.INK2, lw=2.2, zorder=2), ax.plot([xa + 13, xb], [y, y], color=fs.INK2, lw=2.2, zorder=2)
    ax.plot([xb + 13, out], [y, y], color=fs.INK2, lw=2.2, zorder=2)
    ax.plot([9, 9], [y, y + 9], color=fs.INK2, lw=2.2), ax.plot([5.5, 9, 12.5], [y + 13, y + 8, y + 13], color=fs.INK2, lw=2.2)
    label(ax, 10, y - 5, "antenna", size=T_NOTE, color=fs.INK2)
    for x, s_ in ((xa, "first"), (xb, "second")):
        ax.add_patch(Polygon([(x, y - 8), (x, y + 8), (x + 13, y)], closed=True, fc=fs.SURFACE, ec=fs.INK, lw=2.4, zorder=4))
        label(ax, x + 5.0, y - 12.4, s_ + "\namplifier", size=T_NOTE)
    label(ax, out + 1, y - 8.5, "to the mixer", size=T_NOTE, color=fs.INK2, ha="right")
    ax.plot([24, n2], [top, top], color=fs.INK2, lw=4.0, zorder=2, solid_capstyle="round")
    label(ax, 23, top + 4.6, "the supply both share, 5.5 V", size=T_LAB, ha="left", weight="bold")
    zz = np.linspace(0, 1, 200)
    for x in (n1, n2):                                                    # the coils, and a capacitor to ground beside each
        ax.plot([x, x], [y, 45], color=fs.INK2, lw=2.2, zorder=2), ax.plot([x, x], [57, top], color=fs.INK2, lw=2.2, zorder=2)
        ax.plot(x + 1.7 * np.sin(2 * math.pi * 4 * zz) * np.minimum(1, 8 * np.minimum(zz, 1 - zz)), 45 + 12 * zz, color=fs.INK2, lw=2.2, zorder=3)
    label(ax, n1 - 4, 51, "coil", size=T_NOTE, color=fs.INK2, ha="right"), label(ax, n2 - 4, 51, "coil", size=T_NOTE, color=fs.INK2, ha="right")
    caps = []
    for x in (n1, n2):
        cx = x + 9.0
        q = [ax.plot([x, cx, cx], [61, 61, 56.6], color=fs.AQUA, lw=2.6, zorder=3)[0], ax.plot([cx - 2.6, cx + 2.6], [56.6, 56.6], color=fs.AQUA, lw=4, zorder=3)[0],
             ax.plot([cx - 2.6, cx + 2.6], [54.9, 54.9], color=fs.AQUA, lw=4, zorder=3)[0], ax.plot([cx, cx], [54.9, 50.5], color=fs.AQUA, lw=2.6, zorder=3)[0]]
        q += [ax.plot([cx - w, cx + w], [50.5 - k * 1.1] * 2, color=fs.AQUA, lw=2.6, zorder=3)[0] for k, w in enumerate((2.4, 1.5, 0.6))]
        q.append(label(ax, cx, 45.4, "ground", size=T_NOTE, color=fs.INK2))
        q.append(label(ax, cx + 4.0, 55.8, "10 pF", size=T_NOTE, color=fs.INK2, ha="left"))
        caps.append(q)
    # the signal on its way, and the leak on its rounds
    sig, = ax.plot([], [], color=fs.BLUE, lw=3.2, zorder=5)
    lap = [(n2, y), (n2, top), (n1, top), (n1, y), (xb, y), (xb + 13, y), (n2, y)]
    P = np.array(lap, float)
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    trail, = ax.plot([], [], color=fs.ORANGE, lw=5.0, alpha=0.45, zorder=6, solid_capstyle="round")
    dot = ax.plot([], [], "o", ms=14, color=fs.ORANGE, zorder=8)[0]
    down = ax.plot([], [], "o", ms=14, color=fs.ORANGE, zorder=8)[0]
    # what the second amplifier puts out, against time
    gx0, gx1, gy, gh = 121.0, 154.0, 46.0, 17.0
    ax.plot([gx0, gx1], [gy, gy], color=fs.GRID, lw=1.5, zorder=1)
    label(ax, (gx0 + gx1) / 2, top + 4.6, "the leak, lap after lap", weight="bold")
    tr, = ax.plot([], [], color=fs.ORANGE, lw=2.6, zorder=5)
    label(ax, gx0, gy - 21.0, "start", size=T_NOTE, color=fs.INK2, ha="left"), label(ax, gx1, gy - 21.0, "later", size=T_NOTE, color=fs.INK2, ha="right")
    ax.annotate("", (gx1 - 7, gy - 21.0), (gx0 + 7, gy - 21.0), arrowprops=dict(arrowstyle="-|>", color=fs.INK2, lw=1.5, mutation_scale=14))
    verdict = label(ax, (gx0 + gx1) / 2, gy - 26.0, "", size=T_LAB, weight="bold")
    c.footer("This board, computed: each amplifier alone is stable, but with 10 pF the pair could howl near 0.8 GHz. It has 1 nF now.")
    T0, T1, LAP1, LAP = 5.0, 17.0, 5.2, 1.7                               # the first lap is slow, to be followed; then quicker

    def lapped(t):
        """laps gone, before the cure"""
        u = t - T0
        return 0.0 if u < 0 else u / LAP1 if u < LAP1 else 1 + (u - LAP1) / LAP

    def at(q):
        q = (q % 1.0) * d[-1]
        return np.interp(q, d, P[:, 0]), np.interp(q, d, P[:, 1])

    def size(n):
        return 0.10 * 1.52 ** n

    end = lapped(T1)

    def draw(t):
        xs = np.linspace(9, out, 700)
        g = np.where(xs < xa, 0.5, np.where(xs < xb, 1.5, 4.2))
        inside = ((xs > xa) & (xs < xa + 13)) | ((xs > xb) & (xs < xb + 13))
        ys = y + g * np.sin(2 * math.pi * (xs / 5.0 - 1.1 * t))
        ys[inside] = np.nan
        sig.set_data(xs, ys), sig.set_alpha(1.0 - 0.65 * ramp(t, 4.6, 0.6))
        cure = ramp(t, T1 + 0.2, 0.8)
        for q in caps:                                                    # grey and thin at first: too small to help
            for a in q[:-2]:
                a.set_color(fs.AQUA if cure > 0.5 else GREY)
            for a, w0, w1 in ((q[1], 2.0, 6.0), (q[2], 2.0, 6.0)):
                a.set_linewidth(w0 + (w1 - w0) * cure)
            q[-1].set_text("1 nF" if cure > 0.5 else "10 pF"), q[-1].set_fontweight("bold" if cure > 0.5 else "normal")
        dot.set_visible(False), trail.set_visible(False), down.set_visible(False)
        n = lapped(min(t, T1))
        if T0 < t < T1 + 0.2:
            dot.set_visible(True), trail.set_visible(True)
            dot.set_data([at(n)[0]], [at(n)[1]]), dot.set_markersize(10 + 26 * min(1.0, size(n)))
            back = np.linspace(max(0, n - 0.16), n, 60)
            trail.set_data(*np.array([at(b) for b in back]).T), trail.set_linewidth(3 + 9 * min(1.0, size(n)))
        k = (t - T1 - 1.8) / 1.5
        if 0 < k < 5:                                                     # with the capacitor: up the coil, and down to ground, smaller each time
            m = k % 1.0
            way = np.array([(n2, y), (n2, 61), (n2 + 9, 61), (n2 + 9, 50.5)], float)
            e = np.r_[0, np.cumsum(np.hypot(*np.diff(way, axis=0).T))]
            down.set_visible(True), down.set_data([np.interp(m * e[-1], e, way[:, 0])], [np.interp(m * e[-1], e, way[:, 1])])
            down.set_markersize(6 + 22 * 0.45 ** int(k))
        # the record
        total = end + 5.0
        u = np.linspace(0, 1, 900)
        L = u * total
        now = n if t < T1 + 1.8 else end + max(0.0, k)
        a = np.where(L < end, np.minimum(1.0, 0.10 * 1.52 ** L), np.minimum(1.0, 0.10 * 1.52 ** end) * 0.38 ** np.maximum(0.0, L - end))
        w = gy + gh * a * np.sin(2 * math.pi * 3.0 * L)
        see = L <= now
        tr.set_data(gx0 + (gx1 - gx0) * u[see], w[see])
        if t < 12.0:
            verdict.set_text("")
        elif t < T1:
            verdict.set_text("grows: a howl"), verdict.set_alpha(ramp(t, 12.0, 0.4))
        elif t > 21.5:
            verdict.set_text("dies away: quiet"), verdict.set_alpha(ramp(t, 21.5, 0.4))
        else:
            verdict.set_alpha(1.0 - ramp(t, T1, 0.4))
        c.caption(t, acts)

    c.run(draw, frames)


def dither(frames=None):
    """A wave a tenth of a converter's step high. One record says nothing; lift the wave a little, eight times, and the mean of the eight records is the wave at its true size."""
    from math import erf
    c = Clip("dither", "Measuring what is smaller than the smallest step",
             "A converter only counts whole steps. Lift the signal a little, eight times, and average.", 27.0, still=20.0)
    ax = c.ax
    A, SD = 0.10, 0.07                                                    # the wave and the receiver's own noise, in steps
    x0, x1 = 22.0, 100.0
    sy, step = 30.0, 17.0                                                 # the lower step's line, one step in canvas units
    acts = [(0.0, "A converter counts whole steps. This wave is only a tenth of a step high."),
            (4.4, "With the receiver's own noise on it, it still crosses no edge. This record shows no wave."),
            (9.0, "Now lift everything by an eighth of a step, and record again. And again..."),
            (13.5, "Near a step's edge, the wave's crests are counted one higher and its troughs are not."),
            (18.0, "The mean of all eight records is the wave, at its true size. The noise smooths the rest."),
            (23.0, "Noise can do the lifting too: radio telescopes often record with only 1 or 2 bits.")]
    cyc = 5.0
    xs = np.linspace(x0, x1, 1400)
    ph = 2 * math.pi * cyc * (xs - x0) / (x1 - x0)
    rng = np.random.default_rng(5)
    hiss = np.convolve(rng.normal(size=xs.size + 8), np.ones(9) / 3.0, "valid") * SD
    label(ax, x0, 73.5, "what goes in", weight="bold", ha="left")
    for k in range(3):
        ax.plot([x0, x1], [sy + k * step] * 2, color=fs.AXIS, lw=2.0, zorder=2)
    for k in range(2):
        label(ax, x0 - 2, sy + (k + 0.5) * step, "count\n%d" % (20 + k), size=T_NOTE, color=fs.INK2, ha="right")
    ax.annotate("", (x1 + 2.5, sy + step), (x1 + 2.5, sy), arrowprops=dict(arrowstyle="<|-|>", color=fs.INK2, lw=1.5, mutation_scale=12))
    label(ax, x1 + 4.0, sy + step / 2, "one\nstep", size=T_NOTE, color=fs.INK2, ha="left")
    wave, = ax.plot([], [], color=fs.BLUE, lw=2.8, zorder=5)
    lift = label(ax, x1, 68.5, "", size=T_NOTE, color=fs.INK2, ha="right")
    code, = ax.plot([], [], color=fs.ORANGE, lw=3.0, zorder=4)
    label(ax, x0, 24.2, "what is counted", weight="bold", ha="left")
    cy, ch = 16.0, 5.0
    label(ax, x0 - 2, cy, "20", size=T_NOTE, color=fs.INK2, ha="right"), label(ax, x0 - 2, cy + ch, "21", size=T_NOTE, color=fs.INK2, ha="right")
    # right: the mean of the records so far, much magnified
    rx0, rx1, ry, rk = 118.0, 154.0, 46.0, 125.0
    label(ax, (rx0 + rx1) / 2, 73.5, "the mean of the records", weight="bold")
    label(ax, (rx0 + rx1) / 2, 67.0, "enlarged; dashed: the true wave", size=T_NOTE, color=fs.INK2)
    ax.plot([rx0 - 3.0, rx0 - 1.6, rx0 - 1.6, rx0 - 3.0], [ry, ry, ry + rk * A, ry + rk * A], color=fs.INK2, lw=1.5)
    label(ax, rx0 - 3.8, ry + rk * A / 2, "0.1\nstep", size=T_NOTE, color=fs.INK2, ha="right")
    ax.plot([rx0, rx1], [ry, ry], color=fs.GRID, lw=1.5, zorder=1)
    u = np.linspace(0, 1, 300)
    ax.plot(rx0 + (rx1 - rx0) * u, ry + rk * A * np.sin(4 * math.pi * u), color=fs.BLUE, lw=2.2, ls=(0, (5, 4)), zorder=6)
    mean, = ax.plot([], [], color=fs.ORANGE, lw=3.4, zorder=5)
    txt = label(ax, (rx0 + rx1) / 2, 25.5, "", size=T_LAB)
    c.footer("This board reads its calibration tone so: a tenth of a step, eight lifts by the converter's own offset register, true to 0.2 % (simulated).")
    Phi = np.vectorize(lambda z: 0.5 * (1 + erf(z / math.sqrt(2))))
    base = 0.44
    off = [k / 8.0 for k in range(8)]
    folded = [Phi((base + o + A * np.sin(4 * math.pi * u) - 1.0) / SD) for o in off]                     # the share of the readings that count one higher, at each moment of the wave

    def draw(t):
        k = 0 if t < 9.0 else min(7, int((t - 9.0) / 1.25))
        o = piecewise(t, [(0.0, 0.0)] + [(9.0 + 1.25 * j, off[j]) for j in range(1, 8)], 0.35)
        x = base + o + A * np.sin(ph) + hiss * ramp(t, 4.4, 0.8)
        wave.set_data(xs, sy + step * x)
        lift.set_text("" if t < 9.0 else "lifted by %d/8 of a step" % k)
        n = np.floor(x)
        show = ramp(t, 5.2, 1.0)
        m = xs <= x0 + (x1 - x0) * show
        code.set_data(xs[m], cy + ch * n[m])
        got = 0 if t < 6.4 else 1 if t < 9.0 else k + (1 if (t - 9.0 - 1.25 * k) > 0.7 or k == 7 and t > 18.4 else 0)
        got = min(8, max(1, got)) if t >= 6.4 else 0
        if got:
            w = np.mean(folded[:got], axis=0)
            w = w - (w.max() + w.min()) / 2
            mean.set_data(rx0 + (rx1 - rx0) * u, ry + rk * w)
            txt.set_text("%d record%s: %.2f of a step\n(true: %.2f)" % (got, "" if got == 1 else "s", abs(w).max(), A))
        else:
            mean.set_data([], []), txt.set_text("(true: %.2f of a step)" % A)
        c.caption(t, acts)

    c.run(draw, frames)


# ---------------------------------------------------------------------------------------------------------------------
def impostors(frames=None):
    """Why one challenge is a photon. Two impostors either side of an empty place, in space and time: with ordinary messages each keeps a copy and passes one on, and both
    answers come exactly when an honest prover's would; a photon cannot be copied, so one of the two must guess, or measure before it knows how. Without entanglement shared
    beforehand no strategy does better than cos^2(pi/8) = 85 % a round (arXiv:1009.2490, arXiv:2405.13717). Verifiers 30 m either side, as in the race clip."""
    win = math.cos(math.pi / 8) ** 2
    assert 6.5 < 1 / (1 - win) < 7.0 and win ** 30 < 0.01
    c = Clip("impostors", "Two impostors can cheat a race, but not copy a photon",
             "Nobody stands at the place. Two of them stand either side of it, and work together.", 38.0, still=24.6)
    ax = c.ax
    xv1, xp, xv2, ys = 22.0, 80.0, 138.0, 22.5
    m = (xp - xv1) / 30.0
    y0, kt, cu = 27.5, -0.172, 0.2998 * m
    xa, xb = xv1 + 16.0, xv2 - 16.0                                       # the two impostors
    ta, tb = (xa - xv1) / cu, (xb - xv1) / cu                             # when a challenge passes the nearer one, and the farther one
    speed = 40.0
    starts = [4.0, 16.0, 28.0]
    acts = [(0.0, "The place is empty. Two impostors stand either side of it, with no delay at all."),
            (4.0, "Ordinary messages: each keeps a copy of the one that passes, and lets it run on."),
            (8.6, "So each soon has both, and answers the verifier beside it. Both answers are in time."),
            (12.0, "Now one of the two challenges is a single photon. A photon cannot be copied."),
            (16.0, "If the first impostor lets it pass, the second has both, and answers rightly and in time."),
            (21.6, "But the first now has no photon. It must guess, or its answer comes too late."),
            (25.0, "Or it measures the photon at once, before it knows how, and passes on what it saw."),
            (31.0, "At best that is wrong one time in seven. After thirty rounds the pair is as good as caught.")]
    ax.plot([xv1 - 8, xv2 + 8], [ys, ys], color=fs.AXIS, lw=1.5, zorder=1)
    for x, name in ((xv1, "verifier 1"), (xv2, "verifier 2")):
        ax.plot([x], [ys], "s", ms=15, color=fs.INK, zorder=6)
        label(ax, x - (3.0 if x < xp else -3.0), ys - 5.6, name, weight="bold")
    ax.plot([xp], [ys], "D", ms=13, mfc=fs.SURFACE, mec=fs.AXIS, mew=2.0, zorder=6)
    label(ax, xp, ys - 5.6, "the place: empty", size=T_NOTE, color=fs.INK2)
    for x, name in ((xa, "impostor"), (xb, "impostor")):
        ax.plot([x], [ys], "o", ms=15, color=fs.CRIT, zorder=6)
        label(ax, x + (6.0 if x < xp else -6.0), ys - 5.6, name, size=T_NOTE)
    ax.annotate("", (10.0, y0 - kt * 250), (10.0, y0 - 1.0), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    label(ax, 8.0, y0 - kt * 125, "time", size=T_NOTE, color=fs.INK2, rotation=90)
    for x in (xv1, xa, xp, xb, xv2):
        ax.plot([x, x], [y0, y0 - kt * 245], color=fs.GRID, lw=1.5, zorder=1)
    honest = [ax.plot([xp, x], [y0 - kt * 100.07, y0 - kt * 200.13], color="#cfd3d8", lw=2.0, ls=(0, (4, 3)), zorder=2)[0] for x in (xv1, xv2)]
    label(ax, xp, y0 - kt * 178, "dashed: an honest\nprover's answers", size=T_NOTE, color=fs.INK2, bbox=dict(fc=fs.SURFACE, ec="none", pad=2))
    cols = dict(one=fs.BLUE, two=fs.ORANGE, ans=fs.AQUA, bad=fs.CRIT)
    pool = [ax.plot([], [], lw=3.2, zorder=4)[0] for _ in range(6)]
    dots = [ax.plot([], [], "o", ms=13, zorder=8)[0] for _ in range(6)]
    now, = ax.plot([], [], color=fs.INK2, lw=1.2, ls=(0, (4, 3)), zorder=5)
    has = [label(ax, xa - 1.2, 0, "", size=T_NOTE, ha="right"), label(ax, xb + 1.2, 0, "", size=T_NOTE, ha="left")]
    soon = label(ax, xa + 4.0, y0 - kt * ta - 1.6, "", size=T_NOTE, ha="left")
    end = [label(ax, xv1 + 1.5, y0 - kt * 200.13 + 3.2, "", size=T_NOTE, ha="left", weight="bold"), label(ax, xv2 - 1.5, y0 - kt * 200.13 + 3.2, "", size=T_NOTE, ha="right", weight="bold")]
    items = [(fs.BLUE, "verifier 1's challenge", "line"), (fs.ORANGE, "verifier 2's challenge, by radio", "line"), (fs.AQUA, "an answer", "line"), (fs.CRIT, "may be wrong", "line")]
    fs.legend_row(c.fig, items, x=0.045, y=0.815, size=T_NOTE)
    c.footer("Best odds without entanglement shared beforehand: 85 % a round (arXiv:1009.2490, 2405.13717). Lost photons not drawn.")

    def legs(k):
        """(x from, x to, time from, time to, colour, dashed) of each line of round k"""
        t_both = tb
        if k == 0:
            return [(xv1, xb, 0, tb, "one", 0), (xv2, xa, 0, tb, "two", 0), (xa, xv1, t_both, t_both + ta, "ans", 0), (xb, xv2, t_both, t_both + ta, "ans", 0)]
        if k == 1:
            return [(xv1, xb, 0, tb, "one", 1), (xv2, xa, 0, tb, "two", 0), (xa, xv1, t_both, t_both + ta, "bad", 0), (xb, xv2, t_both, t_both + ta, "ans", 0)]
        return [(xv1, xa, 0, ta, "one", 1), (xv2, xa, 0, tb, "two", 0), (xa, xb, ta, tb, "bad", 0), (xa, xv1, t_both, t_both + ta, "bad", 0), (xb, xv2, t_both, t_both + ta, "bad", 0)]

    def draw(t):
        k = max([i for i, a in enumerate(starts) if t >= a] or [-1])
        if t >= 12.0 and k == 0 or 25.0 <= t < starts[2]:                 # between two rounds the board is wiped
            k = -1
        tn = (t - starts[k]) * speed if k >= 0 else 0.0
        ls = legs(k) if k >= 0 else []
        for i, (ln, dt) in enumerate(zip(pool, dots)):
            if i >= len(ls) or tn <= ls[i][2]:
                ln.set_data([], []), dt.set_data([], [])
                continue
            xs_, xe, t0, t1, col, dash = ls[i]
            f = min(1.0, (tn - t0) / (t1 - t0))
            xn = xs_ + (xe - xs_) * f
            ln.set_data([xs_, xn], [y0 - kt * t0, y0 - kt * (t0 + (t1 - t0) * f)])
            ln.set_color(cols[col]), ln.set_linestyle((0, (1.2, 1.0)) if dash else "-")
            dt.set_data([xn] if tn < t1 else [], [ys] if tn < t1 else []), dt.set_color(cols[col])
        now.set_data([xv1 - 6, xv2 + 6] if 0 < tn < 240 else [], [y0 - kt * min(tn, 240)] * 2 if 0 < tn < 240 else [])
        got = ("has both", "has both") if k == 0 else ("no photon", "has both") if k == 1 else ("", "")
        for h, w in zip(has, got):
            h.set_text(w if tn >= tb and k in (0, 1) else ""), h.set_y(y0 - kt * tb - 1.6)
        soon.set_text("measured too soon" if k == 2 and tn >= ta else "")
        said = [("in time", "in time"), ("a guess", "in time"), ("in time, but wrong 1 in 7", "in time, but wrong 1 in 7")][k] if k >= 0 else ("", "")
        for e, w in zip(end, said):
            e.set_text(w if tn >= tb + ta else "")
        c.caption(t, acts)

    c.run(draw, frames)


# ---------------------------------------------------------------------------------------------------------------------
def phase(frames=None):
    """How a phase becomes a time, and two phases the clocks' offset. Left: the arriving carrier against the station's own, and the point on the I/Q plane that says the same.
    Right: both stations' readings; half their difference is the offset, half their sum the path (what of it is not whole cycles). 5.25 GHz: a cycle is 190.5 ps, a degree 0.53 ps.
    The card's own noise on the reading: 0.019 ps after a millisecond (sim/twtt/revc/figures.json)."""
    import json
    fine = json.load(open(os.path.join(ROOT, "sim", "twtt", "revc", "figures.json")))["t2_precision_vs_averaging"]["carrier_ps"][0]
    per = 1e3 / 5.25                                                      # picoseconds a cycle
    ps = lambda deg: per * deg / 360.0                                    # noqa: E731
    pb, pa = 72.0, 30.0                                                   # B's reading and A's, degrees
    assert abs(per - 190.476) < 0.01 and abs(ps(1) - 0.529) < 0.001 and 0.018 < fine < 0.021
    c = Clip("phase", "From a phase to a time",
             "How far the arriving wave stands from the station's own is a time, to a fraction of a picosecond.", 34.0, still=25.5)
    ax = c.ax
    acts = [(0.0, "Station B hears A's carrier, and holds it against its own. Same rate, but not in step."),
            (5.0, "The receiver's I and Q give the angle between the two: here 72°, a fifth of a turn."),
            (10.0, "One turn lasts 190 ps, so B reads A's wave %.0f ps late." % ps(pb)),
            (14.0, "Or late by one whole turn more, or two. A phase cannot tell. The marks can."),
            (19.0, "A does the same with B's carrier, and reads %.0f°: %.0f ps." % (pa, ps(pa))),
            (23.5, "Half the difference is the clocks' offset: %.0f ps. The path drops out, as with the marks." % ps((pb - pa) / 2)),
            (29.0, "And a phase reads finely: to 0.02 ps in a millisecond, where one mark is good to 14.")]
    # the waves
    wx0, wx1, wy, wa = 14.0, 88.0, 54.0, 8.0
    label(ax, wx0, 73.5, "at station B", ha="left", weight="bold")
    ax.plot([wx0, wx1], [wy, wy], color=fs.GRID, lw=1.5, zorder=1)
    own, = ax.plot([], [], color=GREY, lw=3.0, zorder=3)
    arr, = ax.plot([], [], color=fs.AQUA, lw=3.4, zorder=4)
    turn = 24.0                                                           # units a cycle
    fs.legend_row(c.fig, [(GREY, "B's own carrier", "line"), (fs.AQUA, "A's carrier as it arrives", "line")], x=0.085, y=0.765, size=T_NOTE)
    br = [ax.plot([], [], color=fs.INK, lw=2.0, zorder=6)[0] for _ in range(3)]
    br_t = [label(ax, 0, 0, "", size=T_NOTE if i else T_LAB, weight="normal" if i else "bold", ha="left") for i in range(3)]
    cyc = label(ax, 0, wy + wa + 3.6, "", size=T_NOTE, color=fs.INK2)
    cyl = ax.annotate("", (0, 0), (0, 0), arrowprops=dict(arrowstyle="<->", color=fs.INK2, lw=1.4, shrinkA=0, shrinkB=0), zorder=5)
    # the plane
    dx, dy, r = 124.0, 56.0, 10.5
    label(ax, dx, 73.5, "on the I/Q plane", weight="bold")
    ax.add_patch(Circle((dx, dy), r, fc="none", ec=fs.GRID, lw=1.5, zorder=1))
    ax.annotate("", (dx + r + 5, dy), (dx - r - 3, dy), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    ax.annotate("", (dx, dy + r + 4), (dx, dy - r - 3), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    label(ax, dx + r + 6.5, dy, "I", color=fs.INK2), label(ax, dx + 2.2, dy + r + 3.4, "Q", color=fs.INK2)
    arm, = ax.plot([], [], color=fs.AQUA, lw=3.2, zorder=4)
    tip = ax.plot([], [], "o", ms=16, color=fs.AQUA, zorder=6)[0]
    arc, = ax.plot([], [], color=fs.INK, lw=2.0, zorder=5)
    deg = label(ax, dx + 7.0, dy - 11.0, "", ha="left", weight="bold")
    # the two readings, as bars from nought
    bx, k = 52.0, 1.9                                                     # nought, and units a picosecond
    rows = {"B": (31.0, pb, fs.BLUE, "B reads"), "A": (24.0, pa, fs.ORANGE, "A reads")}
    bars, btx = {}, {}
    for who, (y, v, col, nm) in rows.items():
        bars[who] = Rectangle((bx, y - 2.3), 0.0, 4.6, fc=col, ec="none", zorder=3)
        ax.add_patch(bars[who])
        btx[who] = (label(ax, bx - 2.0, y, "", ha="right"), label(ax, bx, y, "", size=T_NOTE, ha="left"))
    ax_l, = ax.plot([], [], color=fs.AXIS, lw=1.5, zorder=1)
    dif = ax.annotate("", (0, 0), (0, 0), arrowprops=dict(arrowstyle="<->", color=fs.INK, lw=2.0, shrinkA=0, shrinkB=0), zorder=6)
    dif_t = label(ax, 80.0, 17.2, "", weight="bold")
    c.footer("5.25 GHz: one turn is 190 ps, one degree 0.53 ps. 0.02 ps is the card's own noise in the reading (computed).")

    def draw(t):
        u = np.linspace(0, 1, 600)
        x = wx0 + (wx1 - wx0) * u
        go = 2 * math.pi * 0.22 * t
        own.set_data(x, wy + wa * np.cos(2 * math.pi * (x - wx0) / turn - go))
        lag = turn * pb / 360.0
        arr.set_data(x, wy + wa * np.cos(2 * math.pi * (x - wx0 - lag) / turn - go))
        # the crest nearest a third of the way along, and the shift marked from it
        crest = wx0 + (go / (2 * math.pi) * turn) % turn + turn * 0.0
        on = t >= 5.0
        show = [on, 14.0 <= t < 19.0, 14.0 <= t < 19.0]
        for j in range(3):
            x1 = crest + lag + j * turn
            y = wy - wa - 3.0 - 3.6 * j
            ok = show[j] and x1 < wx1 + 2
            br[j].set_data([crest, crest, x1, x1] if ok else [], [y + 1.2, y, y, y + 1.2] if ok else [])
            br_t[j].set_text(("%.0f ps" % ps(pb) if t >= 10.0 else "72°") if ok and j == 0 else "or %.0f ps" % (ps(pb) + j * per) if ok else "")
            br_t[j].set_position((x1 + 1.4, y + 0.3))
        full = 10.0 <= t < 19.0
        cyl.set_visible(full)
        if full:
            cyl.xy, cyl.xyann = (crest + turn, wy + wa + 1.6), (crest, wy + wa + 1.6)
        cyc.set_text("one turn: 190 ps" if full else ""), cyc.set_position((crest + turn / 2, wy + wa + 3.8))
        a = -math.radians(pb) * ramp(t, 5.0, 1.0)
        arm.set_data([dx, dx + r * math.cos(a)], [dy, dy + r * math.sin(a)]), tip.set_data([dx + r * math.cos(a)], [dy + r * math.sin(a)])
        for o in (arm, tip):
            o.set_visible(on)
        th = np.linspace(0, a, 40)
        arc.set_data(dx + 4.4 * np.cos(th) if on else [], dy + 4.4 * np.sin(th) if on else [])
        deg.set_text("72° late" if t >= 5.8 else "")
        for who, t0 in (("B", 10.6), ("A", 19.4)):
            y, v, col, nm = rows[who]
            e = ramp(t, t0, 0.8)
            bars[who].set_width(k * ps(v) * e)
            btx[who][0].set_text(nm if e > 0 else ""), btx[who][1].set_text("%.0f ps" % ps(v) if e > 0.99 else ""), btx[who][1].set_position((bx + k * ps(v) + 1.6, y))
        ax_l.set_data([bx, bx] if t > 10.6 else [], [20.6, 34.4] if t > 10.6 else [])
        d = t >= 23.5
        dif.set_visible(d)
        if d:
            x0_, x1_ = bx + k * ps(pa), bx + k * ps(pb)
            dif.xy, dif.xyann = (x1_, 27.5), (x0_, 27.5)
        dif_t.set_text("they differ by %.0f ps; half of that, %.0f ps, is how far the clocks are apart" % (ps(pb) - ps(pa), ps((pb - pa) / 2)) if d else "")
        c.caption(t, acts)

    c.run(draw, frames)


# ---------------------------------------------------------------------------------------------------------------------
def wireline(frames=None):
    """When is a wire a capacitor, and when is it a line? The same open-ended wire driven twice through 50 ohm: with an edge much slower than the time along it (it rises evenly,
    a capacitor being filled) and with one much faster (half the voltage runs out, doubles at the open end and comes back). Exact for a lossless line: each point's voltage is half
    the drive, delayed by the way there, plus half of it delayed by the way over the end. 100 mm of this board's outer trace is 0.62 ns (28 mm a cycle at 5.8 GHz)."""
    v = 28.0 * 5.8                                                        # millimetres a nanosecond
    L = 100.0
    T = L / v
    assert 0.60 < T < 0.63
    slow, fast = 5.0, 0.10                                                # the two edges, nanoseconds from 0 to 1
    c = Clip("wireline", "When is a wire a wire, and when is it a line?",
             "The same 100 mm of trace, driven twice. What counts is how quick the edge is.", 32.0, evidence="computed", still=21.6)
    ax = c.ax
    acts = [(0.0, "Every change runs along a wire at half the speed of light: 0.6 ns for these 100 mm."),
            (4.6, "A slow edge first: 5 ns. News of its start is at the far end long before it is half up."),
            (10.4, "So the whole wire rises together. It is one capacitor being filled, as in section 6."),
            (15.0, "Now a quick edge, 0.1 ns. The near end has changed; the far end has not heard of it."),
            (21.0, "A wave runs along. At the open end it turns round, on top of itself, and comes back."),
            (27.0, "The rule: an edge shorter than the way there and back makes a wire a line.")]
    edge_ = lambda u, w: np.clip(u / w, 0, 1) ** 2 * (3 - 2 * np.clip(u / w, 0, 1))        # noqa: E731
    x0, x1 = 34.0, 128.0
    rows = [(49.0, slow, fs.BLUE, "a slow edge:\n5 ns"), (21.5, fast, fs.ORANGE, "a quick edge:\n0.1 ns")]
    H = 14.0
    parts = []
    u = np.linspace(0, 1, 500)
    for y, w, col, name in rows:
        label(ax, LEFT, y + H * 0.5, name, ha="left", weight="bold")
        ax.plot([x0, x1], [y, y], color=fs.INK2, lw=5.0, solid_capstyle="butt", zorder=2)
        ax.plot([x0 - 4.0, x0], [y, y], color=fs.INK2, lw=1.8, zorder=2), ax.plot([x0 - 4.0], [y], "s", ms=9, color=fs.INK2, zorder=3)
        ax.plot([x0, x1], [y + H] * 2, color=fs.GRID, lw=1.5, zorder=1)
        label(ax, x1 + 2.0, y + H, "full voltage", size=T_NOTE, color=fs.INK2, ha="left"), label(ax, x1 + 2.0, y, "nought", size=T_NOTE, color=fs.INK2, ha="left")
        fill = ax.fill_between([], [], [], color=col, alpha=0.18, zorder=1)
        ln, = ax.plot([], [], color=col, lw=4.0, zorder=5)
        ck = label(ax, x1 + 2.0, y + H * 0.5, "", size=T_NOTE, ha="left")
        parts.append([y, w, col, fill, ln, ck])
    label(ax, x0, 70.6, "the voltage along the wire", ha="left", weight="bold")
    label(ax, x0, 45.4, "driven here", size=T_NOTE, color=fs.INK2, ha="left"), label(ax, x1, 45.4, "the far end, open", size=T_NOTE, color=fs.INK2, ha="right")
    news = ax.plot([], [], "o", ms=13, color=fs.INK, zorder=8)[0]
    c.footer("Computed for a lossless trace driven through 50 ohm, its far end open. On this board 100 mm of outer trace takes 0.62 ns.")

    def clock(t, k):
        """the experiment's time: the slow one runs once, 6.6 ns in 9 s; the quick one runs over and over, a second for 0.13 ns, then rests full"""
        if k == 0:
            return max(0.0, (t - 5.4) * 0.72)
        return max(0.0, (t - 16.0) * 0.125)

    def draw(t):
        for k, (y, w, col, fill, ln, ck) in enumerate(parts):
            tn = clock(t, k)
            d = u * T
            V = 0.5 * edge_(tn - d, w) + 0.5 * edge_(tn - 2 * T + d, w)
            ln.set_data(x0 + (x1 - x0) * u, y + H * V)
            fill.set_verts([np.vstack([np.c_[x0 + (x1 - x0) * u, y + H * V], [[x1, y], [x0, y]]])])
            on = t >= (5.4, 16.0)[k]
            ck.set_text("%.1f ns" % min(tn, 9.9) if on and k == 0 else "%.2f ns" % tn if on else "")
        f = ramp(t, 1.0, 2.6)                                             # the news, once along the upper wire
        news.set_data([x0 + (x1 - x0) * f] if 1.0 < t < 4.2 else [], [parts[0][0]] if 1.0 < t < 4.2 else [])
        c.caption(t, acts)

    c.run(draw, frames)


def wireecho(frames=None):
    """A wire hears its own echo: how the ZCU102's own wires between the FPGA and its plug were measured with nothing plugged in (gateware/fastpath/wires, 2026-12-29). Above, the voltage
    along the wire, computed for a wire without loss with the fit's values for the pin out_p (112 ohm in the driver, 52 in the wire, 3.23 ns there and back); below, the pin's own height
    against time. Then two real records of that pin's own input: an edge 4.5 ns after the pin was let go (it has not come to rest, and the step carries it over at once) and one after 10 ns
    (it has, and only the echo does)."""
    import json
    M = json.load(open(os.path.join(ROOT, "gateware", "fastpath", "wires", "measured.json")))
    W, P = M["wires"]["out_p"], next(p for p in M["pins"].values() if p["name"] == "out_p")
    T, R, Z, th, w = W["one_way_ns"], 112.0, W["ohm"], W["threshold"], 0.3   # one way; the driver, the wire; where the input decides, as a share; the edge
    a, back = Z / (Z + R), (R - Z) / (R + Z)                               # the first step, and what the driver sends back of an echo
    assert 0.30 < a < 0.34 and a < th < a * (2 + back)                     # a third; the first step is not enough, the first echo is
    left = P["edges"]["4.5"][1][0] / 1000                                  # the edge leaves: seen at once where the pin was still in motion
    there = P["edges"]["10.0"][1][0] / 1000 - left
    assert abs(there - 2 * T) < 0.06 and tenth(2 * T) == "3.2" and tenth(there) == "3.2", (there, 2 * T)
    c = Clip("wireecho", "A wire hears its own echo",
             "How long is a wire inside a finished board? Drive one end, and wait for the answer.", 37.0, evidence="measured", still=29.5)
    ax = c.ax
    t_on, t_real = 5.0, 26.0
    acts = [(0.0, "A pin of the FPGA drives a wire on its board. The wire ends at a plug with nothing in it."),
            (5.0, "The pin switches on. The wire holds it down: at first it gets only a third of the way."),
            (10.2, "At the open end the wave cannot go on. It piles up to twice its height, and turns back."),
            (15.2, "Now the echo is home. It lifts the pin past the half, and the pin's own input sees that."),
            (20.4, "There and back in 3.2 ns: so the wire is 1.6 ns long, about 24 cm. No probe was needed."),
            (t_real, "On the real board: a pin still in motion says 1 at once. A pin at rest waits for its echo."),
            (31.6, "Every answer of this card goes along such a wire twice, in and out: 3 of its 12 ns.")]
    step = lambda u: np.clip(u / w + 0.5, 0, 1) ** 2 * (3 - 2 * np.clip(u / w + 0.5, 0, 1))   # noqa: E731

    def volts(tn, d):
        """the wire's voltage as a share of the pin's whole swing, at the time tn, at the place d (0 the pin, 1 the open end)"""
        return sum(a * back ** k * (step(tn - (2 * k + d) * T) + step(tn - (2 * k + 2 - d) * T)) for k in range(4))

    def clock(t):                                                         # the experiment's nanoseconds: slow until the echo is home, then quicker
        return -1.0 if t < 1.0 else min(-0.4, -1.0 + (t - 1.0) * 0.15) if t < t_on else min(8.0, -0.4 + (t - t_on) * 0.36 + max(0.0, t - 18.0) * 0.5)

    x0, x1, yw, H = 40.0, 128.0, 50.0, 13.0                               # the wire, and the height of the full voltage over it
    g0, g1, yg, G = 40.0, 146.0, 23.5, 15.0                               # the pin's height against time, from -1 to 8 ns
    X = lambda tn: g0 + (g1 - g0) * (np.asarray(tn, float) + 1.0) / 9.0    # noqa: E731
    top, real = [], []                                                    # what goes, and what comes, when the real records are shown
    put = lambda q: (top.append(q), q)[1]                                  # noqa: E731
    put(label(ax, x0, yw + H + 5.2, "the voltage along the wire", ha="left", weight="bold"))
    put(ax.add_patch(FancyBboxPatch((x0 - 20.0, yw - 3.5), 16.0, 9.0, boxstyle="round,pad=0,rounding_size=1.2", fc=fs.ORANGE_WASH, ec=fs.ORANGE, lw=2.0, zorder=3)))
    put(label(ax, x0 - 12.0, yw + 1.0, "FPGA", weight="bold"))
    put(ax.plot([x0 - 4.0, x0], [yw, yw], color=fs.INK2, lw=5.0, solid_capstyle="butt", zorder=2)[0])
    put(ax.plot([x0, x1], [yw, yw], color=fs.INK2, lw=5.0, solid_capstyle="butt", zorder=2)[0])
    put(ax.plot([x0, x1], [yw + H] * 2, color=fs.GRID, lw=1.5, zorder=1)[0])
    put(ax.plot([x0], [yw], "o", ms=12, color=fs.ORANGE, mec=fs.SURFACE, mew=2, zorder=6)[0])
    put(ax.add_patch(Rectangle((x1, yw - 3.5), 3.0, 9.0, fc=fs.PANEL, ec=fs.INK2, lw=1.8, zorder=3)))
    put(label(ax, x1 + 5.0, yw + 1.0, "the plug,\nempty", size=T_NOTE, ha="left"))
    put(label(ax, x1 + 2.0, yw + H, "full voltage", size=T_NOTE, color=fs.INK2, ha="left"))
    put(label(ax, x0, yw - 4.6, "the pin", size=T_NOTE, color=fs.INK2))
    fill = put(ax.fill_between([], [], [], color=fs.BLUE, alpha=0.18, zorder=1))
    ln, = ax.plot([], [], color=fs.BLUE, lw=4.0, zorder=5)
    top.append(ln)
    go = arrow(ax, fs.BLUE, lw=3.0, head=18)
    # below: the pin against time, on the axis that the records share
    label(ax, LEFT, yg + G * 0.62, "the pin's\nvoltage", ha="left", weight="bold")
    ax.plot([g0, g1], [yg, yg], color=fs.AXIS, lw=1.5, zorder=1), ax.plot([g0, g1], [yg + G] * 2, color=fs.GRID, lw=1.5, zorder=1)
    ax.plot([g0, g1], [yg + G * th] * 2, color=fs.INK2, lw=1.3, ls=(0, (5, 4)), zorder=2)
    label(ax, g1, yg + G * th - 2.4, "its input decides here", size=T_NOTE, color=fs.INK2, ha="right")
    for tn in range(0, 9, 2):
        ax.plot([X(tn)] * 2, [yg, yg - 1.0], color=fs.AXIS, lw=1.5, zorder=1)
        label(ax, X(tn), yg - 3.0, "%d ns" % tn, size=T_NOTE, color=fs.INK2)
    pin, = ax.plot([], [], color=fs.ORANGE, lw=4.0, zorder=5)
    dot = ax.plot([], [], "o", ms=12, color=fs.ORANGE, mec=fs.SURFACE, mew=2, zorder=8)[0]
    span = arrow(ax, fs.INK, lw=2.4, head=16)
    span.set_arrowstyle("<|-|>", head_length=0.45, head_width=0.22)
    said = label(ax, X(T), yg + G + 3.6, "", weight="bold")
    # the real records
    rows = [(59.0, "4.5", "a pin still\nin motion"), (45.0, "10.0", "a pin\nat rest")]
    h = 7.0
    real.append(label(ax, g0, 70.6, "what the pin's own input says, measured on the board", ha="left", weight="bold"))
    recs = []
    for y, low, name in rows:
        real.append(label(ax, LEFT, y + h / 2, name, ha="left"))
        real.append(ax.plot([g0, g1], [y, y], color=fs.GRID, lw=1.5, zorder=1)[0])
        for v, s in ((0, "0"), (1, "1")):
            real.append(label(ax, g0 - 1.8, y + h * v, s, size=T_NOTE, color=fs.INK2, ha="right"))
        tm, ones = (np.array(q, float) for q in P["traces"][low])
        tm = tm / 1000 - left
        k = (tm >= -1.0) & (tm <= 8.0)
        r, = ax.plot([], [], color=fs.ORANGE, lw=4.0, zorder=5, solid_joinstyle="round")
        recs.append((r, tm[k], y + h * ones[k])), real.append(r)
    ups = [ax.plot([X(q)] * 2, [yg, 67.0], color=fs.INK2, lw=1.4, ls=(0, (3, 3)), zorder=1.5)[0] for q in (0.0, there)]
    real += ups
    c.footer("Measured on a ZCU102 with nothing plugged in. The voltages are computed, for the wire without loss that fits the records best.")
    d = np.linspace(0, 1, 500)
    hist = np.linspace(-1.0, 8.0, 1800)
    hv = volts(hist, 0.0)

    def draw(t):
        tn = clock(t)
        V = volts(tn, d)
        show = t < t_real
        for q in top:
            q.set_visible(show)
        for q in real:
            q.set_visible(not show)
        if show:
            ln.set_data(x0 + (x1 - x0) * d, yw + H * V)
            fill.set_verts([np.vstack([np.c_[x0 + (x1 - x0) * d, yw + H * V], [[x1, yw], [x0, yw]]])])
        out, home = 0.15 < tn < T - 0.25, T + 0.25 < tn < 2 * T - 0.15
        go.set_visible(show and (out or home))
        if out or home:
            xf = x0 + (x1 - x0) * (tn / T if out else 2 - tn / T)
            yf = yw + H * (a * 0.5 if out else a * 1.5)
            s = 1 if out else -1
            go.set_positions((xf + 1.5 * s, yf), (xf + 11.0 * s, yf))
        m = hist <= tn
        pin.set_data(X(hist[m]), yg + G * hv[m])
        dot.set_data([X(tn)] if show else [], [yg + G * float(volts(tn, 0.0))] if show else [])
        far = min(tn, 2 * T)
        span.set_visible(tn > 0.5)
        span.set_positions((X(0.0), yg + G + 0.9), (X(max(far, 0.5)), yg + G + 0.9))
        said.set_position((X(max(far, 0.5) / 2), yg + G + 3.6))
        said.set_text("" if tn <= 0.5 else "%.1f ns" % far if tn < 2 * T else "there and back: 3.2 ns")
        if not show:
            u = -1.0 + 9.0 * ramp(t, t_real + 0.3, 2.6)
            for r, tm, y in recs:
                k = tm <= u
                r.set_data(X(tm[k]), y[k])
        c.caption(t, acts)

    c.run(draw, frames)


def flip(frames=None):
    """How a circuit multiplies: a wave on two wires, and a switch that crosses them in time with the carrier, so it multiplies by +1 or -1 (the Gilbert cell of the ADL5380's sheet, page 21: four
    cross-connected transistors). The average of the output is 2/pi cos(phase) of the wave's height."""
    c = Clip("flip", "How a circuit multiplies: a switch that swaps two wires",
             "Straight through is times +1. Crossed over is times −1. The carrier decides which.", 30.0, still=14.6)
    ax = c.ax
    T, START = 1.6, 8.0                                                   # seconds a turn of the carrier; when the carrier takes the switch over
    acts = [(0.0, "The wave arrives on two wires: when one is up, the other is down."),
            (4.0, "A switch can cross the two. Crossed, the output is upside down: the wave times −1."),
            (8.0, "Now the receiver's own carrier throws the switch, in step with the wave."),
            (12.0, "Each time the wave turns over, so does the switch. Every trough comes out as a crest."),
            (17.0, "A wave that comes half a turn late: every crest comes out as a trough."),
            (21.0, "A quarter turn late: as much above zero as below. The average is nothing."),
            (25.0, "So the average tells how much of the wave keeps step with the carrier: that is I.")]
    keys = [(0.0, 0.0), (17.0, math.pi), (21.0, math.pi / 2), (25.0, 0.0)]

    def late(t):                                                          # it jumps, and the whole strip with it: a phase that slides would bend the wave into a shape no carrier has
        return [p for t0, p in keys if t >= t0][-1] if t > 0 else 0.0

    def sw(t):
        return (1 if math.sin(2 * math.pi * (t - START) / T + 1e-9) >= 0 else -1) if t >= START else -1 if 5.0 <= t < 8.0 else 1

    x0, x1, x2, x3, cy, g = 14.0, 30.0, 48.0, 64.0, 47.0, 8.0              # the wires: in, the switch, out; half the distance between them
    label(ax, (x1 + x2) / 2, 73.0, "four transistors: two are on, two are off", weight="bold", va="baseline")
    ax.add_patch(FancyBboxPatch((x1 - 1.5, cy - g - 5.0), x2 - x1 + 3.0, 2 * g + 10.0, boxstyle="round,pad=0,rounding_size=1.5", fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.5, zorder=1))
    for s in (1, -1):
        ax.plot([x0, x1], [cy + s * g] * 2, color=fs.AQUA, lw=4, zorder=3)
        ax.plot([x2, x3], [cy + s * g] * 2, color=fs.BLUE, lw=4, zorder=3)
    way, gate = [], []                                                    # the four ways through, a transistor in each: two straight, two crossed
    for a, b, q in ((1, 1, 0.5), (-1, -1, 0.5), (1, -1, 0.27), (-1, 1, 0.27)):
        way.append(ax.plot([x1, x2], [cy + a * g, cy + b * g], solid_capstyle="round")[0])
        gate.append(ax.plot([x1 + q * (x2 - x1)], [cy + g * (a + q * (b - a))], "o", ms=19, mew=3)[0])
    ends = [ax.plot([x] * 2, [cy + g, cy - g], "o", ms=9, color=fs.INK, mew=0, zorder=5)[0] for x in (x1, x2)]    # noqa: F841
    sign = {(x, s): label(ax, x, cy + s * g, "", size=30, weight="bold") for x in (x0 - 4.0, x3 + 4.0) for s in (1, -1)}
    label(ax, x0 + 5.0, cy - g - 9.0, "the wave", size=T_LAB), label(ax, x3 - 5.0, cy - g - 9.0, "the product", size=T_LAB)
    says = label(ax, (x1 + x2) / 2, cy + g + 9.5, "", size=T_CAP, weight="bold")
    who = label(ax, (x1 + x2) / 2, cy - g - 13.5, "", size=T_LAB)
    kick = arrow(ax, fs.ORANGE, lw=3.0, head=16)
    kick.set_positions(((x1 + x2) / 2, cy - g - 11.3), ((x1 + x2) / 2, cy - g - 5.6))
    w0, w1, a = 88.0, 150.0, 5.6
    ys = (64.0, 46.5, 28.0)
    names = ("the wave", "the switch: up is straight, down is crossed", "the product")
    lines = [strip(ax, w0, w1, y, col, lw=lw) for y, col, lw in zip(ys, (fs.AQUA, fs.ORANGE, fs.BLUE), (3.2, 3.2, 3.2))]
    for y, n in zip(ys, names):
        label(ax, w0, y + a + 2.6, n, size=T_LAB, ha="left")
    fill = ax.fill_between([w0, w1], [ys[2]] * 2, [ys[2]] * 2, color=fs.BLUE_WASH, lw=0, zorder=2)
    mean, = ax.plot([], [], color=fs.INK, lw=4.5, zorder=7, solid_capstyle="butt")
    mt = label(ax, w1, ys[2] + a + 2.6, "", size=T_LAB, ha="right", weight="bold")
    label(ax, w0, ys[2] - a - 2.8, "now", size=T_NOTE, color=fs.INK2, ha="left"), label(ax, w1, ys[2] - a - 2.8, "earlier", size=T_NOTE, color=fs.INK2, ha="right")
    c.footer("In the ADL5380 the switch goes there and back 5.8 billion times a second. A second one, a quarter turn ahead, gives Q.")

    def draw(t):
        s = sw(t)
        for k, (ln, tr) in enumerate(zip(way, gate)):
            lit = (k < 2) == (s > 0)
            ln.set_color(fs.INK if lit else fs.GRID), ln.set_linewidth(4.0 if lit else 2.4), ln.set_zorder(4 if lit else 3)
            tr.set_markeredgecolor(fs.INK if lit else GREY), tr.set_markerfacecolor(fs.INK if lit else "white"), tr.set_zorder(6 if lit else 5)
        ph = late(t)
        wave = lambda u: math.sin(2 * math.pi * u / T - ph)               # noqa: E731
        v = wave(t)
        for (x, up), o in sign.items():
            u = v * up * (s if x > 40 else 1)
            o.set_text("+" if u > 0.12 else "−" if u < -0.12 else "0")
            o.set_alpha(min(1.0, 0.35 + abs(u)))
        says.set_text("× (+1)" if s > 0 else "× (−1)")
        on = t >= START
        who.set_text("the carrier" if on else ""), kick.set_visible(on)
        xs = np.linspace(w0, w1, 500)
        speed = (w1 - w0) / (3.0 * T)
        ts = t - (xs - w0) / speed
        wv, st = np.array([wave(max(-9.0, u)) for u in ts]), np.array([sw(u) for u in ts])
        lines[0].set_data(xs, ys[0] + a * wv), lines[1].set_data(xs, ys[1] + 0.75 * a * st), lines[2].set_data(xs, ys[2] + a * wv * st)
        nonlocal fill
        fill.remove()
        fill = ax.fill_between(xs, ys[2], ys[2] + a * wv * st, color=fs.BLUE_WASH, lw=0, zorder=2)
        m = float(np.mean([wave(u) * sw(u) for u in np.linspace(t - T, t, 60)]))
        vis = t >= START + 3.0 * T                                        # the strip is full of the switch's work: one average for all of it
        mean.set_data([w0, w1] if vis else [], [ys[2] + a * m] * 2 if vis else [])
        mt.set_text(("average (black): %s" % ("above zero" if m > 0.12 else "below zero" if m < -0.12 else "zero")) if vis else "")
        c.caption(t, acts)

    c.run(draw, frames)


def beam(frames=None):
    """How a dish makes a beam. A 24 dBi dish is 6.8 wavelengths across (35 cm at 5.8 GHz, 55 % efficient), drawn to scale with its waves: the field is summed from the small antenna, or from 81 points
    of the dish's opening. The arrows are the opening cut into nine strips, each as long as its strip, turned by how much later it arrives: they close at 1.22 wavelengths over the width, 10 degrees."""
    c = Clip("beam", "How a dish makes a beam",
             "A mirror that makes every part of the wave leave in step. In step they add, to the side they cancel.", 40.0, still=16.2)
    ax = c.ax
    lam, D = 5.0, 34.0                                                    # canvas units: a wavelength, the dish's width
    xd, cy, f = 20.0, 46.0, 13.0                                          # its vertex, its axis, its focal length
    xf, xl = xd + f, 41.0                                                 # the small antenna; the line that all ways reach together
    acts = [(0.0, "A small antenna sends its wave every way at once. Little of it goes where you want it."),
            (5.0, "A dish is a mirror of one special shape: by way of it, every path to this line is equally long."),
            (13.0, "So all parts of the wave leave in step, as one flat front."),
            (19.0, "Cut the dish into nine strips. Far ahead they arrive together: their arrows line up."),
            (24.0, "To the side, one edge is further away. Its part comes late, and a late arrow is turned."),
            (29.0, "Ten degrees to the side they close on themselves: the parts cancel."),
            (33.0, "4° off, half the power is left. 10° off, none. Ahead: 250 times the small antenna's."),
            (36.5, "Listening works the same way: 250 times more from ahead, and little from the side.")]
    k = 2 * math.pi / lam
    gx, gy = np.meshgrid(np.linspace(8.0, 152.0, 577), np.linspace(18.0, 71.0, 213))
    r = np.hypot(gx - xf, gy - cy) + 1e-3
    small = np.exp(-1j * k * r) * np.sqrt(lam / np.maximum(r, lam / 2)) * 0.9
    ya = np.linspace(-D / 2, D / 2, 81)
    ap = np.zeros_like(small)
    for y in ya:
        q = np.hypot(gx - xl, gy - cy - y) + 1e-3
        ap += np.exp(-1j * k * q) * np.sqrt(lam / np.maximum(q, lam / 4)) * np.cos(math.pi * y / D * 0.8)
    inside = (gx > xl + 1) & (np.abs(gy - cy) < 0.3 * D)
    ap /= np.abs(ap[inside]).mean() * 1.15
    ap[gx < xl] = 0
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("wave", [fs.ORANGE, "#ffffff", fs.BLUE])
    im = ax.imshow(np.zeros(gx.shape), extent=(8, 152, 18, 71), origin="lower", cmap=cmap, vmin=-1.5, vmax=1.5, zorder=0, aspect="auto", interpolation="bilinear")
    ax.set_xlim(0, 160), ax.set_ylim(0, 90)
    ym = np.linspace(-D / 2, D / 2, 60)
    mirror, = ax.plot(xd + ym ** 2 / (4 * f), cy + ym, color=fs.INK, lw=5, zorder=7, solid_capstyle="round")
    feed = ax.plot([xf], [cy], "o", ms=11, color=fs.INK, mew=0, zorder=9)[0]    # noqa: F841
    line, = ax.plot([xl, xl], [cy - D / 2 - 2, cy + D / 2 + 2], color=fs.INK2, lw=2, ls=(0, (5, 4)), zorder=6)
    ry = np.array([-15.5, -11.0, -6.5, 6.5, 11.0, 15.5])
    rays = []
    for y in ry:
        p = np.array([(xf, cy), (xd + y * y / (4 * f), cy + y), (xl, cy + y)])
        leg = np.hypot(*np.diff(p, axis=0).T)
        rays.append((p, leg, ax.plot([], [], color=fs.BLUE, lw=2.5, zorder=6)[0], ax.plot([], [], "o", ms=11, color=fs.BLUE, zorder=8)[0]))
    whole = f + (xl - xd)
    assert all(abs(q[1].sum() - whole) < 1e-9 for q in rays)
    note = label(ax, 98.0, cy, "", size=T_LAB)
    # far away: nine strips of a round opening, as arrows laid end to end
    n = 9
    ye = np.linspace(-1, 1, n + 1)
    yc = (ye[1:] + ye[:-1]) / 2
    area = np.array([np.sqrt(np.maximum(0, 1 - np.linspace(p, q, 50) ** 2)).mean() for p, q in zip(ye[:-1], ye[1:])])
    area = area / area.sum() * 50.0
    ox, oy = 90.0, 33.0
    tint = LinearSegmentedColormap.from_list("strips", ["#7cc0ff", fs.BLUE, "#0a2f5c"])
    arrows = [arrow(ax, tint(m / (n - 1)), lw=4.0, head=15) for m in range(n)]
    mouth = [ax.plot([xl, xl], [cy + D / 2 * p + 0.35, cy + D / 2 * q - 0.35], color=tint(m / (n - 1)), lw=9, solid_capstyle="butt", zorder=6)[0] for m, (p, q) in enumerate(zip(ye[:-1], ye[1:]))]
    how = label(ax, 117.0, 18.6, "", size=T_LAB)
    total = arrow(ax, fs.INK, lw=3.0, head=20, z=7)
    tl = label(ax, 0, 0, "", size=T_LAB, weight="bold")
    head = label(ax, 117.0, 73.0, "", weight="bold", va="baseline")
    look, = ax.plot([], [], color=fs.INK, lw=3, zorder=5)
    lt = label(ax, 0, 0, "", size=T_LAB, weight="bold")
    late = [ax.plot([], [], color=GREY, lw=2.0, zorder=4)[0] for _ in range(2)]
    more, = ax.plot([], [], color=fs.ORANGE, lw=6, zorder=6, solid_capstyle="butt")
    mo_t = label(ax, xl + 1.0, cy - D / 2 - 6.0, "", size=T_LAB, ha="left")
    lobe = ax.add_patch(Polygon([[0, 0]] * 3, closed=True, fc=fs.BLUE_WASH, ec=fs.BLUE, lw=2.5, zorder=2))
    lobe_t = label(ax, 96.0, cy, "", size=T_LAB, weight="bold")
    half = [ax.plot([], [], color=fs.INK, lw=2.5, ls=(0, (5, 4)), zorder=5)[0] for _ in range(2)]
    half_t = [label(ax, 0, 0, "", size=T_LAB, ha="right") for _ in range(2)]
    from scipy.special import j1
    th = np.radians(np.linspace(-60, 60, 1201))
    u = math.pi * D / lam * np.sin(th)
    pat = np.abs(np.where(np.abs(u) < 1e-6, 1.0, 2 * j1(u) / np.where(np.abs(u) < 1e-6, 1, u))) ** 2
    half_deg = float(np.degrees(np.interp(-0.5, -pat[600:680], th[600:680])))
    assert 4.0 < half_deg < 4.5
    v = 9.0                                                               # canvas units a second: the waves
    c.footer("At 5.8 GHz the wave is 5 cm long, and a 24 dBi dish about 35 cm wide: drawn to scale. A pair of them wins back 48 dB.")

    def draw(t):
        rot = np.exp(1j * 2 * math.pi * v * t / lam)
        if t < 5.4:
            im.set_data((small * rot).real * (r < v * 1.6 * t) * (1 - ramp(t, 4.8, 0.6)))
        elif 13.0 <= t < 19.6:
            im.set_data((ap * rot).real * (gx - xl < 2.2 * v * (t - 13.0)) * (1 - ramp(t, 19.0, 0.6)))
        else:
            im.set_data(np.zeros(gx.shape))
        a_m = ramp(t, 5.0, 0.6)
        mirror.set_alpha(a_m)
        line.set_alpha(ramp(t, 6.0, 0.5) * (1 - ramp(t, 19.0, 0.5)))
        go = (t - 6.8) / 4.2                                              # the wave's parts on their ways, all at one speed
        for p, leg, ln, dot in rays:
            d = min(1.0, max(0.0, go)) * whole
            on = 6.8 <= t < 13.3
            if d <= leg[0]:
                q = [p[0], p[0] + (p[1] - p[0]) * d / leg[0]]
            else:
                q = [p[0], p[1], p[1] + (p[2] - p[1]) * (d - leg[0]) / leg[1]]
            q = np.array(q)
            ln.set_data(q[:, 0], q[:, 1]) if on else ln.set_data([], [])
            dot.set_data([q[-1, 0]], [q[-1, 1]]) if on else dot.set_data([], [])
        note.set_text("all of them reach the line\nat the same moment" if 11.0 <= t < 13.0 else "")
        far = 19.4 <= t < 33.0
        deg = 10.35 * (ramp(t, 24.4, 4.4)) if far else 0.0
        ph = k * D / 2 * math.sin(math.radians(deg)) * yc
        z = np.concatenate([[0], np.cumsum(area * np.exp(1j * (ph - ph[0])))])      # the first strip's arrow keeps its direction: the others curl away from it
        for m, arw in enumerate(arrows):
            arw.set_visible(far)
            arw.set_positions((ox + z[m].real, oy + z[m].imag), (ox + z[m + 1].real, oy + z[m + 1].imag))
        for ln in mouth:
            ln.set_alpha(ramp(t, 19.4, 0.6) * (1 - ramp(t, 32.7, 0.4)))
        how.set_text("each arrow: one strip. Its angle: how late it is." if far else "")
        big = far and abs(z[-1]) > 4.0
        total.set_visible(big)
        dn = 4.0
        total.set_positions((ox, oy - dn), (ox + z[-1].real, oy + z[-1].imag - dn))
        tl.set_text("" if not far else "the sum" if big else "nothing left")
        mid_ = z[-1] / 2 + 9.0j * z[-1] / abs(z[-1]) - 1j * dn if big else 0      # beside the sum, on the side that the strips do not take
        tl.set_position((ox + mid_.real, oy + mid_.imag) if big else (ox - 2.0, oy - 7.0))
        head.set_text("the dish's nine strips, as they arrive far away" if far else "")
        L = 25.0
        cs, sn = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        look.set_data([xl, xl + L * cs] if far else [], [cy, cy + L * sn] if far else [])
        for ln, y in zip(late, (cy + D / 2, cy - D / 2)):
            ln.set_data([xl, xl + L * cs] if far else [], [y, y + L * sn] if far else [])
        more.set_data([xl, xl + D * sn * cs] if far else [], [cy - D / 2, cy - D / 2 + D * sn * sn] if far else [])      # how much longer the lower edge's way is
        mo_t.set_text("this much further" if far and deg > 4 else "")
        lt.set_text("%.0f° to the side" % deg if far and deg > 0.5 else "straight ahead" if far else "")
        lt.set_position((xl + 12.0, cy + 9.0))
        R = 100.0 * pat * ramp(t, 33.2, 1.2)
        pts = np.stack([xl - 1 + R * np.cos(th), cy + R * np.sin(th)], 1)
        lobe.set_xy(pts), lobe.set_visible(t >= 33.2)
        lobe_t.set_text("the blue shape: how strong in each direction" if t >= 34.4 else "")
        lobe_t.set_position((104.0, cy + 19.5))
        for sg, ln, tx in zip((1, -1), half, half_t):
            q = 108.0 * ramp(t, 34.4, 1.0)
            ln.set_data([xl, xl + q], [cy, cy + sg * q * math.tan(math.radians(half_deg))]) if t >= 34.4 else ln.set_data([], [])
            tx.set_position((150.0, cy + sg * (108.0 * math.tan(math.radians(half_deg)) + 2.8))), tx.set_text("%.0f° off: half the power" % half_deg if t >= 35.2 else "")
        c.caption(t, acts)

    c.run(draw, frames)


def bent(frames=None):
    """What real parts do to the grid, and what undoes it: the modulator's leak (at its data sheet's size, half a step), the angles, the squeeze and the phase noise (three times too large). The bars are
    sim/concept/points.json's: what each takes from the half step at the worst point of the 5 x 5 grid."""
    P = json.load(open(os.path.join(ROOT, "sim", "concept", "points.json")))
    al, all_ = P["grids"]["5x5"]["alone"], P["grids"]["5x5"]["all"]
    c = Clip("bent", "Real parts bend the grid",
             "Every message should land in the middle of its window. What moves it, and what puts it back.", 40.0, still=13.4)
    ax = c.ax
    A, MAG = 1.02, 3.0
    LEAK = P["leak_steps_untrimmed"] * np.exp(1j * math.radians(95))
    acts = [(0.0, "The plan: 24 messages round the idle, each in the middle of its window."),
            (4.0, "The modulator leaks a little bare carrier. It pushes every point by the same step."),
            (9.0, "The receiver turns the picture until the idle is back on the I axis. The far points miss."),
            (15.0, "The cure: four small voltages push back, until the leak is gone."),
            (19.5, "The modulator's two carriers are not quite a quarter turn apart, so the squares lean."),
            (24.0, "The last amplifier has less to give at full power, so the corners are pulled in."),
            (28.5, "The oscillators tremble by about a degree. The far points swing the widest."),
            (34.0, "For the rest, each threshold goes half way between the messages as they arrive.")]
    U, ox, oy = 11.6, 24.0, 46.0
    ij = np.array([(i, j) for i in range(-2, 3) for j in range(-2, 3)])
    s0 = (A + ij[:, 0]) + 1j * ij[:, 1]
    idle = int(np.nonzero((ij == 0).all(1))[0][0])
    ax.annotate("", (ox + 3.75 * U, oy), (ox - 1.35 * U, oy), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    ax.annotate("", (ox, oy + 2.5 * U), (ox, oy - 2.5 * U), arrowprops=dict(arrowstyle="-|>", color=fs.AXIS, lw=1.5, mutation_scale=14), zorder=1)
    label(ax, ox + 3.75 * U, oy - 2.6, "I", color=fs.INK2), label(ax, ox - 3.4, oy + 2.42 * U, "Q", color=fs.INK2)
    ax.plot(ox + U * s0.real, oy + U * s0.imag, "o", ms=15, color=fs.GRID, mew=0, zorder=2)
    vl = [ax.plot([], [], color=GREY, lw=2, ls=(0, (4, 3)), zorder=3)[0] for _ in range(4)]
    hl = [ax.plot([], [], color=GREY, lw=2, ls=(0, (4, 3)), zorder=3)[0] for _ in range(4)]
    smear, = ax.plot([], [], "o", ms=5, color="#9dc8f7", mew=0, zorder=4)
    pts, = ax.plot([], [], "o", ms=11, color=fs.BLUE, zorder=6)
    bad, = ax.plot([], [], "o", ms=11, color=fs.CRIT, zorder=7)
    one, = ax.plot([], [], "o", ms=14, color=fs.INK, zorder=8)
    push = arrow(ax, fs.ORANGE, lw=4.0, head=18, z=9)
    it = label(ax, 0, 0, "", size=T_NOTE, weight="bold")
    # the bars
    x0, wid = 88.0, 58.0                                                  # half a step is wid long
    label(ax, x0, 73.0, "taken from the half step, at the worst point", weight="bold", va="baseline", ha="left")
    label(ax, x0 + wid, 69.4, "0.5", size=T_NOTE, color=fs.INK2, ha="right")
    th = P["grids"]["5x5"]["phase_noise_rms_at_corner"]["Q"]
    big = label(ax, ox + 1.0 * U, 13.4, "", weight="bold", va="baseline", color=fs.INK)
    hs = ax.annotate("", (0, 0), (0, 0), arrowprops=dict(arrowstyle="<|-|>", color=fs.INK, lw=2.5, mutation_scale=16, shrinkA=0, shrinkB=0), zorder=9)
    hs.set_visible(False)
    hs_t = label(ax, ox + 1.0 * U, 13.4, "", weight="bold", va="baseline")
    rows = [(5.0, "the carrier's leak, not trimmed", 0.5, fs.CRIT, "all of it"),
            (16.5, "the leak trimmed, then 10 °C warmer", al["leak, 10 C after its trim"]["idle"], fs.ORANGE, None),
            (20.5, "angles that are not 90°", al["modulator"]["idle"] + al["demodulator"]["idle"], fs.ORANGE, None),
            (25.0, "corners pulled in", al["squeeze"]["idle"], fs.ORANGE, None),
            (29.5, "trembling, typical (rms)", th, fs.ORANGE, None),
            (31.2, "left before the trembling, thresholds as drawn", all_["idle, 10 C"]["left_1pct"], fs.GOOD, None)]
    left = all_["messages, 10 C"]["left_1pct"]
    rows.append((36.0, "left before the trembling, thresholds that follow", left, fs.GOOD, None))
    bars = []
    for n, (t0, name, v, col, word) in enumerate(rows):
        y = 63.0 - 7.3 * n
        tx = label(ax, x0, y + 2.9, name, size=T_LAB, ha="left")
        back = ax.add_patch(Rectangle((x0, y - 1.6), wid, 2.6, fc=fs.PANEL, ec="none", zorder=1))
        b = ax.add_patch(Rectangle((x0, y - 1.6), 0.0, 2.6, fc=col, ec="none", zorder=3))
        num = label(ax, x0, y - 0.3, word or "%.2f" % v, size=T_LAB, ha="left", weight="bold")
        bars.append((t0, v, y, tx, back, b, num))
    c.footer("Steps of the grid, computed (sim/concept/points.py). Left: ringing and unequal parts counted too. The bars do not simply add.")
    rng = np.random.default_rng(4)
    ghosts = np.radians(P["phase_deg"]) * MAG * rng.standard_normal(26)

    def draw(t):
        d = LEAK * (ramp(t, 4.6, 1.2) - ramp(t, 15.4, 2.2))
        lean = math.radians(2.18 * MAG) * ramp(t, 20.0, 1.5)
        sq = 0.32 * MAG * ramp(t, 24.6, 1.5)
        s = s0 + d
        s = s * 10 ** (-sq * (np.abs(s) / abs(s0).max()) ** 2 / 20)
        s = s.real + 1j * (s.imag * math.cos(lean) + (s.real - A) * math.sin(lean))
        trem = ramp(t, 29.0, 1.0)
        turn = -np.angle(s[idle]) * ramp(t, 9.8, 2.2)
        size = 1 + (A / abs(s[idle]) - 1) * ramp(t, 9.8, 2.2)
        z = s * np.exp(1j * turn) * size
        ph = math.radians(P["phase_deg"]) * MAG * trem * (math.sin(2 * math.pi * t / 1.7) + 0.7 * math.sin(2 * math.pi * t / 0.93 + 1))
        w = z * np.exp(1j * ph)
        foll = ramp(t, 34.6, 1.6)
        lim_i, lim_q = [], []
        for n, e in enumerate((-1.5, -0.5, 0.5, 1.5)):
            for ax_, store in ((0, lim_i), (1, lim_q)):
                x = z.real if ax_ == 0 else z.imag
                mid = (x[ij[:, ax_] == e - 0.5].mean() + x[ij[:, ax_] == e + 0.5].mean()) / 2
                nom = e + (A if ax_ == 0 else 0)
                store.append(nom + (mid - nom) * foll)
            vl[n].set_data([ox + U * lim_i[n]] * 2, [oy - 2.45 * U, oy + 2.45 * U])
            hl[n].set_data([ox + U * (A - 2.3), ox + U * (A + 2.45)], [oy + U * lim_q[n]] * 2)
        out = np.zeros(len(z), bool)
        for ax_, lim, x in ((0, lim_i, w.real), (1, lim_q, w.imag)):
            out |= np.sum(np.array(lim)[:, None] < x[None], 0) != ij[:, ax_] + 2
        ok = ~out
        ok[idle] = False
        pts.set_data(ox + U * w.real[ok], oy + U * w.imag[ok])
        bad.set_data(ox + U * w.real[out], oy + U * w.imag[out])
        one.set_data([ox + U * w[idle].real], [oy + U * w[idle].imag])
        it.set_text("idle"), it.set_position((ox + U * w[idle].real + 3.6, oy + U * w[idle].imag - 3.0))
        if trem > 0:
            g = (z[None] * np.exp(1j * ghosts[:, None] * trem)).ravel()
            smear.set_data(ox + U * g.real, oy + U * g.imag)
        else:
            smear.set_data([], [])
        big.set_text("drawn three times too large" if 20.0 <= t else "")
        half = 0.8 <= t < 4.0
        hs.set_visible(half), hs_t.set_text("half a step: from a point to its threshold" if half else "")
        hs.set_position((ox + U * A, oy + U)), setattr(hs, "xy", (ox + U * (A + 0.5), oy + U))
        show = 4.7 <= t < 9.6 and abs(d) > 0.05
        push.set_visible(show)
        push.set_positions((ox + U * s0[idle].real, oy), (ox + U * (s0 + d)[idle].real, oy + U * (s0 + d)[idle].imag))
        for t0, v, y, tx, back, b, num in bars:
            r_ = ramp(t, t0, 0.9)
            for o in (tx, back, num):
                o.set_alpha(r_)
            b.set_width(wid * v / 0.5 * r_)
            num.set_x(x0 + min(wid * v / 0.5 * r_ + 1.5, wid + 1.5))
        c.caption(t, acts)

    c.run(draw, frames)


def shout(frames=None):
    """Listening while you send: the prover's own +20 dBm beside a message of -44 dBm (1 km, 3 x 3 grid, sim/concept/own_transmitter.py). Dishes that give 50 dB, a filter of 25 dB, and the arm's 9 dB at
    500 MHz bring the own carrier 20 dB under the message. The filter's price is time: about one beat of the two carriers, 2 ns; computed 1.8."""
    d = json.load(open(os.path.join(ROOT, "sim", "concept", "own_transmitter.json")))
    adds = d["least"]["500 MHz, 25 dB"]["adds_ns"]
    c = Clip("shout", "How to hear a whisper while you shout",
             "The prover sends on one carrier and listens on another, at the same time.", 38.0, still=24.4)
    ax = c.ax
    OWN, MSG = 20.0, 20 + 48 - 4 - 107.7
    acts = [(0.0, "A message comes in from one station while our own wave goes out to another."),
            (5.0, "What we send is two million times stronger than what we catch."),
            (10.0, "The first help: dishes that look away from each other. One part in 100 000 gets across."),
            (16.0, "The second help: we send on another pitch, and a filter lets only the message's through."),
            (21.5, "The third help: the receiver smooths the fast ripple away. 1/100 of the message is left."),
            (26.5, "But a filter takes time. To tell two pitches apart it must listen for about one of their beats."),
            (32.5, "Pitches further apart, dishes better screened: then the 3 × 3 grid needs no filter.")]
    lev = [(0.0, OWN), (10.6, OWN - 50.0), (16.8, OWN - 75.0), (22.0, OWN - 75.0 - d["arm_db"]["500"]), (33.2, OWN - 60.0 - d["arm_db"]["900"])]
    # the station
    yt, yr, xd = 60.0, 34.0, 26.0
    dish(ax, xd, yt, 1, mast=9.0), dish(ax, xd, yr, -1, mast=9.0)
    label(ax, xd - 11.0, yt, "we send", size=T_LAB, ha="right", weight="bold")
    label(ax, xd - 3.0, yr - 13.5, "we listen", size=T_LAB, ha="right", weight="bold")
    out, = ax.plot([], [], color=fs.ORANGE, lw=3.2, zorder=4)
    inc, = ax.plot([], [], color=fs.BLUE, lw=3.0, zorder=4)
    leak = FancyArrowPatch((xd + 9.0, yt - 6.0), (xd + 7.0, yr + 4.0), connectionstyle="arc3,rad=-0.35", arrowstyle="-|>", mutation_scale=18, color=fs.ORANGE, lw=3.0, zorder=6)
    ax.add_patch(leak)
    xs_ = [(xd + 3.0, 47.0), (59.0, 68.0), (84.0, 97.0)]                  # the wire's three stretches: dish to filter, filter to receiver, after it
    boxes, names = [], []
    for x0, x1, name in ((47.0, 59.0, "filter"), (68.0, 84.0, "receiver")):
        boxes.append(ax.add_patch(FancyBboxPatch((x0, yr - 5.5), x1 - x0, 11.0, boxstyle="round,pad=0,rounding_size=1.2", fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.8, zorder=5)))
        names.append(label(ax, (x0 + x1) / 2, yr, name, size=T_LAB, weight="bold"))
    ftext = names[0]
    own = [ax.plot([], [], color=fs.ORANGE, lw=2.4, zorder=4)[0] for _ in xs_]
    msg = [ax.plot([], [], color=fs.BLUE, lw=2.4, zorder=4)[0] for _ in xs_]
    tm = label(ax, 53.0, yr - 11.5, "", size=T_CAP + 3, weight="bold")
    # the ladder of levels
    x0, yb, per = 108.0, 19.0, 0.52
    Y = lambda v: yb + per * (v + 75.0)                                   # noqa: E731
    label(ax, 127.0, 73.0, "how strong, by factors of 10", weight="bold", va="baseline")
    for v in range(-70, 21, 10):
        ax.plot([x0, 150.0], [Y(v)] * 2, color=fs.GRID, lw=1.2, zorder=1)
    label(ax, x0 - 1.2, Y(20), "100 mW", size=T_NOTE, color=fs.INK2, ha="right"), label(ax, x0 - 1.2, Y(-10), "0.1 mW", size=T_NOTE, color=fs.INK2, ha="right")
    label(ax, x0 - 1.2, Y(-40), "0.1 µW", size=T_NOTE, color=fs.INK2, ha="right"), label(ax, x0 - 1.2, Y(-70), "0.1 nW", size=T_NOTE, color=fs.INK2, ha="right")
    bm = ax.add_patch(Rectangle((114.0, yb), 10.0, Y(MSG) - yb, fc=fs.BLUE, ec="none", zorder=3))    # noqa: F841
    bo = ax.add_patch(Rectangle((133.0, yb), 10.0, 1.0, fc=fs.ORANGE, ec="none", zorder=3))
    label(ax, 119.0, yb - 2.6, "the message", size=T_NOTE), label(ax, 138.0, yb - 2.6, "our own wave", size=T_NOTE)
    gap = label(ax, 128.5, 0, "", size=T_LAB, weight="bold")
    c.footer("1 km, 500 MHz between the carriers, 50 dB between the dishes (a guess); at the end 900 MHz and 60 dB. The rest is computed.")
    size = lambda v: 0.055 * max(0.0, v + 70.0)                           # noqa: E731  the waves' heights follow the ladder, not the volts

    def draw(t):
        L = float(piecewise(t, lev, dur=1.6))
        far = ramp(t, 33.2, 1.6)                                          # the last act: 900 MHz, 60 dB, no filter
        a1 = OWN - 50.0 * ramp(t, 10.6, 1.6) - 10.0 * far
        a2 = a1 - 25.0 * ramp(t, 16.8, 1.6) * (1 - far)
        a3 = a2 - (d["arm_db"]["500"] + (d["arm_db"]["900"] - d["arm_db"]["500"]) * far) * ramp(t, 22.0, 1.6)
        x = np.linspace(xd + 5.0, 93.0, 300)
        out.set_data(x, yt + size(OWN) * np.sin(2 * math.pi * (x / 4.5 - 1.3 * t)))
        x = np.linspace(4.0, xd - 5.0, 120)
        inc.set_data(x, yr + size(MSG) * np.sin(2 * math.pi * (x / 5.0 - 1.1 * t)))
        for (p, q), w, m, lv in zip(xs_, own, msg, (a1, a2, a3)):
            x = np.linspace(p, q, 80)
            if p < 80:                                                    # two waves whose lengths differ by a tenth, as the carriers' do
                w.set_data(x, yr + size(lv) * np.sin(2 * math.pi * (x / 4.5 - 1.3 * t)))
                m.set_data(x, yr + size(MSG) * np.sin(2 * math.pi * (x / 5.0 - 1.1 * t)))
            else:                                                         # behind the receiver: the message is a level, and the other wave is a ripple on it
                x = np.linspace(p, q, 400)
                lev_ = 3.0 * np.tanh(6.0 * np.sin(2 * math.pi * (x / 17.0 - 0.32 * t)))
                m.set_data(x, yr + lev_)
                w.set_data(x, yr + lev_ + size(lv) * np.sin(2 * math.pi * (x / 1.6 - 1.7 * t)))
        leak.set_linewidth(1.2 + 3.6 * (1 - 0.8 * ramp(t, 10.6, 1.6)))
        bo.set_height(max(0.4, Y(L) - yb))
        diff = L - MSG
        if t >= 5.4:
            gap.set_text("2 million\ntimes" if t < 10.6 else "" if t < 12.4 else "20 times\nthe message" if t < 16.8 else "" if t < 18.6 else "1/13 of\nthe message" if t < 22.0 else "" if t < 23.8 else "1/100 of\nthe message" if t < 33.2 else "" if t < 35.0 else "1/80 of\nthe message")
        else:
            gap.set_text("")
        gap.set_position((119.0, Y(20) - 6.0) if diff > 40 else (138.0, Y(L) + 4.8))
        on = ramp(t, 16.2, 0.8) * (1 - far)
        boxes[0].set_linestyle((0, (4, 3)) if far > 0.5 else "-"), ftext.set_text("no filter" if far > 0.5 else "filter"), ftext.set_fontsize(T_NOTE if far > 0.5 else T_LAB)
        boxes[0].set_facecolor(fs.AQUA_WASH if on > 0.5 else fs.PANEL)
        boxes[0].set_edgecolor(fs.AQUA if on > 0.5 else fs.PANEL_EDGE)
        boxes[1].set_facecolor(fs.AQUA_WASH if t >= 21.8 else fs.PANEL), boxes[1].set_edgecolor(fs.AQUA if t >= 21.8 else fs.PANEL_EDGE)
        tm.set_text("+0 ns" if far > 0.5 else "+%.1f ns" % adds if t >= 27.0 else "")
        c.caption(t, acts)

    c.run(draw, frames)


SHEETS = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu", "B.Cu"]


def _sheets(px=10):
    """The card's eight copper sheets as pictures, px pixels a mm, from board_layers.py's file: ground pale grey, slow copper grey, the radio's lines black, the way in blue, the way out green, the supplies by
    their volts. Returns ({sheet: RGBA}, the vias' places, the outline, {way: [(sheet, line in mm)]})."""
    import re
    from matplotlib.collections import LineCollection, PatchCollection
    from matplotlib.path import Path
    from matplotlib.patches import PathPatch
    f = os.path.join(ROOT, "build", "layers", "copper.json")
    if not os.path.exists(f) or os.path.getmtime(f) < os.path.getmtime(os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb")):
        raise SystemExit("first: ~/.local/kicad10/AppDir/AppRun python3.11 docs/tutorials/board_layers.py")
    d = json.load(open(f))
    sys.path.insert(0, os.path.join(ROOT, "gen"))
    import netclass as NC
    rx = re.compile(r"^DEM_[IQ](HI|LO)(_S)?$|^[IQ]_(IN|OUT|AMP)[PN]$|^[IQ]W\d_[PN]$|^SGN_I_[PN]$")
    tx = re.compile(r"^TX[IQ]\d_[PN]$|^BB[IQ][PN]$|^TX[IQ]_J[PN]$")
    rf = (set(NC.RF_NETS) - set(NC.PULSE_NETS)) | set(NC.TR_LINES)
    volts = [(r"^12|JACK_IN|FAN", "#e0a24a"), (r"^8V|^5V", "#f0d98a"), (r"^3V|^3P3", "#cdb3e6"), (r"^2V5|^1V8|VADJ", "#e8a9bd"), (r"^N2V5", "#a98a6d")]      # colours that mean nothing else in the clips

    def color(net, sheet):
        if net == "GND":
            return "#d3d7dd" if sheet not in ("In1.Cu", "In3.Cu", "In6.Cu") else "#c2c8d0"
        if sheet == "In4.Cu":
            return next((c for p, c in volts if re.search(p, net)), "#8d95a1")
        return fs.INK if net in rf and sheet == "F.Cu" else fs.BLUE if rx.match(net) else fs.AQUA if tx.match(net) else "#8d95a1"
    out = [(0, 0), (168, 0), (168, 13.5), (213, 13.5), (213, 55.0), (168, 55.0), (168, 68.5), (0, 68.5)]
    ims, ways = {}, {"rx": [], "tx": [], "rf": []}
    for name in SHEETS:
        s = d["sheets"][name]
        fig = plt.figure(figsize=(213 * px / 100, 68.5 * px / 100), dpi=100)
        ax = fig.add_axes((0, 0, 1, 1))
        ax.set_xlim(0, 213), ax.set_ylim(68.5, 0), ax.axis("off")
        fig.patch.set_alpha(0)
        ax.add_patch(Polygon(out, closed=True, fc="#fbfbfc", ec="none", zorder=0))
        for net, polys in s["zones"]:
            for p in polys:
                v, k = [], []
                for r in p:
                    v += r + [r[0]]
                    k += [Path.MOVETO] + [Path.LINETO] * (len(r) - 1) + [Path.CLOSEPOLY]
                ax.add_patch(PathPatch(Path(v, k), fc=color(net, name), ec="none", zorder=1 if net == "GND" else 2))
        for z, pick in ((3, lambda c: c == "#8d95a1"), (4, lambda c: c != "#8d95a1")):
            t = [(pts, w, color(n, name)) for n, pts, w in s["tracks"] if pick(color(n, name))]
            ax.add_collection(LineCollection([q[0] for q in t], linewidths=[max(q[1], 0.16 if z == 3 else 0.0 if name == "In4.Cu" else 0.75) * px * 0.72 for q in t], colors=[q[2] for q in t], capstyle="round", zorder=z))
        ax.add_collection(PatchCollection([Polygon(p[0]) for n, _, ps in s["pads"] for p in ps], facecolors=[color(n, name) if n != "GND" else "#aab0ba" for n, _, ps in s["pads"] for p in ps], edgecolors="none", zorder=5))
        for n, pts, w in s["tracks"]:
            for key, hit in (("rx", rx.match(n)), ("tx", tx.match(n)), ("rf", n in rf and name == "F.Cu")):
                if hit:
                    ways[key].append((name, pts))
        fig.canvas.draw()
        ims[name] = np.asarray(fig.canvas.buffer_rgba()).copy()
        plt.close(fig)
    return ims, [(x, y) for _, x, y, _ in d["sheets"]["F.Cu"]["vias"]], out, ways


def sheets(frames=None):
    """What a circuit board is made of: the card's own eight sheets of copper, pulled apart, each with its job, and then a message's way through them. Every sheet is the real one, from the KiCad file."""
    ims, vias, out, ways = _sheets()
    c = Clip("sheets", "Eight sheets of copper, one board",
             "This card's own copper, sheet by sheet. Each has its main job, and the order is part of the design.", 53.5, evidence="design", still=52.6)
    ax = c.ax
    from matplotlib.transforms import Affine2D
    from matplotlib.collections import LineCollection
    jobs = [("The top: parts and the radio's lines", "Black: the way of the 5.8 GHz wave.", ["F.Cu"]),
            ("Second: ground", "Copper on nine tenths of the board.", ["In1.Cu"]),
            ("Third: the fast signals", "Blue: I and Q, 95 mm to the comparators.", ["In2.Cu"]),
            ("Fourth and seventh: ground again", "", ["In3.Cu", "In6.Cu"]),
            ("Fifth: the supplies", "The colours are the voltages, from −2.5 to +12 V.", ["In4.Cu"]),
            ("Sixth: slow signals, and half of the answer", "Green: one of the answer's two voltages.", ["In5.Cu"]),
            ("The back: the connector", "Green: the answer, on eight pairs of wires.", ["B.Cu"])]
    T1 = 7.6
    each = 4.7
    t_via = T1 + each * len(jobs)                                         # 38.4
    t_in, t_out = t_via + 3.4, t_via + 7.4
    says = ["The top carries the parts and the radio's lines. The wave never goes through a hole.",
            "Right under it lies ground. A wave runs between its line and this sheet.",
            "The fast signals cross between two sheets of ground, where little disturbs them.",
            "Two more sheets of ground keep the others apart.",
            "One sheet is cut into islands, one for each supply.",
            "Slow signals get a sheet far from the radio, with the supplies between.",
            "And the back carries the connector to the FPGA."]
    acts = [(0.0, "It looks like one board. It is eight sheets of copper, with glass and resin between them."),
            (4.0, "Here they are pulled apart. The real one is 1.6 mm thick.")] + [(T1 + each * k, s) for k, s in enumerate(says)] + \
           [(t_via, "Four thousand plated holes join the sheets where they have to meet."),
            (t_in, "A message comes in on the top, crosses on the third sheet, and leaves through the back."),
            (t_out, "The answer goes the other way: from the back, up through the board, to the top.")]
    sx, kx, ky = 0.232, 0.085, 0.082                                      # the stack: units a mm along the board, and across it, leaning back
    ox, oy = 8.0, 19.5

    def P(x, y, lift):
        d = 68.5 - y
        return ox + sx * x + kx * d, oy + lift + ky * d
    pics, rims = [], []
    for n, name in enumerate(SHEETS):
        im = ax.imshow(ims[name][::2, ::2], extent=(0, 213, 68.5, 0), origin="upper", interpolation="antialiased", zorder=2 + 0.5 * (7 - n), aspect="auto")
        pics.append(im)
        rims.append(ax.add_patch(Polygon([(0, 0)] * 8, closed=True, fc="none", ec=GREY, lw=1.2, zorder=2.2 + 0.5 * (7 - n))))
    # the sheet itself, from above
    k, fx, fy = 0.415, 67.5, 70.0
    face = {n: ax.imshow(ims[n], extent=(fx, fx + 213 * k, fy - 68.5 * k, fy), origin="upper", interpolation="antialiased", zorder=3, aspect="auto") for n in SHEETS}
    ax.set_xlim(0, 160), ax.set_ylim(0, 90)
    F = lambda x, y: (fx + k * x, fy - k * y)                             # noqa: E731
    base = ax.add_patch(Polygon([F(*q) for q in out], closed=True, fc="#fbfbfc", ec=GREY, lw=1.4, zorder=2.5))
    holes = ax.plot(*zip(*[F(*q) for q in vias]), "o", ms=2.0, color=fs.INK2, mew=0, zorder=4)[0]
    mid = lambda pts: np.mean(np.array(pts), 0)                           # noqa: E731
    ways["rf_in"] = [q for q in ways["rf"] if 110 < mid(q[1])[0] < 170 and mid(q[1])[1] > 44]
    ways["rf_out"] = [q for q in ways["rf"] if 110 < mid(q[1])[0] < 170 and mid(q[1])[1] < 20]
    way = {key: ax.add_collection(LineCollection([[F(*q) for q in pts] for _, pts in ways[key]], linewidths=2.2, colors=col, zorder=5, capstyle="round"))
           for key, col in (("rx", fs.BLUE), ("tx", fs.AQUA), ("rf_in", fs.INK), ("rf_out", fs.INK))}
    ends = [label(ax, fx + k * 170, fy - 68.5 * k - 2.4, "from the antenna", size=T_NOTE, ha="right"), label(ax, fx, fy - 68.5 * k - 2.4, "to and from the FPGA", size=T_NOTE, ha="left"),
            label(ax, fx + k * 170, fy + 2.2, "to the antenna", size=T_NOTE, ha="right")]
    name_t = label(ax, fx, 35.0, "", size=T_CAP + 1, weight="bold", ha="left")
    job_t = label(ax, fx, 28.5, "", size=T_LAB, ha="left")
    # the ways through the stack: (x, y, sheet); drawn straight from place to place
    inn = [(166, 62.5, 0), (122, 56.5, 0), (120, 52, 0), (120, 52, 2), (34, 48, 2), (34, 48, 0), (20, 47, 0), (13, 40, 0), (9, 34, 7)]
    ans = [(9, 24, 7), (70, 24, 7), (84, 12, 7), (84, 12, 2), (118, 8, 2), (118, 8, 0), (123, 6, 0), (166, 6, 0)]
    lines = [ax.plot([], [], color=col, lw=4.5, zorder=20, solid_capstyle="round", solid_joinstyle="round")[0] for col in (fs.BLUE, fs.AQUA)]
    wave_ = [ax.plot([], [], color=fs.INK, lw=4.5, zorder=20.5, solid_capstyle="round", solid_joinstyle="round")[0] for _ in range(2)]      # the parts of the two ways where the wave itself runs
    dots = [ax.plot([], [], "o", ms=13, color=col, zorder=21)[0] for col in (fs.BLUE, fs.AQUA)]
    c.footer("hardware/CostasLink-FMC.kicad_pcb. The board is 213 mm long; the sheets are drawn about 100 times further apart than they are.")

    def draw(t):
        gap = 0.25 + 6.05 * ramp(t, 4.2, 2.4)
        lift = [gap * (7 - n) + 20.0 * (1 - ramp(t, 4.2, 2.4)) for n in range(8)]
        n_act = int((t - T1) // each) if T1 <= t < t_via else None
        on = [SHEETS.index(q) for q in jobs[n_act][2]] if n_act is not None else range(8)
        tr = t >= t_in
        for n, (im, rim) in enumerate(zip(pics, rims)):
            x0, y0 = P(0, 68.5, lift[n])
            im.set_transform(Affine2D.from_values(sx, 0, -kx, -ky, x0 + kx * 68.5, y0 + ky * 68.5) + ax.transData)
            act_ = n in on
            im.set_alpha(1.0 if act_ and not tr else 0.45 if tr else 0.3)
            rim.set_xy([P(x, y, lift[n]) for x, y in out])
        show = SHEETS[on[0]] if n_act is not None else "F.Cu" if t < T1 else None
        if n_act == 3:
            second = (t - T1) % each > each / 2
            show = "In6.Cu" if second else "In3.Cu"
            on = [SHEETS.index(show)]
        for q, im in face.items():
            im.set_visible(q == show)
        for n, rim in enumerate(rims):
            hit = n in on and n_act is not None
            rim.set_edgecolor(fs.INK if hit else GREY), rim.set_linewidth(2.6 if hit else 1.0)
        base.set_visible(True)
        v = t_via <= t < t_in
        holes.set_visible(v)
        way["rf_in"].set_visible(tr), way["rf_out"].set_visible(t >= t_out), way["rx"].set_visible(tr), way["tx"].set_visible(t >= t_out)
        name_t.set_text("The top" if t < T1 else ("Seventh: ground again" if show == "In6.Cu" else "Fourth: ground again") if n_act == 3 else jobs[n_act][0] if n_act is not None else "The holes" if v else "The way in" if t < t_out else "The way in, the way out")
        job_t.set_text("" if t < T1 else jobs[n_act][1] if n_act is not None else "Drilled through all eight sheets, then plated with copper." if v else
                       "Black: the wave. Blue: I and Q, then the comparators' bits.\nThe gaps in a line are the parts." if t < t_out else "Green: eight pairs of wires, joined to two voltages.\nAll of the copper, in and out, takes 1.8 ns.")
        for tx, vis in zip(ends, (tr, tr, t >= t_out)):
            tx.set_visible(vis)
        for w, (ln, dot, t0) in enumerate(zip(lines, dots, (t_in + 0.3, t_out + 0.3))):
            p = np.array([P(x, y, lift[s]) for x, y, s in (inn, ans)[w]])
            leg = np.hypot(*np.diff(p, axis=0).T)
            g = min(1.0, max(0.0, (t - t0) / 3.0)) * leg.sum()
            if t < t0:
                ln.set_data([], []), dot.set_data([], []), wave_[w].set_data([], [])
                continue
            cum = np.concatenate([[0], np.cumsum(leg)])
            m = min(int(np.searchsorted(cum, g, side="right")), len(leg))
            q = p[m - 1] + (p[m] - p[m - 1]) * (g - cum[m - 1]) / leg[m - 1]
            pts = np.vstack([p[:m], q])
            ln.set_data(pts[:, 0], pts[:, 1]), dot.set_data([q[0]], [q[1]])
            radio = pts[:3] if w == 0 else pts[6:]                        # to the mixer; from the modulator on
            wave_[w].set_data(radio[:, 0], radio[:, 1])
            dot.set_color(fs.INK if (w == 0 and len(pts) <= 3) or (w == 1 and len(pts) > 7) else (fs.BLUE, fs.AQUA)[w])
        c.caption(t, acts)

    c.run(draw, frames)


def photons(frames=None):
    """How many photons is that? A zoom from the grid of messages into the idle: the cloud of warmth; then the warmth taken away, and what is left; then a telescope's own cloud with a source in it. For people
    from a quantum optics lab or a radio telescope. Everything to scale in the plane where distance squared counts photons; sim/concept/photons.py. Measuring I and Q both, an empty mode spreads each axis by
    sqrt(1/2): half a photon is the vacuum's, half is the price of measuring both."""
    S = json.load(open(os.path.join(ROOT, "sim", "concept", "photons.json")))
    step, sig, cold, src = S["step"], S["spread_per_axis"], S["a_telescope_of_25K_photons"], S["one_jansky_in_a_25m_dish_photons"]
    assert 3.0e6 < S["photons_in_one_step"] < 3.3e6 and 1000 < S["photons_of_the_surroundings"] < 1080 and 1000 < S["photons_of_the_receiver"] < 1080
    assert 0.4 < src < 0.5 and S["light_1550nm_photons_of_the_surroundings"] < 2e-14 and 85 < cold < 94 and 0.9e6 < S["looks_for_five_sigma_1Jy"] < 1.1e6 and 1.4e-3 < S["seconds_1Jy"] < 1.6e-3
    c = Clip("photons", "How many photons is that?",
             "One point of the grid, looked at closer and closer. Distance from the middle, squared, counts photons.", 55.0, evidence="computed", still=23.0)
    ax = c.ax
    acts = [(0.0, "This receiver measures I and Q at once. An optics lab calls that dual homodyne detection."),
            (5.5, "One step from the middle is 3 million photons, in the 1.5 ns that one decision takes in."),
            (12.0, "Now go closer to that point. It is not a point. It is a cloud."),
            (18.0, "The cloud is warmth: 1000 photons from the surroundings, 1000 more from the receiver."),
            (24.5, "Now take all the warmth away, and give the receiver no noise of its own."),
            (30.5, "One photon is left: half is empty space itself, half the price of measuring I and Q both."),
            (37.0, "A cooled telescope has 90 photons of noise. A bright radio source adds half a photon."),
            (43.0, "In one look nobody sees that. The average of a million looks shows it, after 1.5 ms."),
            (49.0, "In light, warmth puts in almost nothing. A detector that counts clicks can see one photon.")]
    X, Y, H = 43.0, 46.0, 26.0                                            # the window on the plane: its middle and half its side on the slide
    R0, R1, R2, R3 = 2.35 * step, 4.2 * sig, 2.6, 24.0
    rng = np.random.default_rng(5)
    T = np.array([step, 0.0])                                             # the idle: one step out on +I, and the grid stands round it, as in the other clips
    pts = [np.array([i, j]) * step + sig * rng.standard_normal((4000 if (i, j) == (1, 0) else 300, 2)) for i in (0, 1, 2) for j in (-1, 0, 1)]
    unit = rng.standard_normal((1400, 2))
    box = ax.add_patch(Rectangle((X - H, Y - H), 2 * H, 2 * H, fc="#fbfbfc", ec=fs.AXIS, lw=1.6, zorder=1))
    clouds = [ax.plot([], [], "o", ms=3.2, mew=0, color=fs.BLUE, alpha=0.45, zorder=4)[0] for _ in pts]
    empty = ax.plot([], [], "o", ms=4.0, mew=0, color=fs.VIOLET, alpha=0.5, zorder=5)[0]
    dish_ = ax.plot([], [], "o", ms=4.0, mew=0, color=fs.INK2, alpha=0.5, zorder=5)[0]
    for a in clouds + [empty, dish_]:
        a.set_clip_path(box)
    ax_i, ax_q = ax.plot([], [], color=fs.GRID, lw=1.6, zorder=2)[0], ax.plot([], [], color=fs.GRID, lw=1.6, zorder=2)[0]
    name_i, name_q = label(ax, X + H - 1.5, Y - 3.0, "I", ha="right", color=fs.INK2), label(ax, X - H / 2.35 + 2.6, Y + H - 3.2, "Q", color=fs.INK2)
    rings = []
    th = np.linspace(0, 2 * math.pi, 241)
    for d, name in ((7, "10 million photons"), (6, "1 million"), (5, "100 000"), (4, "10 000"), (3, "1000 photons"), (2, "100 photons"), (1, "10"), (0, "1 photon")):
        ln = ax.plot([], [], color=GREY, lw=1.6, ls=(0, (5, 4)), zorder=3)[0]
        ln.set_clip_path(box)
        rings.append((10 ** (d / 2), ln, label(ax, 0, 0, name, size=T_NOTE, color=fs.INK2, z=6, bbox=dict(boxstyle="round,pad=0.12", fc="#fbfbfc", ec="none"))))
    arrow = ax.annotate("", (0, 0), (0, 0), arrowprops=dict(arrowstyle="-|>", color=fs.ORANGE, lw=3.5, mutation_scale=22, shrinkA=0, shrinkB=0), zorder=7)
    # the ruler: photons, each mark ten times the last
    rx, ry, dec = 84.0, 24.5, 5.3
    Z = lambda n: ry + dec * (math.log10(n) + 1)                          # noqa: E731
    ax.plot([rx, rx], [Z(0.1), Z(1e8)], color=fs.AXIS, lw=2.2, zorder=2)
    for d in range(-1, 9):
        ax.plot([rx - 0.9, rx], [Z(10.0 ** d)] * 2, color=fs.AXIS, lw=1.6, zorder=2)
    label(ax, rx - 2.0, Y + H + 1.7, "photons in one look of 1.5 ns", ha="left", weight="bold")
    for d, w in ((0, "1"), (3, "1000"), (6, "1 million")):
        label(ax, rx - 1.7, Z(10.0 ** d), w, size=T_NOTE, ha="right", color=fs.INK2)
    marks = []
    for n, dy, w, col, t0 in ((S["photons_in_one_step"], 0, "one step of the grid, at 1 km", fs.ORANGE, 6.0),
                              (S["photons_of_the_surroundings"] + S["photons_of_the_receiver"], 0, "the noise: warmth and the receiver", fs.BLUE, 18.4),
                              (cold, 0, "a cooled telescope: 25 K of noise in all", fs.INK2, 37.4),
                              (1.0, 0.9, "empty space, I and Q both measured", fs.VIOLET, 30.9),
                              (src, -1.3, "a bright radio source: a quasar, 1 jansky", fs.GREEN, 39.4)):
        marks.append((ax.plot([rx], [Z(n)], "o", ms=13, color=col, zorder=5)[0], label(ax, rx + 2.6, Z(n) + dy, w, size=T_LAB, ha="left"), t0))
    warm = label(ax, rx + 2.6, Z(0.5) - 6.3, "warmth in a mode of light: 0.000 000 000 000 01", size=T_LAB, ha="left", color=fs.INK)
    paper = dict(boxstyle="round,pad=0.2", fc="#fbfbfc", ec="none")
    note, foot = label(ax, X, Y + H - 3.4, "", size=T_LAB, bbox=dict(paper)), label(ax, X, Y - H + 4.6, "", size=T_LAB, bbox=dict(paper))
    c.footer("sim/concept/photons.py: 5.8 GHz, 100 mW, 24 dBi dishes, 1 km; one look lasts 1.5 ns. Source: in a 25 m dish. Light: 1550 nm.")

    def draw(t):
        lg = math.log
        R = math.exp(piecewise(t, [(0.0, lg(R0)), (12.0, lg(R1)), (26.5, lg(R2)), (37.0, lg(R3)), (49.0, lg(R2))], dur=4.0))
        z1, gone = ramp(t, 12.0, 4.0), ramp(t, 24.8, 1.6)
        on = lambda p: (X + H * (p[..., 0] - T[0]) / R, Y + H * (p[..., 1] - T[1]) / R)          # noqa: E731
        for a, p in zip(clouds, pts):
            u, v = on(p)
            ok = (abs(u - X) < H) & (abs(v - Y) < H) & (gone < 1)
            a.set_data(u[ok], v[ok]), a.set_markersize(3.2 * (1.0 + 1.3 * (1 - z1))), a.set_alpha(0.45 * (1 - gone))
        lit = 39.4 <= t < 43.0 and int((t - 39.4) / 0.9) % 2 == 0 or t >= 43.0 and t < 49.0 and int((t - 43.0) / 1.5) % 2 == 0
        for a, n, al in ((empty, 1.0, ramp(t, 27.5, 2.0) * (1 - ramp(t, 37.0, 1.0)) + ramp(t, 50.0, 1.5)), (dish_, cold + src * lit, ramp(t, 37.6, 1.2) * (1 - ramp(t, 49.0, 1.0)))):
            u, v = on(T + unit * math.sqrt(n / 2))
            ok = (abs(u - X) < H) & (abs(v - Y) < H)
            a.set_data(u[ok], v[ok]), a.set_alpha(0.5 * min(1.0, al))
        o = on(np.zeros(2))
        ax_i.set_data([X - H, X + H], [Y] * 2), ax_q.set_data([o[0]] * 2, [Y - H, Y + H])
        ax_q.set_visible(abs(o[0] - X) < H)
        name_i.set_visible(z1 < 0.02), name_q.set_visible(z1 < 0.02)
        for r, ln, tx in rings:
            q = H * r / R
            al = min(1.0, max(0.0, (q - 7.0) / 3.0)) * min(1.0, max(0.0, (24.8 - q) / 2.0)) * ramp(t, 12.5, 1.0)
            ln.set_data(X + q * np.cos(th), Y + q * np.sin(th)), ln.set_alpha(al)
            tx.set_position((X, Y - q)), tx.set_alpha(al), tx.set_visible(al > 0.02)
            tx.get_bbox_patch().set_alpha(0.9 * al)
        show = 5.8 <= t < 12.0
        arrow.set_visible(show)
        if show:
            g = ramp(t, 5.8, 1.6)
            arrow.xy = (o[0] + (X - o[0] - 1.2) * max(g, 0.05), Y)
            arrow.set_position(o)
        for dot, tx, t0 in marks:
            al = ramp(t, t0, 0.8)
            dot.set_alpha(al), tx.set_alpha(al)
        warm.set_alpha(ramp(t, 49.6, 1.0))
        note.set_text("now with the source" if lit else "without the source" if 38.2 <= t < 49.0 else "I and Q would still tremble this much" if t >= 50.0 else "the idle" if t < 12.0 else "")
        note.set_position((X, Y + 4.4) if t < 12.0 else (X, Y + H - 3.4))
        foot.set_text("a million looks: %.1f ± 0.1 photons" % (cold + src * lit) if 43.4 <= t < 49.0 else "one look: 90 ± 90 photons" if 38.6 <= t < 43.4 else "a photon counter does not see it" if t >= 50.0 else "")
        c.caption(t, acts)

    c.run(draw, frames)


def tones(frames=None):
    """Why a quick edge is wide on the air: a train of 20 ns messages built from sine waves (25 MHz and its odd multiples, each a part as tall as its number says), and the same tones beside the carrier. The edge is
    read off the sum as drawn. The card's own width is sim/concept/occupied.json's."""
    W = json.load(open(os.path.join(ROOT, "sim", "concept", "occupied.json")))["grids"]["3x3"]["width_99_percent_MHz"]
    c = Clip("tones", "A quick edge is made of many tones",
             "Any shape is a sum of smooth waves. The quicker its edges, the higher those waves must reach.", 41.0, still=36.0)
    ax = c.ax
    acts = [(0.0, "A message goes up and comes down. How much room does that take on the air?"),
            (5.0, "Begin with one smooth wave. Its crest is as long as the message, but far too round."),
            (10.5, "Add a tone three times as quick and a third as tall. The edge gets steeper."),
            (16.0, "Then five, seven, nine times as quick, each less tall. The edge gets quicker still."),
            (22.5, "An edge of 1 ns takes tones of up to 425 million turns a second."),
            (28.0, "On the air each tone stands on both sides of the carrier. So a quick message is wide."),
            (35.0, "A slower edge would need less room. But the edge is what makes this answer quick.")]
    F0, odd = 25.0, [1, 3, 5, 7, 9, 11, 13, 15, 17]
    start = [5.4, 11.0, 16.6, 18.0, 19.4, 22.9, 23.9, 24.9, 25.9]
    ns = np.linspace(0, 40, 1601)
    wave = lambda n: 2 / math.pi / n * np.sin(2 * math.pi * n * F0 * 1e-3 * (ns - 10.0))      # noqa: E731  the message lasts from 10 to 30 ns

    def edge(v):
        mid = 400                                                         # 10 ns, the middle of the edge: the last time at a tenth before it, the first at nine tenths after
        lo = max(k for k in range(200, mid) if v[k] < 0.1 <= v[k + 1])
        hi = min(k for k in range(mid, 600) if v[k] < 0.9 <= v[k + 1])
        at = lambda k, y: ns[k] + (y - v[k]) / (v[k + 1] - v[k]) * (ns[k + 1] - ns[k])      # noqa: E731
        return at(hi, 0.9) - at(lo, 0.1)
    full = [edge(0.5 + sum(wave(n) for n in odd[:k + 1])) for k in range(len(odd))]
    assert 0.95 < full[-1] < 1.05 and 8.5 < full[0] < 9.5
    # the sum, above; the tones, below
    x0, x1 = 12.0, 74.0
    X = lambda u: x0 + (x1 - x0) * u / 40.0                               # noqa: E731
    yb, h = 48.0, 17.0
    label(ax, x0, 73.0, "the sum", weight="bold", va="baseline", ha="left")
    ax.plot(X(np.array([0, 10, 10, 30, 30, 40])), yb + h * np.array([0, 0, 1, 1, 0, 0]), color=GREY, lw=2.2, ls=(0, (5, 4)), zorder=2)
    label(ax, X(20.0), yb + h + 4.2, "the message: 20 ns", size=T_NOTE, color=fs.INK2)
    total, = ax.plot([], [], color=fs.BLUE, lw=4.2, zorder=5)
    e_txt = label(ax, X(20.0), yb + 5.6, "", size=T_LAB, weight="bold")
    label(ax, x0, 37.6, "its tones", weight="bold", va="baseline", ha="left")
    yt = 25.5
    ax.plot([x0, x1], [yt] * 2, color=fs.GRID, lw=1.4, zorder=1)
    parts = [ax.plot([], [], color=fs.ORANGE, lw=2.6, zorder=4)[0] for _ in odd]
    # the room on the air
    a0, a1, ay = 88.0, 152.0, 46.0
    A = lambda mhz: (a0 + a1) / 2 + (a1 - a0) / 2 * mhz / 460.0           # noqa: E731
    label(ax, (a0 + a1) / 2, 73.0, "on the air, beside the carrier", weight="bold", va="baseline")
    ax.plot([a0, a1], [ay] * 2, color=fs.AXIS, lw=2.0, zorder=2)
    ax.plot([A(0)] * 2, [ay, ay + 21.0], color=fs.INK, lw=5, zorder=4, solid_capstyle="butt")
    label(ax, A(0), ay + 23.2, "carrier", size=T_NOTE)
    for m in (-400, -200, 0, 200, 400):
        ax.plot([A(m)] * 2, [ay - 0.9, ay], color=fs.AXIS, lw=1.6)
        label(ax, A(m), ay - 2.8, ("%+d" % m).replace("-", "−") if m else "0", size=T_NOTE, color=fs.INK2)
    label(ax, a1 + 1.0, ay - 6.2, "MHz", size=T_NOTE, color=fs.INK2, ha="right")
    side = {(n, s): ax.plot([A(s * n * F0)] * 2, [ay, ay], color=fs.ORANGE, lw=5, zorder=3, solid_capstyle="butt")[0] for n in odd for s in (1, -1)}
    bands = []
    for k, (w, text, col, t0) in enumerate(((20.0, "a Wi-Fi channel: 20 MHz", GREY, 29.0), (125.0, "the 5.8 GHz band open to all: 125 MHz", GREY, 30.4), (float(W), "this message, 99 %% of it: %d MHz" % W, fs.BLUE, 31.8))):
        y = 34.0 - 7.6 * k
        r = ax.add_patch(Rectangle((A(-w / 2), y - 1.1), A(w / 2) - A(-w / 2), 2.2, fc=col, ec="none", zorder=3))
        bands.append((r, label(ax, A(0), y + 3.0, text, size=T_LAB, weight="bold" if k == 2 else "normal"), t0))
    c.footer("Drawn for messages that follow each other every 40 ns; the edge is read off the sum. 99 %: sim/concept/occupied.py (computed).")

    def draw(t):
        g = [ramp(t, s, 0.9) for s in start]
        v = 0.5 + sum(a * wave(n) for a, n in zip(g, odd))
        total.set_data(X(ns), yb + h * v)
        total.set_alpha(ramp(t, 5.2, 0.5))
        k = sum(1 for s in start if t >= s + 0.9)
        e_txt.set_text("" if k == 0 else ("edge: %.0f ns" if full[k - 1] > 2.95 else "edge: %.1f ns") % full[k - 1])
        last = max([i for i, s in enumerate(start) if t >= s], default=-1)
        for i, (ln, n) in enumerate(zip(parts, odd)):
            ln.set_data(X(ns), yt + 9.0 * wave(n) * math.pi / 2 * g[i])
            ln.set_alpha((1.0 if i == last and t < 28 else 0.45) * g[i])
        both = ramp(t, 28.4, 1.2)
        for i, n in enumerate(odd):
            y = 20.0 / n * g[i]                                           # as tall as the waves at the lower left are
            side[(n, 1)].set_data([A(n * F0)] * 2, [ay, ay + y])
            side[(n, -1)].set_data([A(-n * F0)] * 2, [ay, ay + y * both])
        for r, tx, t0 in bands:
            q = ramp(t, t0, 0.7)
            r.set_alpha(q), tx.set_alpha(q)
        c.caption(t, acts)

    c.run(draw, frames)


def decibel(frames=None):
    """What a decibel is: powers from 100 mW to 40 nW on one plain scale, where the small one cannot be seen, and on a scale that counts factors of ten. The numbers are the 1 km link's of the clip budget."""
    SENT, GOT = 20.0, 20 + 48 - 4 - 107.7
    assert abs(10 ** (GOT / 10) - 4.27e-5) < 1e-6
    c = Clip("decibel", "Decibels: count the zeros",
             "Radio powers differ by factors of millions. A decibel scale turns every \u201ctimes\u201d into a \u201cplus\u201d.", 47.0, still=43.0)
    ax = c.ax
    acts = [(0.0, "One card sends 100 milliwatts. A kilometre away, 40 nanowatts arrive."),
            (5.0, "If the first bar were 1 km tall, the second would still be under half a millimetre."),
            (10.5, "So count factors of ten. Each line up is ten times more, and that is 10 decibels."),
            (17.0, "Twice as much is about 3. So 200 times is 100 times and twice: 20 plus 3, that is 23."),
            (24.0, "Counted from one milliwatt it is a level, in dBm. +20 leaves, and −44 arrives."),
            (29.6, "Now the way is a sum. A dish aims the wave: 250 times stronger straight ahead, up 24."),
            (36.0, "Over a kilometre the wave spreads out: down 108. The other dish gathers: up 24.")]
    # the plain scale
    lx, yb, h = 27.0, 20.0, 46.0
    left = [label(ax, lx, 73.0, "a plain scale", weight="bold", va="baseline")]
    left += [ax.plot([lx - 17, lx + 17], [yb] * 2, color=fs.AXIS, lw=2)[0]]
    b1 = ax.add_patch(Rectangle((lx - 13, yb), 9, h, fc=fs.ORANGE, ec="none", zorder=3))
    b2 = ax.add_patch(Rectangle((lx + 4, yb), 9, 0.12, fc=fs.BLUE, ec="none", zorder=3))
    label(ax, lx - 8.5, yb - 2.8, "sent", size=T_LAB), label(ax, lx + 8.5, yb - 2.8, "received", size=T_LAB)
    label(ax, lx - 8.5, yb + h + 2.4, "100 mW", size=T_LAB, weight="bold"), label(ax, lx + 8.5, yb + 2.8, "0.000 04 mW", size=T_LAB, weight="bold")
    # the ladder
    rx, per = 82.0, 0.39
    Y = lambda d: 54.5 + per * (d - 20.0)                                 # noqa: E731  dBm
    ax_l = [label(ax, rx, 73.0, "factors of ten", weight="bold", va="baseline")]
    names = {20: "100 mW", 0: "1 mW", -20: "0.01 mW", -40: "0.1 µW", -60: "1 nW", -80: "0.01 nW", 40: "10 W"}
    rungs = []
    for d in range(-80, 51, 10):
        rungs.append(ax.plot([rx - 5.5, rx + 5.5], [Y(d)] * 2, color=fs.AXIS if d % 20 == 0 else fs.GRID, lw=2.2, zorder=2)[0])
        if d in names:
            rungs.append(label(ax, rx - 7.5, Y(d), names[d], size=T_NOTE, color=fs.INK2, ha="right"))
    dbm = [label(ax, rx + 7.5, Y(d), ("%+d" % d).replace("-", "−") if d else "0", size=T_NOTE, color=fs.INK, ha="left", weight="bold") for d in names]
    dbm.append(label(ax, rx + 7.5, Y(50) + 0.4, "dBm", size=T_NOTE, color=fs.INK, ha="left", weight="bold"))
    rail = ax.plot([rx, rx], [Y(-80), Y(50)], color=fs.AXIS, lw=2.2, zorder=1)[0]
    dots = [ax.plot([rx], [Y(v)], "o", ms=17, color=col, zorder=7)[0] for v, col in ((SENT, fs.ORANGE), (GOT, fs.BLUE))]
    # the small table of factors, and the sum
    tx0 = 108.0
    facts = [(11.2, "10 times", "+10"), (12.6, "100 times", "+20"), (14.0, "1000 times", "+30"), (17.6, "twice", "+3"), (20.4, "200 times", "+23")]
    fl = [(t0, label(ax, tx0, 66.5 - 7.6 * k, a, size=T_CAP, ha="left"), label(ax, tx0 + 40.0, 66.5 - 7.6 * k, b, size=T_CAP, ha="right", weight="bold")) for k, (t0, a, b) in enumerate(facts)]
    lev = [(24.8, "100 mW", "+20 dBm"), (25.8, "1 mW", "0 dBm"), (26.8, "0.000 04 mW", "−44 dBm")]
    lv_ = [(t0, label(ax, tx0, 66.5 - 7.6 * k, a, size=T_CAP, ha="left"), label(ax, tx0 + 40.0, 66.5 - 7.6 * k, b, size=T_CAP, ha="right", weight="bold")) for k, (t0, a, b) in enumerate(lev)]
    chain = [(30.0, "the transmitter", SENT, SENT), (31.4, "its dish aims", 24.0, 44.0), (36.4, "spreading, 1 km", -107.7, -63.7), (38.4, "the other dish", 24.0, -39.7), (40.0, "cables, pointing", -4.0, GOT)]
    cl = []
    for k, (t0, a, v, at) in enumerate(chain):
        y = 66.5 - 7.6 * k
        cl.append((t0, label(ax, tx0, y, a, size=T_CAP, ha="left"), label(ax, tx0 + 40.0, y, ("%+.0f" % v).replace("-", "−"), size=T_CAP, ha="right", weight="bold", color=fs.INK)))
    rule = ax.plot([tx0, tx0 + 40.0], [66.5 - 7.6 * 4.62] * 2, color=fs.INK, lw=2)[0]
    res = (label(ax, tx0, 66.5 - 7.6 * 5.3, "what arrives", size=T_CAP, ha="left", weight="bold", color=fs.BLUE), label(ax, tx0 + 40.0, 66.5 - 7.6 * 5.3, "−44", size=T_CAP, ha="right", weight="bold", color=fs.BLUE))
    climb, = ax.plot([], [], color=fs.INK, lw=4.5, zorder=6, solid_capstyle="round")
    c.footer("5.8 GHz over 1 km, two dishes of 24 dBi: the link budget in README.md. Twice is 3.01 decibels, 250 times is 23.98.")

    def draw(t):
        b1.set_height(h * ramp(t, 0.5, 1.2))
        lad = ramp(t, 10.7, 0.8)
        for o in rungs + ax_l + [rail]:
            o.set_alpha(lad)
        lv = ramp(t, 24.4, 0.8)
        for o in dbm:
            o.set_alpha(lv)
        a = ramp(t, 24.0, 0.4)
        for t0, p, q in fl:
            for o in (p, q):
                o.set_alpha(ramp(t, t0, 0.6) * (1 - a))
        for t0, p, q in lv_:
            for o in (p, q):
                o.set_alpha(ramp(t, t0, 0.6) * (1 - ramp(t, 29.5, 0.4)))
        for t0, p, q in cl:
            for o in (p, q):
                o.set_alpha(ramp(t, t0, 0.6))
        for o in (rule,) + res:
            o.set_alpha(ramp(t, 41.2, 0.6))
        run = t >= 29.7
        level = float(piecewise(t, [(0.0, SENT)] + [(t0, at) for t0, _, _, at in chain[1:]], dur=0.9))
        dots[0].set_alpha(lad), dots[1].set_alpha(ramp(t, 12.6, 0.8) if not run else ramp(t, 41.0, 0.4))
        dots[0].set_data([rx], [Y(level if run else SENT)])
        dots[0].set_color(fs.ORANGE)
        climb.set_data([rx, rx], [Y(SENT), Y(level)] if run else [Y(SENT)] * 2), climb.set_alpha(1.0 if run else 0.0)
        c.caption(t, acts)

    c.run(draw, frames)


def inside(frames=None):
    """A dish has an echo of its own. Left: one antenna, its lead and mirror drawn to the lengths that were read from its reflections (1.07 ns of lead, 0.51 ns from feed to mirror). Right: what two of them do to a sharp
    pulse, measured, and to a message of this card, simulated through that measurement (sim/concept/measured_air.py)."""
    sys.path.insert(0, os.path.join(ROOT, "sim", "concept"))
    import measured_air as MA
    P = json.load(open(os.path.join(ROOT, "sim", "concept", "measured_air.json")))["passing"]
    lead, foc = P["lead_ns"], P["feed_to_mirror_ns"]
    assert abs(lead - 1.07) < 0.02 and abs(foc - 0.51) < 0.02
    d = {k: v.astype(complex) if k != "f" else v for k, v in np.load(MA.DATA).items()}
    f = d["f"]
    h = d["link"] / (d["cable_a"] * d["cable_b"])
    h = MA.turned(f, h, MA.arrival(f, h))
    m = (f >= 4.5e9) & (f <= 6.5e9)
    tau, y = MA.impulse(f[m], h[m], 1 << 17)
    tau, y = np.where(tau > tau[-1] / 2, tau - tau[-1], tau), np.abs(y) / np.abs(y).max()
    k = np.argsort(tau)
    k = k[(tau[k] > -1.6) & (tau[k] < 5.0)]
    tau, y = tau[k][::4], y[k][::4]
    late = [float(tau[(tau > a) & (tau < b)][np.argmax(y[(tau > a) & (tau < b)])]) for a, b in ((0.95, 1.6), (1.75, 2.4))]
    assert abs(late[0] - 1.22) < 0.05 and abs(late[1] - 1.99) < 0.05, late
    trk = MA.OA.TRACKS["3x3"][(1, -1)]
    tm, end = MA.t, {}
    for k, v in (("without", trk), ("through", MA.sent(trk, f, MA.gated(f, h, -4.0, 6.0), 5.75e9))):
        v = v.real
        n = np.flatnonzero((tm > 21) & (tm < 28) & (v > 0.5))[-1]          # its last moment over the threshold: time zero below
        end[k] = v[(np.arange(len(v)) > n - int(1.6 / MA.M.DT)) & (np.arange(len(v)) < n + int(5.0 / MA.M.DT))][::4]
    te = np.linspace(-1.6, 5.0, len(end["without"]))
    stays = float(end["through"][te > 1.0].max())
    assert 0.03 < stays < 0.2, stays                                      # of a step, a nanosecond after the end; the threshold is at 0.5
    E = json.load(open(os.path.join(ROOT, "sim", "concept", "everything.json")))["rows"]      # the 5 x 5 grid through these antennas with every other fault: 1.2 ns of waiting, and 1.65
    E = {r["settled_for_ns"]: 1 - r["right"] / r["messages"] for r in E if r["grid"] == "5x5" and r["copy_db"] == "5.75 GHz"}
    assert E[1.2] > 5 * E[1.65], E

    c = Clip("inside", "A dish has an echo of its own",
             "A wave needs time to get through an antenna, and a small part of it takes some of the way twice.", 46.0, evidence="measured", still=30.5)
    ax = c.ax
    acts = [(0.0, "A wave enters a dish at the plug. When is it on its way?"),
            (4.5, "First along the lead to the small antenna: 1.1 ns. Then to the mirror: half a nanosecond."),
            (13.0, "At the small antenna a little turns back. It runs to the plug, and comes out 2 ns late."),
            (21.5, "A little goes from the mirror back to the small antenna, and out again: 1 ns late."),
            (27.5, "Two of the lab's dishes, measured with one sharp pulse. Behind it come the late parts."),
            (34.0, "So a message ends a little less sharply. The late part is there, but far from the threshold."),
            (40.5, "On a finer grid the threshold lies half as high. There the logic waits 0.45 ns longer.")]
    v = 29.0                                                              # canvas units a nanosecond
    xd, cy, F = 28.0, 47.0, foc * v
    xf, xp, D = xd + F, xd + F - lead * v, 42.0
    ym = np.linspace(-D / 2, D / 2, 60)
    ax.plot(xd + ym ** 2 / (4 * F), cy + ym, color=fs.INK, lw=5, zorder=7, solid_capstyle="round")
    ax.plot([xp, xf], [cy] * 2, color=GREY, lw=5, zorder=5, solid_capstyle="butt")
    ax.plot([xf], [cy], "o", ms=12, color=fs.INK, mew=0, zorder=9)
    ax.add_patch(Rectangle((xp - 2.4, cy - 1.7), 3.0, 3.4, fc=fs.INK, ec="none", zorder=8))
    label(ax, xp - 1.0, cy - 5.0, "plug", size=T_NOTE)
    t_small = label(ax, xf + 2.4, cy, "small antenna", size=T_NOTE, ha="left")
    label(ax, xd + 7.4, cy + D / 2 + 2.8, "mirror", size=T_NOTE)
    t_lead = label(ax, (xp + xd) / 2 + 0.5, cy + 4.4, "%.1f ns" % lead, size=T_LAB, weight="bold", color=fs.INK)
    t_foc = label(ax, (xd + xf) / 2 + 1.0, cy - 4.4, "%.1f ns" % foc, size=T_LAB, weight="bold", color=fs.INK)
    dim = [ax.annotate("", xy=(b_, y_), xytext=(a_, y_), arrowprops=dict(arrowstyle="<->", color=fs.INK, lw=1.8, shrinkA=0, shrinkB=0), zorder=6) for a_, b_, y_ in ((xp, xf, cy + 2.2), (xd, xf, cy - 2.2))]      # what the two times are of
    ys = np.linspace(-0.47 * D, 0.47 * D, 61)

    def front(run):
        """the wave's front, run ns after it left the small antenna"""
        s = run * v
        px, py = [], []
        for q in ys:
            mx = xd + q * q / (4 * F)
            leg = math.hypot(mx - xf, q)
            if s < leg:
                px.append(xf + (mx - xf) * s / leg), py.append(cy + q * s / leg)
            else:
                px.append(mx + s - leg), py.append(cy + q)
        return px, py

    def way(tn, part):
        """(where on the axis or None, how long out of the small antenna or None) of a part, tn ns after it entered at the plug"""
        if tn < 0:
            return None, None
        if part == "first":
            return (xp + tn * v, None) if tn < lead else (None, tn - lead)
        if part == "lead":
            if tn < 2 * lead:
                return (xf - (tn - lead) * v if tn > lead else None), None
            return (xp + (tn - 2 * lead) * v, None) if tn < 3 * lead else (None, tn - 3 * lead)
        if tn < lead + foc:                                               # "mirror": from the mirror's middle back to the small antenna, and out again
            return None, None
        return (xd + (tn - lead - foc) * v, None) if tn < lead + 2 * foc else (None, tn - lead - 2 * foc)
    parts = {"first": (fs.BLUE, 6.0, 17), "lead": (fs.ORANGE, 3.6, 12), "mirror": (fs.GREEN, 3.6, 12)}
    art = {k: (ax.plot([], [], color=col, lw=lw, zorder=10, solid_capstyle="round")[0], ax.plot([], [], "o", ms=ms, color=col, zorder=11)[0]) for k, (col, lw, ms) in parts.items()}
    behind = label(ax, 0, cy - D / 2 - 4.4, "", size=T_LAB, weight="bold")
    span = ax.annotate("", xy=(1, 0), xytext=(0, 0), arrowprops=dict(arrowstyle="<->", color=fs.INK, lw=2.4, shrinkA=0, shrinkB=0), zorder=12)
    # right, above: the pulse as measured
    x0, x1, yb, hh = 101.0, 152.0, 50.0, 17.0
    X = lambda u: x0 + (x1 - x0) * (u + 1.6) / 6.6                        # noqa: E731
    top = [label(ax, x0, 72.0, "a pulse through two dishes (field)", weight="bold", ha="left", va="baseline"), ax.plot([x0, x1], [yb] * 2, color=fs.AXIS, lw=2, zorder=2)[0]]
    for u in range(-1, 6):
        top.append(ax.plot([X(u)] * 2, [yb - 0.9, yb], color=fs.AXIS, lw=1.6)[0])
        top.append(label(ax, X(u), yb - 3.0, ("%d" % u).replace("-", "−") + (" ns" if u == 5 else ""), size=T_NOTE, color=fs.INK2))
    pulse, = ax.plot([], [], color=fs.BLUE, lw=3.6, zorder=5)
    hump = [label(ax, X(late[0]) - 0.6, yb + 6.6, "mirror", size=T_NOTE, color=fs.INK, weight="bold"), label(ax, X(late[1]) + 1.6, yb + 6.6, "lead", size=T_NOTE, color=fs.INK, weight="bold"),
            ax.plot([X(late[0])] * 2, [yb + 0.4, yb + 4.6], color=fs.GREEN, lw=4, zorder=4)[0], ax.plot([X(late[1])] * 2, [yb + 0.4, yb + 4.6], color=fs.ORANGE, lw=4, zorder=4)[0]]
    # right, below: a message
    yb2, h2 = 21.0, 14.0
    low = [label(ax, x0, 39.6, "the end of a message", weight="bold", ha="left", va="baseline"), ax.plot([x0, x1], [yb2 + 0.5 * h2] * 2, color=fs.INK2, lw=2, ls=(0, (5, 4)), zorder=2)[0],
           label(ax, x1, yb2 + 0.5 * h2 + 2.2, "threshold", size=T_NOTE, color=fs.INK2, ha="right"), ax.plot([x0, x1], [yb2] * 2, color=fs.GRID, lw=1.6, zorder=1)[0],
           ax.plot(X(te), yb2 + h2 * end["without"], color=GREY, lw=2.8, zorder=3)[0], label(ax, X(2.3), yb2 - 2.7, "without dishes", size=T_NOTE, color=fs.INK2, ha="left")]
    low += [ax.plot([X(u)] * 2, [yb2 - 5.4, yb2 - 4.6], color=fs.AXIS, lw=1.6)[0] for u in range(-1, 6)]
    low += [label(ax, X(u), yb2 - 7.0, ("%d" % u).replace("-", "\u2212") + (" ns" if u == 5 else ""), size=T_NOTE, color=fs.INK2) for u in range(-1, 6)]
    late_txt = label(ax, X(1.15), yb2 + 0.26 * h2, "the late part", size=T_NOTE, color=fs.INK, ha="left", weight="bold")
    fine = [ax.plot([x0, x1], [yb2 + 0.25 * h2] * 2, color=fs.ORANGE, lw=2, ls=(0, (5, 4)), zorder=2)[0], label(ax, x1, yb2 + 0.25 * h2 - 1.7, "threshold, finer grid", size=T_NOTE, color=fs.INK, ha="right")]
    msg, = ax.plot([], [], color=fs.BLUE, lw=3.4, zorder=5)
    c.footer("Two grid antennas, network analyzer, November 2026; the message is simulated. The two ways fit the times; that is no proof.")

    def draw(t):
        # which run of the pulse, and how far
        edge = 150.0 if t < 27.5 else 91.0                                # the right half is free until the plots come
        runs = [(4.8, 0.0, 0.26, ("first",), 12.9), (13.2, 0.9, 0.5, ("first", "lead"), 21.4), (21.7, 0.9, 0.5, ("first", "mirror"), 27.4), (27.6, 0.0, 0.62, ("first", "lead", "mirror"), 34.0)]
        now = [r for r in runs if r[0] <= t < r[4]]
        for k2, (ln, dot) in art.items():
            ln.set_data([], []), dot.set_data([], [])
        behind.set_text(""), span.set_visible(False)
        if now:
            t0, tn0, rate, which, _ = now[0]
            tn = tn0 + rate * (t - t0)
            for k2 in which:
                on, out = way(tn, k2)
                ln, dot = art[k2]
                if on is not None:
                    dot.set_data([on], [cy])
                if out is not None:
                    px, py = front(out)
                    if px[len(px) // 2] < edge:
                        ln.set_data(px, py)
                        ln.set_alpha(min(1.0, max(0.0, (edge - px[len(px) // 2]) / 8.0)))
                        gap = {"lead": 2 * lead, "mirror": 2 * foc}.get(k2)
                        if gap and len(which) == 2 and out > foc + 0.08:              # back from the mirror
                            q = px[len(px) // 2], px[len(px) // 2] + gap * v
                            behind.set_text("%.0f ns" % gap)
                            behind.set_position((sum(q) / 2, cy - D / 2 - 4.4))
                            span.set_position((q[0], cy - D / 2 - 1.2))
                            span.xy = (q[1], cy - D / 2 - 1.2)
                            span.set_visible(q[1] < edge)
                            behind.set_visible(q[1] < edge)
        elif t < 4.8:
            art["first"][1].set_data([xp], [cy])
        t_small.set_alpha(1 - ramp(t, 8.6, 0.5))
        for o, d_, q in ((t_lead, dim[0], ramp(t, 6.4, 0.6)), (t_foc, dim[1], ramp(t, 9.6, 0.6) * (1 - ramp(t, 12.6, 0.4)))):
            o.set_alpha(q), d_.arrow_patch.set_alpha(q)
        a = ramp(t, 27.6, 0.6)
        for o in top:
            o.set_alpha(a)
        n = int(len(tau) * min(1.0, max(0.0, (t - 28.0) / 3.0)))
        pulse.set_data(X(tau[:n]), yb + hh * y[:n])
        for o, t0 in zip(hump, (30.6, 31.4, 30.6, 31.4)):
            o.set_alpha(ramp(t, t0, 0.5))
        b = ramp(t, 34.2, 0.6)
        for o in low:
            o.set_alpha(b)
        late_txt.set_alpha(ramp(t, 37.6, 0.5) * (1 - ramp(t, 40.3, 0.4)))
        for o in fine:
            o.set_alpha(ramp(t, 40.8, 0.6))
        n = int(len(te) * min(1.0, max(0.0, (t - 34.8) / 3.6)))
        msg.set_data(X(te[:n]), yb2 + h2 * end["through"][:n])
        c.caption(t, acts)

    c.run(draw, frames)


def ownring(frames=None):
    """The card times itself: its answer goes back into its own receiver over a cable, a contrary table turns every answer round, and the flips are counted (gateware/bringup/rtl/fast_answer.v,
    sim/concept/ring.py). The turnaround is latency.json's typical one; the cable is one of 5 ns."""
    J = json.load(open(os.path.join(ROOT, "sim", "concept", "latency.json")))
    card = 11.9
    assert "11.9" in json.dumps(J) or any(abs(v - card) < 0.06 for v in _numbers(J)), "the turnaround moved"
    cable = 5.0
    trip, gate = card + cable, 163.84e3                                   # ns; the counter looks for 2^14 cycles of 10 ns
    flips = int(round(gate / trip))
    c = Clip("ownring", "How to time twelve nanoseconds", "The card's own answer, led back into its own ear, turns 12 ns into something a slow clock can count.", 37.0, still=35.0)
    ax = c.ax
    acts = [(0.0, "This card answers about 12 ns after it hears. How would you check that?"),
            (4.6, "Lead its answer back into its own ear: a cable, and an attenuator to keep it weak."),
            (9.0, "And give it a contrary rule: hear low, say high. Hear high, say low."),
            (14.6, "Now it can never come to rest. Every trip round turns the answer over."),
            (21.0, "One trip is too short to time. Thousands of them are easy."),
            (27.0, "Divide the time by the flips: once round. Then subtract what the cable takes."),
            (32.4, "A cable, a counter, and the card has measured itself.")]
    LOW, HIGH = fs.BLUE, fs.ORANGE
    # the loop, clockwise from the decision at the middle of its top edge
    x0, x1, y0, y1 = 17.0, 77.0, 27.0, 62.0
    way = np.array([((x0 + x1) / 2, y1), (x1, y1), (x1, y0), (x0, y0), (x0, y1), ((x0 + x1) / 2, y1)], float)
    run_ = np.r_[0, np.cumsum(np.hypot(*np.diff(way, axis=0).T))]
    tx, rx = run_[2] / run_[-1], run_[3] / run_[-1]                       # where the card ends and where it begins again
    half = card / trip / 2
    place = lambda u: np.interp(u, [0, half, 1 - half, 1], [0, tx, rx, 1]) * run_[-1]            # noqa: E731  a time, in trips, to a place: the cable is as long as its delay says
    XY = lambda d: (np.interp(d, run_, way[:, 0]), np.interp(d, run_, way[:, 1]))                 # noqa: E731

    def piece(line, a, b):
        if b <= a:
            line.set_data([], [])
            return
        d = np.unique(np.r_[place(np.linspace(a, b, 60)), [r for r in run_ if place(a) < r < place(b)]])
        line.set_data(*XY(d))
    ax.add_patch(FancyBboxPatch((x0 - 7.5, y0 + 4.5), x1 - x0 + 15.0, y1 - y0 + 4.5, boxstyle="round,pad=0,rounding_size=2.0", fc="#f1f3f6", ec=fs.AXIS, lw=2.0, zorder=1))
    label(ax, (x0 + x1) / 2, y0 + 9.0, "the card", weight="bold", color=fs.INK2)
    new_, = ax.plot([], [], lw=7, zorder=5, solid_capstyle="round")
    old_, = ax.plot([], [], lw=7, zorder=4, solid_capstyle="round")
    bare, = ax.plot([], [], color=fs.GRID, lw=7, zorder=3, solid_capstyle="round")
    dot, = ax.plot([], [], "o", ms=17, mec=fs.SURFACE, mew=2.5, zorder=9)
    for x, y, w_, name in (((x0 + x1) / 2, y1, 25.0, ""), (x0, (y0 + y1) / 2 + 6.0, 13.5, "hear"), (x1, (y0 + y1) / 2 + 6.0, 13.5, "say")):
        ax.add_patch(FancyBboxPatch((x - w_ / 2, y - 3.6), w_, 7.2, boxstyle="round,pad=0,rounding_size=1.2", fc=fs.SURFACE, ec=fs.INK, lw=2.2, zorder=7))
        if name:
            label(ax, x, y, name, weight="bold")
    rule = label(ax, (x0 + x1) / 2, y1, "", weight="bold")
    for x, name in ((x0, "RX jack"), (x1, "TX jack")):
        ax.add_patch(Rectangle((x - 2.0, y0 + 2.0), 4.0, 5.0, fc=fs.INK, ec="none", zorder=8))
        label(ax, x + (4.0 if x == x1 else -4.0) * 0.0, y0 - 3.4, name, size=T_NOTE, color=fs.INK2)
    cab = label(ax, (x0 + x1) / 2, y0 - 3.4, "cable, 40 dB attenuator: %.0f ns" % cable, weight="bold")
    ask = label(ax, (x0 + x1) / 2, y1 - 9.5, "about 12 ns?", size=T_LAB, color=fs.INK2)
    key = [ax.plot([(x0 + x1) / 2 + d], [y1 - 9.5], "o", ms=11, color=col, zorder=8)[0] for d, col in ((-12.0, LOW), (4.0, HIGH))]
    key += [label(ax, (x0 + x1) / 2 + d, y1 - 9.5, w_, size=T_NOTE, ha="left", color=fs.INK2) for d, w_ in ((-10.0, "low"), (6.0, "high"))]
    # right: what the card says, as time goes by
    bx, bw, by, bh = 98.0, 54.0, 52.0, 11.0
    head = [label(ax, bx, 72.0, "what the card says", weight="bold", ha="left", va="baseline"), label(ax, bx - 2.0, by + bh, "high", size=T_NOTE, ha="right", color=fs.INK2),
            label(ax, bx - 2.0, by, "low", size=T_NOTE, ha="right", color=fs.INK2), ax.plot([bx, bx + bw], [by - 2.6] * 2, color=fs.AXIS, lw=1.6, zorder=2)[0], label(ax, bx + bw, by - 5.2, "time", size=T_NOTE, ha="right", color=fs.INK2)]
    said, = ax.plot([], [], color=fs.INK, lw=3.4, zorder=6, solid_joinstyle="miter")
    count = label(ax, bx, 41.0, "", size=T_LAB, ha="left", weight="bold")
    rows = []
    for k, (l_, r_, b_) in enumerate((("%.0f µs ÷ %s flips" % (gate / 1e3, format(flips, ",")), "%.1f ns once round" % (gate / flips), False), ("less cable, attenuator", "%.1f ns" % cable, False), ("the card", "%.1f ns" % (gate / flips - cable), True))):
        y = 33.0 - 6.4 * k
        rows.append([label(ax, bx, y, l_, ha="left", weight="bold" if b_ else "normal", color=fs.INK if b_ else fs.INK2), label(ax, bx + bw, y, r_, ha="right", weight="bold", size=T_LAB + (4 if b_ else 0))])
    rule_line, = ax.plot([], [], color=fs.INK, lw=2, zorder=4)
    c.footer("%.1f ns is this card's typical turnaround, computed; no card has been measured yet. The counter runs in the FPGA." % card)
    t_on, slow = 14.9, 1.75                                               # the ring starts; seconds a trip while it can be watched

    def phase_(t):
        """trips made since the start, as drawn"""
        u = max(0.0, t - t_on)
        a_ = 21.6 - t_on
        return u / slow if u < a_ else a_ / slow + (u - a_) * 1.6

    def draw(t):
        closed = ramp(t, 5.0, 1.0)
        cab.set_alpha(closed), ask.set_alpha(1 - ramp(t, 4.2, 0.4))
        for o in key:
            o.set_alpha(ramp(t, 9.2, 0.5))
        rule.set_text("decide" if t < 9.6 else "low → high" if (t < 11.8) else "high → low" if t < 14.2 else "turn it over")
        for ln in (new_, old_, bare):
            ln.set_data([], [])
        dot.set_data([], [])
        # the card's own way is always there, the cable once it is plugged on
        d = np.r_[place(np.linspace(1 - half, 1, 40)), run_[-1] + place(np.linspace(0, half, 40))]
        d = np.unique(np.r_[d, run_[4], run_[-1] + run_[1]])
        if closed < 1:
            bare.set_data(*XY(np.where(d > run_[-1], d - run_[-1], d)))
        if t < 4.6:                                                       # one wave in, one answer out
            u = (t % 2.3) / 1.7
            if u <= 1:
                q = (1 - half + 2 * half * u) % 1.0
                dot.set_data(*[[v_] for v_ in XY(place(q))]), dot.set_color(LOW if u < 0.5 else HIGH)
        elif closed > 0:
            xs = np.linspace(x1, x1 - (x1 - x0) * closed, 30)
            if t < t_on:
                old_.set_data(xs, np.full(30, y0)), old_.set_color(fs.GRID if closed < 1 else fs.GRID)
                if closed >= 1:
                    piece(bare, 0.0, 1.0)
            else:
                n = phase_(t)
                k, f = int(n), n - int(n)
                newest = HIGH if k % 2 == 0 else LOW
                piece(new_, 0.0, f), piece(old_, f, 1.0)
                new_.set_color(newest), old_.set_color(LOW if newest == HIGH else HIGH)
                dot.set_data(*[[v_] for v_ in XY(place(f))]), dot.set_color(newest)
        on = ramp(t, 14.2, 0.6)
        for o in head:
            o.set_alpha(on)
        if t >= t_on:
            n = phase_(t)
            pack = 5.0 * 20.0 ** ramp(t, 21.6, 4.6)                       # trips across the strip: it closes up as they become many
            first = max(0.0, n - 0.98 * pack) if t < 21.6 else 0.0
            shown = min(n, pack) if t < 21.6 else pack * min(1.0, n / 5.0)
            ks = np.arange(math.floor(first), math.floor(first + shown) + 1)
            px, py = [], []
            for k in ks:
                a_, b_ = max(k, first), min(k + 1, first + shown)
                if b_ > a_:
                    px += [bx + bw * (a_ - first) / pack, bx + bw * (b_ - first) / pack]
                    py += [by + (bh if k % 2 == 0 else 0)] * 2
            said.set_data(px, py)
            said.set_linewidth(3.4 if pack < 12 else 2.0 if pack < 40 else 1.2)
        else:
            said.set_data([], [])
        many = int(n) if t_on <= t < 21.6 else int(round(math.exp(math.log(4) + (math.log(flips) - math.log(4)) * ramp(t, 21.6, 4.6)))) if t >= 21.6 else 0
        count.set_text("" if t < t_on + slow else "%s flip%s" % (format(many, ","), "" if many == 1 else "s"))
        for k, row in enumerate(rows):
            for o in row:
                o.set_alpha(ramp(t, (27.4, 29.4, 31.0)[k], 0.6))
        rule_line.set_data([bx + bw * 0.62, bx + bw], [23.4] * 2)
        rule_line.set_alpha(ramp(t, 31.0, 0.6))
        c.caption(t, acts)

    c.run(draw, frames)


def _numbers(o):
    """every number in a JSON file's tree"""
    if isinstance(o, dict):
        for v in o.values():
            yield from _numbers(v)
    elif isinstance(o, list):
        for v in o:
            yield from _numbers(v)
    elif isinstance(o, (int, float)):
        yield float(o)


CLIPS = [race, qpv, impostors, forms, iq, modulate, air, beam, demodulate, flip, pll, lock, windows, eye, bent, clockless, settle, table, through, turnaround, decibel, noise, photons, budget, echo, inside, tones, window, shout, fringe, twoway, cancels, average, rulers, phase,
         steer, stamper, selfcal, comb, dither, sampler, ownring, turns, sheets, planted, fillwire, overshoot, howl, wireline, wireecho, line, relief, cancel, launchwave, levels, firstamp]


if __name__ == "__main__":
    a = sys.argv[1:]
    frames = None
    if "--frames" in a:
        k = a.index("--frames")
        frames = "times" if a[k + 1] == "times" else [float(x) for x in a[k + 1].split(",")]
        del a[k:k + 2]
    for f in CLIPS:
        if not a or f.__name__ in a:
            f(frames)
