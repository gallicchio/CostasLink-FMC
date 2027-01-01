#!/usr/bin/env python3
"""Make the folder that an outside reviewer works in: the project's committed text, the makers' data sheets, the last
logs, and the finished board as data, with people's, hosts' and other projects' names taken out.

    python3 design-reviews/make_package.py <new folder outside every repository>

After ECP5-white-rabbit's script of the same name. Line numbers stay, so a finding's file and line are the repository's;
in names and paths the project's own name becomes LinkCard. Left out: the KiCad files (evidence/ has the same as data), pictures, the
tutorials, the chat log, the hand-off, the git history (it holds e-mail addresses), and datasheets/from_uiuc (other people's papers).
It refuses to finish if a forbidden name is left anywhere.
"""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = "mfg/release_revC"
BOARD = os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb")
LEAVE_OUT = re.compile(r"(CLAUDE_CODE_CHAT|CLAUDE|AGENTS|HANDOFF)\.md$|\.gitignore$|LICENSE|^design-reviews/|^docs/(tutorials|agents|images)/|^docs/(readme_figures|figstyle)\.py$|^docs/(EXPERIMENT_SETUP|TO_FETCH)\.md$"
                       r"|^mfg/revB|^docs/DESIGN_REVIEW_PROMPT|^hardware/(?!checks/|.*\.kicad_dru$)|^hardware/checks/netlist\.net$|\.(png|svg|gif|mp4|jpg|step|wrl|npz|pdf|zip|html|bin)$")
REVIEWS = ("README.md", "EVALUATION.md", "2026-12-16_GPT-6.3-Astra/REPORT.md", "2026-12-26_Claude-Opus-5.6/REPORT.md")
SHEETS = ("adi", "aos", "ibis", "mdd", "revC", "rf", "st", "ti", "txt", "xilinx", "zcu102")
LOGS = {"trial/final_checks.log": "final_checks.log", "bsim/v.log": "simulated_board_tests.log", "sweep3_2026-12-29/sweep.log": "planted_faults_sweep.log",
        "timing_sim/night_2026-12-30/night.log": "timing_night.log", "fastpath/settle_j5.log": "settle_j5.log", "chip/build.log": "chip_build.log"}
# Longest first where one name contains another.
NAMES = [
    (r"(/home/[a-z]+|~)/(mnt/local4TB/2TBext4/frank/stuff/mudd/)?pcbs/CostasLink-FMC", "PROJECT"),
    (r"/home/[a-z]+/mnt/local4TB/2TBext4/frank/stuff/mudd", "~"), (r"/home/[a-z]+", "~"),
    (r"https://claude\.ai/code/session_\w+", "(link)"), (r"https?://github\.com/gallicchio/\S*", "(link)"),
    (r"(?i)DroneChirp-ECP5", "sibling-ECP5-SERDES-board"), (r"(?i)DroneChirp-TXR", "sibling-SFP-pod"), (r"(?i)DroneChirp", "sibling-radio"),
    (r"(?i)ECP5-white-rabbit", "sibling-timing-node"), (r"(?i)ECP5-2ADC-2DAC", "sibling-ECP5-ADC-board"), (r"(?i)GPSDO-PYNQ-Z2", "sibling-clock-board"),
    (r"(?i)wireless-white-rabbit", "radio-module-project"), (r"RabbitEars", "sibling-radio-module"), (r"Brain-1_Jason", "lab-FPGA"), (r"(?i)Brain-1s?", "lab-FPGA"), (r"Quantum-FPGA", "lab"),
    (r"(?i)BenchPower", "sibling-power-board"), (r"(?i)BenchRF", "sibling-RF-switch"), (r"(?i)EGGdy ?Currents?", "sibling-coil-board"), (r"(?i)Happy ?B-?Field ?Day", "sibling-field-board"),
    (r"(?i)Hertz ?To ?Heart(-GPiBridge)?", "sibling-lamp-board"), (r"(?i)GPiBridge", "sibling-bridge"), (r"(?i)OWLternating ?(Current)?", "sibling-lamp "),
    (r"(?i)DroneSAR(-[A-D])?", "sibling-radar"), (r"(?i)DroneSDR", "sibling-software"), (r"(?i)\bracon(DigitalPCB|PCB)?\b", "sibling-radar-digital"), (r"(?i)panthalassa", "sibling-sensor-board"),
    (r"PhMOD|IQ-MOD", "sibling-modulator"), (r"Lorenz", "sibling-teaching-board"), (r"OpticsPCBs", "lessons"), (r"mudd/", "work/"), (r"big-plans", "notes"), (r"(?i)zcu102clinic", "zcu102-1"), (r"(?i)zcu102b\b", "zcu102-2"),
    (r"CostasLink", "LinkCard"), (r"COSTASLINK", "LINKCARD"), (r"costaslink", "linkcard"),
    (r"Jason's", "the owner's"), (r"Jason Gallicchio", "the owner"), (r"(?i)gallicchio", "owner"), (r"Jason", "the owner"), (r"JASON", "OWNER"), (r"\bon bell\b", "on the build machine"), (r"`bell`|\bbell\b(?! )", "the build machine"),
    (r"(root@)?[\w-]+\.(local|lan)\b(?!\()", "HOST"), (r"192\.168\.[\d.]+", "ADDRESS"), (r"[\w.+-]+@[\w-]+\.(edu|com|de|org|net)\b", "ADDRESS"),
]
FORBIDDEN = re.compile(r"jason|gallicchio|hmc\.edu|harvey.?mudd|\bmudd\b|dronechirp|rabbitears|costaslink|brain-1|benchpower|benchrf|eggdy|hertz ?to ?heart|happyb|owlternat|dronesar|dronesdr|\bracon|panthalassa|phmod|iq-mod"
                       r"|lamarra|opticspcbs|big-plans|claremont|clinic\b|daughter|birthday|frank/|192\.168\.|session_0|[\w.+-]+@[\w-]+\.(edu|com|de|org|net)\b", re.I)


def clean(text):
    for a, b in NAMES:
        text = re.sub(a, b, text)
    return text


def put(data, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w") as g:
        g.write(clean(data))


def read(path):
    with open(path, errors="replace") as f:
        return f.read()


# ---- run by KiCad's Python: the board as data, in the generator's frame ----
DUMP = r'''
import json, sys
import pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); ox, oy = float(sys.argv[3]), float(sys.argv[4])
P = lambda v: [round(v.x / 1e6 - ox, 3), round(v.y / 1e6 - oy, 3)]
mm = lambda v: round(v / 1e6, 3)
line = lambda c: [P(c.CPoint(i)) for i in range(c.PointCount())]
def polys(ps): return [[line(ps.COutline(i)), [line(ps.CHole(i, h)) for h in range(ps.HoleCount(i))]] for i in range(ps.OutlineCount())]
cu = [b.GetLayerID(n) for n in ["F.Cu"] + ["In%d.Cu" % i for i in range(1, 7)] + ["B.Cu"]]
o = {k: [] for k in ("copper", "parts", "marks")}
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        o["copper"].append(["via", t.GetNetname()] + P(t.GetPosition()) + [mm(t.GetWidth(pcbnew.F_Cu)), mm(t.GetDrill()), t.GetLayerSet().Contains(pcbnew.F_Mask), t.GetLayerSet().Contains(pcbnew.B_Mask)])
    elif t.Type() == pcbnew.PCB_ARC_T:
        o["copper"].append(["arc", t.GetNetname(), t.GetLayerName()] + P(t.GetStart()) + P(t.GetMid()) + P(t.GetEnd()) + [mm(t.GetWidth())])
    else:
        o["copper"].append(["track", t.GetNetname(), t.GetLayerName()] + P(t.GetStart()) + P(t.GetEnd()) + [mm(t.GetWidth())])
for z in list(b.Zones()) + [z for f in b.GetFootprints() for z in f.Zones()]:
    if z.GetIsRuleArea(): continue
    for l in z.GetLayerSet().Seq():
        if l in cu:
            for out, holes in polys(z.GetFilledPolysList(l)): o["copper"].append(["fill", z.GetNetname(), b.GetLayerName(l), out, holes])
def draw(g, ref):
    l = b.GetLayerName(g.GetLayer())
    if hasattr(g, "GetShownText"):
        if l in ("F.Silkscreen", "B.Silkscreen", "F.Cu", "B.Cu", "F.Mask", "B.Mask") and g.IsVisible():
            o["marks"].append(["text", ref, l] + P(g.GetPosition()) + [g.GetTextAngleDegrees(), mm(g.GetTextHeight()), g.GetShownText(True)])
        return
    if l in ("F.Silkscreen", "B.Silkscreen", "F.Mask", "B.Mask", "F.Paste", "B.Paste", "Edge.Cuts", "F.Courtyard", "B.Courtyard", "F.Cu", "B.Cu"):
        s = pcbnew.SHAPE_POLY_SET(); g.TransformShapeToPolygon(s, g.GetLayer(), 0, 20000, pcbnew.ERROR_INSIDE)
        for out, holes in polys(s): o["marks"].append(["shape", ref, l, out, holes])
for g in b.GetDrawings(): draw(g, "")
for f in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
    r = f.GetReference(); flds = {x.GetName(): x.GetText() for x in f.GetFields()}
    o["parts"].append([r, f.GetValue(), {k: v for k, v in flds.items() if k not in ("Reference", "Value", "Datasheet", "Description") and v}] + P(f.GetPosition()) + [f.GetOrientationDegrees(), "back" if f.IsFlipped() else "front", bool(f.IsDNP()), str(f.GetFPID().GetLibItemName())])
    for p in f.Pads():
        ls = [b.GetLayerName(l) for l in p.GetLayerSet().Seq()]
        keep = [l for l in ls if l.endswith((".Mask", ".Paste"))] + (["*.Cu"] if p.GetDrillSize().x else [l for l in ls if l.endswith(".Cu")])
        q = p.GetEffectivePolygon(pcbnew.B_Cu if p.IsOnLayer(pcbnew.B_Cu) and not p.IsOnLayer(pcbnew.F_Cu) else pcbnew.F_Cu, pcbnew.ERROR_INSIDE)
        o["copper"].append(["pad", p.GetNetname(), r + "." + p.GetNumber(), p.GetPinFunction(), keep] + P(p.GetPosition()) + [[mm(p.GetDrillSize().x), mm(p.GetDrillSize().y)], line(q.COutline(0)) if q.OutlineCount() else []])
    for g in list(f.GraphicalItems()) + [x for x in f.GetFields()]: draw(g, r)
json.dump(o, open(sys.argv[2], "w"))
'''


def board(ev):
    """evidence/: copper.jsonl, marks.jsonl, netlist.txt and a picture of each copper layer, all from the board file."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import board_frame
    import kienv
    ox, oy = board_frame.shift(BOARD)
    tmp = os.path.join(ROOT, "build", "package"); os.makedirs(tmp, exist_ok=True)
    with open(os.path.join(tmp, "dump.py"), "w") as g:
        g.write(DUMP)
    out = os.path.join(tmp, "board.json")
    subprocess.run(kienv.python() + [os.path.join(tmp, "dump.py"), BOARD, out, str(ox), str(oy)], check=True, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    o = json.load(open(out))
    put("\n".join(json.dumps(x) for x in o["copper"]) + "\n", os.path.join(ev, "copper.jsonl"))
    put("\n".join(json.dumps(x) for x in o["marks"]) + "\n", os.path.join(ev, "marks.jsonl"))
    L = ["PARTS: reference | value | x | y | turned by (degrees) | side | footprint | fields | NOT FITTED"]
    for r, v, f, x, y, a, side, dnp, fp in o["parts"]:
        L.append("%-7s | %-26s | %7.2f | %6.2f | %5.1f | %-5s | %s | %s%s" % (r, v, x, y, a, side, fp, " ".join("%s=%s" % q for q in sorted(f.items())), " | NOT FITTED" if dnp else ""))
    nets = {}
    for t in o["copper"]:
        if t[0] == "pad":
            nets.setdefault(t[1] or "(no net)", {})[t[2]] = t[3]
    L += ["", "NETS: name: part.pin(pin's name)"] + ["%s: %s" % (n, " ".join("%s(%s)" % q for q in sorted(p.items()))) for n, p in sorted(nets.items())]
    put("\n".join(L) + "\n", os.path.join(ev, "netlist.txt"))
    pictures(o, ev)
    return (ox, oy), len(o["copper"]), len(o["parts"])


def pictures(o, ev):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection, PathCollection
    from matplotlib.path import Path
    pts = [q for m in o["marks"] if m[0] == "shape" and m[2] == "Edge.Cuts" for q in m[3]]
    X, Y = max(q[0] for q in pts), max(q[1] for q in pts)
    for n in ["F.Cu"] + ["In%d.Cu" % i for i in range(1, 7)] + ["B.Cu"]:
        fig = plt.figure(figsize=((X + 4) / 12, (Y + 4) / 12), dpi=220); ax = fig.add_axes([0, 0, 1, 1])
        for kind, gnd in (("fill", True), ("fill", False), ("pad", None)):
            ps, cs = [], []
            for t in o["copper"]:
                if t[0] != kind or (kind == "fill" and (t[2] != n or (t[1] == "GND") != gnd)) or (kind == "pad" and n not in t[4] and "*.Cu" not in t[4]):
                    continue
                rings = [t[3]] + t[4] if kind == "fill" else [t[8]]
                v, c = [], []
                for r in rings:
                    if len(r) > 2:
                        v += r + [r[0]]; c += [1] + [2] * (len(r) - 1) + [79]
                if v:
                    ps.append(Path(v, c)); cs.append("#c9ccd1" if t[1] == "GND" else "#f0a860" if kind == "fill" else "#b03030")
            ax.add_collection(PathCollection(ps, facecolors=cs, edgecolors="none"))
        seg = [t for t in o["copper"] if t[0] == "track" and t[2] == n]
        ax.add_collection(LineCollection([[t[3:5], t[5:7]] for t in seg], linewidths=[max(t[7] / 12 * 72, .2) for t in seg], colors=["#8a9099" if t[1] == "GND" else "#1f5fa8" for t in seg], capstyle="round"))
        if n in ("F.Cu", "B.Cu"):
            for p in o["parts"]:
                if p[6] == ("front" if n == "F.Cu" else "back"):
                    ax.text(p[3], p[4], p[0], fontsize=2.2, ha="center", va="center")
        ax.set_xlim(-2, X + 2); ax.set_ylim(Y + 2, -2); ax.axis("off")
        fig.savefig(os.path.join(ev, "copper_%s.png" % n.replace(".Cu", ""))); plt.close(fig)


def main():
    out = os.path.abspath(sys.argv[1])
    os.makedirs(out)
    ev = os.path.join(out, "evidence"); os.makedirs(ev)
    files = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).split("\n")
    own = [f for f in files if f and not LEAVE_OUT.search(f) and os.path.getsize(os.path.join(ROOT, f)) < 480e3]
    for f in own:
        put(read(os.path.join(ROOT, f)), os.path.join(out, clean(f)))
    put(read(os.path.join(ROOT, "design-reviews", "DESIGN_REVIEW_PROMPT_2.md")), os.path.join(out, "DESIGN_REVIEW_PROMPT.md"))
    for f in REVIEWS:
        put(read(os.path.join(ROOT, "design-reviews", f)), os.path.join(out, "design-reviews", f))
    for a, b in LOGS.items():
        p = os.path.join(ROOT, "build", a)
        if os.path.exists(p):
            put(read(p), os.path.join(ev, b))
        else:
            print("no log build/%s" % a)
    (ox, oy), n, parts = board(ev)
    # the order's files, and the plotted layers that copper.jsonl does not show; each hash is the original's
    L = ["Every file of the release (%s), with the original's size and hash. Names were replaced in the copies here, so their hashes differ." % REL,
         "The Gerbers' frame: the origin at the board's lower left corner, y upwards: x = board x, y = 68.5 mm - board y.",          # round 3's G1: it had KiCad's page here
         "KiCad's own page has the board at x + %.3f, y + %.3f mm." % (ox, oy), ""]
    for f in sorted(os.listdir(os.path.join(ROOT, REL))):
        p = os.path.join(ROOT, REL, f)
        if os.path.isdir(p):
            continue
        raw = open(p, "rb").read()
        L.append("%-44s %9d bytes  sha256 %s" % (clean(f), len(raw), hashlib.sha256(raw).hexdigest()[:16]))
        if f.endswith(".zip"):
            z = zipfile.ZipFile(io.BytesIO(raw))
            for i in z.infolist():
                take = not re.search(r"_Cu\.|\.(gtl|gbl|g\d+)$", i.filename, re.I)
                L.append("    %-52s %9d bytes%s" % (clean(i.filename), i.file_size, "   in evidence/gerbers" if take else "   (copper: see copper.jsonl; not in this copy)"))
                if take and not i.is_dir():
                    put(z.read(i).decode("utf-8", "replace"), os.path.join(ev, "gerbers", clean(os.path.basename(i.filename))))
    put("\n".join(L) + "\n", os.path.join(ev, "RELEASE_FILES.txt"))
    for d in SHEETS:
        shutil.copytree(os.path.join(ROOT, "datasheets", d), os.path.join(out, "datasheets", d))
    bad = []
    for base, dirs, names in os.walk(out):
        for f in names + dirs:
            p = os.path.join(base, f); rel = os.path.relpath(p, out)
            if FORBIDDEN.search(rel):
                bad.append(rel + ": the file's name")
            if os.path.islink(p):
                bad.append(rel + ": a link")
            elif os.path.isfile(p) and not rel.startswith("datasheets") and not f.endswith(".png"):
                for i, line in enumerate(open(p, errors="replace"), 1):
                    m = FORBIDDEN.search(line)
                    if m:
                        bad.append("%s:%d: %s" % (rel, i, line[max(0, m.start() - 50):m.end() + 50].strip()))
    if bad:
        sys.exit("names left in the package (%d):\n" % len(bad) + "\n".join(bad[:60]))
    print("%d project files, %d pieces of copper, %d parts, in %s" % (len(own), n, parts, out))


main()
