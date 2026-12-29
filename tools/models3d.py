#!/usr/bin/env python3
"""Give every part on the board a 3D model that KiCad's viewer can find.

    python3 tools/models3d.py [board.kicad_pcb]      default hardware/CostasLink-FMC.kicad_pcb, in place
    python3 tools/models3d.py --check [board]        only report; exit 1 if a part has no model that resolves

KiCad's footprints name models that its own library does not always have (2026-12-01: 38 of this board's
footprints named a .step that is not in KiCad 10's 3dmodels: every comparator, both synthesizers, the modulator
and demodulator, the FMC connector), and footprints brought from earlier projects named files in those projects.
The viewer then shows a bare pad pattern. For each footprint whose models do not resolve:

  1. a model of the same package from KiCad's own library, where there is one (STANDIN): the path is written with
     ${KICAD10_3DMODEL_DIR}, so it resolves on any KiCad 10 installation;
  2. otherwise a plain body of the part's size, drawn here from its pads (body()) and written once per footprint
     to hardware/lib/CostasLink-FMC.3dshapes/<footprint>.wrl, referenced with ${KIPRJMOD}. These are this
     project's own drawings, not the makers' models: boxes and cylinders of the right size and place.

Mounting holes and fiducials have no body. docs/readme_figures.py renders the board as this leaves it.

The two edge SMA jacks' files in that folder are not plain bodies: tools/sma_models.py writes them, from KiCad's
library models changed to the makers' drawings. This script leaves a file that resolves alone, so it never
overwrites them (hardware/lib/CostasLink-FMC.3dshapes/README.md).
"""
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))

if __name__ == "__main__" and "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import pcbnew                                                           # noqa: E402
import kienv                                                            # noqa: E402
import board_info as BI                                                 # noqa: E402

SHAPES = os.path.join(BI.HW, "lib", BI.NAME + ".3dshapes")
VAR = "${KICAD10_3DMODEL_DIR}"
# footprint name (or its start) -> a model of the same package in KiCad's library
STANDIN = [
    ("Texas_DSG0008A_WSON-8", "Package_SON.3dshapes/WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm.step"),
    ("Texas_DSC0010J", "Package_SON.3dshapes/VSON-10-1EP_3x3mm_P0.5mm_EP1.65x2.4mm.step"),
    ("QFN-12-1EP_3x3mm", "Package_DFN_QFN.3dshapes/QFN-12-1EP_3x3mm_P0.5mm_EP1.65x1.65mm.step"),
    ("Texas_RTE0016D_WQFN-16", "Package_DFN_QFN.3dshapes/WQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm.step"),
    ("VQFN-16-1EP_3x3mm", "Package_DFN_QFN.3dshapes/WQFN-16-1EP_3x3mm_P0.5mm_EP1.68x1.68mm.step"),
    ("TQFN-32-1EP_5x5mm", "Package_DFN_QFN.3dshapes/QFN-32-1EP_5x5mm_P0.5mm_EP3.3x3.3mm.step"),
    ("VQFN-32-1EP_5x5mm", "Package_DFN_QFN.3dshapes/QFN-32-1EP_5x5mm_P0.5mm_EP3.3x3.3mm.step"),
    ("TQFN-24-1EP_4x4mm", "Package_DFN_QFN.3dshapes/HVQFN-24-1EP_4x4mm_P0.5mm_EP2.1x2.1mm.step"),
    ("LFCSP-24-1EP_4x4mm", "Package_CSP.3dshapes/LFCSP-24-1EP_4x4mm_P0.5mm_EP2.3x2.3mm.step"),
    ("SMA_Vertical", "Connector_Coaxial.3dshapes/SMA_Amphenol_132134-10_Vertical.step"),
]
GOLD, BLACK, STEEL, CERAMIC = (0.83, 0.69, 0.22), (0.11, 0.11, 0.12), (0.78, 0.78, 0.80), (0.90, 0.86, 0.76)


def wrl(shapes):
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
        elif kind == "cyl":         # a cylinder along x, as a 20-sided prism (KiCad's VRML reader draws no Cylinder)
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
        else:                       # "zcyl": a cylinder standing on the board, (x, y, z0, z1, r)
            x, y, z0, z1, r = a
            n = 20
            ring = [(x + r * math.cos(2 * math.pi * i / n), -(y + r * math.sin(2 * math.pi * i / n))) for i in range(n)]
            pts = [(xx, yy, z0) for xx, yy in ring] + [(xx, yy, z1) for xx, yy in ring]
            faces = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
            faces += [list(range(n))[::-1], list(range(n, 2 * n))]
            out.append("Shape { appearance Appearance { %s } geometry IndexedFaceSet { solid FALSE creaseAngle 0.8 "
                       "coord Coordinate { point [ %s ] } coordIndex [ %s ] } }" % (
                           mat, ", ".join("%.4f %.4f %.4f" % (px * u, py * u, pz * u) for px, py, pz in pts),
                           ", ".join(" ".join(str(k) for k in f) + " -1" for f in faces)))
    return "\n".join(out) + "\n"


def body(fp):
    """The plain body a part without a model is drawn as, from its pads in the footprint's own frame."""
    name = fp.GetFPIDAsString().split(":")[-1]
    if name.startswith(("MountingHole", "Fiducial")):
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
    if name.startswith("SMA_EndLaunch"):                        # flange at the board's edge (x = 0), barrel outward
        zc = 0.38
        return [("box", (0.0, -3.175, zc - 3.175, 1.0, 3.175, zc + 3.175), GOLD),
                ("cyl", (1.0, 9.52, 0.0, zc, 2.9), GOLD),
                ("cyl", (-3.81, 0.0, 0.0, zc, 0.38), GOLD),
                ("box", (-4.25, -3.175, 0.0, 0.0, -2.365, 0.3), GOLD),
                ("box", (-4.25, 2.365, 0.0, 0.0, 3.175, 0.3), GOLD)]
    if name.startswith(("SMA_BWSMA", "SMA-TH")):                # a right-angle jack, its barrel toward the edge (+x)
        return [("box", (-3.05, -3.05, 0.0, 3.05, 3.05, 6.4), GOLD), ("cyl", (3.05, 11.45, 0.0, 3.2, 3.1), GOLD)]
    if name.startswith("SMA_Vertical"):                         # (used only if KiCad's own model is missing)
        return [("box", (-3.2, -3.2, 0.0, 3.2, 3.2, 1.6), GOLD), ("zcyl", (0.0, 0.0, 1.6, 9.5, 3.1), GOLD)]
    if name.startswith("BarrelJack") and "Vertical" in name:
        # XKB DC-012-5A-2.0 (maker's drawing A0): a body of 9 x 11 mm, 13.1 mm high, its origin on the barrel's axis,
        # the plug going in from above. On top: the sleeve's rim, the 5.5 mm hole and the 2 mm centre pin, so that a
        # render shows which way the plug goes. (Until 2026-12-28 this was drawn as the lying jack's 14.2 x 9 x 11 mm
        # box, which looked like a side-entry jack facing rev C's tongue: Jason asked whether its plug was shut in.)
        return [("box", (-4.5, -4.5, 0.0, 4.5, 6.5, 13.1), BLACK),
                ("zcyl", (0.0, 0.0, 13.1, 13.16, 3.6), STEEL),
                ("zcyl", (0.0, 0.0, 13.16, 13.2, 2.75), (0.02, 0.02, 0.02)),
                ("zcyl", (0.0, 0.0, 13.2, 13.24, 1.0), STEEL)]
    if name.startswith("BarrelJack"):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        return [("box", (cx - 7.1, cy - 4.5, 0.0, cx + 7.1, cy + 4.5, 11.0), BLACK)]
    if "FMC" in name:                                           # the socket's body round its pin field
        return [("box", (x0 - 2.5, y0 - 2.6, 0.0, x1 + 2.5, y1 + 2.6, 6.5), BLACK),
                ("box", (x0 - 0.4, y0 - 0.4, 6.5, x1 + 0.4, y1 + 0.4, 6.6), (0.25, 0.25, 0.27))]
    if name.startswith("Oscillator"):
        return [("box", (x0 + 0.1, y0 + 0.1, 0.0, x1 - 0.1, y1 - 0.1, 1.0), STEEL)]
    if name.startswith("Balun"):
        return [("box", (x0 + 0.05, y0 + 0.05, 0.0, x1 - 0.05, y1 - 0.05, 0.65), CERAMIC)]
    i = 0.12                                                     # an IC's package: inside its pads' ends
    return [("box", (x0 + i, y0 + i, 0.0, x1 - i, y1 - i, 0.85), BLACK),
            ("zcyl", (x0 + i + 0.45, y0 + i + 0.45, 0.85, 0.87, 0.15), (0.75, 0.75, 0.75))]     # the pin-1 dot


def resolve(path, share3d):
    p = path
    for var in (VAR, "${KICAD9_3DMODEL_DIR}", "${KICAD8_3DMODEL_DIR}", "${KICAD6_3DMODEL_DIR}", "${KISYS3DMOD}"):
        p = p.replace(var, share3d)
    return p.replace("${KIPRJMOD}", BI.HW)


def main():
    args = [a for a in sys.argv[1:] if a != "--inside"]
    check = "--check" in args
    paths = [a for a in args if not a.startswith("--")]
    path = os.path.abspath(paths[0]) if paths else BI.PCB
    share3d = os.path.join(kienv.share(), "3dmodels")
    board = pcbnew.LoadBoard(path)
    kept = standin = drawn = none = 0
    missing = []
    wrote = set()
    for fp in board.GetFootprints():
        name = fp.GetFPIDAsString().split(":")[-1]
        models = list(fp.Models())
        good = [m for m in models if os.path.exists(resolve(m.m_Filename, share3d))]
        if good:
            kept += 1
            if len(good) != len(models) and not check:          # a second entry that resolves nowhere: out
                keep = [(m.m_Filename, m.m_Scale, m.m_Rotation, m.m_Offset) for m in good]
                fp.Models().clear()
                for fn, sc, ro, of in keep:
                    m = pcbnew.FP_3DMODEL()
                    m.m_Filename, m.m_Scale, m.m_Rotation, m.m_Offset = fn, sc, ro, of
                    fp.Add3DModel(m)
            continue
        if name.startswith(("MountingHole", "Fiducial")):
            none += 1
            continue
        if check:
            missing.append("%s (%s)" % (fp.GetReference(), name))
            continue
        old = models[0] if models else None
        m = pcbnew.FP_3DMODEL()
        if old is not None:                                      # the footprint's own placing of its model, if it had one
            m.m_Scale, m.m_Rotation, m.m_Offset = old.m_Scale, old.m_Rotation, old.m_Offset
        lib = next((f for k, f in STANDIN if name.startswith(k)), None)
        if lib is None and name.startswith("BarrelJack") and os.path.exists(
                os.path.join(share3d, "Connector_BarrelJack.3dshapes", "BarrelJack_Horizontal.step")) and old is not None:
            lib = "Connector_BarrelJack.3dshapes/BarrelJack_Horizontal.step"
        if lib is not None and os.path.exists(os.path.join(share3d, lib)):
            m.m_Filename = VAR + "/" + lib
            standin += 1
        else:
            shapes = body(fp)
            if not shapes:
                none += 1
                continue
            os.makedirs(SHAPES, exist_ok=True)
            fn = os.path.join(SHAPES, name + ".wrl")
            if name not in wrote:
                open(fn, "w").write(wrl(shapes))
                wrote.add(name)
            m = pcbnew.FP_3DMODEL()                              # drawn in the footprint's own frame: no offset
            m.m_Filename = "${KIPRJMOD}/lib/%s.3dshapes/%s.wrl" % (BI.NAME, name)
            drawn += 1
        fp.Models().clear()
        fp.Add3DModel(m)
    if check:
        print("models3d: %d parts with a model that resolves, %d with none: %s" % (kept, len(missing), " ".join(missing[:40])))
        return 1 if missing else 0
    board.Save(path)
    print("models3d: %d parts kept their model, %d given the same package's from KiCad's library, %d a plain body "
          "(%d footprints drawn in %s), %d holes and fiducials without one" % (
              kept, standin, drawn, len(wrote), os.path.relpath(SHAPES, ROOT), none))
    return 0


if __name__ == "__main__":
    sys.exit(main())
