"""The board's identity and paths, in one place (tools/render_pcb.py and the release read it)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "CostasLink-FMC"
TITLE = "CostasLink-FMC"
TAGLINE = "One low-latency 5 to 6 GHz radio link with detector inputs and trigger outputs, on an FMC card"
REV = "A"
DATE = "2026-11-25"
AUTHORS = "Jason Gallicchio and Claude"
LICENCE = "Hardware CERN-OHL-P-2.0, software MIT"
HW = os.path.join(ROOT, "hardware")
PCB = os.path.join(HW, NAME + ".kicad_pcb")
SCH = os.path.join(HW, NAME + ".kicad_sch")
CHECKS = os.path.join(HW, "checks")
RELEASE = os.path.join(ROOT, "mfg", "release")
PCB_LAYERS = 6                          # JLC06161H-7628
