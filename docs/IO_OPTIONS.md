# The non-RF inputs and outputs: what could change, and what it costs

Written for a conversation with the optics collaborators (2026-12-15), before anything is redrawn. Jason's choices
for version 1 are in "Version 1" near the end; the sections before it are the background. `OPTICS_IO.md`
describes what is fitted now; `INTERFACES.md` gives every FMC pin.

## Fitted now

| jack | circuit | FMC |
|---|---|---|
| DET A, DET B (dual-threshold detector inputs) | 50 ohm as two 24.9 ohm, which halve the pulse; two TLV3801 comparators per jack (timing and qualifying thresholds from DACs) | two LVDS pairs per jack |
| TRIG 0-3 (single-ended trigger outputs) | LMG1025 on 5 V through 2 ohm: about 4.5 V into 50 ohm | one single-ended pin each |
| 1PPS IN | high impedance, a 5 V tolerant Schmitt buffer (SN74LVC1G17); 50 ohm fitted on request | one single-ended pin |
| REF IN | 50 ohm, AC coupled, Schmitt squarer, to the transmit synthesizer and the carrier's clock pair | the clock pair CLK0 |
| REF OUT | the chosen reference | none |

## The FMC connector is full

The module carries the low-pin-count connector: 34 LA pairs (68 pins) and two clock pairs. **All 68 LA pins are
used.** A high-pin-count connector would add the HA and HB pins, but none of the carriers on the shelf wires them:

| site | LA pairs wired | HA, HB |
|---|---|---|
| ZCU102 J5 (HPC0) | LA00-33 | none (UG1182: "a subset of the full FMC HPC connectivity") |
| ZCU102 J4 (HPC1) | LA00-29 | none |
| ZC706 J37 (HPC) | LA00-33 | none (UG954) |
| ZC706 J5, ZedBoard | LA00-33 (low pin count) | none |

Only a carrier of our own (the Kria carrier) could use HA and HB. The 68 LA pins divide as follows:

| use | pins |
|---|---|
| the radio: window comparators and sign (18), transmit pairs (16), ADC top eight bits (8), serial bus (7), loop hold and transmit enable (2) | 51 |
| the I/O: detector inputs (8), trigger outputs (4), 1 pps (1) | 13 |
| the ADC's low four bits (LA32-33; a module on ZCU102 J4 already does without them) | 4 |

The fast serial bus itself has to stay on the FMC, because the FPGA's carrier loop writes the VCXO's DAC over it.

**How to free more pins, cheapest first:**

1. **Read the ADC at eight bits.** This frees LA32 and LA33: two pairs.
2. **Set the serial bus's device-select address over I2C.** The three address lines move to an I2C expander, and
   the strobe stays on the FMC. That frees LA15. Moving the 1 pps onto a comparator pair and the strobe into the
   1 pps pin's place frees LA16 as well: two pairs.

That gives **10 whole pairs for I/O** on ZCU102 J5, the ZC706 and the ZedBoard:

- four in LA00-16, the challenge leg's FPGA bank, where the trigger outputs belong;
- six in LA17-33, the answer leg's bank, where the detector inputs belong.

ZCU102 J4 has six of them, because it lacks LA30-33. Beyond 10 pairs, something in the radio has to give. A
second kind of card, for I/O alone, is for the Kria carrier only (the last section).

## Inputs: a comparator on every jack

**Which comparator.** The TLV3801 again, already on the board 13 times:

- 225 ps, and 5 ps of dispersion with overdrive;
- LVDS outputs at 1.2 V common mode, in range on every carrier;
- 2 mV of hysteresis.

Faster or dual parts (CML, RSPECL or ECL outputs) need translating before the FPGA and cost more.

**What each input needs:**

- the comparator;
- a DAC channel, through a divider and half an OPA2388;
- two 24.9 ohm, 100 ohm and a clamp;
- about twelve parts besides the jack.

**What limits the count:**

- **DAC channels:** the three DAC60508 have 7 spare channels (17 of 24 are used). That allows 11 detector-style
  comparators in all without a fourth DAC.
- **The -2.5 V rail:** its inverter (LM27761, 250 mA) carries about 12 comparators at 17 mA each.

**As a logic input.** Any of these comparators is a logic input with its threshold at the logic family's midpoint:

- about 1.4 V for TTL;
- 1.65 V for 3.3 V CMOS;
- 0.9 V for 1.8 V CMOS;
- -0.4 V for NIM.

One jack then takes any family, with 225 ps edges instead of a Schmitt buffer's few nanoseconds. Through the 50 ohm
divider, the range at the jack is -2 to +5 V.

**A limit found today.** The TLV3801's sheet recommends at most 1.5 V between its two inputs (recommended operating
conditions; the absolute maximum ratings set no limit). After the halving that is 3 V at the jack between signal
and threshold. A 5 V logic pulse with a 1.4 V threshold is 1.8 V at the pins. The input current stays far under the
10 mA limit, so this is a question of how the part behaves, not of damage. It should be tried on the bench. If it
misbehaves, divide by three instead of two.

### Termination, switched by firmware

**50 ohm, always,** is right for timing inputs (detectors, delay generators, time taggers). A weak CMOS driver still
reads into 50 ohm with the threshold set low. But a 3.3 V output held high into 50 ohm sources 66 mA, more than
most logic is rated for. Sources such as a GPS 1 pps or a microcontroller want no DC load.

**Firmware can switch the termination cheaply, because the switches never carry the fast edge.** Each jack's 50 ohm
returns to a node of its own with capacitors to ground. Small FETs, set from an I2C expander, choose only where the
DC goes.

| mode | jack A's FET to ground | jack B's FET to ground | FET joining the two nodes | what the source sees |
|---|---|---|---|---|
| 50 ohm | on | on | off | 50 ohm on each jack |
| AC terminated | off | off | off | 50 ohm for an edge and no DC load (a series RC: the usual termination of a CMOS line) |
| LVDS | off | off | on | 100 ohm across the pair, its centre at AC ground (split termination) |

The two jacks can be set independently, except that LVDS takes both.

**Cost per pair of jacks:**

- three small FETs and two capacitors;
- two expander lines, on a third expander: both TCA6408A addresses are taken, and a TCA9534 or TCA9555 has eight addresses.

**The catches:**

- Outside the 50 ohm mode, nothing halves the DC level. The range at the jack drops to -1 to +2.5 V, and the clamps
  take anything beyond it.
- In the LVDS mode each comparator sees its own leg against a threshold at the common mode: a pseudo-differential
  receiver. Firmware sets the threshold. Alternatively, one more slow switch ties the threshold to the centre node,
  which sits at the common mode by itself.
  - The overdrive at the pins is 62 to 88 mV for LVDS's 250 to 350 mV, above the 50 mV the sheet's timing is
    given at.
  - Fast common-mode noise is not rejected. That is fine on short coax within one lab.
- A true differential comparison (one comparator, one leg on each input) would need a fast switch at the threshold
  input. It is not worth it.

### Or dedicated LVDS inputs?

| | a switchable pair of single-threshold inputs | a dedicated LVDS input (to the FPGA directly) |
|---|---|---|
| jacks | 2 | 2 |
| FMC pairs | 2 (one carries the signal in LVDS mode) | 1 |
| parts | about 25, plus 3 FETs | ESD protection; the 100 ohm is inside the FPGA (DIFF_TERM, set in the gateware) |
| accepts | two single-ended inputs or one LVDS | LVDS only (0.3-1.425 V common mode, 100-600 mV, on ZCU102) |
| if something wrong is plugged in | the comparator takes it | 3.3 or 5 V reaches a 1.8 V FPGA bank (ZCU102's HP banks) |

A dedicated input costs fewer FMC pins. It saves no board area, because the area is mostly the jacks. If the
collaborators need LVDS for certain, dedicated is better. If not, the switchable pairs keep the choice open.

### The 10 MHz reference

REF IN's front end can become a single-threshold input. Its output should not go to the FMC.

- **The front end, yes.** It gets the same termination: 50 ohm for a GPSDO's sine, AC terminated for a CMOS square
  from a source that wants no DC load. One FET is enough, since it needs no LVDS mode. The threshold comes from a
  DAC: 0 V for a sine, the middle of the swing for a square. Today's Schmitt squarer needs at least +7 dBm of sine;
  a comparator with its threshold at the crossing takes weaker sines and any logic family.
- **Its output, not to the FMC.** The reference is not an event for the FPGA. It feeds the transmit synthesizer
  (through the switch that chooses between the TCXO and REF IN), REF OUT, and the clock buffer that sends it to the
  carrier on CLK0. All of that stays. The change costs a comparator and a DAC channel, but no LA pair.
- **One more part.** The synthesizer wants at least 0.7 V peak to peak (MAX2871 sheet), and one leg of an LVDS
  output gives 0.35 V. An LVDS receiver with a 3.3 V CMOS output takes the place of today's Schmitt buffer, U650.
- **Jitter.** A +7 dBm sine at 10 MHz crosses zero at 45 mV/ns, or 22 mV/ns after the halving. Each 10 uV of noise
  on the threshold moves the edge 0.5 ps, and the threshold is filtered. A comparator is the usual way to square a
  reference.
- **The 1.5 V limit.** A +13 dBm sine is 1.41 V peak at the pins against a 0 V threshold: just inside.
- **Layout.** The jack is at the front edge by the synthesizers. The +-2.5 V rails, which only the detector inputs
  use now, would have to reach it.

## Outputs

Choosing by firmware between single-ended and LVDS on the same pair of jacks is **hard**, unlike the inputs. Here the
edge itself must pass through whatever does the choosing:

- the LMG1025 has no off state (it always pulls high or low);
- a selector between two drivers would sit in a 650 ps, 90 mA path.

The ways to get LVDS out:

1. **Separate jacks for LVDS outputs (recommended).** An FPGA LVDS pair goes to two jacks through ESD protection.
   The far end terminates it with 100 ohm; a 100 ohm footprint at our end helps on long cables. Each output costs one
   FMC pair and no active parts.
2. **An assembly option.** Each pair of jacks has footprints for both paths, chosen with 0402 links: no firmware
   choice, and both footprints take room.
3. **A DC-to-GHz relay or MEMS switch per jack.** Expensive and larger, with slower edges. Not recommended.

The single-ended termination is a resistor choice:

- 2 ohm (fitted) for a far end terminated in 50 ohm;
- 47 ohm for an unterminated far end.

A FET across a 47 ohm series resistor could switch it, but the FET's inductance would sit in the edge. Keep it a
resistor swap.

## Configurations that fill the connector

Each uses 10 pairs on ZCU102 J5, the ZC706 and the ZedBoard, after both steps above. A single-threshold input is
one comparator with the switchable termination. In B to E, REF IN's front end is a single-threshold input too, but
its output stays in the clock tree (above): it adds a comparator and no FMC pair. REF OUT is unchanged.

| | single-ended trigger outputs | dual-threshold detector inputs | single-threshold inputs (to the FMC) | LVDS outputs | FMC pairs | jacks | comparators | missing on ZCU102 J4 (LA30-33) |
|---|---|---|---|---|---|---|---|---|
| now | 4 | 2 | 0 (1 pps on a buffer) | 0 | 6.5 | 7 | 4 | the qualifying thresholds |
| B: more of the same | 4 | 2 | 4 | 0 | 10 | 10 | 9 | the qualifying thresholds, 2 single-threshold inputs |
| C: every input single-threshold | 4 | 0 | 8 (four switchable pairs) | 0 | 10 | 12 | 9 | 4 single-threshold inputs |
| D: with LVDS out | 4 | 2 | 2 | 2 | 10 | 12 | 7 | the qualifying thresholds, the 2 LVDS outputs |
| E: more trigger outputs | 8 | 2 | 2 | 0 | 10 | 12 | 7 | the qualifying thresholds, 2 single-threshold inputs (the 1 pps among them) |

- Jacks are those of this table; REF IN and REF OUT are not counted. Comparators include REF IN's in B to E.
- In B to E the 1 pps is one of the single-threshold inputs, because step 2 gives its pin to the strobe.
- In C the detectors are single-threshold inputs and lose their qualifying threshold.
- Every column stays within the 11 comparators the spare DAC channels allow.
- In every column the trigger outputs stay in the challenge leg's bank and the detector inputs in the answer leg's.
- On ZCU102 J4 the four pairs on LA30-33 are missing, so they carry only extras (the last column). Everything a
  card must have goes on the six pairs every site wires: LA06, LA10, LA15, LA16, LA17 and LA18.
- Twelve vertical SMAs on the present 16 mm grid need twice the area the six now take. A denser layout means a
  10 mm pitch (room for the wrench), or MMCX or SMP jacks.

## Two identical cards on one carrier

Jason's plan (2026-12-15): two identical radio cards, one per radio link, on the ZCU102 and the ZC706. The ZedBoard
has one FMC site. A second kind of card is something he would consider only on the Kria carrier. So all the I/O
has to fit on the radio card, and:

- **The ZCU102's J4 card lacks LA30-33.** Since the cards are identical, those four pairs carry only extras (the
  table's last column). On the ZC706 both cards have all ten pairs.
- **A station has the I/O of both cards.** In configuration B on a ZCU102:
  - the J5 card has 4 trigger outputs, 2 dual-threshold detector inputs and 4 single-threshold inputs;
  - the J4 card has 4 trigger outputs, 2 detector inputs with the timing threshold only, and 2 single-threshold
    inputs.
- **The 1 pps is needed once per station.** The J4 card can lack it, as in E.
- **Across cards:** a trigger output or detector input on the other card is in a different FPGA bank from this card's
  radio. It is usable, but it adds the routing delay of crossing banks, to be read from Vivado's timing report.

### On the Kria carrier only: a card for I/O alone

An I/O-only FMC card would have 30 to 34 LA pairs for inputs and outputs alone, for example 16 single-threshold
inputs, 8 single-ended trigger outputs and a few LVDS outputs. It could be four layers and cheap. The carrier would
need a third FMC site for it beside two radio links.

## Version 1: single-threshold inputs and single-ended outputs

Jason's choices (2026-12-15, Prompt 79):

- no LVDS outputs and no dual-threshold detector inputs on the first version;
- about as many single-ended outputs (some of them triggers) as single-threshold inputs;
- the 1 pps on a single-threshold input to the FMC;
- the 10 MHz on a single-threshold front end that feeds the clock tree, not the FMC.

### One signal into two inputs

This is how a detector gets two thresholds without a dual-threshold input. Two ways work:

- **A plain tee, with both inputs at 50 ohm.** It needs no change to the board.
  - The tee's junction sees 25 ohm, so both inputs get 2/3 of the incoming pulse, and a third is reflected toward
    the source.
  - A source with a 50 ohm output (detector modules, pulse and delay generators) absorbs that reflection.
  - A source without one sends it back as an echo, one round trip of its cable later.
  - Once the reflection has made its round trip, the source sees 25 ohm. It is 25 ohm for good at DC.
    - **Pulses at low duty cycle** (detectors, triggers): harmless for nearly any source.
    - **A logic level held high:** the source supplies a third more current if it has a 50 ohm output, twice as much
      if its output is low impedance. Check its rating.
    - **A low-impedance source** also sends the reflection back again. The inputs see 2/3 of the step first, then
      8/9 after one round trip of the source's cable, then the rest. Keep the threshold below 2/3 of the amplitude,
      or the crossing waits for an echo.
  - A resistive splitter (three 16.7 ohm in a star) instead gives each input 1/2 and matches every port, so none of
    the above applies. It must be resistive: a reactive (Wilkinson) splitter blocks DC and the flat tops of pulses.
  - The thresholds are set by firmware, so the smaller pulse only means a lower threshold.
- **The first input unterminated, the second at 50 ohm a few centimetres on.** This needs a true high-impedance
  mode, which the AC-terminated mode is not: to a fast edge it still looks like 50 ohm.
  - The termination would have to be disconnected by a switch that has well under a picofarad when open and passes
    DC to GHz, in the termination's ground path: an RF MEMS switch, an SOI switch rated to DC, or a small signal
    relay (as oscilloscopes use for 50 ohm / 1 Mohm). That is one per input.
  - The unterminated input sees the whole pulse rather than half, so its range at the jack is -1 to +2.5 V.
  - The tap loads the line with about 3 pF (the comparator's 1 pF, the clamp, the switch, the pads). On a 300 ps
    edge that reflects a dip of roughly a quarter of the step and slows the edge by about 75 ps; slower edges are
    hurt less.

Recommended: the plain tee or a splitter, and no high-impedance mode on version 1.

### The options

The pins come from the two steps above: 20 pins on ZCU102 J5, the ZC706 and the ZedBoard, and 12 on ZCU102 J4.

- **Inputs** go on whole pairs, preferably in LA17-33: the answer leg's bank, which also drives the transmitter.
- **Outputs** take one pin each, preferably in LA00-16: the challenge leg's bank, where the receiver's window
  comparators come in.
- **The SMA count** includes both antennas, REF IN and REF OUT. Today's board has 11.
- **Comparators** include REF IN's.

| option | single-threshold inputs to the FMC (with the 1 pps) | single-ended outputs | FMC pins | SMAs | comparators | on a ZCU102 J4 card | in the other bank | longer by about | added latency, input to trigger output |
|---|---|---|---|---|---|---|---|---|---|
| A: least change (step 1 only) | 6 | 5 | 17 | 15 | 7 | 2 in, 5 out | 1 output | 15 mm | 0.20 ns |
| D: inputs ahead | 8 | 4 | 20 | 16 | 9 | 4 in, 4 out | 2 inputs | 19 mm | 0.25 ns |
| D+2: D, one full-site input traded for two outputs | 7 | 6 | 20 | 17 | 8 | 4 in, 4 out | 2 inputs, 2 outputs | 22 mm | 0.29 ns |
| D+4 | 6 | 8 | 20 | 18 | 7 | 4 in, 4 out | 2 inputs, 4 outputs | 26 mm | 0.35 ns |
| D+6 | 5 | 10 | 20 | 19 | 6 | 4 in, 4 out | 2 inputs, 6 outputs | 30 mm | 0.40 ns |
| D+8 | 4 | 12 | 20 | 20 | 5 | 4 in, 4 out | 2 inputs, 8 outputs | 33 mm | 0.44 ns |
| B: nearly equal | 7 | 6 | 20 | 17 | 8 | 3 in, 6 out | 1 input | 22 mm | 0.29 ns |
| C: outputs ahead | 6 | 8 | 20 | 18 | 7 | 2 in, 8 out | none | 26 mm | 0.35 ns |
| E: most outputs | 5 | 10 | 20 | 19 | 6 | 2 in, 8 out | 2 outputs | 30 mm | 0.40 ns |

**Chosen (Prompt 83): D+2.** Every input is a single-threshold input, the 1 pps too, and every output is
single-ended. Laid out, it came to more than this table's estimate: the board is 168 mm long, 48 mm longer (not
22), and a link's latency grows by about 0.68 ns (not 0.29). The two sections below say why.

- **The D family (Prompt 82)** gives every card at least 4 inputs and 4 outputs, a card on ZCU102 J4 included.
  - J4 leaves 12 pins for I/O (LA06, LA10, LA15, LA16, LA17, LA18), and 4 inputs and 4 outputs use exactly 12.
    So every option with at least that much on J4 is D on those six pairs.
  - The four full-site pairs (LA30-33) then carry either one input or two outputs each. Those are the rows D to D+8.
  - On a full site the added outputs sit in the answer leg's bank, so they suit outputs outside the latency path,
    or else pay the FPGA's routing delay across banks.
  - D's two inputs on LA15 and LA16 sit in the challenge leg's bank: give them the 1 pps and other slow inputs.
  - Mark the full-site jacks on the silkscreen ("not on ZCU102 J4").
  - One more output on every card, J4 included: the loop-hold line (LA20_N), which resets the analog fallback
    loop's integrator, could move to the I2C expander if that reset can wait for an I2C write (about 0.1 ms).
- **The first two columns** are a full card: ZCU102 J5, both ZC706 sites, the ZedBoard. **"On a ZCU102 J4
  card"** leaves out what sits on LA30-33, which J4 does not wire.
- **On a Kria carrier,** a site is full only if the carrier wires all 34 pairs to it. The K26 has 116 HP pins
  (1.8 V, where LVDS belongs) and 69 HD pins (AMD's product page): 185 in all, against 204 LA pins on three full
  sites. So a three-site Kria carrier would leave some site short, as J4 is. Which signals the HD pins can take
  (they do not drive LVDS) is for that carrier's design.
- **"In the other bank":** put signals that are not in the latency path there, such as the 1 pps or a slow output.
  A signal in the latency path that crosses banks adds FPGA routing delay.
- **Every option fits the parts on hand:** at most 9 comparators against the 11 that the spare DAC channels and
  the -2.5 V rail allow.
- **Termination switches:** on the I2C chip-select step, one TCA9555 (16 lines) takes the termination FETs and the
  three chip-select address lines.
- **Outputs and the 5 V rail:** an output held high into 50 ohm draws 90 mA. Ten of them would take 0.9 A of the
  analog 5 V regulator's 1 A, which it shares with the baseband and the DACs. Beyond four outputs, the drivers
  get a 5 V regulator of their own.

**How much the board grows.** The width is fixed at 68.5 mm, so all the growth is in length: the board is 120 mm
long today.

- Today the six vertical jacks stand on a 16 mm grid with their circuits beneath them: 256 mm² per jack. Across
  68.5 mm that is about 3.7 mm of length per added jack, so 4 to 8 more jacks make the board about 15 to 30 mm
  longer (135 to 150 mm), with 13 to 25 % more area and PCB cost.
- A 12 to 13 mm pitch, still wide enough for a wrench, takes about a third off.
- Surface-mount vertical SMAs, or MMCX jacks, would leave the layers beneath free and take off more.
- These are estimates from today's layout, not a floorplan.
- **As laid out (D+2, 168 mm).** Thirteen vertical jacks in two rows at the 16 mm pitch take seven columns. The
  edge jacks, the antenna end and the connector's strip keep their places. So a 48 mm band went in 64 mm from the
  connector's rear edge, and everything east of it moved as one block, its RF lines unchanged. The estimate above
  had counted area, but the jacks fill a grid.
  - A 13 mm pitch would have made it about 156 mm; six inputs instead of seven, 152 mm. Both were offered, and
    neither was taken.
  - IN2 and IN3 were first put east of the band, in the old end's gaps. There their parts crowded the telemetry
    ADC, and the first route left ten nets in pieces. They now stand in a third row along the receive side's edge
    (x 87 and 110), south of the demodulator's lines. Between those lines and the outputs' row, a jack would stand
    under the wrench's 16 mm from an output's.

**What it does to latency.** The path is a single-threshold input on one board, its transmitter, the air, the
neighbouring board's receiver, and a single-ended trigger output there.

- The input and output circuits are the ones fitted now: the same comparator and divider, and the same translator
  and gate driver. The termination switches are off the signal path. So the circuits add nothing.
- The cost is the copper. The radio's chain runs from the FMC connector to the antennas at the far end, so any added
  length L lies in it on both boards: 2 x L x 6.7 ps/mm (DESIGN_NOTES section 17: "20 mm is 0.27 ns" for one board
  there and back). That is 0.20 to 0.40 ns for the options above, about 2 to 3 % of the 12 to 16 ns of electronics
  in the path (`research/LATENCY_ESTIMATE.md`).
- That figure holds for an input and an output no farther from the connector than today's jacks. Jacks set in the
  new length are up to L farther: give those to the 1 pps and to signals outside the latency path.
- Putting the added length at the antenna end instead would keep the baseband short, but it lengthens the 5 GHz
  lines, and the receive chain is already 1.7 dB short there (C5). So the length goes in the middle.
- **As laid out (D+2):** the transmit drive's eight pairs reach their dividers at 845 to 888 ps, against 506 to
  526 ps on the 120 mm board. The demodulator's pairs reach the amplifiers at 681 and 701 ps, against 342 and
  362. That is 0.34 ns more on each board, about 0.68 ns for a link (the planned copper of build/d2f1). The latency
  path's jacks are nearest the connector: IN0 and IN1 the first two of the inputs' row, OUT0 to OUT3 the first four
  of the outputs' row. Nothing on their paths grew.

## Carriers with more sites (2026-12-15, Prompt 81)

**What a Kria carrier spends on other things.** Almost nothing from the 185 PL pins:

- On the K26 itself: DDR4, boot flash, eMMC and TPM, all on dedicated PS pins.
- To the carrier, also from the PS: MIO banks 501 and 502 (bank 500 serves the module itself) and four PS-GTR lanes
  (DS987).
  - Ethernet: RGMII on MIO, or SGMII on a PS-GTR lane.
  - USB: 2.0 through a ULPI PHY on MIO, and 3.0 on a PS-GTR lane. A hub with GPS receivers or a Wi-Fi adapter
    hangs off USB; a Wi-Fi card could also use PCIe on a PS-GTR lane.
  - The SD card, the console UART and I2C, all on MIO.
  - AMD's KR260 carrier runs two Ethernet ports and four USB ports this way. Only its third and fourth Ethernet
    ports take PL pins.
- **The carrier's own few PL lines:** the FMC sites' I2C, present and power-good can go through PS I2C and an
  expander, as on the ZCU102. Fans and LEDs can use HD pins.
- **The K26's four GTH transceivers** are on pins of their own, outside the 185. They could link two carriers.

**Three sites on a K26.** A card cut to ZCU102 J4's set uses about 63 pins (LA00-29 and the clocks), 40 of them
for LVDS. Three such cards need 189 pins, 120 of them for LVDS. The K26 has 185 and 116. So a three-site Kria
carrier is just short: each card would need trimming by about two pairs. Otherwise the carrier has two full sites
and one partial site.

**Four or five sites.** A full card uses about 71 PL pins: four take 284, five take 355.

| route | PL I/O | full sites | the FPGA's price, one | the catch |
|---|---|---|---|---|
| two Kria carriers per station | 185 each | 2 each | a few hundred dollars per K26 | a signal passing between radios on different carriers adds an FPGA-to-FPGA hop: a few ns |
| ZU9EG (the ZCU102's chip), on a board of our own | 328 | 4 | not looked up | a board around a large BGA: DDR4, power, many layers; a third-party module avoids it, at a higher price |
| ZU7EG or ZU7EV, 1517 balls | 464 | 6 | about $4,200-4,500 | the same |
| ZU11EG | 512 | 7 | about $5,500-8,500 | the same |
| ZU17EG, ZU19EG | 668 | 9 | not looked up; likely more | the same |
| Artix-7 200T, 1156 balls, beside a K26 or a small computer for Ethernet and USB | 500 | 7 | about $400-600, 40 weeks' lead | 7-series fabric: rev A's Zynq-7020 measured 5.0-6.25 ns pin to pin, against an estimated 2.6-3.0 ns on the ZCU102 |

- Prices are single units from distributors' listings (December 2026), not quotes.
- The PL I/O figures are AMD's maximum for each device, in its largest package.
- If a station's answer depends on challenges arriving over more than one link, those links belong on one FPGA.

## To ask the collaborators

- **Inputs:** how many of each kind (detectors, logic, LVDS); their levels and edges; whether each wants 50 ohm or
  no DC load.
- **Outputs:** how many single-ended trigger outputs; any LVDS outputs; what each one drives.
- **Latency:** which signals are in the latency path (they must sit in the right FPGA bank), and which only need
  timestamps.
