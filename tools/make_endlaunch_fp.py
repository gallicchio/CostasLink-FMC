#!/usr/bin/env python3
"""Write the end-launch SMA's footprint from gen/launch_geom.py (Amphenol RF 132322's recommended layout).

    python3 tools/make_endlaunch_fp.py    -> hardware/lib/CostasLink-FMC.pretty/SMA_EndLaunch_Amphenol_132322.kicad_mod

Origin on the board's edge at the pin's centre line; the board at x < 0, the body at x > 0 (placed at the front edge
with rotation 0). Pads only: the launch's voids, the top pour's tapered clearance, the taper and the ground vias are
the board's, drawn by gen/copper.launches where the jack's place is known.
"""
import os
import sys
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "gen"))
import launch_geom as LG                                                # noqa: E402

NAME = "SMA_EndLaunch_Amphenol_132322"
OUT = os.path.join(ROOT, "hardware", "lib", "CostasLink-FMC.pretty", NAME + ".kicad_mod")


def u():
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "CostasLink-FMC/%s/%d" % (NAME, next(_n))))


_n = iter(range(10 ** 6))


def pad(num, x, y, w, h, side):
    lay = '"F.Cu" "F.Paste" "F.Mask"' if side == "F" else '"B.Cu" "B.Paste" "B.Mask"'
    return ('\t(pad "%s" smd rect (at %.4f %.4f) (size %.4f %.4f) (layers %s) (uuid "%s"))\n'
            % (num, x, y, w, h, lay, u()))


def line(x0, y0, x1, y1, layer, w=0.1):
    return ('\t(fp_line (start %.4f %.4f) (end %.4f %.4f) (stroke (width %.3f) (type solid)) (layer "%s") (uuid "%s"))\n'
            % (x0, y0, x1, y1, w, layer, u()))


def rect(x0, y0, x1, y1, layer, w=0.05):
    return "".join(line(*seg, layer, w) for seg in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)))


def main():
    s = ['(footprint "%s"\n\t(version 20240108)\n\t(generator "costaslink_fmc")\n\t(layer "F.Cu")\n' % NAME,
         '\t(descr "SMA end-launch jack, Amphenol RF 132322 (LCSC C42394535), 1.57 mm board, the maker\'s recommended '
         'layout; the launch (voids, taper, vias) is the board\'s: gen/launch_geom.py")\n',
         '\t(attr smd)\n',
         '\t(property "Reference" "REF**" (at -2.2 -4.4 0) (layer "F.SilkS") (uuid "%s") '
         '(effects (font (size 0.8 0.8) (thickness 0.12))))\n' % u(),
         '\t(property "Value" "132322" (at 4.0 4.4 0) (layer "F.Fab") (uuid "%s") '
         '(effects (font (size 0.8 0.8) (thickness 0.12))))\n' % u()]
    s.append(pad("1", -LG.PAD_LEN / 2, 0.0, LG.PAD_LEN, LG.PAD_W, "F"))
    gx = -(LG.GPAD_X0 + LG.GPAD_LEN / 2)
    for side in ("F", "B"):
        for sy in (-1, 1):
            s.append(pad("2", gx, sy * LG.PITCH, LG.GPAD_LEN, LG.GPAD_W, side))
    h = LG.FLANGE / 2
    # the body beyond the edge, the pin on the board (fabrication layer); the courtyard round both
    s.append(rect(0.0, -h, LG.BODY_LEN, h, "F.Fab", 0.1))
    s.append(rect(-LG.PIN_LEN, -LG.PIN_D / 2, 0.0, LG.PIN_D / 2, "F.Fab", 0.05))
    s.append(rect(-(LG.PAD_LEN + 0.3), -(h + 0.25), LG.BODY_LEN + 0.25, h + 0.25, "F.CrtYd", 0.05))
    s.append(rect(-(LG.PAD_LEN + 0.3), -(h + 0.25), LG.BODY_LEN + 0.25, h + 0.25, "B.CrtYd", 0.05))
    s.append(line(-(LG.PAD_LEN + 0.3), -(h + 0.4), -(LG.PAD_LEN + 0.3), h + 0.4, "F.SilkS", 0.12))
    s.append(")\n")
    open(OUT, "w").write("".join(s))
    print(os.path.relpath(OUT, ROOT))


if __name__ == "__main__":
    main()
