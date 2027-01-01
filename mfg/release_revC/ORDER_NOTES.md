# Ordering rev C from JLCPCB: the options to set

**This is rev C, on `main`.** Rev B is a potential release since 2026-12-26 and stays as it is: its order files are in `mfg/revB-potential-release-2026-12-26/`, with its own copy of these notes, and the git tag `revB-potential-release-2026-12-26` marks the commit they belong to. Rev C's order files are in `mfg/release_revC/`. The stock and prices below were asked for rev B on 2026-12-24; `CODE_CHECK.txt` and the top of `FABRICATION_NOTES.txt` have rev C's own, of the day they were written.

The release (`python3 mfg/make_release.py`, or `tools/final_checks.py` which runs it) writes the Gerbers and drill
files, the BOM, the placement list and `PLACEMENT_CHECKS.txt` into `mfg/release_revC/`, and copies this file there.
Beside them, from JLCPCB's own records of each part (`mfg/release_checks.py`): `FOOTPRINT_CHECK.txt` (their land
pattern against our footprint: a hole the board lacks stops the release) and `CODE_CHECK.txt` (each code's value,
maker's number, package and stock). The CPL's rotations are simulated: JLCPCB's drawing of every part of three or
more pads, placed as the CPL says, must land on our pads pin for pin, on both sides.

**At the order, follow `mfg/release_revC/FABRICATION_NOTES.txt`** (since 2026-12-24): JLCPCB's form line by line, both remarks ready to paste, the three files to
upload, the parts that are short or thin that hour. The release writes it from the board file and fails without it, or when it does not
follow the form (`mfg/order_form.py`). This page gives the reasons.

What the order page asks, and what this board needs:

## The board

| option | set to | why |
|---|---|---|
| layers | 8 | `gen/stack.py`: F / GND / signals / GND / supplies / signals / GND / B |
| dimensions | 213 x 68.5 mm (rev B: 168 x 68.5) | the Gerbers' outline |
| thickness | 1.6 mm; the PCB remark asks for 1.45 to 1.70 mm finished at the right edge | the FMC standard's module thickness; the end-launch SMAs' slot (Amphenol 132322) is 1.73 mm by its drawing, +-0.20 mm, and JLCPCB's +-10 % reaches 1.76 (`gen/launch_geom.py`). Within its tolerance a jack could be too narrow for the thickest board: each is measured and tried on dry (`JACKS_BY_HAND.txt`) |
| impedance control | yes, stack-up **JLC08161H-7628** (the lines and their targets: `docs/DESIGN_NOTES.md` and `gen/stack.py`; JLCPCB's form asks only for the stack) | every line width was solved on this stack (`sim/pair_xsec.py`, `sim/xsec.py`); a different stack moves every 50 ohm line and every pair; `docs/TO_FETCH.md` item 16: compare JLCPCB's stack-up dialog with `docs/research/JLC_8LAYER_STACK.md` |
| material | FR-4, TG155 or better | the PA's and the regulators' heat |
| outer / inner copper | 1 oz / 0.5 oz | the stack-up's own; the rails' resistance and the lines' widths assume it |
| via covering | **Epoxy filled and capped** | vias stand in pads (`tools/via_in_pad.py` counts them): an open via in a pad draws its solder away (`docs/TO_FETCH.md` item 17: that it is still free on 8 layers) |
| minimum via | 0.25 mm hole, 0.45 mm pad; one via of 0.4 mm in 0.6, at the DC jack's eFuse | `gen/project.py`, `tools/revc_astra_round.py` |
| holes that stay open | every hole and slot of a part. The DC jack J350 has three slots of 0.9 x 3.2 mm, the narrowest | filling is for vias; the PCB remark says so |
| minimum track and space | 0.10 mm and 0.09 mm | `gen/project.py` (JLCPCB's multilayer limit is 0.09) |
| surface finish | ENIG | the QFNs' and the FMC connector's flat pads |
| solder mask | green (any) | none of the board's figures depends on the colour |
| board outline tolerance | standard | the end-launch SMAs' pads reach the routed edge by design (`gen/project.py`'s edge rule) |
| order number on the board | **Remove Mark** | JLCPCB has added none by default since May 2026, and the board carries no "JLCJLCJLCJLC" text |
| 4-wire Kelvin test | yes | 8 layers of filled vias: an open or a short inside is found before assembly |

## Assembly

| option | set to | why |
|---|---|---|
| assembly side | both sides | 526 of the 1095 parts JLCPCB places are on the back, the FMC connector among them |
| fiducials | the board's own three on each side: top at 3, 3; 3, 65.5; 156, 27 mm from its top-left corner (as seen from the top); back at 3, 3; 3, 65.5; 159.5, 12 (`gen/floorplan.py` FIDUCIALS_B, moved 48 mm by `bx()` when the board grew; these notes said 111.5 until 2026-12-16: design review round 1, Kimi K3.1 Pro's E5-1) | the back carries 526 parts |
| panel and edge rails | added by JLCPCB, **on the two long edges only, held by tabs, no V-cut** | the outline is a T, 213 x 68.5 mm: a tongue, 45 mm long, stands out of the right short edge at y 13.5 to 55. The pads of the five end-launch jacks reach the edges at x 168 (J1300, J1350) and x 213 (J1615, J1616, J1617). Copper stands 0.30 mm in from the long edges on all eight layers, and [JLCPCB asks 0.4 mm](https://jlcpcb.com/blog/v-cut-panelization-standards) between copper and the middle of a V-cut |
| stencil | 0.12 mm, or 0.15 mm if offered for the FMC connector | Samtec asks for a 0.15 mm stencil for the connector; the 0.5 mm QFNs prefer 0.12 (`docs/TO_FETCH.md` item 10: ask JLCPCB). The form's "Special stencil" stays at No: it means a stencil shipped to the buyer. The form has no line for the thickness, and the 200 characters of the assembly remark are full: JLCPCB chooses it |
| reflow | nitrogen, if offered | Samtec "strongly recommends" it for the connector (`docs/TO_FETCH.md` item 10) |
| parts | all in stock on 2026-12-24, four of them barely: bought first (**What to buy first**, below). Two are short and have a stand-in on the same pads that the release puts into the BOM by itself (`mfg/stand_ins.json`): TCA9511ADGKR for the TCA4307, MX1025D for the LMG1025-Q1. **Jason confirms both at the order** | |
| X-ray inspection | yes | the FMC connector (Samtec ASP-134604-01) and the QFNs |
| confirm parts placement | yes, and read `PLACEMENT_CHECKS.txt` against JLCPCB's preview before paying | every footprint whose rotation no earlier board's preview confirmed is listed there |
| parts bought first | **two. U850, the receiver's mixer ADL5380ACPZ-R7** (C579152): JLCPCB had 0 free on 2026-12-28; 3 of it by Global Sourcing, or from Digi-Key and sent in. **Y1510, the station clock's oscillator, a Si549: 549BACB001937ACG** (C17333112; since 2026-12-28 the kind that distributors stock, no longer one made to order). JLCPCB has none on its shelf: ask its Global Sourcing for 3 of it too, two for two boards and one spare; if it has none to offer, buy them from a distributor and send them in. It starts at 125 MHz at an I2C address that no public page gives; the bring-up program finds it and sets 250 MHz. Its enable is pad 1, active low, which the board leaves open: 50 kohm in the part hold it on. **One made to order (`549BACC` + six digits + `ACG`, enable on pad 2, active high) fits as well,** with nothing changed. The board is not ordered before both have arrived there. | |
| through-hole parts | soldered by JLCPCB | the DC jack, the SMAs and the fan's pin header J1400 (Prompt 63). The fan itself is not on the BOM: a 60 to 80 mm 12 V PC fan, bought separately |
| the five end-launch SMAs | **not in the order**: JLCPCB had one on 2026-12-24, ten are needed for two boards. Buy twelve Amphenol RF 132322 elsewhere (two spare) and solder them by hand (`mfg/release_revC/JACKS_BY_HAND.txt`): centre pin and both top legs on the top, both bottom legs on the bottom. Their lands carry no paste. When JLCPCB has them again: `JACKS_BY_HAND = False` in `gen/board_info.py`, and the remark that they clamp the edge | the good jack, not a worse one |
| the end launches in the preview | they are not there: two empty places at the short edge, three at the tongue's end | |

## Hardware not from JLCPCB

To buy with the order, for each module (`docs/BRINGUP.md` section 2):

| what | how many | for |
|---|---|---|
| M2.5 x 10 mm hex standoffs, female-female, 5 mm across flats at most | 4, if the carrier's FMC site has none | the FMC's four holes (the standard's 10 mm stack) |
| M2.5 male-female hex standoffs in a few lengths (5, 6, 8, 10 mm), and M2.5 washers | enough to build five posts of the measured length | the overhang's five holes (H5, H6 at the main board's edge, H7 in the middle, H8, H9 on the tongue) to the base plate: the length depends on the carrier |
| M2.5 x 5 or 6 mm screws, pan or socket head | 18 | the nine holes, top and bottom |
| a flat base plate, larger than the carrier and the module | 1 per bench station | the carrier and the module's far end on one surface |
| a 60 to 80 mm 12 V PC fan | 1 | J1400 (Prompt 63) |
| 1 uH 1008 inductors, 0.6 A or more (FTC252012S1R0MBCA, LCSC C5832370, as L1351) | 2 or 3 spare | L1301, the transmit feed's choke, is not fitted (Prompt 108): solder one on to put DC up the transmit coax (DESIGN_NOTES 19.11) |

## What to buy first

**Jason bought the scarce parts on 2026-12-30, about 10:35,** for this card and the others in one purchase (`~/pcbs/GLOBAL_SOURCING.md` has whose is whose). This card's share, for two boards:

| from | parts | state |
|---|---|---|
| **pre-order** | 3 of 549BACB001937ACG | **JLCPCB can get it, and asked Jason on 2026-12-31 whether to go on:** 19 working days, to about January 28, and a tariff on top if the parts prove to be made in the USA; the price would then be agreed anew |
| **pre-order** | 3 ADL5380ACPZ-R7 | **not certain yet** (2026-12-31); what JLCPCB cannot buy it refunds |
| JLCPCB's shelf | 32 TLV3801DSGR, 6 MC100EP52DG, 5 HHM1907B1, 23 YC124-FR-0768RL, 3 each of LMK1D1204RGTR, LTC5510IUF#TRPBF, NB7L1008MNTXG, CDCLVD1204RGTR | in the library as soon as they are paid |

1. **Still to buy: twelve Amphenol RF 132322** from Digi-Key, the jacks that are soldered by hand (2. below).
2. **When both pre-ordered parts are booked in:** the release is made again that day (`python3 mfg/make_release.py`; it knows what is in the library, `BOUGHT` in `gen/board_info.py`), then the order.
3. **On the order's BOM page, take these ten lines from "My parts lib", and no more than this card's share.** Other boards' pieces of the same numbers lie there too. One part number comes from one source: the five baluns from the shelf do not mix with the 80 pre-ordered for DroneSAR.
4. **No spare** of the comparators (32 of 32) and of the MC100EP52 (6 of 6).
5. **If a pre-order fails:** the part is bought elsewhere and sent in; `~/pcbs/CONSIGNMENT.md` has the sellers, the other Si549 numbers that fit, and why there is no good substitute. Without the ADL5380 there is no receiver. **Without the oscillator the boards can be ordered all the same,** and it is soldered on later: the card is then the radio without its station clock (`docs/REVC_PLAN.md`, section 5).

**What follows is how these parts were chosen and what they cost and had in stock before the purchase.**

Stock below: JLCPCB on 2026-12-29 at 13:16, Digi-Key's page for the ADL5380 the same day; its other rows are of 2026-12-24, 22:19. "Free" is what an order can still take, the smaller of `stockCount` and `canPresaleNumber`.

**1. Into the JLCPCB library: done on 2026-12-30.** Without the first three the board cannot be built as drawn, and nothing else fits their places.

| code | part | where | placed on two boards | buy | free | each | sum |
|---|---|---|---:|---:|---:|---:|---:|
| C3658765 | TLV3801DSGR | the 16 comparators of a board | 32 | **32** | 996 | $3.27 | $104.73 |
| C579152 | ADL5380ACPZ-R7: **one left, so by Global Sourcing, or from Digi-Key** (point 3) | U850 | 2 | **3** | 1 | $17.96 at Digi-Key | $53.88 |
| C17333112 | 549BACB001937ACG, the Si549: by Global Sourcing, or from Mouser (about $36, 230 to 1,012 there by search results of unknown age, 2026-12-28) | Y1510 | 2 | **3** | 0 | about $36 | about $108 |
| C531388 | HHM1907B1 | T850 | 2 | **5** | 6 | $0.14 | $0.72 |
| C728752 | YC124-FR-0768RL | RN700, RN701, RN720, RN721 | 8 | **20** | 31 | $0.0075 | $0.15 |
| C603229 | MC100EP52DG: 28 free at 18:00, 38 at 13:16, and ECP5-white-rabbit takes 6 from the same shelf | U1530, U1540, U1550 | 6 | **6** | 28 | $9.87 | $59.22 |
| C2985730 | LMK1D1204RGTR: 224 free on December 26, 24 on the 30th; three boards want it | U1520 | 2 | **3** | 24 | $6.15 | $18.45 |
| C688646 | LTC5510IUF#TRPBF | U1720 | 2 | **3** | 18 | $10.45 | $31.35 |
| C899920 | NB7L1008MNTXG | U1670 | 2 | **3** | 33 | $10.72 | $32.17 |
| C485561 | CDCLVD1204RGTR: 59 free on the 29th, 51 on the 30th | U640 | 2 | **3** | 51 | $3.87 | $11.60 |

Together about $420 (JLCPCB's at the prices of 2026-12-29 and 30; its catalogue has the ADL5380 at $23.33 and the oscillator at $56.23, which would make it about $500). The third piece of a chip is a spare of our choice; JLCPCB asks for none. *Why the comparators now, with 996 free:* only 35 were free from December 24 to 28, and nothing else fits. *Why 5 baluns for 2 places:* JLCPCB counts 2 more as lost on the feeder and loads no fewer than 5. The resistor arrays likewise: 8, 6 lost, 20 at the least. SMF20A (D351: C353298 since 2026-12-31, the one that the sister boards take; C41411782 before, 37 free for 2) is bought with the order.

**2. From Digi-Key: twelve Amphenol RF 132322** (ACX1652-ND), the jacks that are soldered by hand: ten for two boards and two spare. 2,918 in stock on 2026-12-24; ten cost $89.18, singles $10.49.

**3. A second source for the scarce ones,** should JLCPCB's be gone, or for another board that wants the same parts:

| part | Digi-Key's stock | price | for this order |
|---|---:|---|---|
| [TLV3801DSGR](https://www.digikey.com/en/products/detail/texas-instruments/TLV3801DSGR/15904201) | 6,948 | $5.20; from 10, $3.96; from 25, $3.66 | 32 for $117.12 |
| [ADL5380ACPZ-R7](https://www.digikey.com/en/products/detail/analog-devices-inc/ADL5380ACPZ-R7/2107486) | 4,097 | $17.96; from 10, $14.27 | 3 for $53.88 |
| [HHM1907B1](https://www.digikey.com/en/products/detail/tdk/HHM1907B1/2342075) | 9,435 | $0.32; from 10, $0.22 | 10 for $2.23 |
| [132322](https://www.digikey.com/en/products/detail/amphenol-rf/132322/2181040) | 2,918 | $10.49; from 10, $8.92 | 12 for $107.04 |

- One part number cannot come from two sources in one order: all 32 comparators from JLCPCB, or all 32 sent in.
- *Sent in to JLCPCB (consigned; their help page):* they look at the request within two working days; the parts go to their Hong Kong warehouse; the handling is 2 % of the value and at least $10 a shipment, with
  import duty and a refundable 13 % VAT deposit on top. How long until a part can be used is not stated.
- **What this order leaves at JLCPCB:** 1 HHM1907B1. Whoever comes second buys at Digi-Key and sends in.
- *No other comparator fits the TLV3801's pads:* only the same chip under two more numbers, TLV3801DSGT (C3658966, 0 free) and the automotive TLV3801QDSGRQ1 (C6285513, 1 listed; its sheet was not read). In TI's
  data sheet the TLV3811 is a 6-ball package and the TLV3802 a double. Other makers were not searched.

## Before paying

- **The release is written again on the day of the order** (`python3 mfg/make_release.py`, a few minutes): stock changes by the hour, and it stops when a part ran short.
- **Three files are uploaded, all with `_revC_` in the name.** Nothing of another board lies beside them in `mfg/release_revC/` any more (until 2026-12-24 the shorter rev A's files did).
- **The scarce parts are in the library** (the section above), the two pre-ordered ones booked in.
- **The amplifier U860, U870 is the THS4541QRGTRQ1 (C2868716), 3 x 3 mm,** since 2026-12-24 (DESIGN_NOTES 19.16, 19.19): 4 needed, 3199 free. The 2 x 2 mm THS4541IRUNR of the first version does not fit this board.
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
  nothing else in stock reaches 5.8 GHz. Also short: the THS4541IRUNR (50; the first version's amplifier), the FMC connector (42), the PMA3-83MP+ (45) (mfg/cost_estimate.py,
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
