# Ordering rev B from JLCPCB: the options to set

The release (`python3 mfg/make_release.py`, or `tools/final_checks.py` which runs it) writes the Gerbers and drill
files, the BOM, the placement list and `PLACEMENT_CHECKS.txt` into `mfg/release/`, and copies this file there.
Beside them, from JLCPCB's own records of each part (`mfg/release_checks.py`): `FOOTPRINT_CHECK.txt` (their land
pattern against our footprint: a hole the board lacks stops the release) and `CODE_CHECK.txt` (each code's value,
maker's number, package and stock). The CPL's rotations are simulated: JLCPCB's drawing of every part of three or
more pads, placed as the CPL says, must land on our pads pin for pin, on both sides.

**At the order, follow `mfg/release/FABRICATION_NOTES.txt`** (since 2026-12-24): JLCPCB's form line by line, both remarks ready to paste, the three files to
upload, the parts that are short or thin that hour. The release writes it from the board file and fails without it, or when it does not
follow the form (`mfg/order_form.py`). This page gives the reasons.

What the order page asks, and what this board needs:

## The board

| option | set to | why |
|---|---|---|
| layers | 8 | `gen/stack.py`: F / GND / signals / GND / supplies / signals / GND / B |
| dimensions | 168 x 68.5 mm (D+2; 120 mm before) | the Gerbers' outline |
| thickness | 1.6 mm; the PCB remark asks for 1.45 to 1.70 mm finished at the right edge | the FMC standard's module thickness; the end-launch SMAs' slot (Amphenol 132322) is 1.73 mm, and JLCPCB's +-10 % reaches 1.76 (`gen/launch_geom.py`) |
| impedance control | yes, stack-up **JLC08161H-7628** (the lines and their targets: `docs/DESIGN_NOTES.md` and `gen/stack.py`; JLCPCB's form asks only for the stack) | every line width was solved on this stack (`sim/pair_xsec.py`, `sim/xsec.py`); a different stack moves every 50 ohm line and every pair; `docs/TO_FETCH.md` item 16: compare JLCPCB's stack-up dialog with `docs/research/JLC_8LAYER_STACK.md` |
| material | FR-4, TG155 or better | the PA's and the regulators' heat |
| outer / inner copper | 1 oz / 0.5 oz | the stack-up's own; the rails' resistance and the lines' widths assume it |
| via covering | **Epoxy filled and capped** | vias stand in pads (`tools/via_in_pad.py` counts them): an open via in a pad draws its solder away (`docs/TO_FETCH.md` item 17: that it is still free on 8 layers) |
| minimum via | 0.25 mm hole, 0.45 mm pad | `gen/project.py` |
| minimum track and space | 0.10 mm and 0.09 mm | `gen/project.py` (JLCPCB's multilayer limit is 0.09) |
| surface finish | ENIG | the QFNs' and the FMC connector's flat pads |
| solder mask | green (any) | none of the board's figures depends on the colour |
| board outline tolerance | standard | the end-launch SMAs' pads reach the routed edge by design (`gen/project.py`'s edge rule) |
| order number on the board | **Remove Mark** | JLCPCB has added none by default since May 2026, and the board carries no "JLCJLCJLCJLC" text |
| 4-wire Kelvin test | yes | 8 layers of filled vias: an open or a short inside is found before assembly |

## Assembly

| option | set to | why |
|---|---|---|
| assembly side | both sides | about 410 of the 830 parts are on the back, the FMC connector among them |
| fiducials | the board's own three on each side: top at 3, 3; 3, 65.5; 156, 27 mm from its top-left corner (as seen from the top); back at 3, 3; 3, 65.5; 159.5, 12 (`gen/floorplan.py` FIDUCIALS_B, moved 48 mm by `bx()` when the board grew; these notes said 111.5 until 2026-12-16: design review round 1, Kimi K3.1 Pro's E5-1) | the back carries about 410 parts |
| panel and edge rails | JLCPCB's choice is fine, but **rails on the two long edges only**, not the front edge | the jacks overhang the front edge by up to 9.7 mm, and the end launches' pads reach it |
| stencil | 0.12 mm, or 0.15 mm if offered for the FMC connector | Samtec asks for a 0.15 mm stencil for the connector; the 0.5 mm QFNs prefer 0.12 (`docs/TO_FETCH.md` item 10: ask JLCPCB). The form's "Special stencil" stays at No: it means a stencil shipped to the buyer. The form has no line for the thickness, and the 200 characters of the assembly remark are full: JLCPCB chooses it |
| reflow | nitrogen, if offered | Samtec "strongly recommends" it for the connector (`docs/TO_FETCH.md` item 10) |
| parts | **THS4541IRUNR (U860, U870) is short** on 2026-12-24: 0 free, 4 needed; buy it first (below). Two others are short and have a stand-in on the same pads that the release puts into the BOM by itself (`mfg/stand_ins.json`): TCA9511ADGKR for the TCA4307, MX1025D for the LMG1025-Q1 | |
| X-ray inspection | yes | the FMC connector (Samtec ASP-134604-01) and the QFNs |
| confirm parts placement | yes, and read `PLACEMENT_CHECKS.txt` against JLCPCB's preview before paying | every footprint whose rotation no earlier board's preview confirmed is listed there |
| consigned parts | none, unless the THS4541 comes that way | |
| through-hole parts | soldered by JLCPCB | the DC jack, the SMAs and the fan's pin header J1400 (Prompt 63). The fan itself is not on the BOM: a 60 to 80 mm 12 V PC fan, bought separately |
| the end-launch SMAs J1300 and J1350 | **not in the order**: JLCPCB has one, four are needed for two boards. Buy six Amphenol RF 132322 elsewhere (two spare) and solder them by hand (`mfg/release/JACKS_BY_HAND.txt`): centre pin and both top legs on the top, both bottom legs on the bottom. Their lands carry no paste. When JLCPCB has them again: `JACKS_BY_HAND = False` in `gen/board_info.py`, and the remark that they clamp the edge | the good jack, not a worse one |
| the end launches in the preview | they are not there: the right short edge has two empty places | |

## Hardware not from JLCPCB

To buy with the order, for each module (`docs/BRINGUP.md` section 2):

| what | how many | for |
|---|---|---|
| M2.5 x 10 mm hex standoffs, female-female, 5 mm across flats at most | 4, if the carrier's FMC site has none | the FMC's four holes (the standard's 10 mm stack) |
| M2.5 male-female hex standoffs in a few lengths (5, 6, 8, 10 mm), and M2.5 washers | enough to build three posts of the measured length | the overhang's three holes (H5, H6 at the far edge, H7 in the middle) to the base plate: the length depends on the carrier |
| M2.5 x 5 or 6 mm screws, pan or socket head | 14 | the seven holes, top and bottom |
| a flat base plate, larger than the carrier and the module | 1 per bench station | the carrier and the module's far end on one surface |
| a 60 to 80 mm 12 V PC fan | 1 | J1400 (Prompt 63) |
| 1 uH 1008 inductors, 0.6 A or more (FTC252012S1R0MBCA, LCSC C5832370, as L1351) | 2 or 3 spare | L1301, the transmit feed's choke, is not fitted (Prompt 108): solder one on to put DC up the transmit coax (DESIGN_NOTES 19.11) |

## Before paying

- **The release is written again on the day of the order** (`python3 mfg/make_release.py`, a few minutes): stock changes by the hour, and it stops when a part ran short.
- **Three files are uploaded, all with `_revB_` in the name.** The `_revA_` files beside them in `mfg/release/` are an older, shorter board (120 mm). Do not upload them.
- **The THS4541IRUNR (C2057378) first.** 0 free on 2026-12-24 (1 in the listing), 4 needed. On the same pads: only THS4541IRUNT (C2876395), the same chip on a small reel, 2 free: enough for one board.
  Everything else in stock has another package: the THS4541QRGTRQ1 (3203 free, 3 x 3 mm) would need both arms laid again. So: JLCPCB's pre-order or global sourcing
  for four THS4541IRUNR or IRUNT, or four from a distributor sent to JLCPCB as consigned parts, and the boards ordered when they lie there.
  - *Elsewhere, asked 2026-12-24.* Digi-Key: IRUNR 0, 3000 expected 2027-02-01, $8.12 each; IRUNT 0, 250 expected 2027-01-11, $9.58 each; the factory's lead time 26 weeks. TI's
    own store and Mouser could not be read. So four parts are in hand in the middle of January at the earliest, if TI's store has none.
  - *Consigned to JLCPCB* (their help page): they look at the request within two working days, the parts go to their Hong Kong warehouse, the handling is 2 % of the
    value and at least $10 a shipment, import duty and a refundable 13 % VAT deposit on top. How long from there until a part can be used is not stated; customs is cleared two
    or three times a week.
  - *JLCPCB's pre-order*: paid in advance, up to 18 days without asking, not to be cancelled after the quotation.
  - **With IRUNT the BOM's line must say so**: its code C2876395 in the place of C2057378, by an entry in `mfg/stand_ins.json` before the release is written. Otherwise JLCPCB looks for the other reel.
  - **The third way needs no waiting:** the branch `amplifier-3x3` carries the same chip in its 3 x 3 mm package, which is in stock (DESIGN_NOTES 19.16). Its release is written, with no part short.
- **Thin on 2026-12-24, 17:28** (free / needed for two boards): ADL5380 3 / 2, balun HHM1907B1 6 / 5, TLV3801 35 / 34, YC124-FR-0768RL 31 / 20. Buying these first with the THS4541 is
  cheap insurance: the board cannot be built without the first three.
- The Gerbers opened in a viewer (KiCad's or JLCPCB's) and looked at layer by layer.
- `PLACEMENT_CHECKS.txt` against the preview: pin 1 of every listed part on the board's pin-1 mark.
- **How the stock went before 2026-12-24**, older figures, kept for the trend (that day: ADL5380 3, PMA3-83MP+ 108):
  The stock of the parts with few left (`CODE_CHECK.txt` lists any short for two boards). The ADL5380 (U850, LCSC
  C579152, ADL5380ACPZ-R7) above all: **none at JLCPCB on 2026-12-08, nor on 2026-12-10** (3 on 2026-12-02, 18 in
  October), and nothing
  else fits its place; two boards need 2. If it is still out at the order: JLCPCB's global sourcing for
  ADL5380ACPZ-R7, or consigned parts (bought from a distributor and sent to JLCPCB before the order), as rev A did for
  its ADI chips (Jason decides at the order). Alternatives searched at JLCPCB on 2026-12-08: the only part for 5 to
  6 GHz in real stock is the HMC525ALC4TR passive I/Q mixer (100, $93), which needs an LO amplifier, about 15 dB more
  gain and the receive section laid again; the LTC5594 (4 in stock) and LTC5586 (2) are as short as the ADL5380, and
  nothing else in stock reaches 5.8 GHz. Also short: the THS4541 (50), the FMC connector (42), the PMA3-83MP+ (45) (mfg/cost_estimate.py,
  2026-12-02). On 2026-12-10 (`tools/jlc_api.py`): the PMA3-83MP+ (U770, C5445183) **13**, falling (33 the day
  before; one a board); the THS4541 42 (two a board); the FMC connector 200.
  On 2026-12-16 (mfg/cost_estimate.py --refresh, the D+2 board): the ADL5380 **10** again; the PMA3-83MP+ **2**,
  the two boards' need exactly; the THS4541 27; the FMC connector 156. Two capacitors of the synthesizers' loop
  filters were short that day (6n8 C0G 2 %, 160p C0G 1 %); they are now C0G 5 % parts in stock (C1518206, 14 638;
  C576706, 8 347), which keep the loops within their margins (DESIGN_NOTES 19.10).
- **If a part runs out before the order.** JLCPCB will not buy a short part inside the assembly order. Each short
  line is bought first, in a parts order of its own from the Parts Manager (Order Parts), and the assembly is
  ordered once it is in their warehouse: a **pre-order** for a part in their library (quoted within 48 hours, bought
  if the supplier can deliver within 18 days), or **global sourcing** by the maker's part number for a part they do
  not list (1 to 3 business days of review, then 9 to 20 business days; a $20 inspection fee a part, and some
  parts pay 3 to 30 % duty). Neither can be cancelled once paid, and leftovers stay with JLCPCB (stored free after a
  pre-order). One part number cannot come from two sources in one order. For the PA (U770) Mini-Circuits
  also sells the PMA3-83MP+ directly and through distributors.
- The identity EEPROM's image ready for first power-up (`docs/FRU_EEPROM.md`).
