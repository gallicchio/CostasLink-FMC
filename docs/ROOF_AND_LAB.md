# Roof and lab: where the boards go at each station

Jason, 2026-11-25 (Prompt 2): some boards can sit on the roof beside the antennas. The stations with quantum optics
(the prover and verifier 0) need a way to get signals between the lab and the roof over 10 or 20 m of cable: the
boards at the antennas with the Pockels and detector signals making the journey, or a radio head (LNA, PA, perhaps a
T/R switch) at the antenna with the board in the lab, or some other split. Latency is to be minimized, so probably no
transceivers and no fibre.

This follows `~/pcbs/CostasLink-PYNQ-Z2/docs/REVB_DESIGN_SPACE.md` section 4.3 and `TRANSCEIVER_LATENCY.md` section 9,
which compared the same splits for a 30 m run and chose RF over coax. It adds the shorter runs, what the choice asks
of this module, and one fact that changes the first experiments: at campus distances the link has enough margin to
run **bare coax, with nothing on the roof but the antennas**.

Labels: **measured** (rev A's bench), **data sheet** (cable makers' tables, read 2026-11-25), **est**.

## 1. The answer

| station | where the boards go | between roof and lab |
|---|---|---|
| verifiers 1 and 2 (no optics) | **at the antennas**: carrier and modules in a box on the roof | power and Ethernet |
| the prover and verifier 0 (optics in the lab) | **in the lab**, beside the Pockels cells and detectors | **two low-loss foam coax per link**, carrying RF. Nothing active on the roof at first; an amplifier unit at the mast when a link's range asks for it |

One module design does both. What it needs for that is in section 5.

## 2. The cable is in the loop whichever signals it carries

The prover's clock runs from the challenge reaching its receive antenna to the answer leaving its transmit antenna.
The basis has to get from the roof to the Pockels cell and the result from the detector back to the roof, so a route
of length L is crossed twice **in every split**. RF, logic pulses and detector pulses all travel at the cable's
speed. The splits differ in what else they add, not in this term.

| cable | speed | loss at 5.8 GHz | round trip, 10 m route | round trip, 20 m route | one-way loss, 10 / 20 m |
|---|---|---|---|---|---|
| free space, for comparison | 3.34 ns/m | | 67 ns | 133 ns | |
| 1/2 in. foam Heliax (LDF4-50A) | 3.79 ns/m (88 %) | 0.20 dB/m | 76 ns | 152 ns | 2.0 / 4.0 dB |
| LMR-600 | 3.83 ns/m (87 %) | 0.24 dB/m | 77 ns | 153 ns | 2.4 / 4.8 dB |
| LMR-400 | 3.92 ns/m (85 %) | 0.35 dB/m | 78 ns | 157 ns | 3.5 / 7.1 dB |
| RG-58, RG-223 (solid dielectric) | 5.05 ns/m (66 %) | | **101 ns** | **202 ns** | |
| single-mode fibre | 4.9 ns/m | | 98 ns | 196 ns | plus two transceiver crossings |

(Data sheet. Speeds are the makers' velocity factors; one copy of the LMR-400 sheet says 84 %.)

* **Every metre of route is 7.6 to 7.8 ns of turnaround**, 1.2 m of position. A 20 m route is 150 ns: seven times the
  module's own share (22 to 24 ns, est, with the detector's and the trigger's way). The route's length matters more than anything on the board.
* **The dielectric is a latency choice.** Foam cable is 45 ns faster than RG-58 over a 20 m route, there and back.
  This applies to the trigger and detector cables as much as to the RF ones: no solid-dielectric cable anywhere in
  the loop.
* Fibre is slower than foam coax by 1 ns/m before its transceivers (16 to 64 ns a crossing, measured). It stays out
  of the loop, as Jason expects. It is the right way to bring Ethernet to a roof box.

## 3. The splits

| | A: boards on the roof, pulses on the cables | **B: boards in the lab, RF on the cables** | C: radio on the roof, FPGA in the lab |
|---|---|---|---|
| on the roof | carrier (FPGA, Linux), three modules, power: about 40 W in a box in the sun | antennas; later, perhaps, a small amplifier unit per link, powered up the coax | modules |
| cables, prover | 4 to 8 trigger coax down, 2 to 6 detector coax up, power, Ethernet | **6 coax** (transmit and receive for each of three links) | about 20 pairs a module: comparator outputs down, drive lines up |
| added to the turnaround beyond the cable | nothing | nothing; about 0.5 ns if an amplifier unit is fitted (est) | pair-to-pair skew of nanoseconds over 20 m |
| the radio's noise and power | best: LNA and PA at the antenna | the cable's loss comes off both directions unless amplified at the mast | best |
| the detector's pulse | travels 10 to 20 m before the comparator: slower edge, more timing jitter, unless a small discriminator sits in the lab | **1 to 2 m to the board** | 1 to 2 m |
| what is outdoors, unattended | a computer that can hang, analog thresholds, 40 W of heat, every calibration | **nothing active** (or a sealed amplifier) | the analog radio |
| to service or probe | on the roof | **on the bench** | both places |
| verdict | right where there are no optics | **right where there are optics** | no: the skew alone rules it out |

**Why B for the prover and verifier 0.** The latency is the same as A's to within a nanosecond. B keeps everything
that can fail, drift or need a scope indoors, and keeps the detector's pulse short, which is what the SNSPD's timing
is paid for. A's advantage is the radio's link budget, and section 4 shows the budget does not need it at these
distances.

**A stays possible with the same hardware.** The trigger outputs drive 50 ohm cable of any length, and the detector
inputs take a pulse that has come down 20 m. If a site's cable route makes six thick coax impractical, the prover's
box can go up.

**No T/R switch at the antenna.** Every carrier is on all the time, because the far end's loop is locked to it, so a
station receives while it transmits. A switch cannot do that; rev A's passed its own transmitter into its receiver
25 dB down in either state (measured, REVB row 55). The alternatives:

* **one dual-polarized dish per link**, transmit on one polarization and receive on the other, on carriers 500 MHz
  or more apart, with a channel filter ahead of RX ANT (outside the module: rev B has no band filter of its own,
  DESIGN_NOTES 19.3). The 5 to 7 GHz dishes with two ports are built for
  this (`research/BANDS_AND_ANTENNAS.md`). Three dishes at the prover;
* or two dishes per link, as rev A's demonstration used. Six at the prover.

**The channel filter costs time**, and stands in the answer's path (computed 2026-12-29, `sim/concept/NOTES.md` section 7). On a 1 km link with the 3 x 3 grid and carriers 500 MHz apart, dishes 50 dB
apart from each other need a filter of 25 dB, which adds 1.8 ns to the card's 11.9. With 900 MHz between the carriers 10 dB do, and add 0.6; with 60 dB between the dishes as well, no filter is
needed. So choose the carriers far apart, buy the isolation in the antennas, and measure it in place first. **Under 50 dB between the antennas** the transmitter's own noise costs the receiver more than 1 dB, and no filter ahead of RX ANT can help.

Either way, two coax per link. One coax per link is possible with a frequency diplexer at each end, at the cost of
the diplexers' delay (a nanosecond or two each for a wide split, est) and a fixed channel plan. Not at first.

## 4. Bare coax first

With +20 dBm peak at the module and 24 dBi dishes, rev A's budget gave about -42 dBm at 1 km (REVB_DESIGN_SPACE 1),
some 45 dB over the noise of a 200 MHz arm (est). Putting the module in the lab takes the cable's loss off twice:
once from the transmitted power, once from the received signal ahead of the LNA.

| route | cable | lost from the link, both ends of one direction | margin left at 1 km | at 300 m |
|---|---|---|---|---|
| 10 m | LMR-400 | 7 dB | 38 dB | 48 dB |
| 20 m | LMR-600 | 9.6 dB | 35 dB | 46 dB |
| 20 m | LMR-400 | 14 dB | 31 dB | 41 dB |

(If only one end of the link is a lab station, half of this. For one false event an hour the 5 x 5 grid needs 36.2 dB
and the 3 x 3 32.1 dB, computed 2026-12-28, `sim/concept/NOTES.md`; until then this page had 34 and 30. **These are the
grid's peak**, the transmitter's +20 dBm, over the noise in 200 MHz. The idle is 6.9 dB under the peak on the 3 x 3 grid and
11.0 dB on the 5 x 5, so at the idle both grids need 25.2 dB. The README's lab example gives the idle's ratio, 38 dB: that is
to be set against 25, not against 30 or 32, and leaves 13 dB. These needs hold from 0.6 ns of settling delay in the logic: with 1 ns they are 1.2 dB lower, with 2 ns 2.4,
and with none 0.8 dB higher.)

* **Inside about 300 m, bare coax carries even the 5 x 5 grid** with 20 m of LMR-400: 41 dB against 36, 5 dB to spare.
* **At 1 km, 20 m of LMR-400 is 1 dB short of what the 3 x 3 needs**: use LMR-600 (3 dB to spare) or Heliax, or fit the mast unit.
* **The cable makes an echo of its own**, which the loss above does not show (2026-12-29, computed: `sim/concept/cable_echo.py`). The card returns a little of what comes down the cable, the antenna returns a little of
  that, and a copy of every message arrives one round trip late; the sending end makes another. With 14 dB of return loss at the antennas (the lab's grids measure 12 to 16), LMR-400 of the same length at both ends, and the two copies in step, at 5.8 GHz:

  | cable at each end | the copies together, at most | 3 x 3 grid, thresholds set on the idle | 5 x 5 |
  |---|---|---|---|
  | 0.3 to 3 m | -18 to -20 dB | yes | **no** |
  | 10 m | -25 dB | yes | yes |
  | 20 m | -32 dB | yes | yes |

  An antenna of 20 dB takes 6 dB off each line. The two cures of `sim/concept/NOTES.md` section 5 (thresholds set on received messages, silence after an answer) make all of these harmless. **So measure the antennas at the end of their cables before buying four alike**, and
  either put the module right at the dish (under 5 cm between them, the copy is too early to matter) or do not fear a long cable for its echo: its loss is what costs.
* **The mast unit** is then an option the range triggers, not a prerequisite: a PA and an LNA on a small board in a
  sealed box at the dish, powered up the coax by the module, no control lines (REVB_DESIGN_SPACE 4.3). It restores
  the whole loss. It is a second, small RF board, designed after the module works.

**Range, with 6 dB held back** for pointing, Fresnel-zone clearance and weather (2026-11-26; computed again 2026-12-28 with the needs above).
Each distance below is where the signal to noise, 45 dB at 1 km before cables less 20 log(d / 1 km) and the cables'
loss, falls to the grid's need plus the reserve:

| set-up, the same at both ends | cable lost | 3 x 3 (32.1 + 6 dB) | 5 x 5 (36.2 + 6 dB) |
|---|---|---|---|
| module at the dish, 1 m of cable, no amplifiers | 0.7 dB | 2.0 km | 1.3 km |
| module in the lab, 20 m of LMR-400 | 14 dB | 0.44 km | 0.28 km |
| module in the lab, 20 m of LMR-600 | 9.6 dB | 0.73 km | 0.46 km |
| a mast unit (PA +20 dBm, LNA) at each dish | 0.7 dB | 2.0 km | 1.3 km |
| a mast unit with a +27 dBm PA | 0.7 dB, +7 dB | 4.6 km | 2.8 km |
| a mast unit with a +30 dBm PA | 0.7 dB, +10 dB | 6.5 km | 4.0 km |

**The lab's own grids are weaker than their label** (measured with rev A in October and November; `sim/concept/measured_air.py`): 39 to 44 dB for the pair, where this table has 44.7 (48 less 3.3 for connectors, pointing and polarisation). With them take
0.55 to 0.95 of each distance: 1.1 to 1.9 km for the bare module on the 3 x 3 grid. Peak them on the received level before believing a range. A wave spends 1.6 ns in each of them between mirror and plug, and they make a copy of every message 2.1 ns late and
14 dB down: use both cures with them, thresholds set on received messages and silence after an answer.

**At 3 km (Jason's aim) on the 3 x 3 grid**: the bare module is 3.3 dB short; a +27 dBm mast PA and an LNA leave
3.7 dB to spare (+30 dBm, 6.7 dB). Without the reserve every range doubles. Dish gain counts twice: 30 dBi dishes
(about 0.7 m) in place of 24 dBi add 12 dB, the bare module then reaching about 8 km. The 45 dB checks from first
principles: 107.7 dB of free space at 1 km and 5.8 GHz, +20 dBm and two 24 dBi dishes give -39.7 dBm at the far
jack; 3.3 dB are allowed for connectors, pointing and polarisation, which makes -43 dBm, and 0.7 dB for a metre of
cable at each end (the board's own losses are inside its figures at the jacks); -174 dBm/Hz over 200 MHz with a 3 dB noise figure is -88 dBm. A +27 dBm PA radiates +51 dBm EIRP
from a 24 dBi dish: the licence's question (`docs/TO_FETCH.md` item 8). The module's antenna jacks already carry each
mast unit's DC (10 to 15 V from the DC jack, 0.5 A, switched from software: `docs/DESIGN_NOTES.md` section 14), about
7 W: enough for a +27 to +30 dBm PA and an LNA. Each adds its group delay, a few hundred picoseconds (est), against
7.6 to 7.8 ns per metre of cable it lets the station keep.

**How high above the roof?** (Computed 2026-12-29, `sim/concept/NOTES.md` section 5.) The ground or roof between the dishes sends a copy of every message. Stand both dishes
**sqrt(wavelength x distance) / 2** above the open surface between them, 2.0 m at 300 m, 3.6 m at 1 km, 5.1 m at 2 km: the copy then arrives in step and only 0.09 ns late, and adds 2 to 5 dB. At twice that
height it cancels up to 14 dB. Higher still, or where the ground falls away, it comes nanoseconds late and can look like a second message: set the thresholds on received messages and use
`gateware/fastpath/quiet.v`. If a link is weaker than the budget says, move one dish up or down by a fraction of wavelength x distance / (2 x height), which is 2.6 m at 1 km and 10 m, before anything else.

The same unit is where another band would live. A mast unit with a mixer and a local oscillator turns the module's
3 to 6 GHz ports into an intermediate frequency for 10 GHz or above, and the coax then carries the lower frequency,
where it loses less (`research/BANDS_AND_ANTENNAS.md`).

## 5. What this asks of the module

| # | requirement | why |
|---|---|---|
| 1 | Antenna jacks are SMA, 50 ohm, and each can feed DC up its coax: switched from software, current-limited, its current read back. The static-drain and ESD parts at the jack must not short that DC | a mast amplifier or converter powered up the cable, with no extra wire. Rev A's 6.8 nH shunt to ground at each jack would short it |
| 2 | Footprints to put the 25 MHz reference on the same coax | a mast converter's oscillator locked to the module's, so the link still carries frequency from one station to another |
| 3 | The receiver works with a peak of about -57 dBm (3 x 3 grid; -53 dBm for the 5 x 5) to -3 dBm at its jack, the top with the attenuator up (computed, `sim/circuit/NOTES.md`; until 2026-12-28 this said -75). The bottom is the noise: a weaker peak leaves less than the 32 or 36 dB of section 4. At the top the attenuator must be turned up, 13 dB or more at -15 dBm, or the comparators' input range ends first (`docs/BRINGUP.md` section 3); with it at 31.75 dB the first amplifier compresses at about 0 dBm | an antenna directly; an antenna through 7 dB of cable; a mast LNA's output |
| 4 | The transmitter gives its full linear power at the jack without a mast unit | bare coax |
| 5 | Each trigger output drives 50 ohm cable of 20 m and more to 3 V or more at the far end, edge under 4 ns there | split A; and the BME driver may not sit beside the board in any split |
| 6 | Each detector input takes a pulse that has come through 20 m of cable: threshold steps of a millivolt or less, either polarity | split A |
| 7 | The module runs unattended from -20 to +60 C with every trim automatic | the roof stations; nobody trims a board on a roof |
| 8 | The board reports its own temperatures, currents and lock, and has a hardware watchdog on the carrier | the roof stations |
| 9 | The module's overhang is held: three M2.5 standoffs from its holes H5, H6 and H7 to the box's floor (`docs/BRINGUP.md` section 2) | the 91.5 mm past the carrier carries the jacks; held only at the FMC connector, a cable's pull or a wrench bends the board there |

Not needed on the module: a T/R switch.

## 6. Open

* The actual route lengths at the prover's and verifier 0's buildings, and whether six coax of 10 to 16 mm fit the
  route (`TO_FETCH.md`).
* Lightning and grounding where the coax enters the building: arrestors that pass DC if the mast unit is used.
* Whether verifier 0 needs the low latency at all (it does not: its delays are calibrated out). It could be a roof
  box with its optics signals on long cables. Treating it like the prover keeps one arrangement for both.
