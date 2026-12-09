# The vendor documents on disk

`datasheets/` is not in git: these are other people's copyright. This list says what is there, where each came from
and what it settled, so a fresh clone knows what to fetch again.

## `datasheets/zcu102/` (put there by Jason, 2026-11-25; sorted the same day)

| file | what it is | what it settled |
|---|---|---|
| `ug1182_zcu102_user_guide_v1.7_2023-02.pdf` | AMD UG1182 v1.7, the ZCU102's user guide, 124 pages | the FMC pin tables (read by `tools/fmc_carriers.py` as a third source), how VADJ is chosen, the system controller. **Its text layer clips two cells**: "AG1" for J4's LA16_P and LA22_N, where the board has AG10 and AG11 |
| `zcu102_schematic_rev1.0_0381701_2016-09.pdf` | the board's schematic, HW-Z1-ZCU102 rev 1.0, 87 sheets | LA18 on J4 is on Y8 / Y7. The parts around the FMC sites by reference designator, for the clearance question |
| `ar68050_zcu102_changes_revD_to_rev1.0.pdf` | AMD's answer record 68050, a page saved from the web | **four FMC pairs are on different pins on revision D boards**, which is why Vivado's board file has another answer for LA18 on J4 |
| `forum_zcu102_fmc_la01_cc_not_clock_capable_2016-09.pdf` | an AMD forum thread of 2016 | on the ZCU102 not every "_CC" pair reaches a clock pin, and AMD says a card should be designed with that in mind |
| `xtp426_zcu102_quickstart_2018.pdf` | the kit's quick-start guide, 4 pages | the boot-mode switch and the first power-up |

**Removed on 2026-11-25** (Jason: "Keep what is useful and remove the rest"):

* two byte-identical copies of UG1182 **v1.5** (January 2019). Its 140 FMC pin rows are the same as v1.7's, checked
  by program; v1.7 supersedes it;
* a page saved from Analog Devices' documentation titled "ZCU102 Quickstart": it is the quick start for the
  AD9694-500EBZ, another board, and says nothing about the FMCOMMS5 or FMC spacers. The page that does is
  https://analogdevicesinc.github.io/system-level/solutions/reference-designs/fmcomms5/quickstart/zcu102/

## `datasheets/rf/` (fetched for the simulations and the parts, 2026-11-26)

| file | what it is | what it settled |
|---|---|---|
| `datasheets/rf/osc80/txc_7x_series_cmos_xo_revA_2023-11-27_C5203597.pdf` | TXC 7X series CMOS XO, rev A (2023-11-27): Y690, the ADC's 80 MHz clock (7X80000600). The file LCSC and JLCPCB serve for C5203597 | its pads (1 enable, 2 GND, 3 OUT, 4 VDD) and levels; no ordering table, so 1.8 V / ±50 ppm / −40-105 °C are the listing's |
| `datasheets/rf/sparams/passives/` | Murata SimSurfing S-parameters (LQW15AN, LQW18AN, LQG15HS, GJM, GCM) and Coilcraft 0402CS / 0603CS S-parameters with their SPICE notes (Document 158-1) | the as-laid simulation's passive models; Coilcraft's end just above each part's resonance |
| `datasheets/rf/end_launch/` | End-launch SMA drawings and listings | Amphenol RF 132322 (C42394535) for J1300 and J1350 |

## `datasheets/ibis/` (fetched 2026-12-09)

| file | what it is | what it settled |
|---|---|---|
| `datasheets/ibis/sn74lvc1g17q1.ibs` | TI's IBIS model of the SN74LVC1G17-Q1 (SCEM558.zip from the part's product page; dated 2013-04-29) | the clock drivers' edge and output resistance in `sim/clk_edge.py` (S4): 0.40 ns 20 to 80 % typical at 3.3 V, 13 ohm |

## To fetch

`docs/TO_FETCH.md`. For the ZCU102: AMD's answer record 70045 (the changes from revision 1.0 to 1.1) and the board's
fabrication drawing, which AMD's product page lists and which would give the positions of the tall parts.
