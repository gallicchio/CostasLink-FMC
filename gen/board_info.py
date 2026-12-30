"""The board's identity and paths, in one place (tools/render_pcb.py and the release read it)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "CostasLink-FMC"
TITLE = "CostasLink-FMC"
TAGLINE = "One low-latency 5 to 6 GHz radio link with detector inputs and trigger outputs, on an FMC card"
REV = "C"          # docs/REVC_PLAN.md; rev B is frozen in mfg/revB-potential-release-2026-12-26/; rev A is the earlier board, CostasLink-PYNQ-Z2 (DESIGN_NOTES.md 19)
# The design's date: on the silkscreen first, as the revision people can read (Jason, Prompt 54: the year and month
# matter most, the day need not be exact); the schematic's title blocks take it too. 2026-12-16: the D+2 board,
# 168 mm, routed and repaired (DESIGN_NOTES.md 19.9; 2026-12-09 before); tools/post_fixups.py dates the silkscreen
DATE = "2026-12-29"
# The two antenna jacks (J1300, J1350: Amphenol RF 132322, LCSC C42394535) are bought and soldered by hand: they stay
# out of the BOM and the placement list, and the release writes JACKS_BY_HAND.txt. Set so on 2026-12-24, when JLCPCB had
# one left (337 the day before). False puts them back into the order.
JACKS_BY_HAND = True
# Parts that JLCPCB has not on its shelf, bought before the order through its Global Sourcing or bought by Jason and sent in (consigned): ref -> (maker's
# number, what it is, what to know, JLCPCB's code for it). They stay in the BOM and the placement list; FABRICATION_NOTES.txt says so at its top.
CONSIGNED = {"Y1510": ("549BACB001937ACG", "the station clock's oscillator, Skyworks Si549, the kind that distributors stock",
                       "Three pre-ordered on 2026-12-30; JLCPCB confirms price and delivery by about January 1. ECP5-white-rabbit has five more in the same library. The board also takes a made-to-order 549BACC......ACG (enable on pin 2, active high).", "C17333112"),
             "U850": ("ADL5380ACPZ-R7", "the receiver's I/Q mixer, Analog Devices", "Three pre-ordered on 2026-12-30; JLCPCB confirms price and delivery by about January 1. DroneSAR has five more in the same library.", "C579152")}
# Bought from JLCPCB's shelf ahead of the order, 2026-12-30; they wait in Jason's library there ("My parts lib"), beside other boards' pieces of the same numbers: code -> (this card's share, name).
# The release does not ask the shelf for a part of which this is enough.
BOUGHT = {"C3658765": (32, "TLV3801DSGR"), "C603229": (6, "MC100EP52DG"), "C2985730": (3, "LMK1D1204RGTR"), "C688646": (3, "LTC5510IUF#TRPBF"), "C899920": (3, "NB7L1008MNTXG"),
          "C485561": (3, "CDCLVD1204RGTR"), "C531388": (5, "HHM1907B1"), "C728752": (23, "YC124-FR-0768RL")}
AUTHORS = "Jason Gallicchio and Claude"
DESIGNER = "Jason Gallicchio"
URL = "github.com/gallicchio/CostasLink-FMC"
LICENCE = "Hardware CERN-OHL-P-2.0, software MIT"
HW = os.path.join(ROOT, "hardware")
PCB = os.path.join(HW, NAME + ".kicad_pcb")
SCH = os.path.join(HW, NAME + ".kicad_sch")
CHECKS = os.path.join(HW, "checks")
NETLIST = os.path.join(CHECKS, "netlist.net")     # KiCad's netlist of the drawn schematic (gen/draw.py)
RELEASE = os.path.join(ROOT, "mfg", "release_revC")  # every script takes the folder from here
import stack as _ST                                                     # noqa: E402
PCB_LAYERS = _ST.N                      # gen/stack.py: eight on JLC08161H-7628 (six on JLC06161H-7628 with COSTASLINK_LAYERS=6)
STACKUP = _ST.NAME
