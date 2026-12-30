#!/usr/bin/env python3
"""The files JLCPCB takes: gerbers and drill files (one zip), the BOM and the placement list (CPL).

    python3 mfg/make_release.py

Writes mfg/release_revC/CostasLink-FMC_revC_{gerbers.zip, bom.csv, cpl.csv}, FABRICATION_NOTES.txt (what to select on JLCPCB's
order page, line by line in its own order: mfg/order_form.py), IMPEDANCE_TABLE.txt (also in the zip),
PLACEMENT_CHECKS.txt, JACKS_BY_HAND.txt and a copy of docs/ORDER_NOTES.md (why each option is set so).

**It fails** (exit 1, the files written for a look) when JLCPCB is short of a part for two boards, asked within the hour:
a part with a stand-in (mfg/stand_ins.json) is then ordered as the stand-in, and only a part without one is a failure.
Also when FABRICATION_NOTES.txt does not follow the form or a remark is over 200 characters (tools/check_order_notes.py),
and when the Gerber job file's stack-up, finish or revision is not the order's (tools/board_facts.py).
Each part's LCSC code: a chip's from its definition (gen/parts/*.json), a passive's from gen/passives.json (chosen by
JLCPCB's stock and the voltage it sees, build/passives_needed.json). The CPL's rotations go through mfg/jlc_rotation.py
(vendored from DroneChirp-ECP5: corrections read off JLCPCB's own placement preview on earlier boards); every part
nobody has read in a preview is listed in PLACEMENT_CHECKS.txt, to be looked at in JLCPCB's preview before paying.

Against JLCPCB's own records (mfg/release_checks.py, rev A's checks ported 2026-12-08): every part's land pattern
against our footprint (mfg/footprint_check.py, FOOTPRINT_CHECK.txt); the rotation their drawing predicts where no
preview has read the part; their origin where it is not ours (the CPL point moves there); their drawing placed by the
CPL onto our pads, pin for pin; each code's record against the model's value, maker's number and package, and its
stock for two boards (CODE_CHECK.txt). A failure prints FAIL and the release exits 1, its files written for a look.
"""
import collections
import csv
import datetime
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
import kienv                                                            # noqa: E402
import board_info as BI                                                 # noqa: E402
import jlc_rotation                                                     # noqa: E402
import footprint_check as FC                                            # noqa: E402
import release_checks as RC                                             # noqa: E402
import jlc_api                                                          # noqa: E402
import board_facts                                                      # noqa: E402
import check_order_notes                                                # noqa: E402
import order_form as OF                                                 # noqa: E402

OUT = BI.RELEASE
import stack as ST                                                      # noqa: E402
LAYERS = ",".join(ST.COPPER) + ",F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
TAG = "%s_rev%s" % (BI.NAME, BI.REV)


def parts():
    """ref -> dict(value, fp, lcsc, mpn, dnp) from the model (build/board_input.json, written by gen/board.py)."""
    d = json.load(open(os.path.join(ROOT, "build", "board_input.json")))
    pas = json.load(open(os.path.join(ROOT, "gen", "passives.json"))) if os.path.exists(
        os.path.join(ROOT, "gen", "passives.json")) else {}
    out = {}
    for ref, p in d["parts"].items():
        lcsc, mpn = p["lcsc"], p["mpn"]
        if p["npins"] == 2 and p["prefix"] in ("R", "C", "L", "FB", "TH", "D") and not lcsc:
            pkg = p["fp"].split(":")[1]
            for key in ("%s %s %s" % (p["prefix"], p["value"], p.get("pkg", "")),
                        "%s %s %s" % (p["prefix"], p["value"], pkg.split("_")[1] if "_" in pkg else pkg),
                        "%s %s %s" % (p["prefix"], p["value"], pkg)):
                if key in pas:
                    lcsc, mpn = pas[key]["lcsc"], pas[key]["mpn"]
                    break
        if ref in BI.CONSIGNED:
            mpn, lcsc = BI.CONSIGNED[ref][0], BI.CONSIGNED[ref][3]
        hand = BI.JACKS_BY_HAND and "EndLaunch" in p["fp"]
        # by hand: in the design and on nobody's list here, like a part not fitted
        out[ref] = dict(value=p["value"], fp=p["fp"], lcsc=lcsc, mpn=mpn, dnp=p["dnp"] or hand, hand=hand and not p["dnp"])
    return out


def supply(P):
    """Asks JLCPCB for every code of this hour, puts a stand-in (mfg/stand_ins.json) in the place of a first choice that
    is short for RC.BOARDS boards, and returns (short, stand-ins used, thin), each a list of lines."""
    twins = {k: v for k, v in json.load(open(os.path.join(HERE, "stand_ins.json"), encoding="utf-8")).items() if k != "_"}
    fitted = {r: p for r, p in P.items() if not p["dnp"] and p["lcsc"] and r not in BI.CONSIGNED}
    jlc_api.fresh({p["lcsc"] for p in fitted.values()} | {t["code"] for t in twins.values()})

    def look(code, n):
        part, ts = jlc_api.by_code(code)
        if part is None:
            return 0, RC.BOARDS * n, "", ""
        return jlc_api.free(part), jlc_api.order_qty(part, RC.BOARDS * n), part.get("componentModelEn") or "", ts[:16].replace("T", " ")
    short, used, thin = [], [], []
    for code, n in sorted(collections.Counter(p["lcsc"] for p in fitted.values()).items()):
        refs = [r for r in sorted(fitted, key=lambda r: (len(r), r)) if fitted[r]["lcsc"] == code]
        free, buy, name, ts = look(code, n)
        where = "%s%s" % (", ".join(refs[:6]), " ..." if len(refs) > 6 else "")
        t = twins.get(code)
        if BI.BOUGHT.get(code, (0,))[0] >= buy:                    # it lies in the library already: notes() lists it
            continue
        if free < buy and t:
            tfree, tbuy, tname, tts = look(t["code"], n)
            if tfree >= tbuy:
                for r in refs:
                    P[r].update(lcsc=t["code"], mpn=t["mpn"], value=t["value"])
                used.append("%s %s in the place of %s %s (%d free, %d to buy) on %s: %d free, %d to buy. Not the same: %s" % (
                    t["code"], t["mpn"], code, name, free, buy, where, tfree, tbuy, t["differs"]))
                continue
        line = "%s %s (%s): %d free, %d to buy (asked %s)" % (code, name, where, free, buy, ts)
        if free < buy:
            short.append(line)
        elif free < 3 * buy:
            thin.append(line + (": a stand-in is ready, %s %s" % (t["code"], t["mpn"]) if t else ""))
    return short, used, thin


def notes(B, P, rows, supplied, gerbers, zpath):
    """FABRICATION_NOTES.txt: what is wrong first, then the order page line by line, then what the order buys."""
    short, used, thin = supplied
    old = sorted(f for f in os.listdir(OUT) if BI.NAME in f and TAG not in f)
    n = collections.Counter(p["lcsc"] for p in P.values() if not p["dnp"])
    top = [(c, w, n[c] * RC.BOARDS) for c, w in (("C5445183", "the power amplifier"), ("C579152", "the demodulator"),
                                                ("C3658765", "the comparator")) if n[c]]
    N = ["%s rev %s: the order at JLCPCB (written %s; design date %s)" % (BI.NAME, BI.REV, datetime.date.today().isoformat(), BI.DATE), ""]
    if short:
        N += ["STOP. JLCPCB cannot fill this order for %d boards:" % RC.BOARDS] + ["  " + t for t in short]
        N += OF.wrap("  Each is bought first, in a parts order of its own (Parts Manager, Order Parts: pre-order or global sourcing), and the boards "
                     "are ordered when it lies in their warehouse. docs/ORDER_NOTES.md, 'If a part runs out before the order'.") + [""]
    if thin:
        N += OF.wrap("BUY FIRST, before the upload: %d parts of which JLCPCB has less than three times what this order takes. One other buyer can stop "
                     "the order. Buy them into the JLCPCB library (Parts Manager, Order Parts); prices and a second source: ORDER_NOTES.md, "
                     "'What to buy first'." % len(thin))
        for t in thin:
            N += OF.wrap("  " + t)
        N += [""]
    if used:
        N += ["STAND-INS in this order, because the first choice is short today (mfg/stand_ins.json):"]
        for t in used:
            N += OF.wrap("  " + t)
        N += [""]
    for ref, (mpn, what, note, code) in sorted(BI.CONSIGNED.items()):
        N += OF.wrap("%s COMES FROM 'MY PARTS LIB': %s (%s), %s at JLCPCB, which has none on its shelf. %s Order the boards when %d of them are booked in, and see on the "
                     "BOM page that this line has found them: without them JLCPCB leaves the part off. If they do not come: ORDER_NOTES.md, 'What to buy first'."
                     % (ref, mpn, what, code, note, RC.BOARDS)) + [""]
    if BI.BOUGHT:
        N += OF.wrap("ALSO FROM 'MY PARTS LIB', bought ahead for this card. Choose the library for these lines on the BOM page and take no more than this card's share, as other "
                     "boards' pieces of the same numbers lie there too: " + ", ".join("%s %s (%d placed, share %d)" % (c, w, n[c] * RC.BOARDS, k)
                                                                                     for c, (k, w) in sorted(BI.BOUGHT.items()) if n[c]) + ".") + [""]
    if BI.JACKS_BY_HAND:
        N += OF.wrap("%s ARE NOT IN THIS ORDER: Amphenol RF 132322, %d for %d boards, bought elsewhere and soldered by hand (JACKS_BY_HAND.txt). "
                     "JLCPCB leaves them off." % (" and ".join(B.jacks), len(B.jacks) * RC.BOARDS, RC.BOARDS)) + [""]
    N += ["Upload these three and nothing else: %s_gerbers.zip, %s_bom.csv, %s_cpl.csv." % (TAG, TAG, TAG)]
    if old:
        N += ["NOT these, which are another revision's and stay here as a record: " + ", ".join(old) + "."]
    N += [""] + OF.lines(B, 5, RC.BOARDS) + OF.after(B, len({k[2] for k in rows}), RC.BOARDS, top)
    N += ["STOCK for %d boards, asked within the hour: %s%s." % (
        RC.BOARDS, "%d SHORT, see the top" % len(short) if short else "enough of every part",
        "; %d of them barely: BUY FIRST, at the top" % len(thin) if thin else "")]
    N += ["", "Files in the zip: " + ", ".join(gerbers) + "."]
    bad, unsure = check_order_notes.check("\n".join(N), zipfile.ZipFile(zpath).namelist())
    open(os.path.join(OUT, "FABRICATION_NOTES.txt"), "w", encoding="utf-8").write("\n".join(N) + "\n")
    return ["FABRICATION_NOTES.txt does not follow JLCPCB's form: " + x for x in bad + unsure]


def main():
    os.makedirs(OUT, exist_ok=True)
    gdir = os.path.join(OUT, "gerbers")
    os.makedirs(gdir, exist_ok=True)
    for f in os.listdir(gdir):
        os.remove(os.path.join(gdir, f))
    kienv.run_cli(["pcb", "export", "gerbers", "--layers", LAYERS, "--use-drill-file-origin", "-o", gdir + "/", BI.PCB])
    kienv.run_cli(["pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "--drill-origin", "plot",
                   "--excellon-units", "mm", "-o", gdir + "/", BI.PCB])
    B0 = OF.Board()
    with open(os.path.join(OUT, OF.TABLE), "w", encoding="utf-8") as f:
        f.write(OF.impedance_table(B0))
    zpath = os.path.join(OUT, TAG + "_gerbers.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(gdir)):
            z.write(os.path.join(gdir, f), f)
        z.write(os.path.join(OUT, OF.TABLE), OF.TABLE)
    zipped = zipfile.ZipFile(zpath).namelist()
    P = parts()
    supplied = supply(P)
    # the BOM, one row per orderable part
    rows = collections.OrderedDict()
    missing = []
    for ref in sorted(P, key=lambda r: (r.rstrip("0123456789"), int("0" + "".join(ch for ch in r if ch.isdigit())))):
        p = P[ref]
        if p["dnp"]:
            continue
        if not p["lcsc"] and ref not in BI.CONSIGNED:
            missing.append(ref)
        key = ("%s, CONSIGNED" % BI.CONSIGNED[ref][0] if ref in BI.CONSIGNED else p["value"], p["fp"].split(":")[1], p["lcsc"])
        rows.setdefault(key, []).append(ref)
    bom = os.path.join(OUT, TAG + "_bom.csv")
    with open(bom, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #"])
        for (value, fp, lcsc), refs in rows.items():
            w.writerow([value, ",".join(refs), fp, lcsc])
    failures = board_facts.job_faults(gdir)
    failures += ["JLCPCB is short: " + t for t in supplied[0]]
    # a fitted part with no code is left off by JLCPCB without a word (design review round 1: Kimi K3.1 Pro's E6-2)
    if missing:
        failures.append("%d fitted parts without an LCSC code: %s" % (len(missing), " ".join(missing[:20])))
    # no paste on a part that is not fitted (tools/post_fixups.py 6f; design review round 1: Kimi K3.1 Pro's DNP-1)
    for f in sorted(os.listdir(gdir)):
        if "Paste" in f:
            text = open(os.path.join(gdir, f), errors="replace").read()
            pasted = [r for r in sorted(P) if P[r]["dnp"] and ("%%TO.C,%s*%%" % r) in text]
            if pasted:
                failures.append("paste on parts not fitted, in %s: %s" % (f, " ".join(pasted)))
    # each code's record at JLCPCB against the model
    problems, low, clines = RC.code_check([(v, fp, c, refs) for (v, fp, c), refs in rows.items()], P)
    failures += problems
    open(os.path.join(OUT, "CODE_CHECK.txt"), "w").write(
        "\n".join(["%s rev %s: each LCSC code's JLCPCB record against the model (mfg/release_checks.py)" % (BI.NAME, BI.REV),
                   ""] + clines + ["", "problems:"] + (problems or ["none"]) + ["", "short of stock for %d boards:"
                                                                              % RC.BOARDS] + (low or ["none"])) + "\n")
    # does every ordered part fit its copper (JLCPCB's land pattern against our footprint)?
    nbad, fp_lines = FC.report(bom, pcb=BI.PCB, bom_label=os.path.relpath(bom, ROOT))
    open(os.path.join(OUT, "FOOTPRINT_CHECK.txt"), "w").write("\n".join(fp_lines) + "\n")
    undrawn, code = set(), ""
    for ln in fp_lines:
        m = re.match(r"  (?:ok|!!|\?) +(C\d+)", ln)
        if m:
            code = m.group(1)
        if ln.startswith("       HOLE"):
            failures.append("%s wants a hole the board lacks: %s" % (code, ln.strip()))
        if ln.startswith("       NOFP") or (ln.startswith("  ?  ") and "easyeda said no" in ln):
            undrawn.add(code)
    B = FC.read_board_full(BI.PCB)
    fps = {f["ref"]: f for f in B["fps"]}
    fitted = [(ref, P[ref]["lcsc"]) for ref in sorted(P) if not P[ref]["dnp"] and P[ref]["lcsc"] and ref in fps]
    preds = RC.predictions(fitted, fps, FC.FITS)
    for ref, c in fitted:
        if c in undrawn:
            preds[(c, fps[ref]["short"])] = (None, "JLCPCB has NO DRAWING of this part: their engineer draws it at "
                                                   "review, and the CPL carries KiCad's angle")
    # the placement list
    pos = os.path.join(OUT, "pos_native.csv")
    kienv.run_cli(["pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both",
                   "--use-drill-file-origin", "-o", pos, BI.PCB])
    conv, conv_fp = jlc_rotation.verify_bottom_convention(BI.PCB)
    unchecked, moved, jlc_rows = [], [], {}
    cpl = os.path.join(OUT, TAG + "_cpl.csv")
    with open(pos) as fh, open(cpl, "w", newline="") as out:
        w = csv.writer(out)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in csv.DictReader(fh):
            ref = r["Ref"]
            if ref not in P or P[ref]["dnp"]:
                continue
            side = r["Side"].lower()
            fpn = P[ref]["fp"].split(":")[1]
            code = P[ref]["lcsc"]
            fp = fps[ref]
            # KiCad's own position export against the board file as this script read it
            X0, Y0 = RC.to_cpl(fp["at"][0], fp["at"][1], B["aux"])
            if abs(X0 - float(r["PosX"])) > 0.002 or abs(Y0 - float(r["PosY"])) > 0.002 or \
                    abs((float(r["Rot"]) - fp["at"][2] + 180) % 360 - 180) > 0.01 or fp["short"] != fpn:
                failures.append("%s: KiCad's position file (%s, %s, %s) is not the board file's (%.4f, %.4f, %g, %s)"
                                % (ref, r["PosX"], r["PosY"], r["Rot"], X0, Y0, fp["at"][2], fp["short"]))
            if code in jlc_rotation.VIEWER_HALF_TURN:
                failures.append("%s (%s) is turned about its body in JLCPCB's viewer: this release does not move "
                                "the point for it" % (ref, code))
            fit = FC.FITS.get((code, side == "bottom", fp["short"]))
            sx, sy = RC.datum_shift(fp, fit)
            if sx or sy:
                moved.append((ref, code, sx, -sy))
            pred = preds.get((code, fp["short"]), (None, ""))[0]
            rot = jlc_rotation.cpl_rotation(float(r["Rot"]), side, fpn, code, predicted=pred)
            if not jlc_rotation.checked(fpn, code):
                unchecked.append((ref, fpn, code))
            X, Y = float(r["PosX"]) + sx, float(r["PosY"]) - sy
            jlc_rows[ref] = dict(X=X, Y=Y, side=side, R=rot)
            w.writerow([ref, "%.4fmm" % X, "%.4fmm" % Y, "Top" if side == "top" else "Bottom", "%g" % rot])
    os.remove(pos)
    # JLCPCB's drawing of each part, placed as the CPL says, onto our pads pin for pin
    sim_bad, sim_ok = RC.simulate(fitted, fps, FC.FITS, jlc_rows, B["aux"])
    failures += sim_bad
    # a part of three or more pads must not ship at KiCad's bare angle unread and unpredicted (rev A's rule;
    # CLAUDE_PCB.md section 8: the ECP5 board's SMAs and sockets did, and lay the wrong way in the preview)
    bare = collections.OrderedDict()
    for ref, c in fitted:
        fp = fps[ref]
        if fp["short"] in jlc_rotation.ROTATION_NA or len(RC.pad_spots(fp)) < 3 or c in undrawn:
            continue
        corr, conf, _ = jlc_rotation.correction(fp["short"], c)
        if conf == "none" and preds.get((c, fp["short"]), (None, ""))[0] is None:
            bare.setdefault((c, fp["short"]), []).append(ref)
    for (c, short), rs in bare.items():
        failures.append("no rotation for %s %s (%s): %s. Read the body's direction off JLCPCB's drawing and put it in "
                        "mfg/jlc_rotation.py as 'predicted'" % (c, short, " ".join(rs), preds[(c, short)][1]))
    by_fp = collections.OrderedDict()
    for ref, fpn, code in unchecked:
        by_fp.setdefault((fpn, code), []).append(ref)
    L = ["%s rev %s: PLACEMENT CHECKS for JLCPCB's preview" % (BI.NAME, BI.REV), "",
         "Every footprint below has no rotation reading from an earlier board's preview (mfg/jlc_rotation.py). Look",
         "at each in JLCPCB's 'Confirm parts placement' view, pin 1 against the board's pin-1 mark, before paying.",
         "Back-side footprints are stored mirrored %s (read from %s)." % (conv, conv_fp), ""]
    for (fpn, code), refs in by_fp.items():
        L.append("%-58s %-10s %3d: %s" % (fpn, code, len(refs), " ".join(refs[:12]) + (" ..." if len(refs) > 12 else "")))
        corr, conf, why = jlc_rotation.correction(fpn, code)
        pred, pwhy = preds.get((code, fpn), (None, ""))
        if conf != "none":
            L.append("      correction %d, %s: %s" % (corr, conf, why[:150]))
            if pred is not None and pred != corr:
                L.append("      LOOK: JLCPCB's drawing by pin number would say %d (%s)" % (pred, pwhy))
        elif pred is not None:
            L.append("      correction %d, predicted: %s" % (pred, pwhy))
        else:
            L.append("      no correction (KiCad's angle): %s" % pwhy)
    L += ["", "JLCPCB's origin is not ours for these: the CPL point is moved by (dx, dy) mm, y up (FOOTPRINT_CHECK.txt's "
          "'datum'). In the preview each should sit squarely on its pads."]
    L += ["  %-7s %-10s (%+.3f, %+.3f)" % m for m in moved] or ["  none"]
    L += ["", "Undrawn at JLCPCB (their engineer draws the part at review; the CPL carries KiCad's angle): "
          + (", ".join(sorted(undrawn)) or "none"),
          "", "Placed by the CPL, JLCPCB's drawing lands on our pads pin for pin: %d parts; %d do not%s"
          % (len(sim_ok), len(sim_bad), (":\n  " + "\n  ".join(sim_bad)) if sim_bad else ".")]
    open(os.path.join(OUT, "PLACEMENT_CHECKS.txt"), "w").write("\n".join(L) + "\n")
    # the options to set on JLCPCB's order page, beside the files
    import shutil
    shutil.copy(os.path.join(ROOT, "docs", "ORDER_NOTES.md"), os.path.join(OUT, "ORDER_NOTES.md"))
    failures += notes(B0, P, rows, supplied, zipped, zpath)
    hand = os.path.join(OUT, "JACKS_BY_HAND.txt")
    if BI.JACKS_BY_HAND:
        open(hand, "w", encoding="utf-8").write(OF.jacks_by_hand(B0, RC.BOARDS))
    elif os.path.exists(hand):
        os.remove(hand)
    print("release: %s, %s (%d lines), %s; %d parts without an LCSC code%s; %d footprints to check in the preview" % (
        os.path.relpath(zpath, ROOT), os.path.relpath(bom, ROOT), len(rows), os.path.relpath(cpl, ROOT), len(missing),
        (" (" + " ".join(missing[:20]) + ")") if missing else "", len(by_fp)))
    print("release: %d parts placed by the CPL land on their pads in JLCPCB's drawing; %d moved to JLCPCB's origin; "
          "%d codes short of stock for %d boards; %d stand-ins" % (len(sim_ok), len(moved), len(supplied[0]), RC.BOARDS, len(supplied[1])))
    # a short part last: tools/trial_checks.py lets a release pass whose first failure is one
    for f in sorted(failures, key=lambda f: f.startswith("JLCPCB is short")):
        print("FAIL: " + f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
