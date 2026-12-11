#!/usr/bin/env python3
"""3D models of the two edge SMA jacks, from KiCad's library models modified to the makers' drawings.

    ~/.local/micromamba/envs/em/bin/python tools/sma_models.py      (needs gmsh, with its OpenCASCADE kernel)

Writes, into hardware/lib/CostasLink-FMC.3dshapes/, for each jack a .step (the solids, for a mechanical export:
KiCad's STEP exporter takes a .step of the same name in place of the .wrl) and a .wrl (the same solids meshed and
coloured, which the footprints name and the renders use).

* SMA_EndLaunch_Amphenol_132322 (J1300, J1350, the antenna jacks). Started from KiCad's
  SMA_Samtec_SMA-J-P-H-ST-EM1_EdgeMount.step: the same shape (a 6.35 mm square flange, four legs straddling the
  board, a 7.83 mm barrel). Its barrel is kept and scaled to Amphenol's 7.87 mm and the 1/4-36 thread's 6.3 mm.
  Flange, legs and pin are drawn again to Amphenol's drawing 132322 rev D
  (datasheets/rf/end_launch/amphenol_132322_C42394535.pdf): flange 6.35 square and 1.65 thick, its back face the
  board's edge; pin 0.76 on the board's top face, axis 0.38 up; four legs 0.81 wide and 3.81 long at +-2.77, the
  top pair 1.02 thick on the top face, the bottom pair 1.07 thick, 1.73 below it.
* SMA_BWSMA-KWE-Z001 (J650 REF IN, J680 1PPS IN). Started from KiCad's SMA_Molex_73251-2200_Horizontal.step,
  the library's one right-angle through-hole SMA. Its threaded barrel is kept, cut to length and scaled to
  6.2 mm. The body, neck, legs and pin are drawn again to Bat Wireless' drawing (CostasLink-PYNQ-Z2
  datasheets/BWSMA-KWE-Z001_C496551.pdf, page 6): a 6 x 6 body 9.5 high on the board, the barrel's axis 6.4 up,
  8.5 from the body's face to the tip, 6.2 across; four 0.9 square legs at +-2.55 and a 0.9 pin, 3.5 below.

The frames are the footprints' own: the end launch's flange back at x = 0, the barrel toward +x; the right-angle
jack's centre pin at the origin, its barrel toward +x; z up from the board's top face. Both jacks are symmetric
about y = 0, so KiCad's model y (the footprint's -y) needs no care.

The library models are KiCad's (CC-BY-SA 4.0 with KiCad's exception); these derived files carry the same licence,
as hardware/lib/CostasLink-FMC.3dshapes/README.md says.
"""
import math
import os
import sys

import gmsh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "hardware", "lib", "CostasLink-FMC.3dshapes")
GOLD = (0.859, 0.738, 0.496)       # the colours of KiCad's SMA_Amphenol_132134-10_Vertical.step, the board's other jacks
PTFE = (0.895, 0.891, 0.813)


def share3d():
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import kienv
    return os.path.join(kienv.share(), "3dmodels", "Connector_Coaxial.3dshapes")


occ = None


def piece(step, lo, hi, axis):
    """The part of a library model between lo and hi along axis (0 = x, 1 = y), as a list of volume dimTags."""
    vols = occ.importShapes(step)
    occ.synchronize()
    bb = gmsh.model.getBoundingBox(-1, -1)
    big = 50.0
    if axis == 0:
        box = occ.addBox(lo, -big, -big, hi - lo, 2 * big, 2 * big)
    else:
        box = occ.addBox(-big, lo, -big, 2 * big, hi - lo, 2 * big)
    out, _ = occ.intersect(vols, [(3, box)])
    occ.synchronize()
    return out


def max_radius(dimtags, axis, c1, c2, lo, hi):
    """The largest distance from the axis (along x or y, through (c1, c2) in the other two) of the meshed surface
    nodes between lo and hi: a B-spline's bounding box is too loose to measure a thread by."""
    gmsh.option.setNumber("Mesh.MeshSizeMax", 0.15)
    gmsh.model.mesh.generate(2)
    r = 0.0
    for d, t in gmsh.model.getBoundary(dimtags, oriented=False, combined=False):
        _, xyz, _ = gmsh.model.mesh.getNodes(2, abs(t), includeBoundary=True)
        for i in range(0, len(xyz), 3):
            p = xyz[i:i + 3]
            if lo <= p[axis] <= hi:
                a, b = (p[1], p[2]) if axis == 0 else (p[0], p[2])
                r = max(r, math.hypot(a - c1, b - c2))
    gmsh.model.mesh.clear()
    return r


def end_launch(lib):
    """Amphenol 132322 from the Samtec SMA-J-P-H-ST-EM1's barrel."""
    src = os.path.join(lib, "SMA_Samtec_SMA-J-P-H-ST-EM1_EdgeMount.step")
    x0, x1, zc0 = 3.79, 11.62, 0.50             # the Samtec barrel, flange front to tip, and its axis (measured)
    barrel = piece(src, x0, x1 + 0.1, 0)
    r = max_radius(barrel, 0, 0.0, zc0, x0 + 2.5, x1 - 0.5)
    zc, flange, length, od = 0.38, 1.65, 9.52 - 1.65, 6.30
    occ.translate(barrel, -x0, 0, -zc0)
    occ.dilate(barrel, 0, 0, 0, length / (x1 - x0), od / 2 / r, od / 2 / r)
    occ.translate(barrel, flange, 0, zc)
    parts = list(barrel)
    parts.append((3, occ.addBox(0, -3.175, zc - 3.175, flange, 6.35, 6.35)))
    for y in (-2.77, 2.77):
        parts.append((3, occ.addBox(-3.81, y - 0.405, 0.0, 3.81, 0.81, 1.02)))
        parts.append((3, occ.addBox(-3.81, y - 0.405, -1.73 - 1.07, 3.81, 0.81, 1.07)))
    parts.append((3, occ.addCylinder(-3.81, 0, zc, 3.81 + 0.2, 0, 0, 0.38)))
    occ.synchronize()
    return parts, (0, 0.0, zc, flange), "the Samtec barrel %.2f mm long, %.2f across, made %.2f and %.2f" % (
        x1 - x0, 2 * r, length, od)


def right_angle(lib):
    """Bat Wireless BWSMA-KWE-Z001 from the Molex 73251-2200's barrel."""
    src = os.path.join(lib, "SMA_Molex_73251-2200_Horizontal.step")
    tip, zc0 = 16.51, 6.35                      # the Molex barrel's tip and axis (measured), the barrel along +y
    face, neck, zc, od = 3.0, 2.2, 6.4, 6.2     # Bat Wireless: body face at x = 3, a plain neck, then the thread
    thread = 8.5 - neck
    barrel = piece(src, tip - thread, tip + 0.1, 1)
    r = max_radius(barrel, 1, 0.0, zc0, tip - thread + 0.3, tip - 0.6)
    occ.translate(barrel, 0, -tip, -zc0)                 # the tip at the origin, the axis on z = 0
    occ.rotate(barrel, 0, 0, 0, 0, 0, 1, -math.pi / 2)   # +y to +x
    occ.dilate(barrel, 0, 0, 0, 1.0, od / 2 / r, od / 2 / r)
    occ.translate(barrel, face + 8.5, 0, zc)
    parts = list(barrel)
    parts.append((3, occ.addCylinder(face - 0.1, 0, zc, neck + 0.1, 0, 0, 2.65)))
    base = occ.addBox(-3, -3, 0, 6, 6, 1.2)
    band = occ.addBox(-2.8, -2.8, 1.2, 5.6, 5.6, 0.3)
    body = occ.addBox(-3, -3, 1.5, 6, 6, 8.0)
    occ.synchronize()
    faces = gmsh.model.getBoundary([(3, body)], combined=False, oriented=False)
    top = set(gmsh.model.getBoundary(faces, combined=False, oriented=False))      # the body's edges
    edges = []
    for d, t in top:
        bb = gmsh.model.getBoundingBox(1, t)
        if bb[2] > 9.4 and bb[5] > 9.4 and abs(bb[1] - bb[4]) > 5:     # the two top edges along y (rounded, side view)
            edges.append(t)
    body2 = occ.fillet([body], edges, [1.6])
    parts += [(3, base), (3, band)] + body2
    for x in (-2.55, 2.55):
        for y in (-2.55, 2.55):
            parts.append((3, occ.addBox(x - 0.45, y - 0.45, -3.5, 0.9, 0.9, 3.5)))
    parts.append((3, occ.addCylinder(0, 0, -3.5, 0, 0, 3.5 + 0.1, 0.45)))
    occ.synchronize()
    return parts, (0, 0.0, zc, face + neck), "the Molex thread %.2f across, made %.2f; %d top edges rounded" % (
        2 * r, od, len(edges))


def write_wrl(path, axis_info):
    """The meshed surfaces as VRML 2.0 in KiCad's units (0.1 inch): gold, and the PTFE face in the barrel's mouth
    white (a flat ring across the axis, inside the barrel, between the pin and the bore)."""
    _, ay, az, xin = axis_info
    gmsh.option.setNumber("Mesh.MeshSizeMax", 0.6)
    gmsh.option.setNumber("Mesh.MeshSizeMin", 0.02)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 16)
    gmsh.model.mesh.generate(2)
    u = 1 / 2.54
    shapes = {GOLD: ([], []), PTFE: ([], [])}
    ntri = 0
    for d, t in gmsh.model.getEntities(2):
        tags, xyz, _ = gmsh.model.mesh.getNodes(2, t, includeBoundary=True)
        pos = {int(n): (xyz[3 * i], xyz[3 * i + 1], xyz[3 * i + 2]) for i, n in enumerate(tags)}
        et, _, nodes = gmsh.model.mesh.getElements(2, t)
        if not len(et):
            continue
        tri = [tuple(int(n) for n in nodes[0][k:k + 3]) for k in range(0, len(nodes[0]), 3)]
        cx = sum(p[0] for p in pos.values()) / len(pos)
        rr = [math.hypot(p[1] - ay, p[2] - az) for p in pos.values()]
        xs = [p[0] for p in pos.values()]
        flat = max(xs) - min(xs) < 0.05                 # a face across the axis
        col = PTFE if cx > xin and flat and 0.3 < min(rr) and max(rr) < 2.45 else GOLD
        pts, faces = shapes[col]
        index = {}
        for n, p in pos.items():
            index[n] = len(pts)
            pts.append(p)
        faces += [(index[a], index[b], index[c]) for a, b, c in tri]
        ntri += len(tri)
    out = ["#VRML V2.0 utf8", "# tools/sma_models.py: derived from KiCad's library models (CC-BY-SA 4.0); see README.md"]
    for col, (pts, faces) in shapes.items():
        if not faces:
            continue
        out.append("Shape { appearance Appearance { material Material { diffuseColor %.3f %.3f %.3f "
                   "specularColor 0.30 0.27 0.20 shininess 0.4 } }" % col)
        out.append("geometry IndexedFaceSet { solid FALSE creaseAngle 0.6 coord Coordinate { point [")
        out.append(",\n".join("%.4f %.4f %.4f" % (x * u, y * u, z * u) for x, y, z in pts))
        out.append("] } coordIndex [")
        out.append(",\n".join("%d %d %d -1" % f for f in faces))
        out.append("] } }")
    open(path, "w").write("\n".join(out) + "\n")
    gmsh.model.mesh.clear()
    return ntri


def main():
    global occ
    lib = share3d()
    os.makedirs(OUT, exist_ok=True)
    for name, make in (("SMA_EndLaunch_Amphenol_132322", end_launch), ("SMA_BWSMA-KWE-Z001", right_angle)):
        gmsh.initialize()
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add(name)
        occ = gmsh.model.occ
        parts, axis_info, note = make(lib)
        gmsh.model.removeEntities([e for e in gmsh.model.getEntities(3) if e not in parts], recursive=True)
        occ.synchronize()
        bb = gmsh.model.getBoundingBox(-1, -1)
        gmsh.write(os.path.join(OUT, name + ".step"))
        n = write_wrl(os.path.join(OUT, name + ".wrl"), axis_info)
        gmsh.finalize()
        print("sma_models: %s: %s; x %.2f..%.2f, y %.2f..%.2f, z %.2f..%.2f mm; %d triangles" % (
            name, note, bb[0], bb[3], bb[1], bb[4], bb[2], bb[5], n))


if __name__ == "__main__":
    if os.nice(0) < 19:
        os.nice(19 - os.nice(0))
    main()
