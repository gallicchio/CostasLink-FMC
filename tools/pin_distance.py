#!/usr/bin/env python3
"""How far each bypass capacitor, each part of a chip's own small net and each switcher's inductor stands from the
pin it serves, on a placed or routed board (the review of 2026-11-26, DESIGN_NOTES.md section 17: the boards routed
until then had the ADC's bypass capacitors 15 to 20 mm from it, the synthesizers' 11 to 17 mm from theirs and a
switcher's inductor on 13 mm of switch node, and no gate measured it).

    python3 tools/pin_distance.py [board.kicad_pcb] [--all]

Measured pad to pad, in the board's plane (a part on the back under its pin is near it):
  bypass   a capacitor from a supply to ground: its supply pad to the nearest chip pin on that supply.
           Up to 1 uF: 5 mm (3 mm is what the fan-out's two rows of vias leave a capacitor on the back; the median
           is under 2). Larger (a regulator's or a rail's reservoir): 8 mm.
  local    a part on a net of at most three pads that has a chip pin on it (a feedback divider, a loop filter's
           part, a reference's or a threshold's capacitor): whichever of its pads is nearer a chip pin on its net,
           6 mm. The 50 ohm nets are left out (their parts are placed in the chains and judged by the cascade), and
           the telemetry's slow RC filters.
  switch   an inductor or capacitor on a switcher's switch or bootstrap node: 4 mm.
  hot loop a switcher's high-frequency input capacitor (1 uF or less, its supply pad nearest that switcher's supply
           pin): the worse of its supply pad to that pin and its ground pad to the switcher's ground pin, 1.5 mm.
           Every switcher must have one.
  home     every other part the placer placed by a home pin (placement.json beside the board, when there is one):
           its nearest pad to that pin's pad (to the home part's nearest pad when it has no pin), 12 mm. (build/d2r2,
           2026-12-15: three 24.9 ohm resistors of D+2's inputs, on 50 ohm nets that "local" leaves out, were
           spilled by the legalizer 15, 26 and 124 mm from their pins, and no gate measured them.)
Parts that are far on purpose are listed in FAR with the reason; a part that only holds a static level (a pull-up, a
bias resistor) is listed in STATIC, by reference, with its reason, and has 10 mm (by reference and not by value: a
feedback divider's or a current-setting resistor is also "some kilohms to ground"). Exit status 1 if any part is over
its limit;
--all prints every part's distance. Writes <board's directory>/pin_distance.json.
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))

if "--inside" not in sys.argv:
    import subprocess
    import kienv
    r = subprocess.run(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT, text=True,
                       capture_output=True)
    sys.stdout.write("\n".join(ln for ln in r.stdout.splitlines() if ln.strip() and "Font '" not in ln) + "\n")
    if r.returncode not in (0, 1):
        sys.stderr.write(r.stderr[-2000:])
    sys.exit(r.returncode)

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402
import netclass as NCL                                                  # noqa: E402

LIMIT = {"bypass": 5.0, "bulk": 8.0, "local": 6.0, "switch": 4.0, "node": 5.0, "hot loop": 1.5, "home": 12.0}
# far on purpose: ref (or a pattern) -> why
FAR = {
    r"^R101$": "the unused leg of the ADC's clock pair held low through 1 k: a level, on the carrier's side",
    r"^L13[05]1$": "the mast feed's choke stands on the antenna line, its switch at the DC jack's end",
    r"^R13[05]0$": "the mast feed's bleed, at the choke",
    r"^C13[05]\d$": "the mast feed's capacitors, at the choke on the antenna line",
    r"^R7[02][0-7]$": "the transmit drive's 68.1 ohm, at the modulator's end of the FPGA's line (DESIGN_NOTES.md 6.7)",
    r"^R10[0-6]3$|^R653$": "a threshold's 100 ohm, at its comparator with the 100 nF it feeds (gen/floorplan.py _cmp2); "
                         "the line to it from the op-amp, which serves two inputs, carries a level",
    r"^D121[1-4]$|^R121\d$": "the LEDs and their resistors, at the board's edge",
    r"^R1402$": "the fan's tachometer pull-up, for a probe (nothing on the module reads it): beside the fan eFuse's "
                "enable pull-up, the header's pins and the DC jack's leaving no room within 6 mm (Prompt 63)",
    r"^C351$": "rev C's 47 uF against ringing at the DC jack: the first free place for its 9.5 x 7 mm is on the tongue; its own "
               "0.3 ohm does the damping (docs/REVC_PLAN.md section 7)",
    r"^R1632$": "the 330 ohm that lets the CLK and PPS jacks into IN4 stands at IN4, so that the input's line has no branch",
    r"^TH123[345]$": "a thermistor stands at the part it measures (NEAR, below), and its slow line runs to the ADC",
    r"^R795$": "the pull-up of the line that holds four output drivers off: at one of them, where their own 5 V is, not at the inverter that pulls it down",
    r"^R404$": "rev C: LOOP_HOLD's pull-down, 4.7 kohm at the loop's switch: a level",
    r"^R660$": "a select line's 100 kohm to ground: a level",
    r"^R611$": "the 33 ohm of the receive reference: rev C's multiplexer U1607 found its first free place 10 mm from it, 0.06 ns of line "
               "against an edge of about 1 ns",
    r"^R41[0-9]$": "100 ohm in a chip select's line, which is quiet but for its two edges",
}


# parts whose place is the point of them: ref -> (the part they must stand at, mm from centre to centre). On 2026-12-29 the three thermistors "at the power
# amplifier, the demodulator, the oscillators" were found side by side at the ADC, 20 to 40 mm away: LIMIT had put them there, and this file had passed them.
# And the 51 ohm that ends the transmit detector's line stood 13 mm from it
NEAR = {"TH1233": ("U770", 4.0), "TH1234": ("U850", 4.0), "TH1235": ("Y610", 4.0)}
# a static level only: ref (or a pattern) -> why. Limit STATIC_MM.
STATIC_MM = 10.0
STATIC = {
    r"^R5[02]2$": "a synthesizer's RF-enable pull-up, 10 kohm to its supply: a level set once",
}


# A net with no chip, jack or transformer pin on it, where it is not a supply and not a 50 ohm net: its pads' greatest
# distance apart is limited to LIMIT["node"], unless it is a line by design, listed here with what it is. (2026-11-27:
# the VCXO's divided clock was such a net, three passive pads, and nothing measured any of its parts; one of them
# stood 55 mm from the other two. A part on such a net serves no pin this tool can measure it against.)
# 5 mm. (I first set 8, which let the transmit loop filter's 6.8 nF pass at 7 mm from its 820 ohm; an hour later its
# node was the one net of build/trialY2 no rip-up could join. It is in its synthesizer's cell now.) One net is over
# and is named in LINES with what is to be done about it, not covered by the limit.
LINES = {
    r"^ECK_VB$": "a level: C1528 stands at the two 50 ohm ends of the flip-flops' clock, 2.6 mm, and only the divider that sets it is farther",
    r"^INJ_LINE$": "the calibration tone's 50 ohm line from its switch to the 1 kohm at the receiver's input",
    r"^TONE_PAD$": "the 51 ohm node between the tone's pad and its switch: 5 to 6 mm of a 50 ohm line",
    r"^CLK[01]_LINE$": "a reference clock's line from its driver's 68.1 ohm to the clock buffer's 10 nF",
    r"^REF_[RT]X$": "a reference's line from its 33 ohm at the oscillator to the synthesizer's capacitor",
    r"^LED\d_A$": "an LED and its resistor, the resistor at the pin that drives it",
    r"^VMID$": "the baseband's mid-rail, from its buffer's resistor to both amplifiers",
    r"^TX[IQ]_J[PN]$": "the transmit drive's joined node: from the four resistor arrays west of the mounting hole to the "
                       "174 ohm at the modulator, laid by hand (gen/fastpath.py; 20 to 33 mm, sim/tx_line.py)",
    r"^DEM_[IQ](HI|LO)$": "a demodulator pair's leg, from its 22 ohm at the chip to the amplifier's 200 ohm (gen/fastpath.py)",
    r"^LF_RX$": "NOT by design: the receive loop filter's 6.8 nF, 6.0 mm from its 820 ohm. A series branch to ground, "
                "and the filter's least sensitive node (sim/loop_filter_pickup.py; DESIGN_NOTES.md 17.12): left. The "
                "node to shorten in the next layout is TUNE_RX, with a cell at the receive synthesizer as the transmit one's",
}


def farads(v):
    m = re.match(r"^(\d+)([pnu])(\d*)$", v or "")
    return float(m.group(1) + "." + (m.group(3) or "0")) * {"p": 1e-12, "n": 1e-9, "u": 1e-6}[m.group(2)] if m else 0.0


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    pcb = os.path.abspath(args[0]) if args else BI.PCB
    d = json.load(open(os.path.join(ROOT, "build", "board_input.json")))
    P, sup = d["parts"], set(d["supplies"])
    board = pcbnew.LoadBoard(pcb)
    chip = {}                                   # net -> [(x, y, ref, pin)]
    two = {}
    npads = {}
    for fp in board.GetFootprints():
        r = fp.GetReference()
        if r not in P:
            continue
        ischip = P[r]["npins"] > 2 or P[r]["prefix"] in ("J", "T")
        for p in fp.Pads():
            n = p.GetNetname()
            if not p.GetNumber() or not n:
                continue
            q = p.GetPosition()
            xy = (pcbnew.ToMM(q.x), pcbnew.ToMM(q.y))
            npads[n] = npads.get(n, 0) + 1
            if ischip:
                chip.setdefault(n, []).append((xy, r, p.GetNumber()))
            elif not P[r]["dnp"]:
                two.setdefault(r, []).append((n, xy))

    def nearest(net, xy):
        best = None
        for (cx, cy), r, pin in chip.get(net, ()):
            dd = math.hypot(cx - xy[0], cy - xy[1])
            if best is None or dd < best[0]:
                best = (dd, "%s.%s" % (r, pin))
        return best

    # the switchers (a chip with a pin on a switch node) and the supply each takes in: its supply pins other than
    # ground (the TPS62933F's VIN)
    bucks = {}
    for n, pins in chip.items():
        if re.match(r"^SW_", n):
            for _, r, _ in pins:
                bucks[r] = {m for m, pp in chip.items() if m in sup and m != "GND" and any(q[1] == r for q in pp)}

    def pin_of(ref, net, xy):
        """(distance, "ref.pin") from xy to `ref`'s nearest pin on `net`."""
        got = [(math.hypot(cx - xy[0], cy - xy[1]), "%s.%s" % (r, pin)) for (cx, cy), r, pin in chip.get(net, ())
               if r == ref]
        return min(got) if got else None

    rows = []
    looped = set()
    for r, pads in two.items():
        if len(pads) != 2:
            continue
        nets = [n for n, _ in pads]
        pre, val = P[r]["prefix"], P[r]["value"]
        kind = best = None
        hot = None
        if pre == "C" and farads(val) <= 1.0e-6 and "GND" in nets:
            n, xy = next(((n, xy) for n, xy in pads if n != "GND"), pads[0])
            near_pin = nearest(n, xy)
            u = near_pin[1].split(".")[0] if near_pin else None
            if u in bucks and n in bucks[u]:
                hot = (u, n, xy, next(xy for m, xy in pads if m == "GND"))
        if hot:
            # a switcher's high-frequency input capacitor (TI, TPS62933 data sheet 12.1: "as close as possible to VIN
            # and GND pins"): the worse of its supply pad to the switcher's supply pin and its ground pad to the
            # switcher's ground pin (Prompt 69: the 100 nF stood 2.7 and 3.7 mm off, and the 5 mm bypass limit passed it)
            u, n, sxy, gxy = hot
            a, g = pin_of(u, n, sxy), pin_of(u, "GND", gxy)
            kind, net = "hot loop", n
            best = max(a, g) if a and g else (a or g)
            looped.add(u)
        elif any(re.match(r"^(SW|BST)_", n) for n in nets) and pre in ("L", "C"):
            n, xy = next((n, xy) for n, xy in pads if re.match(r"^(SW|BST)_", n))
            kind, best, net = "switch", nearest(n, xy), n
        elif pre == "C" and all(n in sup for n in nets):
            n, xy = next(((n, xy) for n, xy in pads if n != "GND"), pads[0])
            kind, best, net = ("bypass" if farads(val) <= 1.0e-6 else "bulk"), nearest(n, xy), n
        else:
            # a part on a chip's own small net; it serves whichever of its ends is nearer a chip pin (a series
            # resistor at the far end of a line is at the pin its other pad serves)
            if any(n != "GND" and n not in sup and npads.get(n, 9) <= 3 and n in chip for n, _ in pads):
                got = [(nearest(n, xy), n) for n, xy in pads if n != "GND" and n not in sup and n in chip]
                b, net = min(got, key=lambda t: t[0][0])
                kind, best = "local", b
        if kind is None or best is None:
            continue
        if kind == "local" and (any(n in NCL.RF_NETS for n in nets) or any(n.startswith("TEL") for n in nets)):
            continue
        why = next((w for pat, w in FAR.items() if re.match(pat, r)), None)
        static = next((w for pat, w in STATIC.items() if re.match(pat, r)), None) if kind == "local" else None
        rows.append(dict(ref=r, value=val, kind=kind, mm=round(best[0], 2), pin=best[1], net=net,
                         limit=STATIC_MM if static else LIMIT[kind], far_on_purpose=why, static_level=static))
    # the nets with no chip pin
    allpads = {}
    for r, pads in two.items():
        for n, xy in pads:
            allpads.setdefault(n, []).append((xy, r))
    spans = []
    for n, pp in sorted(allpads.items()):
        if n in chip or n in sup or n == "GND" or n in NCL.RF_NETS or len(pp) < 2:
            continue
        span = max(math.hypot(a[0][0] - b[0][0], a[0][1] - b[0][1]) for a in pp for b in pp)
        why = next((w for pat, w in LINES.items() if re.match(pat, n)), None)
        spans.append(dict(net=n, mm=round(span, 2), parts=sorted({r for _, r in pp}), line_by_design=why))
        if span > LIMIT["node"] and not why:
            rows.append(dict(ref="/".join(sorted({r for _, r in pp})[:4]), value="", kind="node", mm=round(span, 2),
                             pin="(no chip pin)", net=n, limit=LIMIT["node"], far_on_purpose=None, static_level=None))
    for r, (u, lim) in NEAR.items():                    # a part whose place is the point of it
        a, z = (board.FindFootprintByReference(x).GetPosition() for x in (r, u))
        rows.append(dict(ref=r, value=P[r]["value"], kind="at its part", mm=round(pcbnew.ToMM((a - z).EuclideanNorm()), 2), pin=u, net="", limit=lim, far_on_purpose=None,
                         static_level=None))
    # every other part the placer placed by its home pin (placement.json, written beside each trial board)
    # (beside a trial's board; for the shipped board, the copy tools/final_checks.py makes in build/ of the placement
    # of the trial it ships: only the homes are read from it, the places are the board's)
    place = os.path.join(os.path.dirname(pcb), "placement.json")
    if not os.path.exists(place):
        place = os.path.join(ROOT, "build", "placement.json")
    homed = 0
    if os.path.exists(place):
        fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
        judged = {t["ref"] for t in rows}
        for r, v in sorted(json.load(open(place)).items()):
            h = v.get("home")
            if not h or r in judged or r not in fps or h[0] not in fps or P.get(r, {}).get("dnp"):
                continue
            hp = [q for q in fps[h[0]].Pads() if h[1] is None or q.GetNumber() == str(h[1])]
            mine = [q for q in fps[r].Pads() if q.GetNumber()]
            if not hp or not mine:
                continue
            dd, a, b = min((pcbnew.ToMM((x.GetPosition() - y.GetPosition()).EuclideanNorm()), x, y)
                           for x in mine for y in hp)
            homed += 1
            why = next((w for pat, w in FAR.items() if re.match(pat, r)), None)
            rows.append(dict(ref=r, value=P.get(r, {}).get("value", ""), kind="home", mm=round(dd, 2),
                             pin="%s.%s" % (h[0], b.GetNumber()), net=a.GetNetname(), limit=LIMIT["home"],
                             far_on_purpose=why, static_level=None))
    else:
        print("home: no placement.json beside the board or in build/: the placer's homes not judged")
    rows.sort(key=lambda t: -t["mm"])
    bad = [t for t in rows if t["mm"] > t["limit"] and not t["far_on_purpose"]]
    for k in ("hot loop", "switch", "bypass", "bulk", "local", "node", "home"):
        kk = [t for t in rows if t["kind"] == k]
        if kk:
            mm = sorted(t["mm"] for t in kk)
            print("%-7s %3d parts: median %.1f mm, worst %.1f mm; %d over the %g mm limit" % (
                k, len(kk), mm[len(mm) // 2], mm[-1], sum(1 for t in kk if t in bad), LIMIT[k]))
    for t in (rows if "--all" in sys.argv else bad):
        print("   %-7s %-6s %-6s %5.1f mm from %-10s on %s%s" % (t["kind"], t["ref"], t["value"], t["mm"], t["pin"],
              t["net"], ("   (on purpose: %s)" % t["far_on_purpose"]) if t["far_on_purpose"] else
              ("   (static, %.0f mm: %s)" % (STATIC_MM, t["static_level"])) if t["static_level"] else ""))
    json.dump(dict(board=os.path.relpath(pcb, ROOT), limits=LIMIT, over=bad, parts=rows),
              open(os.path.join(os.path.dirname(pcb), "pin_distance.json"), "w"), indent=0)
    held = [t for t in rows if t["static_level"] and t["mm"] > LIMIT[t["kind"]]]
    for t in held:
        print("   static  %-6s %-6s %5.1f mm from %-10s on %s: over %.0f mm, within the %.0f mm of a static level" % (
            t["ref"], t["value"], t["mm"], t["pin"], t["net"], LIMIT[t["kind"]], STATIC_MM))
    print("nets with no chip pin: %d; %d of them lines by design (%s); the rest at most %.1f mm from pad to pad (limit %.0f)" % (
        len(spans), sum(1 for t in spans if t["line_by_design"]),
        ", ".join("%s %.0f mm" % (t["net"], t["mm"]) for t in spans if t["line_by_design"] and t["mm"] > LIMIT["node"]),
        max([t["mm"] for t in spans if not t["line_by_design"]] or [0.0]), LIMIT["node"]))
    # a check that measured nothing fails: every switcher has its high-frequency input capacitor
    unlooped = sorted(set(bucks) - looped)
    for u in unlooped:
        print("   FAIL hot loop: %s has no capacitor of 1 uF or less from its supply pin to ground nearer it than any "
              "other chip" % u)
    print("pin_distance: %d of %d parts over their limit" % (len(bad), len(rows)))
    return 1 if bad or unlooped else 0


if __name__ == "__main__":
    sys.exit(main())
