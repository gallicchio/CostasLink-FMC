#!/usr/bin/env python3
"""The files JLCPCB takes: gerbers and drill files (one zip), the BOM and the placement list (CPL).

    python3 mfg/make_release.py

Writes mfg/release/CostasLink-FMC_revB_{gerbers.zip, bom.csv, cpl.csv}, PLACEMENT_CHECKS.txt and a copy of
docs/ORDER_NOTES.md (the options to set on the order page).
Each part's LCSC code: a chip's from its definition (gen/parts/*.json), a passive's from gen/passives.json (chosen by
JLCPCB's stock and the voltage it sees, build/passives_needed.json). The CPL's rotations go through mfg/jlc_rotation.py
(vendored from DroneChirp-ECP5: corrections read off JLCPCB's own placement preview on earlier boards); every part
nobody has read in a preview is listed in PLACEMENT_CHECKS.txt, to be looked at in JLCPCB's preview before paying.
"""
import collections
import csv
import json
import os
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

OUT = os.path.join(ROOT, "mfg", "release")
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
        out[ref] = dict(value=p["value"], fp=p["fp"], lcsc=lcsc, mpn=mpn, dnp=p["dnp"])
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    gdir = os.path.join(OUT, "gerbers")
    os.makedirs(gdir, exist_ok=True)
    for f in os.listdir(gdir):
        os.remove(os.path.join(gdir, f))
    kienv.run_cli(["pcb", "export", "gerbers", "--layers", LAYERS, "--use-drill-file-origin", "-o", gdir + "/", BI.PCB])
    kienv.run_cli(["pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "--drill-origin", "plot",
                   "--excellon-units", "mm", "-o", gdir + "/", BI.PCB])
    zpath = os.path.join(OUT, TAG + "_gerbers.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(gdir)):
            z.write(os.path.join(gdir, f), f)
    P = parts()
    # the BOM, one row per orderable part
    rows = collections.OrderedDict()
    missing = []
    for ref in sorted(P, key=lambda r: (r.rstrip("0123456789"), int("0" + "".join(ch for ch in r if ch.isdigit())))):
        p = P[ref]
        if p["dnp"]:
            continue
        if not p["lcsc"]:
            missing.append(ref)
        key = (p["value"], p["fp"].split(":")[1], p["lcsc"])
        rows.setdefault(key, []).append(ref)
    bom = os.path.join(OUT, TAG + "_bom.csv")
    with open(bom, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #"])
        for (value, fp, lcsc), refs in rows.items():
            w.writerow([value, ",".join(refs), fp, lcsc])
    # the placement list
    pos = os.path.join(OUT, "pos_native.csv")
    kienv.run_cli(["pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both",
                   "--use-drill-file-origin", "-o", pos, BI.PCB])
    conv, conv_fp = jlc_rotation.verify_bottom_convention(BI.PCB)
    unchecked = []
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
            rot = jlc_rotation.cpl_rotation(float(r["Rot"]), side, fpn, P[ref]["lcsc"])
            if not jlc_rotation.checked(fpn, P[ref]["lcsc"]):
                unchecked.append((ref, fpn, P[ref]["lcsc"]))
            w.writerow([ref, "%.4fmm" % float(r["PosX"]), "%.4fmm" % float(r["PosY"]), "Top" if side == "top" else "Bottom",
                        "%g" % rot])
    os.remove(pos)
    by_fp = collections.OrderedDict()
    for ref, fpn, code in unchecked:
        by_fp.setdefault((fpn, code), []).append(ref)
    L = ["%s rev %s: PLACEMENT CHECKS for JLCPCB's preview" % (BI.NAME, BI.REV), "",
         "Every footprint below has no rotation reading from an earlier board's preview (mfg/jlc_rotation.py). Look",
         "at each in JLCPCB's 'Confirm parts placement' view, pin 1 against the board's pin-1 mark, before paying.",
         "Back-side footprints are stored mirrored %s (read from %s)." % (conv, conv_fp), ""]
    for (fpn, code), refs in by_fp.items():
        L.append("%-58s %-10s %3d: %s" % (fpn, code, len(refs), " ".join(refs[:12]) + (" ..." if len(refs) > 12 else "")))
    open(os.path.join(OUT, "PLACEMENT_CHECKS.txt"), "w").write("\n".join(L) + "\n")
    # the options to set on JLCPCB's order page, beside the files
    import shutil
    shutil.copy(os.path.join(ROOT, "docs", "ORDER_NOTES.md"), os.path.join(OUT, "ORDER_NOTES.md"))
    print("release: %s, %s (%d lines), %s; %d parts without an LCSC code%s; %d footprints to check in the preview" % (
        os.path.relpath(zpath, ROOT), os.path.relpath(bom, ROOT), len(rows), os.path.relpath(cpl, ROOT), len(missing),
        (" (" + " ".join(missing[:20]) + ")") if missing else "", len(by_fp)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
