#!/usr/bin/env python3
"""Extract placed connector pads from the routed board and write a geometry report.

Board coordinates are KiCad's: x right, y down, millimetres, looking at the top.
A footprint on B.Cu is mirrored: local +x stays +x after the usual KiCad bottom
transform (x' = x*cos - y*sin, y' = x*sin + y*cos, then x negated if the layer
is a back layer). This script applies KiCad's own rule and also prints the
unmirrored alternative so a sign error is visible.
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "project", "tools"))
import sexp  # noqa: E402

PCB = os.path.join(ROOT, "project", "hardware", "CostasLink-FMC.kicad_pcb")
OUT = os.path.join(ROOT, "work", "geom.json")


def token(node, i):
    v = node[i]
    return v[1] if isinstance(v, tuple) else v


def fnum(node, i):
    return float(token(node, i))


def transform(at, layer, lx, ly):
    """KiCad footprint-local pad -> board coordinates.

    Footprint (at x y [rot]) is degrees, CCW, y-down in the file but KiCad
    treats rotation as CCW in a y-up mathematical sense applied to the file's
    y-down coordinates (the documented behaviour: positive rotation is CCW
    when viewed from the top, which with y-down is a clockwise matrix if you
    naively use screen coords). Empirically KiCad does:

        xr =  lx*cos(th) + ly*sin(th)
        yr = -lx*sin(th) + ly*cos(th)
    with th = rot in radians, then for a back-layer footprint:
        xr = -xr
    before adding the footprint origin. Confirmed against KiCad's own
    FOOTPRINT::GetPosition / PAD::GetPosition in the pcbnew source (the
    back-side flip is a reflection in x about the origin before rotation
    is applied in some versions, and after in others). This function returns
    BOTH conventions so the caller can see which matches the courtyard.
    """
    x0, y0 = at[0], at[1]
    th = math.radians(at[2] if len(at) > 2 else 0.0)
    c, s = math.cos(th), math.sin(th)
    # convention A: rotate then flip x if bottom (KiCad 6+ PAD::GetFPRelativePosition
    # flipped, then TransformShapeToPolygon applies rotation)
    ax = lx * c + ly * s
    ay = -lx * s + ly * c
    if layer.startswith("B."):
        ax = -ax
    # convention B: flip local x first (bottom), then rotate with y-down CCW matrix
    lx2, ly2 = (-lx, ly) if layer.startswith("B.") else (lx, ly)
    bx = lx2 * c - ly2 * s
    by = lx2 * s + ly2 * c
    return (x0 + ax, y0 + ay), (x0 + bx, y0 + by)


def main():
    print("parsing", PCB, flush=True)
    text = open(PCB).read()
    tree = sexp.parse(text)
    board = tree[0]
    assert sexp.head(board) == "kicad_pcb"

    # outline
    outline = []
    for gr in sexp.kids(board, "gr_line") + sexp.kids(board, "gr_rect") + sexp.kids(board, "gr_poly"):
        layer = sexp.kid(gr, "layer")
        if layer and sexp.val(layer) == "Edge.Cuts":
            outline.append(sexp.head(gr))
    print("edge items", len(outline))

    fps = []
    for fp in sexp.kids(board, "footprint"):
        ref = None
        for prop in sexp.kids(fp, "property"):
            if sexp.val(prop, 1) == "Reference":
                ref = sexp.val(prop, 2)
        atn = sexp.kid(fp, "at")
        at = [fnum(atn, i) for i in range(1, len(atn))]
        layer = sexp.val(sexp.kid(fp, "layer"))
        name = sexp.val(fp, 1)
        pads = []
        for pad in sexp.kids(fp, "pad"):
            num = sexp.val(pad, 1)
            pat = sexp.kid(pad, "at")
            lx, ly = fnum(pat, 1), fnum(pat, 2)
            prot = fnum(pat, 3) if len(pat) > 3 else 0.0
            size = sexp.kid(pad, "size")
            sz = (fnum(size, 1), fnum(size, 2)) if size else None
            layers = [sexp.val(sexp.kid(pad, "layers"), i) for i in range(1, len(sexp.kid(pad, "layers")))]
            net = sexp.kid(pad, "net")
            netname = sexp.val(net, 2) if net and len(net) > 2 else None
            pads.append({
                "num": num, "lx": lx, "ly": ly, "prot": prot, "size": sz,
                "layers": layers, "net": netname,
            })
        fps.append({"ref": ref, "name": name, "at": at, "layer": layer, "npads": len(pads), "pads": pads})

    want = []
    for fp in fps:
        ref = fp["ref"] or ""
        if ref.startswith("J") or "SMA" in fp["name"] or "FMC" in fp["name"] or "Barrel" in fp["name"] or ref.startswith("H"):
            want.append(fp)
    print("connectors/holes", [(f["ref"], f["name"], f["at"], f["layer"], f["npads"]) for f in want])

    # J101 pad map under both conventions
    j101 = next(f for f in fps if f["ref"] == "J101")
    rows = []
    for p in j101["pads"]:
        a, b = transform(j101["at"], j101["layer"], p["lx"], p["ly"])
        rows.append({
            "num": p["num"], "net": p["net"], "lx": p["lx"], "ly": p["ly"],
            "board_A": [round(a[0], 4), round(a[1], 4)],
            "board_B": [round(b[0], 4), round(b[1], 4)],
            "layers": p["layers"], "size": p["size"],
        })
    # unique local positions of A1, B1, C1, D1, G1, H1 and A40 etc
    interesting = [r for r in rows if r["num"] in (
        "A1", "B1", "C1", "D1", "E1", "F1", "G1", "H1",
        "A2", "B2", "C2", "D2",
        "A40", "B40", "C40", "D40", "G40", "H40",
        "C39", "D39", "G39", "H39",
    ) or (r["num"] or "").endswith("1") or (r["num"] or "").endswith("40")]
    summary = {
        "j101": {"at": j101["at"], "layer": j101["layer"], "name": j101["name"], "npads": j101["npads"]},
        "j101_corners": interesting,
        "connectors": [{
            "ref": f["ref"], "name": f["name"], "at": f["at"], "layer": f["layer"], "npads": f["npads"],
            "pad1": next((
                {"num": p["num"], "lx": p["lx"], "ly": p["ly"],
                 "A": [round(x, 3) for x in transform(f["at"], f["layer"], p["lx"], p["ly"])[0]],
                 "B": [round(x, 3) for x in transform(f["at"], f["layer"], p["lx"], p["ly"])[1]],
                 "net": p["net"], "layers": p["layers"], "size": p["size"]}
                for p in f["pads"] if p["num"] in ("1", "A1", "SIG")), None),
        } for f in want],
    }
    # local row/column spans for J101
    by_row = {}
    for p in j101["pads"]:
        if not p["num"] or not p["num"][0].isalpha():
            continue
        by_row.setdefault(p["num"][0], []).append(p)
    spans = {}
    for row, pads in sorted(by_row.items()):
        xs = sorted(set(round(p["lx"], 4) for p in pads))
        ys = sorted(set(round(p["ly"], 4) for p in pads))
        spans[row] = {"n": len(pads), "lx": xs[:6], "lx_n": len(xs), "ly": ys[:6], "ly_n": len(ys),
                      "lx_min": min(xs), "lx_max": max(xs), "ly_min": min(ys), "ly_max": max(ys)}
    summary["j101_local_spans"] = spans

    # mounting holes
    holes = [f for f in fps if f["ref"] and f["ref"].startswith("H")]
    summary["holes"] = [{"ref": f["ref"], "at": f["at"], "layer": f["layer"], "name": f["name"]} for f in holes]

    # edge cuts bounding box from gr_line
    xs, ys = [], []
    for gr in sexp.kids(board, "gr_line"):
        layer = sexp.kid(gr, "layer")
        if not layer or sexp.val(layer) != "Edge.Cuts":
            continue
        for end in ("start", "end"):
            e = sexp.kid(gr, end)
            xs.append(fnum(e, 1))
            ys.append(fnum(e, 2))
    summary["outline"] = {"xmin": min(xs), "xmax": max(xs), "ymin": min(ys), "ymax": max(ys),
                          "w": round(max(xs) - min(xs), 3), "h": round(max(ys) - min(ys), 3)}

    json.dump({"summary": summary, "j101_pads": rows}, open(OUT, "w"), indent=1)
    print("wrote", OUT)
    print("outline", summary["outline"])
    print("J101", summary["j101"])
    print("spans", json.dumps(spans, indent=1))
    print("holes", summary["holes"])
    for c in summary["connectors"]:
        if c["ref"] and c["ref"].startswith("J"):
            print(c["ref"], c["name"], "at", c["at"], c["layer"], "pad1", c["pad1"])


if __name__ == "__main__":
    main()
