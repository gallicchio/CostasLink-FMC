#!/usr/bin/env python3
"""The KiCad project's design rules and net classes, for JLCPCB's multilayer process (the stack-up is gen/stack.py's:
JLC08161H-7628, eight layers, since 2026-11-26).

    python3 gen/project.py      writes hardware/CostasLink-FMC.kicad_pro (rules, classes) and .kicad_dru

JLCPCB's limits for multilayer boards (as DroneChirp-ECP5's gen/project.py, the same stack-up): track and space
0.09 mm, via 0.15 mm hole in a 0.25 mm pad, hole to hole 0.2 mm. Ours: 0.10 mm signal tracks 0.10 mm apart (since
2026-11-26; 0.15 / 0.127 before, which left no track between two vias 0.8 mm apart), 0.45/0.25 mm vias. The RF class is the 50 ohm grounded coplanar line: 0.29 mm with
a 0.25 mm gap to the pour (DroneChirp-ECP5 sim/rf_lines.py: the same top dielectric, 0.2104 mm of 7628).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import board_info as BI                                                 # noqa: E402
import netclass as copper                                                # noqa: E402

LIMITS = {
    "min_clearance": 0.09, "min_track_width": 0.10, "min_via_diameter": 0.45, "min_through_hole_diameter": 0.25,
    "min_via_annular_width": 0.1, "min_microvia_diameter": 0.3, "min_microvia_drill": 0.1,
    "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25, "min_silk_clearance": 0.0, "min_text_height": 0.6,
    "min_text_thickness": 0.1, "min_copper_edge_clearance": 0.3, "min_connection": 0.0, "min_resolved_spokes": 1,
    "solder_mask_clearance": 0.0, "solder_mask_min_width": 0.0,
    "solder_mask_to_copper_clearance": 0.09,                      # JLCPCB: from an opening to another net's copper; at 0 KiCad does not ask
}
# name, track, clearance, via diameter, via drill, pair width, pair gap
CLASSES = [
    ("Default", 0.10, 0.09, 0.45, 0.25, 0.10, 0.10),     # 0.10 mm tracks 0.10 mm apart (the router's grid leaves 0.10
                                                          # or more; the rule is JLCPCB's six-layer limit, 0.09 mm)
    ("RF", copper.RF_W, 0.2, 0.45, 0.25, copper.RF_W, copper.RF_GAP),
    ("Power", 0.15, 0.09, 0.45, 0.25, 0.4, 0.2),
    # the differential pairs laid by gen/fastpath.py: 0.12 mm tracks 0.20 mm apart inside (0.15 / 0.15 outside)
    ("Pair", 0.12, 0.09, 0.45, 0.25, 0.12, 0.20),
]

DRU = '''(version 1)
# Written by gen/project.py.  Edit that, not this.
# The 50 ohm lines' CPWG gap: the ground pour keeps 0.25 mm from every RF track and pad.
(rule "CPWG gap"
    (constraint clearance (min 0.25mm))
    (condition "A.NetClass == 'RF' && B.Type == 'Zone'"))
# The differential pairs (gen/fastpath.py; sim/pair_xsec.py solves them with no copper beside them): a ground pour on
# a pair's own layer keeps 0.30 mm from its tracks (two gaps: nearer, it lowers the pair's impedance)
(rule "Pair to pour"
    (constraint clearance (min 0.3mm))
    (condition "A.NetClass == 'Pair' && A.Type == 'Track' && B.Type == 'Zone'"))
# The SMA launches: the planes stay 1.35 mm from a through-hole RF pin's 1.3 mm hole on the inner and back layers
# (DroneChirp-ECP5, review B of Prompt 31: a 4 mm antipad)
(rule "SMA launch antipad, inner"
    (constraint hole_clearance (min 1.35mm))
    (condition "A.Pad_Type == 'Through-hole' && A.NetClass == 'RF' && B.Type == 'Zone'")
    (layer inner))
# The end-launch jacks' centre pads run to the routed edge by design (Amphenol 132322's land pattern; CLAUDE_PCB.md
# section 8): no copper-to-edge clearance for those pads alone. Ignored, not set to 0 mm: a pad that ends exactly on
# the edge still "collides" with it at 0 mm, and both jacks were reported on every board since they were end launches
# (2026-11-27). tools/launch_check.py measures these pads in the plotted gerbers.
(rule "End-launch pad at the edge"
    (severity ignore)
    (constraint edge_clearance (min 0mm))
    (condition "A.memberOfFootprint('J1300') || A.memberOfFootprint('J1350') || A.memberOfFootprint('J1615') || A.memberOfFootprint('J1616') || A.memberOfFootprint('J1617') || B.memberOfFootprint('J1300') || B.memberOfFootprint('J1350') || B.memberOfFootprint('J1615') || B.memberOfFootprint('J1616') || B.memberOfFootprint('J1617')"))
# Pad to pad, the land patterns' own spacing: the ADL5380's 0.5 mm pitch leaves 0.15 mm between its RF pins and their
# neighbours, under the RF class's 0.2 mm (which is for lines and the pour)
(rule "Pad to pad"
    (constraint clearance (min 0.127mm))
    (condition "A.Type == 'Pad' && B.Type == 'Pad'"))
# The RF class's vias are on the low-level nets past the 1 kohm taps and on REF IN, never on a 50 ohm path (those are
# on the top alone): they keep 0.15 mm
(rule "RF vias"
    (constraint clearance (min 0.15mm))
    (condition "A.Type == 'Via' && A.NetClass == 'RF'"))
(rule "SMA launch antipad, back"
    (constraint hole_clearance (min 1.35mm))
    (condition "A.Pad_Type == 'Through-hole' && A.NetClass == 'RF' && B.Type == 'Zone'")
    (layer "B.Cu"))
# A mounting hole's foot: the grounded M2.5 standoff on the back (a 5 mm hex, its corners 2.89 mm out) and the screw's
# head or a washer on the top (3.0 mm) bear on the solder mask round each hole (H1 to H7): no other net's copper on the
# outer layers within 3.2 mm of the centre, 0.9 mm from the 4.6 mm pad (gen/routing.py STANDOFF_R). Last, so that it
# wins over "Pad to pad"
(rule "Standoff foot"
    (constraint clearance (min 0.9mm))
    (condition "A.memberOfFootprint('H*') && A.Type == 'Pad'")
    (layer outer))
'''


def write():
    pro = os.path.join(BI.HW, BI.NAME + ".kicad_pro")
    d = json.load(open(pro)) if os.path.exists(pro) else {"meta": {"filename": BI.NAME + ".kicad_pro", "version": 3}}
    # The schematic's inter-sheet references stay off: tried for rev B's audit (CLAUDE_PCB.md, no disappearing
    # labels), they put "[]" beside every name tag that stays on its own sheet (the sheets name wired nets with small
    # global labels) and made 570 pairs of overlapping words on the PDF. Where a net goes is in the sheets' notes.
    drw = d.setdefault("schematic", {}).setdefault("drawing", {})
    drw.update({"intersheets_ref_show": False})
    rules = d.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rules", {})
    rules.update(LIMITS)
    ds = d["board"]["design_settings"]
    ds.setdefault("defaults", {})
    ds["track_widths"] = [0.0, 0.15, 0.2, 0.25, 0.29, 0.4]
    ds["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.45, "drill": 0.25}]
    sev = ds.setdefault("rule_severities", {})
    for k in ("lib_footprint_issues", "lib_footprint_mismatch", "footprint_symbol_mismatch", "silk_overlap",
              "silk_over_copper", "silk_edge_clearance", "text_height", "text_thickness"):
        sev[k] = "ignore"
    classes = []
    for name, tw, cl, vd, vdr, dw, dg in CLASSES:
        classes.append({"name": name, "track_width": tw, "clearance": cl, "via_diameter": vd, "via_drill": vdr,
                        "diff_pair_width": dw, "diff_pair_gap": dg, "diff_pair_via_gap": dg, "bus_width": 12,
                        "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1, "pcb_color": "rgba(0, 0, 0, 0.000)",
                        "schematic_color": "rgba(0, 0, 0, 0.000)", "wire_width": 6, "priority": 2147483647 if name == "Default" else 0})
    pats = [{"netclass": "RF", "pattern": n} for n in sorted(copper.RF_NETS)]
    try:
        model = json.load(open(os.path.join(os.path.dirname(BI.HW), "build", "board_input.json")))
        pair_nets = sorted({n for _, p, q in model["pairs"] for n in (p, q)} | {"DEM_IHI", "DEM_ILO", "DEM_QHI", "DEM_QLO"})
    except (OSError, KeyError):
        pair_nets = []
    pats += [{"netclass": "Pair", "pattern": n} for n in pair_nets]
    d["net_settings"] = {"classes": classes, "meta": {"version": 4}, "net_colors": None,
                         "netclass_assignments": None, "netclass_patterns": pats}
    json.dump(d, open(pro, "w"), indent=2)
    open(os.path.join(BI.HW, BI.NAME + ".kicad_dru"), "w").write(DRU)
    return pro


if __name__ == "__main__":
    print(write())
