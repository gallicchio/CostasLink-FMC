# Design notes: the decisions and their reasons

Each block's decisions as they are made, before the block goes into the model (`gen/blocks.py`). A decision that a
check or a data sheet later overturns is changed here first. PLAN.md is the specification; this is why the circuit
is the way it is.

## 1. Power

**1.1 Every rail of the module comes from one 12 V bus.** The bus is the FMC's 12 V or the auxiliary jack, joined
through an eFuse each (TPS259470A) so neither feeds the other (two Schottky diodes until 2026-11-25: below). The carrier's 3.3 V is not used for power.

* One source means no ordering between the carrier's rails and the module's: a board whose 3.3 V parts ran from the
  carrier and whose 5 V parts ran from its own regulators would have every interface between them as a
  sequencing case.
* The module then works off a carrier from the jack alone, and a ZedBoard's shared 3.3 V regulator (3 A for the
  whole board) is not asked for anything.
* The carrier's 3.3 V is noisy logic supply; the comparators' thresholds are millivolts.
* The cost: 12 V carries everything, about 0.9 A of the FMC's 1 A by the first budget (est). The budget is re-run
  with data-sheet currents; if it does not close, full power needs the jack, and the board says so in its status.
* **The two sources join through two eFuses, not two diodes** (changed 2026-11-25, after the part definitions).
  A TPS259470A on each source blocks reverse current, so neither feeds the other, as the diodes did. It also does
  three things diodes cannot: it limits what the module takes from the carrier to the FMC's 1 A whatever fails on
  the module; it shuts off above a set voltage if someone plugs a laptop supply of 19 or 20 V into the jack;
  and it reports the current to the telemetry ADC. It drops millivolts where a diode drops 0.4 V. When the jack is
  powered, the FMC's eFuse is turned off, so the jack carries the whole module and the carrier's 12 V carries
  nothing.
* It is the 470, with an overvoltage lockout, not the 472 the survey listed, which clamps its output: the data
  sheet says the clamping versions are "not recommended for use in ORing applications" (L3150 of
  `datasheets/txt/tps25947.txt`). 4,170 at JLCPCB on 2026-11-25. Its pins 2 to 4 differ from the 472's, so it
  gets its own definition.

**1.1a How the two sources are joined, as built in the model** (`gen/blocks.py`, `power`; the data sheet's own
priority arrangement, its figure 8-10):

* **The jack comes first.** Its eFuse (U350) says "my input is good" on its AUXOFF pin, and that line holds the
  FMC's eFuse (U200) off through its OVLO pin. The carrier's 12 V then carries nothing.
* **AUXOFF is pulled up from the jack itself**, through a divider (1.3 to 1.8 V while the jack is good), not from a
  logic rail as the data sheet draws it. An unpowered TPS259470 lets that pin sit as high as 1 V, and the other
  part reads anything over 1.08 V as "stay off": with the pull-up on the jack, an absent jack cannot lift the line
  at all.
* **The jack's eFuse locks out above 17.2 V and lets go below 15.7 V** (typical, at the eFuse; 15.1 and 13.7 V until
  2026-12-24: section 19.12). The thresholds are 9 % apart, and a supply rings past the upper one as it is plugged in,
  so the lower one must lie above the highest supply the label allows. A 20 V laptop supply in the jack is therefore ignored, and
  the carrier goes on feeding the bus (a state the model checks). The two mast switches hang on the jack itself; **since rev C their own OVLO pins have the same divider**
  (`gen/blocks2.py`, OV_MAST; on rev B they are grounded, section 19.15).
* **A series diode at the jack** (SS34). The eFuse stands a reversed input, but only to 21 V below the bus: with
  the bus at 12.6 V from the carrier, a reversed 12 V plug would be 24.6 V below it.
* **Limits**: 1.25 A from the carrier (2.67 k on ILM), 2.5 A from the jack (1.33 k). The same pin gives 0.18 mA
  per ampere for the telemetry ADC: no more than 50 pF may hang on it, so the ADC reads it through a resistor.
* **66 uF on the bus**, charged at 13 mA through the eFuses' slew limit. A changeover from jack to carrier takes about 90 us, **and it restarts the radio** (worked out by hand from the data sheets, 2026-12-29; until then this line said
  "sags under a volt"). U350 lets go only when the falling jack has brought the bus to about 9.1 V, the converters stop at 8.9 V, and 90 us of 15 W take another few volts from 66 uF. Nothing is harmed, but every register is to be set again: do not pull the
  jack's plug in a run, and run the set-up again after it.
* **Because the bus can be anything up to 15 V from the jack, the mast feed's switch is the unclamped TPS259470A**,
  not the TPS259540 looked at first, whose input must stay under its 13.3 V clamp.
* **To draw**: the TPS259470's footprint (TI's RPW0010A, ten pads on an uneven pitch). KiCad has none.

**1.2 Two buck converters, then an LDO for each rail.** One to 5.5 V for the 5 V rails (receive, transmit,
analog). One to about 3.8 V for the 3.3 V rails (each synthesizer with its oscillator; the comparators; the DACs
and detectors; the logic), the ADC's 1.8 V, the detectors' +2.5 V and, through an inverting charge pump, their
-2.5 V. A single buck with the 3.3 V rails dropped from 5.6 V would put 12 V over 1 A. The tree with its parts and
currents is section 10.

**1.3 A switching converter is new on this radio, and its ripple lands in the baseband.** Rev A ran from a bench
supply through LDOs. A buck's fundamental and harmonics (hundreds of kilohertz to tens of megahertz) are inside the
arms' 0 to 250 MHz, where the comparators decide on millivolts. So:

* the converters switch at 1.66 MHz (2.1 until 2026-12-29), where a ferrite and a capacitor take 35 to 65 dB and the loop (3 kHz) does
  not see them;
* **the converter is the TPS62933F, not the plain TPS62933** the survey chose. The plain part drops into a
  pulse-skipping mode whenever its inductor's peak current would fall under about 0.75 A, and each of these two
  converters runs at 0.6 to 0.9 A: it would have hovered at that boundary, putting bursts at a varying, lower
  frequency into the baseband. It also dithers its frequency by 6 %. The F version runs at a fixed frequency in
  continuous conduction at every load and does not dither (its data sheet, table at L133 to L139 and L40 to L42 of
  `datasheets/txt/tps62933.txt`). 2,537 at JLCPCB on 2026-11-25;
* each rail has an LDO chosen for its rejection at that frequency, behind an LC filter;
* the two converters and their inductors sit at the connector end, a board's length from the receiver;
* **requirement**: supply-borne spurs at the comparators' inputs under 100 uV, measured at bring-up with the
  board's own ADC, and simulated before the layout from the regulators' rejection curves.

**1.4 Nothing is sequenced by firmware.** Regulators start when their input is there. What must not happen before
the rails are up is prevented in hardware (2.2).

**1.5 Mast feeds** come from the auxiliary jack only, each through a switch with a current limit that reports its
current.

## 2. The I/O domains

**2.1 Three supplies meet at the connector**: VADJ (1.8 V, 2.5 V, or 0 V on a ZCU102 until the EEPROM is written),
the auxiliary 3.3 V (the EEPROM alone), and the module's own rails. Each of the model's states is one combination,
and no pin may be driven above its limit in any of them.

**2.2 What crosses, and how.**

| signals | crossing | when VADJ is off | when the module's rails are off |
|---|---|---|---|
| slow lines from the FPGA (serial bus, selects, loop hold, transmit enable) | a dual-supply translator, VADJ on one side | isolated: both ports high impedance | isolated |
| slow lines to the FPGA (serial data, 1 pps) | single dual-supply translators | isolated | isolated |
| ADC data and its clock | the ADC's output drivers are powered from VADJ | the drivers are off | to check from its data sheet |
| comparator LVDS pairs | direct | **the comparators' supply is switched off by a "VADJ present" detector**, so they push nothing into an unpowered bank | off |
| transmit drive lines | direct, through the drive network's resistors | the FPGA is not driving | resistors limit what reaches the modulator's pins: to compute |
| trigger lines | direct to the drivers' inputs, with pull-downs | the drivers are disabled | the pull-downs hold |
| I2C | the EEPROM directly; everything else behind a translator with an enable | the EEPROM still answers | the module's segment is disconnected, so unpowered parts do not load the bus |

**2.3 One "rails good" signal enables the translators.** Until every module rail is up, nothing from the FPGA
reaches a chip. This closes rev A's fault of serial words written into unpowered synthesizers at every cold start
(rev A's pin audit).
- **The threshold, since 2026-12-16 at 87 % of each rail** (255 k, 261 k and 121 k over 12.4 k; it was 95 %). At 95 %,
  with the TPS7A94's limits (FB_PG 0.19 to 0.21 V rising, 100 nA, tps7a94.txt L374 and L380), the set current's 1 %
  (L283) and 1 % resistors, a rail's trip could sit above the rail itself, and one low PG holds every translator
  off: the card could not be programmed (design review round 1, GPT-6.3 Astra's P2). At 87 % the worst trip is 5 %
  under the worst output, and the divider stays under the 12.5 k that keeps the full current limit (L1528).
- **The cost: a slower last stretch.** The regulator's fast start ends at its PG threshold; the rest comes on NR/SS's
  own time constant (33.2 k x 4.7 uF, 0.16 s), about 0.4 s from 87 % to within 1 %. So "rails good" can come while
  5V0_A is still under the 5.0 V the DAC60508s' gain of two needs. Software waits 0.5 s after "rails good" before it
  sets the DACs' gain, or reads their alarm and clears it (docs/BRINGUP.md).
- **On rev C's three 3.3 V supplies (U1500, U1590, U1660) the same divider is a limit from below too** (looked at again on 2026-12-31, after an outside review of ECP5-white-rabbit). The station clock's buffer U1520, an LMK1D1204, wants its supply
  up from 10 to 90 % in 20 ms (lmk1d1204.txt L514). Until 2026-12-31 the trip stood at 85 % (162 k over 12.4 k) with 1 uF at NR/SS: up to 20.9 ms with every tolerance against it, and 0.9 uF where the regulator
  wants 1 (Astra's D3). Now 174 k over 12.4 k and 1.5 uF: 1.6 to 19.6 ms, 1.35 uF at the least, and the highest trip 1.5 % under the rail, all by the tolerances alone (computed; what a pin's leakage and the temperature add is in 19.29). The 2.5 V rail takes 25 ms, 62 at the worst; the CDCLVD1204 on it names no limit.

**2.4 Outputs that act on the world rest off.** The transmit enable and the four trigger lines have pull-downs on
the module's side that beat any pull-up an unconfigured FPGA applies; the trigger drivers and the PA also need a
bit that only software sets (OUT_EN, PA_EN). The pull-downs are 2.2 k (10 k until 2026-12-29, too weak: 19.28). The model checks the resting level of each as a resistor network (`must_rest_low`).

## 3. The serial bus and its selects

**3.1 Three address lines and a strobe, not four address lines.** A decoder driven by address lines alone
pulses other parts' selects as the address bits change. A synthesizer acts on the rising edge of its select with
whatever its shift register then holds, and an attenuator is transparent while its latch line is high (3.3), so
a stray pulse is a wrong setting. With a strobe, the address is set while every select is idle, and exactly one
select moves. (The pin plan's fourth address line became SPI_CS_STROBE; same pin.)

**3.2 Eight selects, all used**: the two synthesizers, the two attenuators (receive and transmit), the three
threshold DACs as one chain, the VCXO's DAC, the fast ADC's configuration, the telemetry ADC.

**3.3 Two kinds of part hang on the bus, and one of them needs its select the other way up** (from the data
sheets):

* **framed parts** shift only while their select is low and act when it rises: the DACs, the two ADCs, and the
  MAX2871 ("When LE is logic-low, the logic level at DATA is shifted at the rising edge of CLK. At the rising edge
  of LE, the 29 data bits are latched", L829 to L831 of its text). An active-low decoder output frames them.
* **the PE43711 shifts on every clock, whoever is addressed, and is transparent while its LE is high** ("load the
  shift register while holding LE low. To latch the new data into the DSA, toggle the LE input high and then low
  again", L364; "For direct parallel programming, pull the LE line high", L356). Idling its LE high, as a decoder
  output does, would let every other part's bits walk through the attenuator. Each attenuator's LE is therefore
  the decoder's output inverted (one dual inverter): it rests low, and the FPGA writes an attenuator by shifting
  its bits with the strobe low, so that no framed part listens, and then pulsing the strobe at the attenuator's
  address.

**3.4 Lock detects and other status** go to the I/O expander, not onto the shared data-out line. The parts that
do share it release it when not selected: the DAC60508's SDO is high impedance with its select high, and the three
DACs chain through it. The fast ADC is configured over the bus and not by its pins: its two pin-strap tables
contradict each other on which supply the straps refer to.

**3.5 The translators' enable.** The eight lines from the FPGA cross through an SN74AXC8T245 whose output enable
is on its VADJ side. "Rails good" lives on the 3.3 V side, and nothing says the enable pin may be driven with VADJ
off. So the enable is pulled up to VADJ (disabled) and pulled down by an open-drain inverter on the 3.3 V side
when the rails are good: with VADJ off the translator is off whatever the gate does, and with the 3.3 V rail off
the gate's output is open.

## 4. I2C

The EEPROM sits on the carrier's bus on the auxiliary supply. The expanders, current monitors and temperature
sensors sit on the module's segment behind a translator whose enable is "rails good". Addresses: the EEPROM at
0x50 (the standard's); nothing else of the module in 0x50 to 0x57.

## 5. What the part definitions changed (2026-11-25)

Forty-eight data sheets were transcribed into `gen/parts/a/` with every figure cited by line and the citations
checked by `tools/check_part.py`. What they overturned:

| the data sheet says | so |
|---|---|
| PMA3-83MP+ (the PA) needs 7.6 to 8.4 V, 144 mA typical, 175 mA at most; 8 V times 175 mA is its 1.4 W absolute maximum | an 8 V rail the plan did not have, from its own LDO (TPS7A4700) on the 12 V bus; the PA on copper with vias under it and a temperature sensor beside it |
| TPS7A94 (the adjustable LDO chosen for the 5 V rails): 5.7 V in at most, 6.0 V absolute | it cannot make the 8 V rail from 12 V, and the 5 V rails' bus is 5.5 V, not 5.6 (10.1) |
| the plain TPS62933 skips pulses below about 0.75 A of peak inductor current and dithers its frequency | the F version (1.3) |
| LMG1025 (the trigger driver candidate): its input may need 2.6 V to read high | it cannot be driven from an FPGA pin at 1.8 V or at 2.5 V; section 9 |
| TLV3801: inputs must stay 1.5 V above its negative rail | a detector pulse below ground needs a negative rail; section 8 |
| ADL5375-05: each baseband pin must stay within 0 to 1 V, about a 0.5 V bias; output P1dB at 5.8 GHz is +4.9 dBm | the transmit drive's levels are set by a divider, and the chain after the modulator carries the gain; section 6 |
| ADL5380: output common mode with its ADJ pin open is 3.8 V by one table and 3.2 V by another | the arms take their input common mode from the demodulator's outputs as they are, not from an assumed value; to measure on rev A, whose demodulator is the same part |
| TPS7A52 (the 2 A LDO candidate): 25 dB of rejection at 500 kHz at 5 V out | not used; the 5 V rails are split so that a quieter 1 A part serves each |
| TPS7A20 in SOT-23-5 is stocked at 3.3, 1.8, 3.0 and 1.2 V, not at 5.0 or 2.5 V | 3.3 V and 1.8 V rails use it; the 5 V, 8 V and 2.5 V rails use one adjustable part |
| TPS259521 (the mast feed switch candidate) clamps its output at 3.8 V | the 13.7 V clamp version, TPS259540, for a 12 V feed |
| CDCLVD1204 (the reference's buffer) is a 2.5 V part only | it runs from the detectors' +2.5 V rail |
| DAC60508: its 2.5 V reference needs 5 V of supply unless its divider bit is set, or its outputs sit at 0 V | the DACs run from the 5 V analog rail |
| MAX2871: 10 MHz is its lowest reference; its registers are written twice, 20 ms apart | a 10 MHz GPSDO can be its reference directly; the start-up sequence keeps rev A's |
| SKY65017 (a gain-block candidate) is conditionally stable from 4.0 to 5.7 GHz by its own S-parameters | not used; the PMA3-83LN+ is the gain block |

## 6. The transmit drive

**6.1 Four LVDS pairs an axis, joined on the module.** The plan had four single-ended lines an axis through equal
resistors. Rev A's drive of that kind leaked about 15 % of a driven axis into the other, on both boards (measured,
REVB row 66). Its levels were also the FPGA's I/O supply divided down: the supply's noise and its 5 % tolerance
went straight into the constellation. (Rev A's 2.4 ns in the drive network was mostly the PYNQ-Z2's own 200 ohm
series resistors, by model, `bringup/LATENCY.md`: an FMC carrier has none, so that is not a reason for this
change.)

Here each of the four lines is an LVDS pair. The four P legs are joined, each through 68 ohm, and the four N legs
likewise. Each pair drives one way or the other, so the joined nodes move in five equal steps, in opposite
directions:

* **the drive is differential by construction**, about a common mode that does not move with the level. A
  single-ended drive moves the modulator's common mode by half the signal, which is one candidate for rev A's leak;
* **the levels are set by the driver's own regulated swing**, not by the I/O supply;
* **every pair is always on**, so the source resistance is the same at every level and the five levels fall on a
  straight line;
* **no transition can pass through a level outside its two ends**, whatever the skew between pairs, as with the
  single-ended unary drive;
* **the network is 28 ohm at each node** and about 80 ohm at the modulator's pin, so its RC there is a fraction
  of a nanosecond.

**6.2 What the FPGA maker's models say** (`sim/tx_drive.py`, `docs/research/TX_DRIVE.md`). The IBIS models that
ship with Vivado show each leg of an LVDS output to be a source of about 40 ohm, about 1.5 V when high and 0.9 V
when low, not a current source. Solved from those tables at their typical, minimum and maximum corners:

| | ZCU102 and Kria (HP bank, 1.8 V) | ZC706 and ZedBoard (HR bank, 2.5 V) |
|---|---|---|
| one level at the modulator | 112 to 122 mV | 136 to 154 mV |
| any level off the straight line | under 0.5 % of the range | under 0.5 % |
| common mode at the modulator's pins | 0.46 V | 0.50 to 0.52 V |
| most current in one leg | 5.0 mA | 7.1 mA |

The modulator wants 0.5 V of bias and gets it from the divider with no trim (but see 6.3: a trim converter at 0 V pulls). Without the 68 ohm in each leg, a leg
opposing the other three would carry 12 to 21 mA for as long as the level is held: that is why they are there.

**6.3 The divider and the trims.** From each joined node 174 ohm to the modulator's pin and 124 ohm from the pin to
ground. A DAC channel through about 900 ohm into each of the four pins adds the offset that puts the idle on +I and
trims the carrier leak on both axes: 95 uV a step (the program sets the converters to 0 to 5 V; at 2.5 V it was 46). **The table above leaves the four 909 ohm out** (found 2026-12-24, by the simulated board of
`gateware/bringup/`): the converters wake at 0 V and pull the bias to 0.47 V (2.5 V banks) or 0.42 V (1.8 V banks), and each level is 8 % (0.7 dB) smaller than in
the table whatever they are set to. The program sets them to 0.5 V, which leaves the bias alone. The modulator takes 0 to 1 V at these pins, so nothing on the board changes. The corner of the 5 x 5 grid is then about -3 dBm at the
modulator's output, 8 dB under its compression (est, from its data sheet's -1.36 dBm at 1 V peak to peak).

**6.4 The gain after the modulator**: a step attenuator (the same PE43711 as the receiver's, which powers up at its
greatest attenuation), the PMA3-83LN+ as driver (21 dB), the PMA3-83MP+ (19 dB). +20 dBm at the jack needs about
11 dB set on the attenuator with 1.8 V banks, 12.5 dB with 2.5 V, and transmit power becomes a setting in 0.25 dB steps.

**6.5 What is known from the maker's guides, what is not, and the fallbacks on the same copper**
(`docs/research/PART_QUESTIONS_2.md` section 1).

* The guides call the driver "a true current source", which seemed to contradict the model's 40 ohm legs. They
  do not: on UltraScale, "The internal differential termination (100 ohm) is turned on in the driver" (UG571
  p. 132). A current source across its own 100 ohm is the model's source of about 86 ohm between the legs. For the
  7 series the guide does not say, and the IBIS model is the only evidence.
* Because every pair is the same linear source, the five levels are equally spaced whatever that resistance is;
  what could differ on a real FPGA is the size of a level, and the transmit attenuator has 11 dB in hand for that (12.5 with 2.5 V banks).
* Nothing in the data sheets or guides speaks of several LVDS outputs joined, or of a common-mode load: "not
  stated". An LVDS output's swing is specified only into 100 ohm across the pair (247 to 454 mV on UltraScale+,
  to 600 mV on the 7 series). The first measurement on a carrier is five voltages with a meter.
* The modulator's data sheet lets the bias move as long as each pin stays within 0 to 1 V, and says nothing of
  performance against bias; the model's 0.46 to 0.52 V is inside that with every level applied. Each leg's resistor is its own footprint, so the
same board can be populated two other ways with a change of gateware: the eight pins of an axis as complementary
CMOS lines through larger resistors, or four of them as rev A's single-ended drive.

**6.6 What it cost**: eight more FMC pins. They came from the ADC's bus (eight of its twelve bits on every site,
the low four on the pins a second module on a ZCU102 does not have) and from the detectors' qualifying thresholds
(on those same pins). `gen/fmc_pins.py`; `docs/INTERFACES.md`.

**6.7 The resistors stand at the modulator, and the legs are 50 ohm lines** (2026-11-26, the review of section 17;
`sim/tx_line.py`, `sim/tx_line_result.json`). The first placement put the sixteen 68.1 ohm at the connector and ran the
two joined nodes of each axis to the modulator: 64 mm on one routed board, 104 mm on another. A joined node is a
27 ohm source, and the divider at its far end is 280 ohm: a line matched at neither end. With the FPGA maker's 40 ohm
a leg, 80 mm of the carrier's own 50 ohm line and a 0.3 ns edge:

| layout | overshoot at the modulator's pin | within 5 % after |
|---|---:|---:|
| resistors at the connector, joined node 64 mm of 0.10 mm track | 36 % | 1.8 ns |
| the same, 104 mm | 36 % | 3.0 ns |
| resistors at the modulator, each leg 65 mm of 0.10 mm track (65 ohm) | 22 % | 2.0 ns |
| resistors at the modulator, each leg 65 mm of 0.20 mm track (50 ohm) | **10 %** | 2.1 ns |

So each of the eight pairs runs the board as a pair, 0.20 mm wide on In2 (about 50 ohm a leg, like the carrier's), and
ends in its own two resistors beside the modulator's baseband pins (as built since: 0.15 mm legs 0.15 mm apart, 100 ohm
between them, on the back with no via, into four 68 ohm resistor arrays; 17.5, 18.3) (`gen/floorplan.py` HANG; `gen/copper.py` LINE50).
The FPGA's driver is then the line's source termination, as its maker intends, and what is left is the driver's own
mismatch: 10 % for 2 ns with a 40 ohm leg, none with the 50 ohm UG571 implies (6.5). A 100 ohm resistor across each
pair at the modulator would remove that too and put every driver on its specified load, at the cost of half the level
(5 of the transmit attenuator's 11 dB in hand) and eight parts where there is no room: not fitted, and the first
thing to try if the measured steps overshoot. The legs and the network are alike and linear, so one pair switching
alone has the same shape as four.

## 7. The comparators

**TLV3801 for the eight windows and the sign comparator, not the TLV3604** the plan had as its baseline:

| | TLV3604 | TLV3801 |
|---|---|---|
| delay, typical | 800 ps | 225 ps |
| delay change with overdrive | 350 ps (10 to 250 mV) | 5 ps (20 to 100 mV), 15 ps (10 mV to 1 V) |
| delay change with common mode | 200 ps | 2 ps |
| hysteresis | none, and no pin for it | 2 mV, fixed |
| supply current | 12 mA | 20 mA |
| input range | 0.2 V beyond both rails | from 1.5 V above the negative rail to the positive rail |
| JLCPCB, 2026-11-25 | 668 at $3.82 | 404 at $6.24 |

A window comparator on a multi-level signal is driven by anything from a few millivolts to several steps, so the
TLV3604's 350 ps of overdrive dispersion would be timing error on every decision, and requirement 13 asks for 50 ps.
The 0.6 ns of delay comes off every pass. The cost is 0.1 A more at 3.3 V and about $30 a board.

On a single 3.3 V supply its inputs must sit between 1.5 and 3.3 V: the arms' outputs are centred at 2.4 V, and the
thresholds come from the DACs at 5 V of supply and a gain of two (1.2 mV a step). Its LVDS output is referred to
ground (1.25 V common mode) on single or split supplies; its inputs take up to 10 uA of bias and are 1 pF. Its
data sheet gives no thermal-pad row for the single part (the dual's says VEE): the pad goes to VEE, which is
ground for the windows and -2.5 V for the detectors, and is confirmed against TI's footprint drawing before layout. Test 1 can still change the
arms' amplifier; it no longer chooses the comparator.

## 8. The single-threshold inputs (D+2, Prompt 83; rev B had two detector inputs with two thresholds each)

Six inputs (IN0 to IN2, IN4 to IN6; rev B had a seventh, IN3) and REF IN share one circuit, `front_end` in `gen/blocks2.py`. The pulses may be positive
(TTL, an APD module's output, a 1 pps) or negative (NIM: 0 to -0.8 V into 50 ohm). The inputs are DC coupled and
put no voltage on the cable.

* **50 ohm as two 24.9 ohm** (0805, 0.4 W: 5 V held at the jack puts 0.25 W in each). The first runs from the jack
  to the tap; the second runs from the tap to a foot node of its own.
  * The foot has 1 nF to ground and an AO3400A to ground, switched from the I2C expander (U1202, TERM_n).
  * **FET on, 50 ohm** (the default: on at power-up, the expander's port pulled up inside). The tap is half the
    jack: **-2 to +5 V at the jack**.
  * **FET off, AC terminated.** An edge still sees 50 ohm (the 1 nF, 50 ns). A level sees no load, and the tap
    then follows the jack: -1 to +2.5 V for levels. The body diode holds the foot above -0.6 V.
* **LVDS pairs.** IN0/IN1, IN4/IN5 and IN2/IN3 can be joined into one LVDS input (100 ohm across the pair).
  * A second pair of AO3400A, back to back so that no body diode joins the feet while they are off, joins the
    two feet (LINK_INab). Both termination FETs are then off.
  * The pair's middle is at AC ground on the two 1 nF, and the DC common mode passes to the taps.
  * Each comparator compares its own leg with a threshold set at the common mode.
  * The link is off at power-up: 4.7 k to ground against the expander's 100 uA pull-up gives 0.47 V, under the
    FET's 0.65 V.
* **The input stage:** 100 ohm and a BAV99 clamp to +-2.5 V, then a TLV3801 on +2.5 V and -2.5 V.
  * The signal goes to IN-, with both pin pairs swapped as on the window comparators.
  * The input range at the pins is -1.0 to +2.5 V (VEE + 1.5 V to VCC).
  * The LVDS outputs are referred to ground and go straight to the FPGA.
* **The threshold:** a DAC60508 channel (0 to 5 V), divided to -2.5 V by 10k over 15k (-1.0 to +2.0 V at the pin,
  -2 to +4 V at the jack in the 50 ohm mode; with the hysteresis network's pull below, -0.87 to +1.96 V at the pin and
  -1.75 to +3.91 V at the jack: GPT-6.3 Astra's I1, 2026-12-16). An OPA2388 half buffers it, then 100 ohm and 100 nF.
  * Keep the signal within 1.5 V of the threshold at the pins: the TLV3801's recommended limit between its inputs.
    Past about 1.4 V its input diodes (back to back, 2 x 50 ohm, tlv3801.txt L884-918) conduct into the threshold's
    100 nF: a 5 V pulse in the 50 ohm mode (2.5 V at the tap) against a threshold near 0 V puts about 3.7 mA in,
    which moves the threshold about 4 mV for each 100 ns of the pulse, restored by the buffer in about 10 us
    (Grok 4.7's F2, design review round 1). Under the pin's 10 mA; a cost to fast trains of long pulses.
* **Hysteresis (Prompt 84).** The TLV3801 has 2 mV of its own (its data sheet L316). That is enough for fast
  edges: a 10 MHz sine of +7 dBm crosses at 22 mV/ns and is through 2 mV before the comparator can respond. It is
  not enough for slow or noisy inputs. So:
  * **Circuit:** 100 ohm (R x7) between the threshold's 100 nF and IN+, and 3k3 (R x8) from OUT+ back to IN+. OUT+
    falls as the signal rises past the threshold, so this is positive feedback.
  * **Amount:** 350 mV x 100/3.4k = **10 mV at the pins**, 20 mV at the jack in the 50 ohm mode. It takes effect
    within 0.2 ns.
  * **Bias error:** the input's bias current (10 uA at most) puts 1 mV on the 100 ohm.
  * **Threshold shift:** the feedback pulls the threshold 5.7 % of the way toward the outputs' 1.2 V common
    mode at DC: the buffer's 100 ohm and the 100 ohm before IN+ together, 200 over 3.5 k (2.9 % until 2026-12-16,
    which counted one; the hysteresis likewise grows from 10 mV at an edge to 20 mV after the 100 nF settles). It is a fixed linear map, which the software inverts when it sets the DAC.
  * **Load on the LVDS leg:** at most 0.66 mA.
  * **Changing the amount:** 6k8 gives 5 mV. Not fitted gives the internal 2 mV alone. 330 ohm in place of the
    100 ohm gives 32 mV, at the cost of 3 mV of bias error.
  * **Firmware cannot set the analog hysteresis.** The DAC is too slow (SPI, then 10 us of filter) to move a
    threshold after an edge. The gateware should instead hold an input off for a settable time after each edge:
    that keeps the first edge's time and removes any chatter that is left. Firmware-set hysteresis needs two
    thresholds per input, which is the dual-threshold detector input left out of version 1.
* **The +-2.5 V rails** are off until CMP_EN (the carrier's VADJ) is up, so the comparators drive nothing into an
  unpowered bank. The -2.5 V rail is an LM27761 from the 3.8 V bus (section 10).
* **Placement on the FMC:**
  * IN0/IN1 on LA17/LA18 (the answer leg's bank) and IN2/IN3 on LA15/LA16 (the challenge leg's bank): every site.
    IN2 is the 1 pps by convention.
  * IN5, IN4 and IN6 on LA30, LA31 and LA32: absent on ZCU102 J4. (IN5 on LA30 and IN4 on LA31: their pairs
    reach the pads in the order their comparators stand, section 19.9.)
  * Each output pair is laid as a pair from the comparator to the FMC: on In2, IN5's on In5 (section 19.9).

## 9. The single-ended outputs (D+2; rev B's four triggers)

Six outputs, OUT0 to OUT5.

* **Each output:** the FPGA's line (VADJ), an SN74AXC1T45 up to 3.3 V, then an LMG1025 (7 A; edges of 0.65 ns up and 0.85 ns down into 220 pF, shortest pulse 1.25 ns) on 5 V
  with its two outputs joined, 2 ohm, and the jack.
  * About 4.8 V into a 50 ohm load at the end of the cable, 5 V into an open.
  * 2.2 k before the translator and 10 k behind it hold the line low while the FPGA is not loaded or the translator has no supply.
  * The driver's IN- is OUT_INH for OUT0 to OUT3 (high until software sets OUT_EN on the expander) and a line each for OUT4 and OUT5: the outputs do not hang on the transmitter.
* **Their own regulator**, 5V0_OUT: a TPS7A94 (U1160, 4.98 V) behind its own ferrite from the 5.5 V bus.
  * An output held high into 50 ohm draws 96 mA, so six draw 0.58 A.
  * Rev B's four shared 5V0_A with the arms and the DACs, whose noise matters.
* **Placement on the FMC:** OUT0 to OUT3 on LA06 and LA10 (the challenge leg's bank, every site). OUT4 and OUT5 on
  LA33 (absent on ZCU102 J4).

## 10. The power tree

The tree is in the model (`gen/blocks.py`, `power`), and `gen/build_model.py` computes each rail's current from
the parts' own data-sheet figures and writes it to `docs/MODEL_CHECKS.md`. This table says what each rail is for.

| rail | from | part | loads |
|---|---|---|---|
| 12 V bus | the FMC's 12 V or the jack | 2 x TPS259470A (U200, U350; 1.1a) | everything |
| 8 V PA | the 12 V bus | TPS7A4700, set to 8.0 V by grounding two of its program pins | PMA3-83MP+ |
| 5.5 V | the 12 V bus | TPS62933F at 1.66 MHz, 4.7 uH | the three 5 V rails |
| 5 V receive | 5.5 V | TPS7A94 | LNA, gain, demodulator |
| 5 V transmit | 5.5 V | TPS7A94 | modulator, driver |
| 5 V analog | 5.5 V | TPS7A94 | arms, DACs, log detectors |
| 5 V outputs | 5.5 V | TPS7A94 (U1160) | the six LMG1025 output drivers (D+2) |
| 3.8 V | the 12 V bus | TPS62933F at 1.66 MHz, 4.7 uH | the rails below |
| 3.3 V receive synthesizer | 3.8 V | TPS7A2033 | MAX2871, VCXO |
| 3.3 V transmit synthesizer | 3.8 V | TPS7A2033 | MAX2871, TCXO |
| 3.3 V comparators | 3.8 V, enabled by VADJ itself | TPS7A2033 | nine TLV3801 |
| 3.3 V analog | 3.8 V | TPS7A2033 | telemetry ADC, switches, op-amps |
| 3.3 V logic | 3.8 V | TPS7A2033 | translators, expanders, decoder, LEDs |
| 1.8 V ADC | 3.8 V | TPS7A2018 | AD9251 |
| +2.5 V | 3.8 V | TPS7A94 | seven TLV3801 (the six timing inputs and REF IN), their five OPA2388, the clock buffer |
| -2.5 V | 3.8 V | LM27761, 105 k and 100 k | the same seven TLV3801 and five OPA2388 |

**10.1 The TPS7A94 is a 5.7 V part.** I had it down, from memory, as an 18 V part and gave it the PA's 8 V rail
from the 12 V bus. Its data sheet says 1.7 to 5.7 V in, 6.0 V absolute maximum. So:

* the PA's 8 V comes from a TPS7A4700 (36 V in), set by grounding its 6.4 V and 0.2 V program pins;
* the 5 V rails' bus is **5.5 V, not 5.6**: with the converter's tolerance it is 5.40 to 5.64 V (59.0 k over 10.0 k, 0.1 %, since 2026-12-31; 5.38 to 5.66 before), under the 5.7 V
  limit and above 5.05 V plus the 0.24 V dropout. The margin at the bottom is 60 mV with every tolerance against
  it; the model's headroom rule holds it.
* Its quiescent current is 15 mA (41 mA at 1 A), which the tree counts.

**10.2 Rev C draws 1.31 A from 12 V with everything on: 15.8 W** by typical figures (`docs/MODEL_CHECKS.md`, 1313 mA; 1.61 A
with every part at its maximum), and about 1.0 A as the radio alone. About 15 W is dissipated on the board. **It runs from 12 V at its
DC jack when fully used**, with a fan across it at 2 m/s or more. The rest of this section is rev B's:
0.97 A and 11.7 W (974 mA, D+2;
852 mA and 10.2 W with rev B's two detector inputs and four triggers). The FMC allows 1 A. The standard's allowance
for a module's heat is 10 W, which D+2 is over.

* **A fully used D+2 card therefore runs from its DC jack.** The carrier's 12 V then carries nothing.
* The figure does not count the outputs' load. Six outputs held high into 50 ohm add 0.58 A at 5 V, about 0.3 A at
  12 V. As pulses, their average is small.

* By typical figures it fits the 1 A, with 11 % to spare without a fan and 3 % with one (893 and 973 mA,
  `sim/budget_max.py`, D+2; 15 % before D+2); by maximum figures (1.07 and 1.17 A) it will not. The FMC's eFuse is
  therefore set to trip at about 1.25 A, as protection against a fault, not at 1.0 A, where it would trip in
  normal use. The carriers in the lab feed their FMC 12 V from their own 12 V input, so 1.1 A harms nothing; it
  is over what the standard promises, and the module says so in its status.
* **Run from the jack whenever a mast amplifier is fed or the board is hot**: the jack's eFuse then carries
  everything and the carrier's 12 V nothing.
* The heat goes where PLAN.md 3.8 says: the PA, the demodulator and the regulators on the half of the board that
  overhangs the carrier.
* What would bring it down, if a carrier objects: the nine TLV3801 cost 0.18 A at 3.8 V where TLV3604 would cost
  0.11 A; the detector front end (four comparators on two rails) costs about 0.17 A at 3.8 V and could be fitted
  only on the module that has detectors.

**10.3 The enable pins sit on dividers that the model computes.** A converter's EN is limited to 5.5 V and is
divided from the 12 V bus (1.6 V at 12.6 V; it starts the converter when the bus passes 9.4 V). The model's rule
for pins held only by resistors (`_dividers`) fails the build if such a pin is over its maximum.

## 11. Two witnesses for every part's pins

`docs/METHOD.md` 2.3 asked for two independent transcriptions. What is done is narrower and more independent:

* **the pins, the supply ranges and the absolute maxima** are what the model's rules consume, and what kills a
  board when misread. Each chosen part gets a second witness for those: a symbol drawn by someone else from the
  same data sheet (KiCad's library; rev A's library, whose symbols were built into boards that work), or, where
  there is none, a second reading of the sheet by a reader who has not seen the first;
* **the performance figures** are read once, each with its line cited and the citation checked by program.

JLCPCB's own symbol library would have been a witness for every part with a part code. Its server refuses
automated requests, so it is not used.

## 12. The synthesizers and the clocks: what is carried from rev A, and what is still to design

Written on 2026-11-25, before any of it was in the model, so the next step would start from facts, not memory. It
is all in the model now, and section 13 settles what this section left to design.

**Carried from rev A's generator** (`gen/sch_blocks.py`, `synthesizer()`, and `gen/levels.py` in the rev A
repository; that circuit locked and was measured):

* MAX2871 on its own 3.3 V rail: supply pins 6, 10, 16, 17, 28, 32, each with its capacitor; CE (pin 4) and
  RFOUT_EN (pin 26) pulled up through 10 k; SW (pin 5) open; RSET (pin 22) 5.1 k; 1 uF on each of pins 19, 23, 24.
* Reference into pin 29 through 100 nF. It needs 0.7 V peak to peak or more, 10 to 210 MHz.
* Loop filter, 80 kHz at a 25 MHz phase detector: CP_OUT (pin 7) to 390 pF, and to 820 ohm in series with 6.8 nF
  (C0G); then 2 k to TUNE (pin 20), with 160 pF there. The 6.8 nF and 160 pF are C0G at ±5 % since 2026-12-16
  (section 19.10).
* Each RF output pin: 27 nH to the rail and a 1.5 pF block. Output A to the modulator or demodulator's LO.

**Changed from rev A** (PLAN.md 3.3): each pull-up at its pin, never on a stub (REVB rows 12, 49); the two
synthesizers apart and under cans (row 57); the second output is not taken across the board to a jack (row 4).

**Still to design:**

* the reference tree. Sources: the TCXO, the VCXO (the receive synthesizer's reference, always), the REF IN jack.
  Takers: the transmit synthesizer (TCXO or REF IN), the FPGA's clock pair (any of the three, as LVDS), the REF OUT
  jack. One leg of an LVDS pair is about 0.35 V peak to peak, under the synthesizer's 0.7 V: the synthesizers take
  their references in CMOS, before any LVDS buffer;
* REF IN's squarer. Since D+2 it is the inputs' front end (section 8) into an SN65LVDT2 receiver for 3.3 V CMOS:
  a sine at its zero crossing, or a logic square at its middle, of any family;
* the VCXO's control: the FPGA's loop through the DAC8551, or the analog integrator, chosen by an analog switch;
* what the second RF output of each synthesizer does: off, or the self-test path's LO.

## 13. The rest of the circuit (2026-11-25, night)

`gen/blocks2.py`. Every block of PLAN.md section 3 is in the model; the rules pass in all seven power states.

* **Synthesizers**: rev A's circuit (section 12); output B tied to VCC_RF as the MAX2871's sheet asks for an unused
  output; lock detect on an LED and an expander pin.
* **References**: the TCXO or REF IN through an SN74LVC1G3157 to the transmit synthesizer (REF IN squared until D+2 by
  an SN74LVC1G17 biased at 1.5 V, +7 to +13 dBm of sine; since D+2 by a single-threshold input's comparator, section
  8, and an SN65LVDT2 receiver by the switch) and, buffered, to REF OUT; a CDCLVD1204 on 2.5 V sends that or the VCXO to
  the carrier's CLK0 as LVDS. Each of its two inputs is driven by an SN74LVC1G34 (rev B: SN74LVC1G17) beside the source, through 124 ohm
  into the line and, at the buffer's pin, 10 nF and 68.1 ohm to VAC_REF, with the - input on VAC_REF (1.06 Vpp about
  VAC_REF; its pins' limit is VCC + 0.2 V, kept on the first edge after a rest too). Until 2026-11-27 each source
  drove a 1k/1k divider at its own end; that reached the buffer on an edge a tenth of the 1.5 V/ns its sheet
  characterises it at (section 17.8);
  the VCXO's control from a DAC8551 or rev A's integrator, through a TS5A3159 and 100 ohm. The 2.40 V mid-point for
  the arms comes from the integrator's op-amp, through 22 ohm into 1 uF (the OPA2388's capacitive-load curve stops at
  1 nF).
* **Transmitter and receiver**: as their makers' application circuits (APPLICATION_FACTS_RF.md): 100 pF blocks, the
  PMA3-83LN+'s 18 nH input shunt and 39 nH choke, the PMA3-83MP+'s 33 nH choke, 0.3 pF at its pins and 1.7 V on Iadj
  from its own 8 V; the gain blocks on the 5.5 V bus through beads (their minimum is 5.0 V); the ADL5380's ENBL
  grounded (active low); rev A's balun with a 1.5 pF block in each balanced leg. A 1 k pick-off at each chain's end
  feeds a log detector (AD8317, 51 ohm and 47 nF, 500 ohm on TADJ); the transmit one through an absorptive switch
  that can send it, 26 dB down, to a 1 k injection at the LNA's input instead (self-test). **No filter bank** on these
  boards: two SP3T switches before the LNA would cost 1.8 dB of noise figure for filters not chosen, and JLCPCB
  stocks no 5 to 6 GHz filter.
* **Arms**: THS4541 at a gain of 1.81 from the demodulator's pins (402 over 22 + 200 ohm; 1.63 from its internal source, 25 ohm a leg; until 2026-12-16 written as 2: design review round 1) on 5.10 V, Vocm from the mid-point, DC coupled from the
  demodulator. Places for a feedback capacitor and an input capacitor are left unfitted. **Each output reaches its
  comparators through 22 ohm, with the feedback taken at the amplifier's pin** (2026-11-26, section 17): the data
  sheet says a capacitive load straight on the output "can lead to an unstable response" and asks for series
  resistors (its section 7.7 and figure 7-11: 17 ohm for 22 pF at this gain). A leg's load is 2 or 3 comparator inputs
  of 1 pF and about 12 mm of copper: 4 pF, 0.09 ns behind 22 ohm. The comparators' bias current (10 uA each at most)
  drops 0.7 mV in it, steady, and the thresholds' calibration takes it out.
* **Comparators, ADC, DACs**: as sections 7 and 3; the AD9251's serial lines and select on the carrier's side of the
  translator, because its pins are limited to DRVDD + 0.3 V (APPLICATION_FACTS_BB.md); its inputs through dividers
  that take the arms' 2.40 V to its 0.9 V: **200 over 124 ohm with 1.5 pF across the pair** since 2026-11-26 (0.92 V;
  77 ohm a leg, about 170 MHz into the converter), tapped at the amplifiers' own pins. They had been 1 k over 604
  with 4.7 pF: 29 MHz, a 12 ns edge, where PLAN.md 3.5 asks the ADC to show the received edge and the carrier loop's
  simulation samples the arms' own 320 MHz (283 MHz until 2026-12-16, at a gain of 2). Each leg takes 7.4 mA from its amplifier (30 mA in all on 5V0_A, 13 mA at
  12 V, which the model's budget does not count). **5V0_A is 5.10 V**: the DAC60508's gain of two needs VDD of 5.0 V or more.
* **Detectors and triggers**: sections 8 and 9's baseline (translator and LMG1025, 2 ohm into the cable). An
  open-drain inverter holds the modulator's DSOP (TX_MUTE, pulled up to 5V0_TX), another the IN- of OUT0 to OUT3's drivers (OUT_INH, pulled up to 5V0_OUT).
* **Housekeeping**: two TCA6408A behind a TCA4307 hot-swap buffer (their sheet asks for VCCP before VCCI, which the
  carrier's auxiliary rail would break); 16 telemetry channels on an ADS7953 (the VCXO's control, both log detectors,
  six rails, the four eFuses' currents, three thermistors); seven LEDs, six off from one bit and LINK from its own.
* **Mast feeds**: a TPS259470A from the jack's supply for each antenna, 0.5 A, enabled from software, off at rest.

## The LO pairs' polarity (2026-11-26)

Both synthesizers drive their mixer's LO pins + to − (`gen/blocks2.synth`), so the pairs do not cross between two chips
whose pins are numbered the same way round. The sign this turns over is not seen anywhere downstream:
- **Receive.** I and Q both change sign at the demodulator. The carrier loop locks to the idle carrier by driving Q to
  zero, and its feedback's sign is fixed by the loop, not by the LO: with I' + jQ' = −(I + jQ), the stable point of a
  loop on Q' is the one with I' > 0. So the idle still sits on +I as the comparators, SGN_I and the decision table see
  it; only the VCXO's phase against the received carrier differs by 180°.
- **Transmit.** The modulated carrier turns by 180°. The far receiver locks to the idle carrier as it arrives, whatever
  its absolute phase.

## 14. The jacks and their limits (2026-11-26)

Every external connector says on the silkscreen of its own face what it is, which way the signal goes and the
limit it must be kept to (`gen/jack_labels.py` writes the labels and finds each a place beside its connector; Jason,
Prompts 22 and 28). The labels are as
short as the room allows; this table is the whole of each.

| jack | label | carries | the limit, and where it comes from |
|---|---|---|---|
| J1300, TX antenna (end launch) | TX OUT +20dBm / DC OUT 10-15V | out: 5-6 GHz from the PA (PMA3-83MP+) through 1.5 pF; and the mast feed's DC through 1 uH | +20 dBm peak (PLAN.md requirement 8): an instrument needs an attenuator. **With the feed on, the jack carries the DC jack's 10 to 15 V** (0.5 A limit, a TPS259470A switched from software, off at rest): an instrument without a DC block must not be connected then, and no DC may be fed into it |
| J1350, RX antenna (end launch) | RX IN +16dBm MAX / DC OUT 10-15V | in: to the LNA (PMA3-83LN+) through 1.5 pF; the mast feed as TX | **+16 dBm continuous at most** (the LNA's absolute maximum, its data sheet L144; +19 dBm for 5 minutes, L142). It works with a peak of -57 dBm (3 x 3 grid; -53 for the 5 x 5) to -3 dBm, the top with the attenuator up (requirement 6; -75 until 2026-12-28). **The attenuator is set first**: at least 10 dB over -30 dBm, 20 dB over -20 dBm, 31.75 dB over -10 dBm (`docs/BRINGUP.md` section 3). The feed as TX |
| J1000 to J1060, inputs 0 to 6 (vertical) | IN0 / -2..+5V | in: 50 ohm (two 24.9 ohm, the foot switched to ground) or AC terminated; 100 ohm, clamps, a TLV3801 (section 8) | **-2 to +5 V at the jack** in the 50 ohm mode (the default); -1 to +2.5 V for levels when AC terminated. The terminations are 0805s of 0.4 W: +5 V may be held there. IN4 to IN6 are absent on ZCU102 J4 ("NOT ON ZCU102 J4" on the silk) |
| J1100 to J1150, outputs 0 to 5 (vertical) | OUT0 / OUT 5V | out: an LMG1025 on its own 5 V through 2 ohm | about 4.8 V into 50 ohm. Into 50 ohm only, and never driven from outside: held high into a short, 2.5 A would flow through the 2 ohm 0603. OUT4 and OUT5 are absent on ZCU102 J4 |
| J650, REF IN (edge) | REF IN 10MHz / -2..+2.5V | in: the inputs' front end (section 8), TERM_REFIN, into an SN65LVDT2 | **-2 to +2.5 V at the jack.** Since rev C the comparator has the jack's whole voltage (R650 is 0 ohm), so -1.0 to +2.6 V is the range it is specified for, 2.8 V either way its absolute maximum, and 5 V would push 18 mA through the clamp (until 2026-12-29 this row and the silkscreen said +5 V, rev B's figure). A GPSDO's sine (threshold near 0 V, 50 ohm) from about -10 to +10 dBm; +13 dBm reaches -1.4 V, harmless but outside the specified range: 3 dB before the jack. Or a 3.3 V logic square from 50 ohm (threshold at the middle of its swing). 10 or 25 MHz, as the synthesizer's registers are set. Rev B's Schmitt squarer needed +7 dBm or more |
| J670, REF OUT (edge, the 1 pps's place in rev B) | REF OUT / 3.3V | out: an SN74LVC1G34 on 3.3 V through 33 ohm | 3.3 V CMOS for an input of high impedance; into 50 ohm about 1.6 V and 32 mA, past the 24 mA its sheet recommends (50 is its maximum): to look at, not to run; REF IN, the TCXO, the VCXO or the station clock's 125 MHz, as selected |
| J350, DC jack | DC IN 11-15V 3A / Antenna Bias-T DC (Jason's words, Prompt 55; 0.75 mm text on end between U350 and the jack, section 19.5) | in: centre positive, through an SS34 (a reversed plug sees a diode) and an eFuse (TPS259470A, U350) | **11 to 15 V at the jack**: on above 10 V at the eFuse (402k over 54.9k, VUVLO 1.20 V), locked out above 17.2 V there and back below 15.7 V (402k over 30.1k, VOV 1.20 and 1.09 V; `tools/jack_range.py`), about 0.4 V more at the jack; 2.5 A limit (1.33k on ILM). A supply over 15 V is not for this jack: the eFuse leaves the card off, but the clamp D351 stands before it and begins to conduct at 22.2 V (until 2026-12-31 this line called 24 V harmless). **Not 28 V**: that is the eFuse's absolute maximum, and a plug pushed on to a live supply overshoots (C350 is 50 V, D350 40 V). It feeds the mast feeds and can feed the whole module |
| J1400, fan header (pins) | FAN 12V / 1: GND (0.75 mm, on end beside pin 1) | out: the 12 V bus through a TPS259470A (U1400), 0.5 A (6.49 k; the sheet's range for ILM ends at 6.65 k, and 1 % over that was outside: 0.44 to 0.59 A); pin 3 the fan's tachometer (10 k to 3.3 V), pin 4 PWM open | a 60 to 80 mm 12 V PC fan, 3- or 4-pin plug, pin 1 ground (section 19.5); the bus is the jack's own voltage when a supply is in it, so 12 V there |
| J101, FMC LPC (back) | FMC LPC / IN 12V, VADJ 1.8/2.5V (on the back) | in from the carrier: 12P0V, VADJ, 3P3VAUX; the fast LVDS both ways | 12 V at about 1000 mA typical as the radio alone, 1313 mA with rev C's station clock and tone, against the standard's 1 A (a fully used card runs from 12 V at its DC jack, section 10.2); VADJ 1.8 V (ZCU102) or 2.5 V (ZC706, ZedBoard), set by the carrier from the EEPROM |

How the labels are placed: beside their own jacks, nearer each than any other jack by 2.5 mm, over no pad and as
little as possible of any part's body; where the parts round a jack leave no room, the label stands off and a silk
arrow points to its jack. Reference designators give way (36 hidden on the board of 2026-12-10, build/capF8; the jacks' own among them),
and the board's name and revision went to the back.


## 15. Basic parts where they are good enough (2026-11-26)

JLCPCB charges $2.70 to load each Extended part code, per order, plus 35 % duty on it. Jason, Prompt 27: switch to
Basic parts where the Extended ones are not needed. Every Extended passive was searched again on JLCPCB that day, and
each line kept or changed for a stated reason (`gen/passives.json`'s "why" for each).

| line | was | now | why it is good enough |
|---|---|---|---|
| 10 pF 0402 (4, the RF amplifiers' bias decoupling) | Murata C0G ±1% | Basic C32949, C0G ±5% | at the chokes' cold end, which a 39 nH choke isolates from the line. **Since 2026-12-29 at the power amplifier only; the other three are 1 nF (19.21)** |
| 47 pF 0402 (3, self-test and detector taps) | Murata C0G ±1% | Basic C1567, C0G ±5% | DC blocks behind 1 kohm or into the detector's 51 ohm; past self-resonance both makers' 0402s are about 0.35 nH |
| 2.2 pF 0402 (2, the demodulator's baseband outputs) | ±0.05 pF | Preferred C1559, ±0.25 pF | a pole near 1.4 GHz, far above the 250 MHz arms |
| 4.7 pF 0402 (2, the fast ADC's input) | ±0.05 pF | Preferred C1569, ±0.25 pF | baseband (no longer fitted: 1.5 pF there since 2026-11-26, section 13) |
| 470 pF 0402 (1, the telemetry ADC's input) | C0G | Preferred C1537, X7R | it reads slow DC |
| 2.2 nF 0402 (4, the eFuses' ITIMER) | C0G | Preferred C1531, X7R | their sheet asks a 4 V rating only (L353); the 2 ms overload blanking becomes about 1.6 to 2.4 ms |
| 52.3 ohm (2, the log detectors' match) | Extended | 51 ohm, Preferred C25125 | with the AD8317's own input, 48.9 ohm: under 0.1 dB, which calibration takes out |
| 390 pF 0402 (2, the synthesizers' loop filters) | Murata C0G ±1%, short at JLCPCB | Yageo C541474, C0G ±1% (still Extended) | the same part class; the Murata line had 446 in stock against a 645-piece feeder minimum |
| 6.8 nF 0402 (2, the loop filters; 2026-12-16) | Murata C0G ±2% (C3856821), 4 in stock | Murata C1518206, C0G ±5% (Extended) | the loop's worst phase margin 46.7 degrees against 47.6 (section 19.10) |
| 160 pF 0402 (2, the loop filters; 2026-12-16) | Murata GCM C0G ±1% (C1864374), 6 in stock | Yageo C576706, C0G ±5% (Extended) | the crossover moves 1.3 % at most (section 19.10) |

Kept Extended, each because a Basic part would change what the circuit does: the RF chain's high-Q capacitors and
wire-wound inductors (their makers' measured files are in the cascade) and its 100 pF DC blocks (1.5 pF at the two antenna jacks since 2026-12-29, 19.23); the regulators',
eFuses' and power-good dividers (no Basic part at those E96 values; the nearest change a rail or a threshold, and
5V0_A must stay at 5.0 V or more for the DACs); the THS4541's 402 ohm, the ADC driver's 604 ohm (gone since 2026-11-26: its divider is 200 over 124 ohm, both already on the board), the PA's bias, the
transmit drive network, the loop filters' 820 ohm, 6.8 nF and 160 pF (C0G for the loop); the 600 ohm ferrites (the
Basic one is rated 200 mA, against 1 A); the 35 V 22 uF bulk capacitors (the Basic is 25 V, under twice 12.6 V); the
1 uH and 4.7 uH power inductors; the green LED (no Basic green 0603 exists). Six codes fewer to load; the order is
about $25 less (`mfg/cost_estimate.py`: $1,741 to $1,845 delivered for 5 PCBs, 2 assembled).

## 16. The carrier loop in the FPGA: the design the gateware is to follow (2026-11-26)

Simulated in `sim/lock/carrier_loop.py` with the board's parts and chains; the README's "Locking to the carrier" has the
figures. No hardware changes came of it: the DAC8551, the VCXO, the ADC and rev A's synthesizer filter are enough.

- **Why one lock point.** The grid is centred on the idle, so a PRBS of messages averages to the idle: the received
  signal keeps a line at the carrier, and the loop locks to it with I > 0. No Costas squaring, no 180° ambiguity.
- **Acquire.** 250 ns means of the ADC's samples (20 at 80 MS/s), 1024 of them into an FFT (+-2 MHz, 256 us, a Hann
  window, the peak interpolated). Jump the DAC by the beat over the VCXO's gain; wait 60 us; FFT again. The two
  readings and the jump give the gain (the data sheet gives the pull range, not the slope or its sign); repeat until
  the beat is under 2 kHz. Three FFTs from anywhere within +-550 kHz with the gain 0.8 to 1.2 of nominal.
- **Pull in.** A PI loop on atan2 of each microsecond's mean of the samples: crossover 3 kHz, zero at 750 Hz, its gain
  divided by the measured VCXO gain so the bandwidth does not depend on the part. One write to the DAC every 6 us,
  its proportional part from the mean of the errors since the last one; 7 us from the samples to the new code. (Until 2026-12-24 one write a microsecond and 2 us: that
  needed a 30 MHz clock, which this bus of 283 mm and nine chips cannot carry: 19.12. The slower writes cost 11° of the phase margin, 49° now.)
- **Track.** On the idle's own samples: each sample within +-0.5 step of the idle on both axes with both neighbours
  there too. The loop holds through every symbol by itself. Decision-directed (each sample against its nearest point)
  works as well when locked. Either takes over only once it has read under 0.2 rad for 50 us and the mean's phase over
  ~128 us is under 0.15 rad: both trackers have eight false zeros (36 to 135° away), the mean has none.
- **Watch.** While tracking, the mean's phase over ~0.5 ms; past 0.35 rad, back to pulling in. This is the false-lock
  check PLAN.md 3.5 asks for, done by the gateware in a millisecond instead of rev A's 2 s by software.
- **What not to do.** Track on every sample's mean with the 5 x 5 grid: its messages' Q becomes phase, 7.2° rms at a
  3 kHz loop (2.5° at 300 Hz), moving the corner points 0.46 step rms against +-0.5 step windows.
- **Still open.** The VCXO's and the TCXO's phase noise (neither data sheet gives any) sets how narrow the loop may be;
  measure it on the first board with the loop held. Interferers: the FFT takes the strongest line within +-2 MHz,
  so a CW stronger than the carrier there would be acquired; the lock watch does not see that. Check the far end's
  modulation (the idle's place and the messages' spacing) before declaring lock.

### 16.1 The signs, end to end (rev B, 2026-12-01)

An inverted arm is a mirror of the constellation, not a rotation (CLAUDE_PCB.md); both axes inverted alike is a
half turn, which the loop takes out. From the demodulator to what the FPGA sees, read from the model's nets
(gen/blocks2.py):

| stage | I | Q | where it is set |
|---|---|---|---|
| demodulator | IHI - ILO = +I | QHI - QLO = +Q | ADL5380 pin names |
| amplifier | I_AMPP - I_AMPN = +2 I | Q_AMPP - Q_AMPN = +2 Q | HI on IN+; OUT+ - OUT- = (Rf/Rg)(IN+ side - IN- side) |
| window comparators | IW3, IW4 on I_OUTP (high as +I passes their thresholds); IW1, IW2 on I_OUTN (high as -I does) | QW1 to QW4 the same | comparators(): _P high when the leg is above its threshold |
| sign comparator | SGN_I high when I_OUTP is above TH_SGN_I (set at the middle): I > 0 | none | U908 |
| fast ADC | channel B = **-I** (I_AMPP's divider on VIN-B) | channel A = +Q | adc(); docs/INTERFACES.md |
| analog fallback | none | integrates Q: VC_ANA falls while Q > 0 (Q_AMPP into the inverting input) | R635, R636, C636, R632 |
| VCXO | unknown: its data sheet gives the pull range, not the sign | | measured at start-up (above) |

So the one mirror in the receive path is the ADC's channel B, which the gateware undoes (I = -B). Until rev B a
comment in the model and docs/INTERFACES.md said both arms were inverted; that was true before Prompt 41 put HI on
IN+ and was left unchanged afterwards (re-derived for the audit, 19.2 item 4).

## 17. The top-to-bottom review (2026-11-26, Prompt 34)

Jason: "Take a step back and reassess the whole strategy from top to bottom." What was kept, what was found wrong,
what changed, and what was weighed and left.

**17.1 Kept: the architecture.**

- A carrier line on +I with the grid centred on it, a coherent zero-IF receiver, window comparators straight into the
  FPGA's fabric, and the FPGA's own LVDS pairs summed into a linear modulator. Nothing clocked is in the path: an ADC's
  pipeline alone (the AD9251's is 9 cycles, 112 ns) is ten times the budget. An envelope receiver needs no lock but
  has one dimension: 1 of 8 would be nine levels on one axis, where the grid has three on two.
- Where the turnaround's time is (LATENCY_ESTIMATE.md): the FPGA 3.0 to 3.4 ns (2.6 to 3.0 until a chip was measured on 2026-12-29), the two RF chains 1.9 ns as laid,
  the received edge about 1 ns, the comparator 0.23 ns, the ZCU102's own wires between its connector and the FPGA 3 ns there and back (measured on 2026-12-29; this list did not have them), and copper. **The card's copper has a floor set by the board's
  length**: the antennas are 111 mm from the connector, there and back is 222 mm, 1.5 ns at 6.7 ps/mm, whichever part
  of it is RF line and whichever baseband. Only a shorter board lowers that (20 mm is 0.27 ns), and the board is full.
  What the layout controls is the detours on top of it: 0.9 to 1.2 ns on the boards routed before this review.
- The baseband amplifiers stay. The comparators could take the demodulator's outputs directly on a 5 V supply, saving
  the amplifiers' 0.56 ns and their copper; but each window compares one leg with a DAC's voltage, so the leg's common
  mode is a threshold error, and the demodulator's is 3.2 or 3.8 V by which of its tables one reads, moving with
  temperature. The amplifier's common-mode loop pins it to the 2.40 V mid-point.
- The parts. Nothing was found that a better stocked part would do: the TLV3801 (225 ps, 5 ps of dispersion), the
  ADL5380 and ADL5375 (390 and 750 MHz of baseband), the PMA3-83 amplifiers (matched from 0.5 to 8 GHz, so no input
  network to lay out wrong, rev A's fault), the MAX2871s with rev A's loop filter.
- 120 x 68.5 mm. Six layers were kept at first and became eight the same evening (17.5).

**17.2 Found, and changed.**

| found | how | changed |
|---|---|---|
| The baseband amplifiers' outputs drove the comparators' inputs and their copper directly | the THS4541's sheet, section 7.7: "can lead to an unstable response" | 22 ohm in each output, feedback at the pin (section 13) |
| The ADC's divider hung on the comparators' nets, and the ADC was 60 mm away: every amplifier output net ran 80 to 176 mm with 4 to 19 vias | `tools/fastpath_lengths.py`; the nets' spans on the board of trial F4 | the dividers and the fallback integrator's 10 k tap the amplifiers' pins; the ADC stands beside the amplifiers, south of the demodulator's line to them, its data pins toward the board's edge |
| The ADC's input was 29 MHz wide (1 k over 604 ohm into 4.7 pF) | arithmetic; PLAN.md 3.5 asks it to show the edge, and `sim/lock` assumes it samples the arms' bandwidth | 200 over 124 ohm, 1.5 pF: about 200 MHz |
| The transmit drive's resistors were at the connector, their joined nodes 64 to 104 mm from the modulator | `sim/tx_line.py`: 36 % of overshoot, 1.8 to 3.0 ns to settle | at the modulator, the legs as 50 ohm lines: 10 % (6.7) |
| Every latency net's pin had a fan-out stub and via | the fan-out's rule gave every fine-pitch signal pin one | none on a latency net: the router lays those first and changes layer only where it must |
| The annealer's placement, by wire length alone: the -2.5 V charge pump beside the demodulator, the VCXO 18 mm from its synthesizer with a 70 mm control line through the logic, the carrier's clock buffer 32 mm from its pins, the nine window comparators over 30 mm | reading the placement against the schematic | every chip on a hand anchor by function (`gen/floorplan.py`), no annealing; the comparators one column at their pads in pad order, the amplifiers beside it with their own parts placed as a cell, the VCXO and its control beside the receive synthesizer, the charge pump with the detectors |
| The vertical jacks' grid stood between the connector and everything else | the floorplan | 4.4 mm further from the connector and 4 mm toward the transmit side: 19 mm of clear board beside the connector for the receive baseband; 30 ps on the detector and trigger lines |
| Supply rails as searched tracks were 27 % of the routed length and 35 % of its area (track width plus clearance); the three switcher buses were laid after the fan-out vias | the copper of trial F4 by layer and kind | the buses first, 0.8 mm, on In3; In3 the rails' layer |
| Every rail but the three buses was laid at 0.3 mm: the DC jack's 2.5 A, the FMC's 12 V, the switch nodes | `gen/copper.py`: one width for every rail | those start at 0.8 to 1.2 mm and narrow only where a pad will not take it (`HEAVY`) |
| 0.15 mm tracks with 0.127 mm between them left no track between two vias 0.8 mm apart | the router's grid: three cells a track | 0.10 mm and 0.10 mm, two cells (JLCPCB's six-layer limit is 0.09); planned stubs stay 0.15 mm, because a thinner one off the grid can own no cell |
| Via fences along the detector, trigger and reference jacks' lines | `gen/copper.fences` fenced every 50 ohm net | fences on the 5 to 6 GHz lines only: 119 where there were 228 |
| The model's fault tests had failed since the comparators were drawn (the tests wired in a "U900" of their own), unseen | running `build.py` after the circuit change | the tests' parts renamed, one stale case rewritten: 12 of 12 caught; `build.py` is now the first step of `tools/final_checks.py` |
| The notes and the README called 1 PPS IN a 50 ohm input | the model: R680 is unfitted | section 14 corrected: 10 kohm, the termination's place left for a source that needs it |

**17.2a The largest finding: the passives were not at their pins, and nothing measured it.** Found late in the review,
when the new cluster's bypass capacitors came out 8 to 12 mm from the comparators and the same measurement was then
run on the boards routed before (`tools/pin_distance.py`, new; pad to pad in the board's plane):

| on the board of trial F4 (the best routed until then) | parts | median | worst | over the limit |
|---|---:|---:|---:|---:|
| bypass capacitors up to 1 uF, to the nearest pin on their supply (4 mm) | 132 | 4.2 mm | 24.9 mm | 69 |
| larger capacitors on a supply (6 mm) | 34 | 6.1 mm | 21.9 mm | 17 |
| parts on a chip's own small net: feedback dividers, loop filters, references (4 mm) | 241 | 4.9 mm | 57 mm | 151 |
| the switchers' inductors and bootstrap capacitors (4 mm) | 4 | 5.3 mm | 13.0 mm | 2 |

The ADC's bypass capacitors were 15 to 20 mm from it, the transmit synthesizer's 11 to 17 mm from its pins, a
switcher's inductor on 13 mm of switch node and its input capacitor 7 to 10 mm from VIN. A board built from that
would have been lucky to lock and quiet enough for nothing. The causes, all in `gen/board.py`, and what replaced
them:

- **Each part's place was worked out before anything was placed, and a taken place meant "the nearest free spot to
  that place", not to the pin.** Now a part that serves a pin is searched for outward from the pin itself, on both
  faces, its serving pad toward the pin (`to_pin`).
- **Every fine-pitch chip's fan-out band was closed to every two-pin part on both faces.** In a cluster the bands
  join, and its parts were thrown out of it. Now a part keeps out of every band on the top and out of its own chip's
  on both faces, and may stand in another chip's band on the back.
- **Every bypass capacitor of a chip went to its first pin on the rail** (the count of what a pin already had was
  kept under another key): four capacitors in a line out from one pin, seven supply pins with none. Now a capacitor
  larger than the one declared before it shares that one's pin, and any other starts at the next pin
  (`bypass_pin`).
- **The order was the model's**, so a block declared early took the room of a later block's bypass capacitors. Now:
  bypass capacitors first, then the parts hung at a named pin, then the parts of small nets, then the rest.
- **The switchers, the baseband amplifiers and the comparators are cells placed by hand** (`gen/floorplan.py` CELLS:
  93 parts), the same for each chip of a kind.

After: bypass capacitors median 1.9 mm, none over 5 mm; the switchers' parts 2.9 mm; one part of 362 over its limit
(a bias resistor of the carrier's clock buffer, 6.1 mm against 6). `tools/pin_distance.py` is a step of
`tools/final_checks.py`. PLAN.md section 9 had asked for exactly this of the RF parts ("anchored by hand and the
distance measured by the build"); it was done for the 50 ohm chains and for nothing else.

**17.3 Weighed and left.**

- **Eight layers: first left, then adopted the same evening** (17.5). I had written here that JLCPCB's 8-layer
  stack-ups were not published and left the board on six. Jason (Prompt 36): "You can't read JLCPCB's 8 layer stack
  up? I find that hard to believe." He was right: one web search found a public copy of JLCPCB's own calculator
  data, with a template that keeps the six-layer board's 0.2104 mm of 7628 under the top copper.
- **A shorter board.** 0.27 ns for 20 mm, and no room.
- **A termination across each transmit pair at the modulator.** 6.7.
- **REF IN at 100 ohm instead of 50**, for more margin with a logic source. It would take a +13 dBm sine below
  ground at the squarer's input; 50 ohm keeps the +7 to +13 dBm range and leaves a 3.3 V logic source 0.10 V
  beyond both thresholds (section 14).
- **A dedicated power layer** (In3 as pours only). Tried on an earlier placement (trial M): 124 nets unrouted, with
  three layers left for signals.

**17.4 The simulations.**

- Informative, and each changed the board: the 2D solve of the 50 ohm line (0.30 mm, not the closed form's 0.29);
  the 3D solves of the launches (the through-hole SMA reflects half its power at 5.8 GHz: end launches, all four
  inner planes voided); the chains as laid from the makers' measured files (the demodulator moved to the chain's
  end, the necks, the LO pairs' swap, the relief windows); the transmit drive from the FPGA maker's models; the
  carrier loop (track on the idle's samples, not the mean).
- **Missing until this review: anything at circuit level between the demodulator and the comparators, and between
  the connector and the modulator.** Both faults there (the amplifiers' capacitive load, the drive's unterminated
  run) were in the part of the board no simulation looked at. `sim/tx_line.py` now covers the second. The first is
  the data sheet's own rule and an RC (22 ohm into 4 pF); a transient with TI's model of the THS4541 on the routed
  copper would be the better check and is not done.
- Still to run on the routed board (SIMULATION_PLAN.md rows 6 to 10): the supply pins' impedance, the transmitter's
  leak into the receiver, the rails' drop (`tools/rail_drop.py` runs in the release gates), the pairs' skew, the
  layout gates.
- **The received edge** was the largest unknown (rev A's was twice its model's). One candidate, rev A's resonant input
  branch, which lost 30 dB at 5.8 GHz, was excluded for this board here, and on 2026-12-28 for rev A too: its RF chains as laid
  change its edge by 0.2 ns. The cause is the capacitance of its long baseband wires (section 19.20). How to measure the edge on this board without a probe: sweep a window's
  threshold and time its comparator's edge in the FPGA (225 ps comparators, a 21 ps time stamp), which samples the
  waveform at the comparator's own input.

**17.5 Eight layers** (`gen/stack.py`; `docs/research/JLC_8LAYER_STACK.md`).

| layer | six layers, as it was | eight layers, JLC08161H-7628 |
|---|---|---|
| F.Cu | parts, 50 ohm lines, routes | the same |
| In1 | ground, 0.2104 mm under F | ground, **the same 0.2104 mm of 7628 under F** |
| In2 | signals, 0.4 mm from In1 and 0.2 mm from In3's signals and rails | signals between two grounds, 0.2 mm from each: the latency lines, 50 ohm at 0.15 mm |
| In3 | signals and every rail | ground |
| In4 | ground | the supplies: the three buses and every rail |
| In5 | | signals, between the supplies and a ground |
| In6 | | ground |
| B.Cu | parts, routes | the same |

- **What it buys**: the rails off the signal layers (they were 27 % of the routed length and 35 % of its area); no
  two signal layers facing each other 0.2 mm apart; a ground plane beside every signal layer; the same four signal
  layers for the router, with nothing else on them.
- **What carries over unchanged**: everything solved for the top layer (the 0.30 mm line and its gap, the relief
  windows under the 50 ohm lines' pads, the cascade's pad model), because the dielectric under F is the same.
- **What had to be redone**: the antenna launch's 3D solve, on the eight-layer stack with all six inner layers voided
  under the pad (`sim/launch/endlaunch.py`); the as-laid extraction's table of what lies under each layer
  (`sim/aslaid/extract.py`: through a relief window the pad now sees In2's fill 0.41 mm down, not 0.61).
- **The launch on eight layers** (`sim/launch/el8_In1toIn6*.log`). With the six-layer board's geometry it came out
  where that one had, 0.05 dB short of the 15 dB line. Five more solves found which dimension matters:

  | taper from the 1.5 mm pad to the 0.30 mm line | void under the pad | worst S11, 4.9 to 6.0 GHz |
  |---|---|---|
  | 1.5 mm | 3.0 mm | -11.8 dB |
  | 1.0 mm (the six-layer board's) | 3.0 mm | -14.9 dB |
  | 1.0 mm | 4.0 mm | -14.5 dB |
  | 1.0 mm | 2.6 mm | -14.5 dB |
  | 0.5 mm | 3.0 mm | -19.2 dB |
  | **0.25 mm** | **3.0 mm** | **-23.1 dB** (-24.0 at 5.8 GHz; -18.7 over 3.9 to 7.2 GHz); solved again on 2026-12-24 it is **-17.2 dB**: section 19.12 |

  The taper lies beyond the voids, over In1 0.21 mm below, and is wider than the line there: a shunt capacitance,
  smaller the shorter it is. The eight-layer board has 0.25 mm (`gen/launch_geom.py`), 8 dB inside the line.
- **What is not known**: the price. The template's record carries a fee of 330 with a coefficient of 55, units not
  stated (its six-layer counterpart cost $33 on an earlier order); `mfg/cost_estimate.py` carries the bare boards as
  an estimate until a cart gives the number.
- **Before the order**: the table is a third party's copy of JLCPCB's calculator data from 2026-10. Compare it with
  the Layer Stackup dialog on the order page (TO_FETCH 16).
- `COSTASLINK_LAYERS=6` builds the six-layer board as it was.

**17.6 The first full route on the new placement, and what it showed** (2026-11-27, `build/trialW2`, six layers, the
latency nets frozen first). 17 of 433 nets were left in pieces after 2.5 hours. Instead of another run, each
failure was traced to its cause; the next run waited until a ten-minute diagnostic came back clean
(`COSTASLINK_FASTFREEZE=1 COSTASLINK_DIAG=1`: the planned copper, the latency nets frozen, then every other net routed
alone and taken out again, with what bounds the pocket of each one that fails).

| what was found | how | what was changed |
|---|---|---|
| Every walled-in pin had no via of its own: its only way out was on the top, and a frozen latency line or a neighbour's track had closed it | `tools/pin_walls.py` (new: every other net's copper round a pin, by bearing) on the 12 walled pins | below |
| 113 chip pins had found no place for a via. Most, because another chip's pads stood 1 to 2.5 mm in front of them (a pin's two rows of vias need 1.8 mm, and so does the chip facing it); the rest, a part on the back or a bus on an inner layer | the fan-out now prints, for each pin it leaves, what stood at each place it tried | ten chips turned or moved in the floorplan (the list is in `gen/floorplan.py` above `FIXED`); a via under the body for a chip with no exposed pad (the TSSOPs, the VSSOPs), whose outward lane is then given up to the chip facing it; no part, on either face, where a pin's via goes. 113 pins without a via became 46: sixteen are the switchers' and the synthesizers' pins with their own parts hand-placed against them |
| The latency lines, laid after every pin's escape lane was lifted and then frozen, ran across other pins' only exits | the walled pins' neighbours were latency nets in 5 of 12 cases | laid while every other pin still holds its lane; a latency line a sibling walls in (the next pin's line turned across its exit) has the sibling taken up and laid after it |
| The power buses, kept out from under fine-pitch chips on the supplies' layer alone, crossed under them on the next layer, and when that was closed, on the back | the fan-out's reasons: "3V8_SW:track" on In2, then on B.Cu, at 8 and 14 pins | kept out on every layer, with a window round each of a bus's own pads on that pad's face; the switchers and fuses, whose nets the buses are, exempt |
| **The DC jack's diode was treated as an SMA jack**: its package is called SMA (DO-214AC), and the code that cuts an antipad under each SMA's centre pin matched the name. A 4 mm square was cut out of all six inner layers and the back under the diode, and a bus capacitor beside it could not be reached | a net walled in by "keep: 228 cells" and nothing else | the match excludes `D_SMA` (three places) |
| **A 50 ohm net laid as 131 mm of line round half the board**: the receive detector's input, three pads within 9 mm. The top-only pass joined two of them by the only top-layer path there was, x 61 to 96 and y 19 to 65, failed the third, and left the copper | the fan-out's reasons named `RXDET_IN` in front of three chips 40 mm from its pads | that pass is confined to 6 mm round a net's pads and takes out what a failed try laid; the net has its two vias under the detector again |
| **Nets crossing on the same layer, 29 times**, on the routed board | `tools/drc.py` on the trial | the negotiated router's test for two nets sharing a cell sampled a track's centre line every 0.05 mm and counted a cell only where a sample fell exactly on its centre: along a diagonal, at the two ends. Now every cell within 0.036 mm of the line |
| **93 hole-clearance errors of 5 um** | the same DRC | at 0.095 mm of spacing a via's pad keeps other copper 0.320 mm from its centre, and the 0.2 mm hole clearance asks 0.325. A via now keeps 0.335 mm, laid first or second |
| Eleven long nets ran out of search budget with nothing in their way | the diagnostic's "search budget" against "walled in" | on five routing layers, each with its own direction cost, a long net's best path costs some 10 % more than the straight line the heuristic knows, and an exact search opens every state inside that margin. A search that runs out is tried once more with the heuristic weighted 1.6 |
| A paddle via landed on a bus's track on the back | DRC on a partly routed board | the vias in an exposed pad are checked against every layer |
| A trigger translator's direction pin, tied to its own supply pin across the body, was walled in by the latency net beside it | the diagnostic | such a pair is tied under the body before anything else is laid; every chip's supply pins now get a planned via, whatever the pitch |
| The FMC's I2C buffer stood in the trigger drivers' row with a trigger line under its body: its anchor, between two jacks, had never fitted (5.9 mm of pads in a 6.4 mm gap) and the placer had dropped it 3.8 mm south. FMC_SCL and FMC_SDA failed on every board | the diagnostic, then a render | anchored on open board at (45.7, 39.6), between the trigger lines and the Q demodulator lines |

**17.7 The transmit drive at the modulator, laid by hand** (2026-11-27). Following the I2C lines' failure to the
modulator's corner showed what the placer had made of the drive network's 28 resistors, which the review had moved
to the modulator and left "hung at the pins":

| what | as the placer left it | now |
|---|---|---|
| the 124 ohm from each baseband pin to ground, the divider's 174 ohm, the trim's 909 ohm | within 5 mm: BBQN's 124 ohm 5.0 mm from its pin and its 174 ohm 4.3 mm; the copper on BBIN's node 11.2 mm against BBIP's 4.3, BBQN's 10.9 against BBQP's 2.8 | a cell (`floorplan.CELLS["U740"]`): mirror images about the chip's centre line. North (I), three in a row on the top, pads on the pin's node toward the chip, 1.05 mm apart. South (Q), the 174 ohm on the top at the pin and the other two on the back at the row's end (the row's next places are the synthesizer's courtyard and its output inductor) |
| the sixteen 68.1 ohm, one a leg | a pair's two resistors 2.5 to 5.6 mm apart, the - legs' on the far side of the chip from their own 174 ohm | each pair's + resistor on the top and its - resistor on the back at the same place; the four I pairs in a column 5.3 mm west of the chip, where the lines arrive, the four Q pairs 4.8 mm east. Each joined node is a bus down its column and 4 to 6 mm to its 174 ohm |
| the two legs of each FPGA pair, each a 50 ohm line of its own | laid one at a time: up to 13 mm apart across the board, and 70 to 81 ps different in length on three pairs of eight (`tools/pair_skew.py`, new). No delay tap in the FPGA moves one leg of a pair against the other | the second leg is laid along the first (`copper.partner`, the router's `guide`), and where they still differ the longer is laid again along the shorter. The gate: 30 ps a pair, a tenth of the driver's edge |
| the comparators' LVDS pairs | the + leg 1.4 to 5.3 mm longer on every one (10 to 38 ps): the TLV3801's OUT+ and OUT- are at the ends of opposite sides, and the column stands with one side toward the connector | left, with its own limit of 40 ps: the cure is length added to the shorter leg, on the path the board exists to shorten, and the difference is a fixed offset of each comparator, calibrated with its threshold |

What it measured, the latency nets laid alone on the planned copper (`tools/fastpath_lengths.py`,
`tools/pair_skew.py`):

| build | what was new in it | transmit pairs, longest leg | drive network | a pair's two legs, worst | each pin's node, copper (I+ / I- / Q+ / Q-) |
|---|---|---|---|---|---|
| `build/fast8` (lengths), `build/diagV11` (legs, nodes) | the placer's network, legs laid singly | 722 ps | 119 ps | 81 ps | 4.3 / 11.2 / 2.8 / 10.9 mm |
| `build/diagV13` | the pins' cell; legs laid along their partners | 818 ps | 103 ps | 119 ps | 2.1 / 6.5 / 4.3 / 4.6 |
| `build/diagV15` | the line resistors as stacked pairs in two columns | 681 ps | 82 ps | 42 ps | 2.2 / 8.0 / 5.5 / 4.6 |
| `build/diagV16` | the longer leg laid again along the shorter; a lane cut where a pad stands in it | 727 ps | 75 ps | 67 ps (one pair; the rest 17 ps) | 2.2 / 2.6 / 5.5 / 4.9 |
| `build/diagV20` | pair by pair; the columns 1.5 mm from pair to pair; a via at every supply pad | 708 ps | 63 ps | 28 ps | 2.2 / 2.5 / 5.6 / 4.9 |

With the receive side's 428 + 24 + 73 + 163 ps on `build/diagV20` the turnaround's copper is 1.46 ns, against 1.49 ns
on `build/fast8` and 1.53 ns on the six-layer board (`build/trialW2`).

**These figures were corrected on 2026-11-27.** The two length columns and this paragraph first read 620, 691, 607,
594 and 595 ps and "1.26 ns, against 1.37 and 1.55": `tools/fastpath_lengths.py` listed the six-layer board's copper
layers by name, a track on In5 was joined to no via in its walk, and a net with one was reported as 0 mm and left out.
Thirteen of the sixteen transmit legs were, so each "longest leg" was the longest of the three on In2 alone, and the
receive side's 394 + 24 + 44 + 140 was short in the same way. The tool now takes every layer, counts a via standing
in a pad, and fails on a net it cannot walk (section 17.8). What the changes of this section bought is therefore the
drive network (119 to 63 ps), the pairs' matching (81 to 28 ps) and the pins' nodes, and not the 0.1 ns of turnaround
first claimed for them; eight layers against six is 0.09 ns, not 0.18.

Three more things this turned up:

- **The detectors' threshold dividers were in the latency class** (`netclass.FAST_PATTERNS`): DETx_HI_D, _LO_D,
  _HI_DIV and _LO_DIV are a DAC's levels through 10 k and 15 k to an amplifier. Laid first and frozen with the real
  latency nets, they walled in a divider resistor's -2.5 V pad on two diagnostics. Out of the class.
- **Every supply pad of a two-pad part now gets a planned via** (318 pads, from 120 "crowded" ones): a rail goes
  down to its own layer in any case, and a pad left to the router has only its own face to leave by.
- **Keeping the latency lines to In2** (In5's cost for them 2.0 instead of 1.2, so that In5 stays free for the nets
  that cross them) was tried and was worse: In2 cannot take sixteen legs side by side, and four pairs came out 41
  to 116 ps apart (`build/diagV21`). Reverted. The ADC's four low data lines, which run 85 mm up the connector's
  side across every transmit and comparator line and had run out of search budget on each diagnostic, get a
  longer last search instead (4 million steps).

The numbers of the routed board are in section 17.8 and the release's log.

The lesson common to most of these is in `~/OpticsPCBs/CLAUDE_PCB.md`: a router's "in pieces" is the end of a chain,
and each link (no via, because a neighbour is too close, because the floorplan never asked how much room a fan-out
needs) is cheaper to find with a ten-minute diagnostic than with another route.

### 17.8 The first full eight-layer route, and what it showed (2026-11-27)

`build/trialX5`: 692 parts, 7838 tracks, 2605 vias, two hours and twelve minutes; the negotiation went from 165 nets
sharing 6698 cells to none in twelve rounds. One net of 433 was left in pieces, and DRC on the rest, run before
anything was done about that net, had no crossing and no hole-clearance error (17.6's two router faults stay fixed).
What that one net and that DRC led to:

| found | how | what changed |
|---|---|---|
| **The latency figures of the last two days were too low.** The routed board's turnaround copper is 1.44 ns, not the 1.26 ns reported for the latency-only build; the six-layer board's was 1.53 | `tools/fastpath_lengths.py` named the six-layer board's layers; a track on In5 joined nothing in its walk and its net was reported as 0 mm and left out: 13 of 16 transmit legs, so "the longest leg" was the longest of three. Found when the tool's "longest" (81 mm) was shorter than a leg `tools/pair_skew.py` printed beside it (92 mm) | Every layer; a via standing in a pad counts; a net with copper and no path between its pins is an error, and the tool prints the turnaround's sum. Section 17.7's table is corrected. Each transmit leg is 3 to 18 % longer than the straight run between its ends (the longest 91.6 mm for 81.6), so about 85 ps is the most a better route of them could still give |
| **The one net in pieces was the VCXO's clock to the clock buffer**, shut in at both ends: 353 cells round a divider resistor's pad (a telemetry line wound round three sides of it) and 6477 under the 2.5 V regulator, where the placer had put the clock buffer's input capacitors among the regulator's thermal vias | the router's "walls of" line; `tools/pin_walls.py` | The rip-up pass took the walls of the pocket searched last only, the net stayed shut at its other end, and everything was put back. It now takes every pocket of the net, the smallest first, a wall from each in turn, the nets with most copper on the pocket's edge first, and never a bus |
| **That clock reached the buffer on an edge a tenth of what the buffer asks.** The CDCLVD1204's sheet wants 1.5 V/ns of an LVCMOS input; each oscillator (edges up to 5 and 8 ns into 15 pF) drove a 1 k/1 k divider at its own end and the divided clock crossed the board on a 500 ohm line: 0.11 to 0.22 V/ns | reading the net that would not route, then `sim/clk_edge.py` | A 74LVC1G17 beside each source, 124 ohm at its output, and at the buffer's pin 10 nF and 68.1 ohm to VAC_REF (the line's end), the - inputs on VAC_REF: 1.06 Vpp about VAC_REF at about 0.9 to 1.0 V/ns (with the driver's edge assumed 1.0 ns; its sheet gives none), and inside the pin's absolute limits on the first edge after a rest, which the old circuit was not. Two chips and two capacitors more, six parts fewer: 690 |
| **The clock buffer's own parts had no place** | the same pocket | The buffer turned half round: inputs to the free strip along the edge, outputs to the connector, nothing toward the regulator; its five input parts placed by hand in that strip (`floorplan.CELLS`) |
| **Two status LEDs stood on a mounting hole's pad**, one shorted to it | DRC: `shorting_items`, `courtyards_overlap` | The placer had been moving three of the four LEDs out of their row; on the 26th I fixed them in the row without asking why it moved them. The row is now west of the hole, and `gen/board.py` stops before routing if any part stands on a hole or a fiducial (round test) or two courtyards overlap |
| **Four clearance errors of 10 to 40 um**, each the end of a 0.8 mm bus track at a via | DRC | The search checked a path's cells for the track's width, but the cell a via lands on only for the via (0.24 mm from its centre; a 0.8 mm track needs 0.4). A wide track now leaves a via at the via's pad width for its first grid step (`routing.lay`); one step on, the full width is where the search proved it fits. Refusing the landing instead (`router.LAND_CHECK`, kept for the self-test) was tried first and was worse: a 0.8 mm bus could then come down beside no pad on the back, went round under the transmit synthesizer on the open face and took the places of four of that chip's vias (`build/diagY1`). For a board routed before: the tidy pass narrows such an end the same way |
| **Two vias of one net 0.2 mm apart**, their drills overlapping | DRC: `hole_to_hole` | One path had changed layer twice two cells apart. No second via within six steps of a path's last (`router.VIA_APART`); the tidy pass makes one of such a pair |
| **Three ground-fill islands with a ground pad and no via** | DRC: "unconnected" between two ground zones | `tidy.stitch_islands` existed and was never called. Called after the tidy pass |
| **Both end-launch pads reported at the edge on every board** | DRC | A pad that ends on the edge "collides" with it even at 0 mm of clearance; the rule for those two footprints is now `severity ignore`. `tools/launch_check.py` measures the pads in the gerbers |

Four more from the ten-minute diagnostic of the placement that came out of this table (`build/diagY1`), found
while the full route of it was twenty minutes in; the route was stopped:

- **The transmit inhibit's inverter (U795) stands between the transmit regulator and the transmit resistors'
  column**, its output pin toward the column. The latency lines come up their vias exactly there, and with the clock
  buffer's parts new in the strip they pass, their vias moved and closed the pin in (105 cells). A five-pin chip got
  no planned via on a signal pin, only an escape lane. **Every chip with pins 0.8 mm apart or closer now gets the
  fan-out, from four connected pads up** (it asked six), and the placer keeps two-pin parts out of a small
  fine-pitch chip's via places on both faces as it does for a large one's (a pull-up and a capacitor on the back
  stood in this inverter's). The inverter itself moved 0.3 mm: there is one place 0.9 mm wide where its lanes
  leave both the regulator's output pin and its own output pin their vias.
- **The transmit reference's clock driver, placed below its switch, stood in the I2C expander's fan-out rows**: four
  of that chip's pins without a via. The placer does not hold an anchored chip out of another chip's rows; it now
  prints which chips stand in which. On the back now, west of the switch.
- **The 3.8 V bus ran under the transmit synthesizer on the back** and took the via places of its three SPI pins and
  a supply pin. The buses are laid before any fan-out via, kept out from under the chips; a bus pad that cannot be
  reached that way (the transmit regulator's bead, in a ring of chips) gets a last pass with the two faces open,
  and that pass also ran before the fan-out. It now runs after it. (Last night's board did not show this: its
  rip-up pass had taken the bus up and laid it again along the board's edge.)
- **With the two-pin parts moved by all this, the chip-select decoder's bypass capacitor came out 6 mm from its
  pin** (the place under the pin is the regulator's input capacitor's). Placed by hand just north of the pin.

**Resuming a route.** `COSTASLINK_RESUME=<board>` brings the router back to a saved board's state in the six minutes
the planned copper and the latency nets take (they are laid again; the latency pairs came out to the last via as the
first run's), takes every other net's routes from the file, and goes on to the rip-up pass. The first version kept
the buses as the planned stage lays them; the first run's rip-up had moved a bus, and the result had 85 shorts. Every
net the router can move is now taken from the file, and DRC on the resumed board then matched the first run's item for
item (`build/resumeX5b`). `COSTASLINK_RESUME_OLD=1` lays the planned stage with the router as it was before the two
via rules, for a board routed before them.

It is for the same placement. It also routes again what no longer fits a changed one, and that was tried on the
placement of this section (57 parts moved, four added, six gone; `build/resumeX5c`): the fan-out's vias move with the
parts, 126 nets had to be routed again on a full board, three were left in pieces, and the buses, kept as the file
had them, shorted against latency lines laid afresh (22 shorts). A changed placement gets a full route
(`build/trialY1`).

`sim/clk_edge.py`, the clock's edge at the buffer's pin:

| clock | circuit | the oscillator's edge | swing | 20 to 80 % |
|---|---|---|---|---|
| the transmit reference (TCXO) | before: 1k/1k at the oscillator, 25 mm of line | a typical part, 2 ns assumed | 1.49 V | 0.22 V/ns |
| the transmit reference (TCXO) | before: 1k/1k at the oscillator, 25 mm of line | the sheet's maximum, 8 ns | 1.49 V | 0.13 V/ns |
| the transmit reference (TCXO) | after: 74LVC1G17, 124 ohm, 25 mm of line, 68.1 ohm to VAC_REF | any (the buffer's own 1.0 ns, assumed) | 1.06 V | 0.89 V/ns |
| the VCXO | before: 1k/1k at the oscillator, 60 mm of line | a typical part, 2 ns assumed | 1.49 V | 0.13 V/ns |
| the VCXO | before: 1k/1k at the oscillator, 60 mm of line | the sheet's maximum, 5 ns | 1.49 V | 0.11 V/ns |
| the VCXO | after: 74LVC1G17, 124 ohm, 60 mm of line, 68.1 ohm to VAC_REF | any (the buffer's own 1.0 ns, assumed) | 1.06 V | 0.94 V/ns |

The 1.5 V/ns is the sheet's figure for a full 2.5 V LVCMOS swing; the same input takes 0.3 Vpp at 800 MHz as a
differential one, which is 0.75 V/ns at most. The swing is held to 1.06 Vpp, and the edge with it, by the first edge
after the clock has stood still: the 10 nF then holds the line's resting level, and the whole step lands on one side of
VAC_REF. At the corners (VAC_REF 1.1 to 1.35 V, the 3.3 V rail 5 % either way, the driver 10 to 30 ohm):

| at the driver / at the pin | the pin on that first edge | allowed |
|---|---|---|
| 124.0 ohm / 68.1 ohm (the board) | -0.07 V to 2.52 V | -0.2 V to 2.7 V |
| 68.1 ohm / 100.0 ohm (first drawn: 1.75 Vpp, 1.4 V/ns) | -0.85 V to 3.30 V | -0.2 V to 2.7 V |

The circuit before the change put 1.25 + 1.65 = 2.9 V on the pin on that edge.

### 17.9 Why eight layers bought 0.09 ns, and five tries at more (2026-11-27, Prompt 39)

Every inner layer here is the same FR-4 at 7.1 ps/mm, so a layer more can shorten nothing but detours and vias. On
`build/trialX5` the turnaround's copper is 1.44 ns as routed; with every latency line straight between its ends and
two vias on each it would be 1.22 ns (`tools/fastpath_lengths.py`'s nets, their pads' positions). Distance, which the
floorplan sets, is 85 % of it. Six layers had 0.31 ns of detour and vias, eight had 0.22 last night and have 0.19 on
`build/trialY2` (1.41 ns).

Where that 0.19 ns is, on the routed board's paths: each long transmit leg takes two to five vias in its first 15 mm,
leaving the connector among the comparators' 26 lines and the connector's own pads' vias (60 latency nets in a strip
12 mm wide, on two inner layers and the back); the Q axis's legs go round the transmit synthesizer or through the gap
between it and the modulator; and every via is a through via, so a chip's vias stand in the way on every layer.

Tried, each a build of the latency nets alone on the placement of `build/trialY2` (8 minutes):

| build | what | receive + transmit | turnaround | cost |
|---|---|---|---|---|
| `build/diagY3`, `build/trialY2` | as it is: the chips' vias, the pads' and ground vias, then the lines, the shortest first | 659 + 753 ps | **1.41 ns** | |
| `build/fastLF` | the lines before any via (`COSTASLINK_LINES_FIRST=1`) | 602 + 724 | 1.33 | 66 more chip pins without a place for their via (121 against 55): the transmit synthesizer's, the comparators' decoder's, the I2C expander's |
| `build/fastB2` | the lines after the chips' vias and before the pads' and ground vias (`=2`) | 651 + 767 | 1.42 | 56 pads fewer with a via |
| `build/fastSA` | the I axis's legs on In2 and the Q axis's on In5, the resistors in the connector's pin order (`COSTASLINK_SPLIT=1`) | 677 + 836 | 1.51 | five pairs over 30 ps |
| `build/fastSB` | that, and before the pads' vias | 651 + 811 | 1.46 | three pairs over |
| `build/fastLG` | the long lines before the short ones (`COSTASLINK_LONG_FIRST=1`) | 705 + 785 | 1.49 | the legs 52 ps shorter, a drive node 18 mm long |
| `build/fastLG2` | that, and before the pads' vias | 666 + 710 | 1.38 | a drive node in pieces, one pair at 44 ps |

The layer split was my guess at the cause (that the two axes' legs change layer to cross each other) and it was wrong:
with a pair's two legs held to one layer the second leg could no longer run under the first, and came out longer. The
orders move the result by 0.03 to 0.08 ns either way, which is the spread of this router's choices. Only laying the
lines before every via is a clear gain (0.08 ns), and it is paid for in pins without vias, the cause of the nets left
in pieces two nights ago. None of it is on the board. The switches stay in the code, off.

What would take the rest: a corridor for the long lines in the floorplan, as the 50 ohm lines have (the chips whose
vias stand on `build/fastLF`'s paths moved off them): about 0.1 ns for a re-floorplan of the north-west quarter.
The outer layers are 14 % faster (6.1 ps/mm), 0.13 ns on the long lines if they could run on the back, which holds
270 parts and the connector. And the distance itself: the mixers at the connector with the 50 ohm lines running the
board on the top (about 0.2 ns, for 1.5 dB of line a chain and the RF floorplan again), or the antenna jacks nearer
the connector.

### 17.10 The board that routes whole (2026-11-27): `build/trialY2` and four resumes

`build/trialY2`, the full route of the placement of 17.8 (73 minutes): 4 of 433 nets in pieces. From there by
resumes of six minutes each (`COSTASLINK_RESUME`), every one followed by DRC:

| build | what | nets in pieces | DRC |
|---|---|---|---|
| `build/trialY2` | the full route | 4: a switcher's supply pin, a telemetry line, a threshold line, the transmit loop filter's node | |
| `build/resumeY2a` | the rip-up pass with every net rippable | 2 | |
| `build/resumeY2b` | the loop filter's 820 ohm and 6.8 nF in the synthesizer's cell (3 parts moved); the search from a net's enclosed end | 0 | no error; one ground pin joined to nothing; 56 dangling stubs |
| `build/resumeY2c` | the ADC's regulator 2.5 mm east, out of the ADC's via rows (5 parts moved) | 0 | 8 shorts: the saved 3.8 V bus on the new ground vias |
| `build/resumeY2d` | the same from `resumeY2b`, a bus with a moved pad kept as laid; contained tracks removed | **0** | **no error, nothing unconnected, 6 dangling stubs** |

What each showed:

- **The nets the short-join pass had made whole could not be taken up.** The rip-up pass takes up only a net it has
  a routing spec for, and a spec was written when a net was first routed by the long search; 229 nets joined by the
  short pass had none. A switcher's supply pin shut in by its own enable line: "0 nets taken up". Every rail and
  signal now gets its spec before the routing.
- **A search that "walls in" after flooding the board has found its goal enclosed, not itself.** Two nets failed
  after 2.5 million steps from one pad; the pad at the other end was the enclosed one, the search from it was skipped
  (a rule of the 24th: "every other piece is shut in"), no pocket was recorded and nothing was taken up. A piece now
  counts as shut in only if its search stayed inside a pocket.
- **The transmit loop filter's 6.8 nF, a part with no chip pin on its net, had been placed by the legalizer 7 mm
  from its resistor**, among other parts' ground vias, and its pad could not be reached at all. It and the 820 ohm
  are in the synthesizer's cell now, in line under the 2 kohm (section 17.8's new gate had measured the 7 mm; the
  limit I gave that gate, 8 mm, let it pass, and the router then found what the gate had not).
- **The ADC's 1.8 V regulator stood in the ADC's via rows, and its ground pin, between its two input pins, had no
  via, no track and no way to either**: it was joined to a patch of the top fill and to nothing else, on every board
  routed since the floorplan of the 26th. DRC had said so each time, as "unconnected" between two ground zones, and
  I had read those lines as islands of fill wanting a stitching via. The placer's new line (17.8) names the pair.
  The regulator moved 2.5 mm east, where the top was empty.
- **A wide supply's planned stub and its trimmed copies.** Each resume put back, beside the stub the planned stage
  lays, the shorter copy the tidy pass had left the time before: 56 and then 84 dangling tracks. The resume no
  longer takes a track that lies inside one laid here, and the tidy pass removes any that lies inside another.
- **Still to change before the next route from scratch** (it alters the planned copper, so not during these
  resumes): the buses are laid while every pin's escape lane counts as that pin's copper, and a switcher's supply
  pin whose lane touched its own input capacitor's pad counted as joined; the rip-up pass joined it afterwards.

### 17.11 The release run on the routed board, and three gates that had not been measuring (2026-11-27)

`tools/final_checks.py` on `build/resumeY2d`, now `hardware/CostasLink-FMC.kicad_pcb`:

| gate | result |
|---|---|
| the model, its rules in every power state, the twelve wired faults, the schematic read back | pass (690 parts, 433 nets) |
| DRC, zones refilled | no error, nothing unconnected; 6 warnings (a 0.7 mm stub at an amplifier's input pad and five slivers under 0.05 mm inside connector pads) |
| release | gerbers, drill, BOM (130 lines), placement; no part without a JLCPCB code; 38 footprints to check in their preview |
| launches in the gerbers | 11 launches and 82 relieved pads as designed |
| parts at their pins | 0 of 360 over their limits |
| latency copper | 659 ps in + 761 ps out = 1.42 ns |
| pairs | every FPGA pair within 29 ps leg to leg; the comparators' pairs within 38 ps (their pinout's) |
| vias in pads | 42 in two-pad parts' pads, 48 in chip pins: the board is to be ordered with its vias filled and capped |
| rails | every supply pin reached; highest 207 mOhm (3.3 V logic at the telemetry ADC); largest drop 14 mV |
| chains whole | **not met**: receive 1.7 dB under the reference at 5.2 GHz, transmit 2.9 dB under at 5.1 GHz; within 0.2 dB and over it at 5.8 GHz (SIMULATION_PLAN.md) |

The rails' gate and the chains' are where the run found something:

- **The rails' gate had been printing "UNREACHED" for 27 supply pins**, four whole rails among them (every load of
  the 2.5 V and of the three low-noise 5 V rails), on lines above the eight the release run shows. The copper was
  joined (DRC); the tool's graph was not: a regulator's output pin drawn as two pads, the source on one and the
  copper on the other; a via standing in a pad; a track through a pad without an end in it; two ends inside each
  other's caps; and KiCad's custom pads, read at their anchor's size (`sim/aslaid/geom.py`: a QFN's chamfered corner
  pins, 40 pads, 0.19 mm for 0.25 x 0.83). All five are in; a pin it cannot reach now fails the gate, and the release
  run ends with a list of the gates not met, whatever the tails show.
- **The PA's 0.3 pF output shunt, the maker's test board's, costs this board 0.4 to 1.0 dB** and is now a place
  (SIMULATION_PLAN.md). Found by terminating one section of the chain at a time and leaving out one shunt part at
  a time. The day's routing did not move the chains: `build/trialX5` gives the same figures to 0.01 dB.
- The release run now writes the model's parts file itself: a part made a place after the routing was still in the
  BOM until a board was next generated.

### 17.12 A corridor weighed and not built; the loop filters as built; which way round each part goes (2026-11-27, Prompt 40)

**The question** (Jason): would a dedicated corridor make the RF path simpler, neater, lower loss and less prone to
as-built surprises? If so, a day on it; if the gains are not worth it, the silkscreen's pin-1 and diode marks
instead. Measured on the routed board (`hardware/`, commit bedc61e, which is the backup he asked for):

| what a corridor could change | as routed | with a corridor | what measured it |
|---|---|---|---|
| the two RF chains (5 to 6 GHz) | every net on the top layer, 0.30 mm, no via: 32 mm of line receive, 28 mm transmit, in a straight row each | the same: they are planned copper, laid before anything is routed | the board's segments by net and layer (session script; the nets are `netclass.RF_NETS`) |
| the chains' shortfall toward 5.0 GHz | 1.7 and 2.9 dB under the reference | the same: it is the stages' match, not the lines (17.11) | `sim/aslaid/cascade.py` |
| the turnaround's copper | 1.42 ns | about 1.3 ns (the straight-line floor is 1.22) | `tools/fastpath_lengths.py`; 17.9 |
| the transmit pairs' arrival | I's four pairs over 0.07 ns, Q's over 0.14 | together | `hardware/checks/fastpath_lengths.json` |
| the decisions that follow | 3.73 to 3.78 ns (3 x 3), 3.73 to 4.27 (5 x 5) | 3.65 to 3.67 and 3.65 to 4.16 | the trajectory model of `docs/readme_figures.py` run with the pairs as routed and then all together (session script) |
| vias on a transmit leg | 2 to 8 | 2 | `tools/fastpath_lengths.py` |

So a corridor is worth 0.1 ns of copper and 0.1 ns of decision time in a turnaround of 8 to 9 ns, nothing in loss,
and nothing for the RF chains; against it, a new floorplan for the board's north-west quarter and the routes from
scratch that follow, each of which found a new way to shut a pin in over the last two days. **Not built.** His own
bar was 0.5 ns or a more robust board (Prompt 37).

**What the look found in the copper as built**, none of it changed:

- The 50 ohm side lines do change layer: the transmit detector's line (`TXDET_IN`, 21 mm, 15 of them on In2 through
  two vias), the self-test switch's two short links (through In5). They carry taps to the detectors and the
  self-test, 20 dB or more down, not the link. The receive detector's line has 9.5 mm at 0.10 mm width (about
  85 ohm): its reading will ripple with frequency and is to be calibrated, as it would be anyway.
- **One transmit leg of sixteen is 0.10 mm wide, about 61 ohm** (`TXQ1_N`, 85 mm on In2; the router's fallback
  where 0.15 mm did not fit). `sim/tx_line.py` with every leg at that width overshoots 20 % at the modulator's pin
  against 10 % at 50 ohm; one leg of eight on its axis is an eighth of that difference: about 1 % of a step for a
  nanosecond. Left.
- **The comparators' LVDS pairs to the FMC connector are not laid as pairs.** Thirteen pairs, 10 to 22 mm, each
  leg a 0.10 mm track routed on its own; in 11 of the 13 one leg is mostly on the top (about 85 ohm) and the other
  on an inner layer (about 61 ohm). Between the legs that is about 146 ohm into the carrier's 100 ohm pair: a
  fifth of the step reflected, which a current-mode driver turns into about 19 % of overshoot for twice the
  section's delay (0.15 to 0.3 ns), in the direction of more margin. The legs are within 38 ps of each other
  (`tools/pair_skew.py`). It works at this length; it is the least tidy copper on the board, and the first thing
  to lay by hand in the next layout (both legs on one layer, side by side, 0.15 mm), before any corridor.

**The loop filters as built** (Jason: is 6 mm uncomfortably far for the receive synthesizer's loop-filter
capacitor?). No: that capacitor's node is the one place in the filter where length is cheap. The 6.8 nF and its
820 ohm are a series branch to ground; the track between them (`LF_RX`, 6 mm, 5.6 of them on the back, nothing
within 0.35 mm of it) adds about 3 nH to 820 ohm and under 1 pF to 6.8 nF, and whatever couples into it meets the 6.8 nF first.
`sim/loop_filter_pickup.py` (the filter, the VCO's 100 MHz/V and the loop closed; the coupling capacitances are
assumed, a tenth of a line's own; since 2026-12-09 they are solved, read from the routed board and gated: section
19.8):

| node | its track as built | a 3.3 V edge on a track 6 mm alongside | 30 mV of ripple at 1.5 MHz on it |
|---|---|---|---|
| between the 820 ohm and the 6.8 nF (`LF_RX`) | 5.6 mm, no neighbour | 0.6 degrees of LO phase | -122 dBc |
| the charge pump's (`CP_TX`: 23 mm, three vias; `CP_RX`: 8 mm) | the reference's line beside `CP_TX` for 1 mm | 4 degrees | -87 dBc |
| the tuning pin's (`TUNE_RX`: 17 mm, 15 of them on In2, three vias; `TUNE_TX`: 3.3 mm) | beside `TUNE_RX`: a mast feed's enable for 6.5 mm (set once), the analog loop's integrator nodes for 5 mm (slow), the SPI clock's via at 0.26 mm | 15 degrees | -68 dBc |

The node that should be short is the tuning pin's, and on the receive synthesizer it is not: the VCXO stands where
the filter's last resistor and capacitor belong (east of the chip, 2.5 mm from its tuning pin), so the 2 kohm sits
by the charge pump's pin and the tuning node runs under the chip to the far side, with its 160 pF 5.3 mm from the
pin. The transmit synthesizer has the cell that keeps it short (`floorplan.CELLS["U520"]`, 2.6 mm). As routed,
`TUNE_RX` is a stripline between two ground planes and its neighbours are quiet: the enable is a level, the
integrator's nodes do not swing, and the SPI clock's via (it runs whenever the carrier loop writes the VCXO's DAC,
every 6 us) is estimated at -78 dBc at the clock's frequency. **Left as it is; for the next layout: the
receive synthesizer gets the transmit one's cell, and the VCXO moves 3 mm east to make room** (about twenty parts
and the routes from scratch, which is why it is not done now).

**Which way round each part goes** (`gen/pin_marks.py`, `tools/silk_marks.py`, a release gate):

- 98 parts have more than two pads or are diodes. 18 cannot be fitted turned round (their pads fit one way only: the
  SOT-23s, the five-pin SC-70s and SOT-23-5s, the FMC connector with its two pegs, the DC jack). **80 can**: every
  QFN, DFN, TSSOP, SOIC, six-pin SOT, the three oscillators, the balun, the four LEDs, the input diode.
- All 80 had KiCad's own mark at pin 1 (the cathode) left after the pads' mask openings are taken out of the
  silkscreen, at the right pin. **67 of the 80 had a reference designator printed across it**: every reference
  stood where the library puts it, 1 mm high, 650 of them on a board with no room for half.
- Now: every reference is put beside its own part where it covers no mask opening, no mark, no other part's
  courtyard, no other text and no connector's label, the 80 parts' first, or it is not printed (392 printed, 285
  not: most of the 0402s in the dense rows; the assembler works from the placement file, and every reference is
  on the fabrication layer). The 31 parts whose library mark is under 0.1 mm2 (the 2 mm packages' 0.3 mm
  triangle), or covered by a connector's label, get a 0.5 mm dot at pin 1 as well, each clear of every part and
  nearer its own pin 1 than any other marked part's pad.
- The audit after it: 80 of 80 marked at pin 1, none printed over, none covered when the parts are fitted. Six
  chips' references found no place (U270, U401, U403, U795, U1130, U1131) and one diode's (D1050).
- Silkscreen needs no routing: `tools/post_fixups.py` applies it to a routed board, and the generator to a new one.
- The silkscreen as it will print, with the mask openings under it: [the top](images/silk_top.png),
  [the bottom, seen from below](images/silk_bottom.png) (KiCad's plot of the silkscreen, mask and edge layers of
  the shipped board).

**Rebuilding the board from the repository** (found while checking the generator's new silkscreen step, the same
day). The board file in `hardware/` is the record of the routed copper, and commit bedc61e is the backup Jason
asked for. The generator could not have given it back: every board since 03:08 that morning was built with
`COSTASLINK_SA=0 COSTASLINK_NC=1 COSTASLINK_FASTFREEZE=1 COSTASLINK_NC_BUDGET=14000`, and those four settings
were written only in the trial log under `build/`, which git does not keep. Run plain, the generator annealed the
chips' places, put 334 parts elsewhere, and a resume on that placement left 5 nets in pieces
(`build/silkgen`, removed). **The four settings are the generator's defaults now** (`gen/board.py`,
`gen/copper.py`). Checked: `COSTASLINK_OUT=build/regen COSTASLINK_RESUME=hardware/CostasLink-FMC.kicad_pcb
python3 gen/board.py`, nothing else set, gives the shipped placement part for part (0 of 690 differ) and a board
with no net in pieces in 9 minutes. It is not the shipped copper track for track: a resume lays the planned copper
anew and routes again what no longer fits it (29 of 433 nets here, 45 nets' tracks differ), so a resumed board
needs its DRC and its gates like any other. A route from scratch (no `COSTASLINK_RESUME`) takes one to two hours
and stops its negotiation on a clock, so it is not expected to repeat the shipped copper either.

## 18. The fast path laid by hand: true pairs, matched impedance (2026-11-27, Prompt 41)

Jason: "reroute properly, with emphasis on the fast, impedance-matched RF path and true matched-length impedance
matched differential pairs ... a board whose layout I'm proud to show off and whose latency and reliability will be
difficult to beat." The first routed board is commit f4649b3, tag `revA-first-route`. This section is the working
record of the second: decisions first, then what each step found.

### 18.1 What the first board's pairs were (`hardware/` at f4649b3)

Every differential pair was two nets routed one at a time: 8 transmit pairs (74 to 91 mm, the legs on different
inner layers, 2 to 8 vias a leg), 13 comparator pairs (10 to 22 mm, 11 of them with one leg on the top and one
inside), the demodulator's I and Q (46 to 55 mm), the reference clock to the carrier (92.7 mm and 74.2 mm: 18.5 mm
between its legs), the ADC's inputs and clock, the two LO pairs (the transmit one 4.3 and 2.8 mm).

### 18.2 The geometries (`sim/pair_xsec.py`, a 2D field solve of this stack; `sim/pair_xsec_result.json`)

| where | tracks, gap | between the legs | each leg, odd mode | delay |
|---|---|---|---|---|
| a pair on In2 or In5 (between planes) | 0.12 mm, 0.20 mm | 99.8 ohm | 49.9 ohm | 7.07 ps/mm |
| a pair on the top or the back | 0.15 mm, 0.15 mm | 101.2 ohm | 50.6 ohm | 5.94 ps/mm |
| a pair's neck among the connector's pads or at a pin, top or back | 0.10 mm, 0.10 mm | 97.4 ohm | | 6.00 ps/mm |
| one track on In2 or In5 | 0.15 mm | | 50.5 ohm | 7.07 ps/mm |
| the 50 ohm line on the top | 0.30 mm, ground 0.25 mm either side | | 49.8 ohm | 6.07 ps/mm |
| (a 0.30 mm track taken inside without narrowing) | | | 35.1 ohm | |
| (a 0.10 mm track: inside, outside) | | | 59.7, 79.9 ohm | |

Pair to pair (the same solve, four tracks): outer pairs 0.30 mm apart (0.75 mm pitch) put 1.8 % of a step on the
neighbour's near end and 0.2 % on its far end over 70 mm at a 300 ps edge; inner pairs 0.40 mm apart 0.5 % and none.
An outer layer is 16 % faster than an inner one.

### 18.3 Decisions

1. **The transmit pairs: one bus of eight on the back, no via.** The connector's pads are on the back; the pairs
   leave them eastward between the pads of rows G and H (necked, one pair to a gap: the gaps at y 20.27, 21.55,
   24.09, 25.37, 26.63, 27.90, 29.17, 30.43; TXQ1 from row C steps one gap south past TXQ0's own pads), gather at
   0.75 mm pitch, climb north-east and run east on the modulator's axis (y 6.5) to four 0402 x 4 resistor arrays in
   a column west of the standard's mounting hole (68 ohm 1 %, YC124-FR-0768RL, C728752, 31 in stock on 2026-11-27;
   the 5 % YC124-JR-0768RL, C136840, fits the same pads). Each array ends two neighbouring pairs of one axis
   (Q2 Q3, I2 I3, Q0 Q1, I0 I1 from the north). Past each resistor a 0.5 mm stub and a via to one of four bars on
   In2 (IJP, IJN, QJP, QJN, each in its own column of vias), and from the bars the I nodes round the north of the
   hole and the Q nodes round the south to the dividers at the modulator's pins (about 14 mm; `sim/tx_line.py`
   run with the node 1, 6, 14 and 20 mm long: 10.1 % of overshoot at the pin for all but the last, 13 %).
   Why the back and not an inner layer: 0.36 ns from connector to resistors where the first board took 0.55 to
   0.71, no via in any pair, and the crosstalk above. Estimated connector to modulator pin: 0.47 ns (0.76).
2. **The demodulator's I and Q: two pairs on In2**, between ground planes all the way (small signals, past the
   ADC's logic), a via pair at each end with ground vias beside it, equal lengths. **Back-terminated**: 22 ohm in
   series with each of the demodulator's four output pins (25 ohm on chip + 22 = 47 ohm a leg against the pair's
   50; the far end is 2 x 200 ohm into the amplifier). Without it the pair is driven from 50 ohm and ended in
   400: 20 % of overshoot at the amplifier, ringing every 0.65 ns. It costs 0.9 dB.
3. **The comparators turned a quarter**, OUT- and OUT+ (pins 1 and 8, the two corners of one end) toward the
   connector, IN- and IN+ toward the amplifiers. Each LVDS pair leaves that end symmetrically, runs west on the
   top over the connector, drops through a via pair in the connector's empty columns (E/F between rows D and G,
   J/K east of row H) and reaches its pads on the back in 1 to 2 mm. Equal lengths within the window group.
4. **The reference clock to the carrier, the ADC's two input pairs and its clock, the two LO pairs: pairs too.**
5. **Every 50 ohm net at 50 ohm on whatever layer it is on** (0.30 mm with its gap on the top; 0.15 mm inside).
6. **The receive synthesizer's loop filter in a cell like the transmit one's** (17.12).
7. Rules for every pair: both legs on one layer, one gap, the legs within 0.1 mm of each other in length; another
   pair 0.30 mm away or more on an outer layer and 0.40 mm inside; any other copper 0.25 mm; the ground pour 0.30 mm;
   a via pair with a ground via beside each signal via.
8. The pin order at the connector (gen/fmc_pins.py: an axis's four pairs in one FPGA bank on every carrier site)
   interleaves the axes two by two, which is why the bars are on an inner layer: no pair crosses another.

What it moves: the chips of the top row (the bus's lane, 6.3 mm wide with no via in it), the detectors'
comparators (they stood where the bus leaves the connector), the clock buffer, the transmit drive's sixteen 0402s
(now four arrays on the back).

### 18.4 Progress log (working notes; the planned-copper builds are `build/fp1`)

Done and measured by `COSTASLINK_OUT=build/fp1 COSTASLINK_PLANNED=1 python3 gen/board.py` (two minutes):

- **Circuit**: the comparators' inputs and outputs both exchanged (declared with `c.swap`, which the model's pair
  rule checks on both halves); 22 ohm in series with each demodulator output; the nine window pairs' pins
  permuted within LA00 to LA09 so that their pads follow the comparators' column (`gen/fmc_pins.py`; the triggers
  moved to LA06 and LA10). Model: 694 parts, 437 nets, no error; the constraint files are regenerated.
- **`gen/fastpath.py`** lays the pairs before any other copper (called first in `copper.build`); the sixteen 68 ohm
  0402s are packed into four arrays when the model is handed to the board (`floorplan.ARRAYS`, `gen/board.py`).
- **The transmit bus**: eight pairs on the back, 53.2 to 61.8 mm, every pair's legs equal (row C's pair makes up
  0.95 mm with one bump among the connector's empty columns). At the dividers after 506 to 549 ps (the Q pairs
  over 9 ps, the I pairs over 23 ps, I 32 ps after Q); the first board took 590 to 760 ps.
  The bars' south ends feed the nodes: the pairs that leave the connector last (the southern arrays') then reach
  the node first, which takes 37 ps of the 39 ps between the Q arrays' pairs.
- **The comparators' pairs**: thirteen, each leg within 0.06 mm of its partner; the nine of the windows 13.5 to
  16.0 mm (80 to 95 ps; seven of them within 1.5 ps, the two row-D pairs QW1 and IW3 9 and 15 ps short: a row-D
  pair's length does not depend on where its vias are). The first board: 10 to 22 mm, legs up to 38 ps apart.
- Found on the way: the router joins copper by shared 0.1 mm grid cells, and a track narrower than a cell laid
  off the grid shared none (four legs were routed a second time); the same-net tie step laid its ties on the top
  for a part on the back; the fan-out gave vias to pins of nets already whole. All three fixed.

Still to do, in this order: the ADC out of the demodulator pairs' line (to the board's lower middle, turned so
its analog side faces west) and those two pairs on In2, the I pair folding back under the demodulator between its
paddle's vias; the amplifiers' inputs exchanged (HI to IN+, LO to IN-: both arms inverted, a half turn of the
constellation, which the carrier loop takes out since it puts the idle on +I) so that neither pair crosses itself;
the reference clock's pair; the ADC's pairs; the receive synthesizer's cell; the LO pairs' lengths; every 50 ohm
net at its width on its layer; then the route-alone diagnostic, the full route, DRC and the gates, and a gate for
the pairs themselves (`tools/pair_check.py`: one layer, one gap, legs within 0.1 mm).

### 18.5 Progress log, continued (2026-11-27 afternoon; `build/fp1` planned copper, `build/diagP1`, `build/diagP2`)

- **`tools/pair_check.py`** (replaces `tools/pair_skew.py`, whose limits were 30 and 40 ps between a pair's legs):
  every pair on one set of layers with equal vias, its legs within 0.10 mm, no crossing, 60 % or more of it at
  its gap. On the planned copper: **24 of 24** (8 transmit, 9 window and sign, 4 detector, the demodulator's two,
  the reference clock), every pair's legs equal to 0.00 mm, 74 to 97 % coupled.
  It found, the first time it ran, that the thirteen comparator pairs' legs **crossed each other twice** (my
  offset put them on the wrong sides after the breakout): a pair whose legs change sides and change back
  measures as a pair in every other respect. Crossing is now a failure of its own.
- **The demodulator's pairs**: I 51.5 mm (362 ps), Q 48.6 mm (341 ps), 49 and 46 mm of it on In2, two vias a
  leg. The I pair comes back west under the demodulator between its paddle's vias (the paddle's middle row of
  vias is left out where the pair is). The ADC moved to the board's lower middle (56.0, 50.3), turned a quarter.
  The unfitted low-pass capacitor of each pair is on the back, its two pads on the pair's two vias at the
  amplifier.
- **The reference clock**: the buffer is on the back south of the comparators' column (on the top its + pin is
  the northern one whichever way it is turned, and the connector's is the southern): 16.0 mm on the back, no via,
  legs equal. It was 92.7 and 74.2 mm.
- **The receive synthesizer's cell** is the transmit one's turned half round; the VCXO 1.3 mm east for it.
- **The route-alone diagnostic** on the first complete placement (`build/diagP1`): 3 of 298 nets could not be
  routed even alone. Two connector pads between two transmit pairs' gaps (TX_ENABLE at H25, PPS_IN at H26): every
  pad the pairs pass on both sides now has a via in it (five). The detectors' +2.5 V at two comparators 3.1 mm
  apart: every comparator's two supply pins now carry one planned via.
- **The amplifiers' outputs** (being added): each amplifier level with the gap between its + output's
  comparators and its - output's, the thresholds' parts moved to the back with a via in each IN+ pad, and each
  output's track laid on the top along the column with a 1 mm branch into each signal pin, no via (as routed on
  the planned board these four nets had three vias each).
- `tools/fastpath_lengths.py` on the planned board, its own way (each leg's longest net, 6.1 and 7.1 ps/mm, 10 ps
  a via): receive 635 ps, transmit 629 ps, **1.26 ns** (the first board: 659 + 761 = 1.42). The transmit figure
  adds the longest pair to the longest node though no pair has both; pair by pair it is 506 to 549 ps.

Known and not yet done: the I node is 24 mm (it leaves the bars' south end and goes back north round the hole);
the two row-D window pairs are 9 and 14 ps shorter than the other seven; the LO pair to the modulator is 4.3 and
2.8 mm; the ADC's two input pairs and its clock; the 50 ohm side lines' widths on inner layers.

### 18.6 The first full route, and what it and the gates found (2026-11-27, later; `build/routeP1`, `build/diagP3`, `build/fp1`)

The first full route of the hand-laid board (63 minutes) joined 297 of 298 nets and failed DRC with 70 errors.
Every one was in copper or parts placed by hand that morning, and every one shows in a DRC of the planned copper
alone, which takes four minutes:

| what DRC said | what it was | what was done |
|---|---|---|
| 23 clearances between transmit pairs | where the bus opens from its 0.75 mm pitch to the arrays' pitch all eight pairs began their 45 degree step at one x: side by side on a diagonal they are 0.53 mm apart, 0.08 mm of copper to copper | each pair steps 0.311 mm after its outer neighbour |
| 21 shorts, 13 hole clearances, 13 mask bridges | every comparator's bypass capacitor on the back stood the wrong way round, its ground pad under the supply pins' via: the placer turned a back-side part's y direction over | the placer mended (below); `tools/cell_pads.py` reads every cell part's pads back from the board |
| 2 shorts (planned copper) | the Q pair's run north passed 0.26 mm inside a trigger jack's ground leg | the run moved 0.5 mm west |

One net was in pieces (the expander's fault line): the expander stood with 0.7 mm between its west pins and the
TCXO. The TCXO moved 1.5 mm west.

`tools/pin_distance.py` on the new placement: 17 of 348 parts over their limits, then 0 of 344, by:

- **the ADC's analog side as a cell.** A level translator and the 80 MHz oscillator had been anchored against the
  converter's analog pins, and its reference capacitors stood 6.3 to 6.5 mm out beyond them. Now: the reference's
  100 nF, the common-mode pin's 100 nF and the bias resistor in one column 1 mm from the pins; the reference's
  1 uF on the back under its 100 nF; each input's 1.5 pF across its two pins in the same column; the oscillator on
  the back under the chip's corner at the clock pins (the clock keeps to the back, the inputs to the top); the
  four output-supply 100 nF on the back under the chip; the translator 12 mm away.
- **the charge pump's cell**: flying capacitor across its pins, pump capacitor at the paddle's edge, the input
  and output capacitors and the divider on the back under the chip. Nothing of it on the north-west, where the
  transmit bus passes. (Left to the placer, the flying capacitor was 3.7 mm from a 2 MHz pump and the pump's
  output capacitor 6.8 mm, under the threshold DAC, whose reference capacitor stood at the pump.)
- one capacitor each at the second threshold DAC, the expander and the receive 5 V regulator.

**The placer reversed every back-side cell part that points north or south**, and had since the cells were
written (`gen/board.py` cells(): "the back mirrors y", applied to pads already taken on their own face).
`tools/cell_pads.py`, written to read each hand-placed part's pads back from the board (the pad its cell names
must be nearer the chip's pin on its net than its other pad is), found seven besides the comparators': both
baseband amplifiers' common-mode resistors, the modulator's two 124 ohm on the back (their node pad was the far
one, 1 mm of stub), and three whose cells had been written to suit the fault. The first board (tag
`revA-first-route`) has them so; none was a short there. The placer is mended, the cells written to suit it are
turned back, and the check runs with the release's gates: 149 parts judged, none the wrong way round.

The route-alone diagnostic on that placement (`build/diagP3`): 1 of 294 (the receive regulator's enable: its new
input capacitor's ground pad stood where the pin's via goes; the capacitor is now north of that).

**The joined nodes are 35 ohm lines.** Each node is driven by four legs side by side, each 68.1 ohm with its
pair's 50 ohm behind it: 29.5 ohm. As first laid the node's bars and lines were 0.15 mm (50 ohm) and 14 to 30 mm
long. `sim/tx_line.py`, case C: at the modulator's pin a 24 mm node of 50 ohm overshoots 14 % and a 30 mm one
20 %, where the drive alone gives 10 %; at 35 ohm (0.30 mm inside) both give 10 to 11 %. After the modulator's own
750 MHz the difference is gone (10.1 % in every case), so this buys a clean pin, not a different eye.
The I nodes still leave their bars' south ends and run 23.5 mm: tapped at the north end the node would be 6.5 mm
shorter, but the pairs that end at the southern array are the longest of the bus (56.2 and 60.3 mm against 53.7
and 55.1), so the last arrival would be the same 548 ps and the four pairs would arrive over 77 ps, not 23.

**The transmit LO's legs are one length.** The synthesizer's output pins face north and the modulator's LO pins
west; as routed the leg on the inside of the turn was 1.48 mm the shorter (5.46 against 6.94 mm, 8.8 ps, 18
degrees of 5.8 GHz between the legs). The inner leg now drops 0.7 mm south of its capacitor before it comes up
beside the modulator: 7.96 and 7.99 mm. `tools/pair_check.py` checks both LOs' legs (0.10 mm).

**The FPGA's pins, timed again** (`tools/fastpath_timing.py`, Vivado 2022.1, the five FMC sites) after the
connector's pins were reassigned: nothing moved by more than 0.2 ns on the ZCU102 or the ZC706
(docs/research/FASTPATH_TIMING.md).

Not done, and why: the ADC's two input pairs are not coupled pairs (each leg leaves its amplifier through
200 ohm on its own side of the chip, 5 mm from the other; they meet at the 1.5 pF at the converter; 80 MS/s);
the two row-D window pairs are 9 and 14 ps shorter than the other seven.

### 18.7 The routed board (2026-11-27 evening; `build/routeP3`, `build/resumeP2`, installed in `hardware/`)

The planned copper passed DRC, the pair check, the pin distances and the cell check, and the route-alone
diagnostic found no net walled in (`build/diagP5`: 0 of 294). The full route (`build/routeP3`, 114 minutes on a
loaded machine) then ended with **no DRC error and four nets in pieces**, each walled in by other nets' copper in
a crowded corner though each could be routed alone. What they were, and what else the routed board showed:

| net | where | what was done |
|---|---|---|
| 3V8_IN_NEG | the charge pump's enable pin, between its feedback pin and a flying-capacitor pin, their parts 1 mm out | a via in the pin's pad and 2 mm on the back to the input capacitor under the chip |
| N2V5 | the four detector comparators' paddles (on -2.5 V, so no ground via) and their capacitors on the back; a divider resistor in the bottom row | a via at each paddle's west end, 0.45 mm from its capacitor's pad; a via in the resistor's pad |
| REF_SEL | the reference switch (on the back) to its pull-down 1.5 mm away, cut off by the switch's own output | laid straight, on the back |
| MAST_TX_EN | the expander's second pin, between its neighbours' escapes | joined by the router once the others were laid |
| (REF_TX_SRC, after REF_SEL was laid) | the switch's output had to cross the line leaving its own series resistor | the resistor turned round (a cell, `CELLS["U660"]`), the output laid on the back to its near pad |

- **The amplifiers' outputs to their 22 ohm**, the one link of the latency path not yet laid by hand: the router
  had taken each by 3.3 mm of 0.10 mm track round a tap's pad, one of the four through two vias
  (`tools/fastpath_lengths.py`: 40 ps). Each is now 1.6 mm straight from the pin to the resistor's pad, 10 ps.
- **A neck beside a hand-laid LO leg**: the step that gives every fine-pitch 50 ohm pin a 0.2 mm neck laid one at
  the modulator's LO pin as well, 0.3 mm of it past the point where the hand-laid leg arrives: a triangle of
  copper, and the pair check read the leg 0.52 mm long. A net already laid whole gets no neck.
- **The tidy pass removed both of two vias on one spot** (a planned via and its copy taken back from the saved
  board on a resume): it then trimmed the tracks to that via as stubs, and a window comparator's leg was in two
  pieces (`build/resumeP1`; the pair check and DRC both said so). It removes one via for each merge now.

These were laid as planned copper (`gen/fastpath.py` ties(), arms()) and the board brought back with
`COSTASLINK_RESUME=build/routeP3/...` (seven minutes): the routes of 296 nets taken from the saved board, 8
routed again because the new planned copper stood in their way, the placement the same but for the one resistor
turned round. **`build/resumeP2`: every net whole; DRC no errors, nothing unconnected.** How the shipped board was
made, then: a full route, and two resumes from it as the hand-laid repairs were added. A plain run of the
generator at this commit lays those repairs first and routes from scratch; that run has not been made.

On it: `tools/pair_check.py` 24 of 24 pairs (every pair's legs equal to 0.00 mm, 74 to 97 % coupled) and both
LOs' legs equal (0.02 mm); `tools/fastpath_lengths.py`: receive 543 ps (demodulator to its 22 ohm 8, to the
amplifier 371, to its output resistor 10, to the comparator 49, to the connector 105) and transmit 584 ps (pair
by pair, connector through array, node and divider to the modulator's pin: I 556 to 579, Q 536 to 545):
**1.13 ns of copper in the turnaround, where the first board had 1.42.**

### 18.8 The release gates on that board, and what is open (2026-11-27, 20:00; `build/final_checks.log`)

`tools/final_checks.py build/resumeP2/CostasLink-FMC.kicad_pcb`: **one gate not met, the one that was not met
before** (the RF chains as laid toward 5.0 GHz: receive 1.7 dB below the pins' circuit less the line at 5.2 GHz, as
on the first board; transmit 2.9 dB below at 5.1 GHz, as on the first board too (17.11, 17.12)). Everything else passes: the
model and its twelve fault tests, the schematic read back, DRC (no error, nothing unconnected), the release files,
the launches, the pin distances (0 of 344 over), the cells (150 parts, none turned), the pairs (24 of 24, both
LOs), the silkscreen (84 of 84 marks clear), the rails.

Three things the gates found on the way, each of them a gate that had been passing what it should not:

- **A net can be whole in KiCad and held together by two shapes' edges.** `tools/rail_drop.py` called the transmit
  synthesizer unreached though DRC had nothing unconnected: its whole supply reached it through a track that ran
  past an inductor's pad with 0.035 mm of copper in common. The router works on a 0.1 mm grid and calls a track
  joined to a pad when they share a cell; 162 track-to-pad contacts on this board were by the edge only, and five
  nets depended on one (the synthesizer's supply; both of the modulator's I baseband pins' nodes, 0.040 mm each;
  the 2.5 V regulator's feedback; a detector's threshold). `tools/thin_joins.py` puts each net together again
  counting only joins 0.05 mm deep or more, and `tools/post_fixups.py` lays a track across each thin join a net
  depends on: seven welded, none left. The first board (tag `revA-first-route`) was not checked for this.
- **`tools/drc.py` returned 0 whatever it found**, and the gates passed a board with a `zones_intersect` error
  (two pours of one rail, one inside a hole of the other, at one priority). It fails on any error or unconnected
  item now; each pour has its own priority.
- **`tools/rail_drop.py` did not follow a track across a via's land between the track's ends**; with that mended it
  reaches every pin.

**Open, for the next session:**

1. **Two regulators stand 47 to 50 mm from their loads**, moved to the bottom row on 2026-11-27 to clear the
   transmit bus's lane: the transmit synthesizer's 3.3 V (U270: 0.52 ohm to the synthesizer, at most 89 mV at the
   rail's whole current, where the first board's worst rail was 0.21 ohm) and the +2.5 V (U250: 0.34 to 0.41 ohm to
   the detector comparators, at most 59 mV). Both are within their chips' limits (the MAX2871 from 3.0 V). The
   negotiated route also left five rails with little or nothing on the supplies' layer (3V3_D, 2V5, 3V3_PLL_TX,
   8V0_PA, N2V5 run on In2 and In5 as 0.2 and 0.3 mm tracks), so `tools/rail_pours.py` has nothing of theirs to
   widen. Two ways on: `rail_pours.py` taught to pour In4 along a rail's runs on In2 and In5 as well (a second
   path joined by the vias at the runs' ends; written and not yet applied: its first edit did not go in); or the
   two regulators moved back beside their loads, which is a new placement there and a new route. No free place of
   a SOT-23-5's size is left within 10 mm of the synthesizer as the board stands.
2. The ADC's two input pairs are not coupled pairs; the two row-D window pairs are 9 and 14 ps shorter than the
   other seven; the I node is 23.5 mm (18.6).
3. `docs/TO_FETCH.md` 18 and 19: the arrays' stock at the order (31 on 2026-11-27) and the placement preview for
   the parts now on the back.
4. A plain run of the generator at this commit has not been made (18.7): the shipped board is `build/routeP3`
   brought back twice with `COSTASLINK_RESUME` as repairs were laid by hand.

## 19. Rev B: everything open addressed, the schematic redrawn, the board routed again (from 2026-12-01, Prompt 46)

**Names.** "Rev A" in these notes is the earlier board, CostasLink-PYNQ-Z2. This board's first revision is **rev B**
(`gen/board_info.py`), so that the two are never confused; the git tag `revA-first-route` keeps its old name.

This section is the working record of the week: a list of everything the design record left open on 2026-12-01
(sections 1 to 18 of this file, PLAN.md, docs/SIMULATION_PLAN.md, docs/TO_FETCH.md, docs/DESIGN_REVIEW_PROMPT.md,
read through for it), what is being done about each, and the results. `[ ]` not done, `[x]` done (with where),
`[-]` left as it is, with the reason, `[p]` only a person or the bench can close it (docs/TO_FETCH.md).

### 19.1 The worklist

**Circuit changes**

- [x] C1. The +2.5 V and -2.5 V rails on only while the carrier gives VADJ, like the comparators' 3.3 V: the four
  detector comparators and the clock buffer on those rails drive LVDS into the carrier's bank too, and nothing
  gated them.
- [x] C2. The four trigger drivers (7 A peak each) off the 5 V analog rail they shared with the baseband arms, the
  threshold DACs and the log detectors: a rail of their own behind a ferrite.
- [x] C3. The ADC's channels exchanged (I on B, Q on A) if that lets its two input pairs run without crossing;
  the pairs laid as pairs.
- [x] C4. The detector jacks' 50 ohm terminations: 62.5 mW parts under a label that reads -2 to +5 V.
- [x] C5. The RF chains' shortfall toward 5.0 GHz (the one gate not met): match values searched for with the
  as-laid model, on this machine's cores. Done 2026-12-08 (`sim/aslaid/match_search.py`, every candidate a part
  with its maker's measured file): no value helps without a cost at 5.8 GHz; the makers' values stay and the gate's
  FAIL stands, explained below under "C5, searched".
- [x] C6. The first LNA's supply: section 13 has the gain blocks on the 5.5 V switcher bus through beads, section 10
  on the receive LDO. What the model has, and whether it is right.
- [x] C7. RX IN's limit is +16 dBm and the module's own TX OUT gives +20: a cable from one jack to the other.
- [x] C8. The module's transmitter in its own receiver: no isolation number, the baseband low-pass an unfitted
  place. The budget, and the capacitors' values if it calls for them. Section 19.3: 98 dB from TX ANT to RX ANT;
  the board's share 100 dB TX OUT to RX IN, measured at bring-up; the 2.2 pF stay unfitted.
- [x] C9. The antenna jacks' mast-feed chokes (1 uH on a 5.8 GHz line): what they are in the as-laid model.
- [x] C10. Found under S8: the window comparators' inputs driven while their rail is off (the amplifiers through
  22 ohm, the threshold DACs through 100 ohm) and the Vocm pins at power-up. The amplifiers' PD from the
  comparators' rail through 10 kohm (R869, R879); the thresholds and the Vocm feeds through 1 kohm.

**Layout**

- [x] L1. Every regulator beside its load with its own parts tight round it (cells for the four TPS7A94, the
  TPS7A47, the six TPS7A20); the transmit synthesizer's regulator back beside the synthesizer.
- [x] L2. The rails on the supplies' layer: a rail leaves In4 only to reach a pad; `tools/rail_drop.py` fails a
  rail over a stated resistance.
- [-] L3. The two row-D window pairs brought to the length of the other seven.
- [x] L4. Section 17.10's "still to change before the next route from scratch". Made 2026-12-01 (562a33d,
  `gen/copper.py` before the buses are laid: `lift_lanes(R, only=lambda n: n in BUSES)`, so a bus's pin no longer
  counts its own escape lane as joined to it). Both routes from scratch since used it: build/routeB5 and build/fanF1,
  whose log has the three buses whole ("0 in pieces") and whose DRC has nothing unconnected.
- [x] L5. The pair check also to measure each pair's distance to other copper and the ground via beside each
  signal via (18.3 rule 7).
- [x] L6. The reference's copper against the transmit baseband after the buffer and the switch moved (PLAN 3.7).
  Met from B15 on: the reference nets are laid in the early frozen pass with a 0.55 mm halo from the baseband, and
  `tools/ref_clear.py` gates 0.5 mm (rev A's REVB row 5).
- [x] L7. A plain run of the generator makes the shipped board (18.8 open 4). Done 2026-12-02: build/routeB5, commit
  cc66ca3 run plain, 61 minutes, 0 nets in pieces, KiCad's DRC no error and nothing unconnected; it is the shipped board.
- [-] The I nodes stay tapped at the bars' south ends (18.6: the north tap arrives no sooner and spreads the four
  pairs over 77 ps); I arrives 32 ps after Q at the dividers and is not equalised.

**Simulations and calculations**

- [x] S1. Thermal: the PA at its 1.4 W limit, the 8 V regulator from 12 to 15 V, the demodulator's paddle with its
  middle row of vias gone, the modulator, the synthesizers. Done 2026-12-08 (`sim/thermal.py`; "S1, calculated"
  below): the card needs air moving across it, 2 m/s or more; and the PA's paddle had no via (nine on that board).
  **Re-opened and closed again 2026-12-16** (design review round 1): on the 168 mm board the paddle had two, and
  the model had not seen it ("S1, again at 168 mm" below).
- [x] S2. The 12 V budget at maximum figures against the FMC's 1 A. 1020 mA with every part at its maximum
  (`sim/budget_max.py`, 2026-12-08; "S2" below).
- [x] S3. Supply spurs at the comparators' inputs (the regulators' rejection curves); the beads' resonances. Done
  2026-12-09 ("S3, calculated" below): from the two switchers, 1.7 uV at most at any comparator's input even with
  the beads taken as wires and no rejection at the loads (the smallest threshold step is 1.22 mV); the one path of
  note is the -2.5 V pump's own ripple at the detector comparators' VEE. No change.
- [x] S4. The reference clock buffer's input edge with the buffer where it now is. Done 2026-12-09 ("S4,
  calculated" below): as laid, with TI's IBIS model of the driver, 1.5 V/ns typical and 0.97 V/ns at the slow
  corner, clean; above the sheet's 0.75 V/ns for the differential input it is driven as. No change. Since
  2026-12-10 the lines are read from the routed board, not typed in, and it is a release gate at 0.75 V/ns. On
  build/capF8 the slow corner is 0.96 V/ns (section 19.8).
- [x] S5. The loop filters' pickup on the routed board. Done 2026-12-08 (`tools/loop_pickup.py`, a report): each
  synthesizer's charge pump, loop filter and tuning node is 1 to 24 mm of copper, and what runs within 0.5 mm of
  them is their own quiet nodes (the noise and bias filters, their 3.3 V); the most is CP_TX 0.8 mm beside BBQN at
  0.40 mm on the back, about 0.016 pF into a node with 390 pF to ground. The analog VCXO loop's summing node,
  INT_SUM, is 77 mm long by design: R635 sits in the Q amplifier's cell so that its 10 kohm keeps the 62 mm run off
  Q_AMPP, the latency path's node. Along it, at 0.10 mm on In2, run TRIG2 (20.7 mm), FMC_SCL (13.9) and TRIG0 (9.6):
  about 1.6 pF in all, so a 3.3 V edge puts some 5 pC on C636's 100 nF, 50 uV on the VCXO's control, which the
  opposite edge takes back (a few hundredths of a hertz at 25 MHz, on the loop that is not the default). No change.
  Since 2026-12-09 it is a release gate (section 19.8). It counts pads and vias as well as tracks: counting tracks
  only it had missed HK_SCL along CP_TX's filter pads on build/capF5. Each neighbour is judged in
  `sim/loop_filter_pickup.py`, and the router keeps logic 1 mm off the loop filters. On the board in `hardware/`
  (build/capF8) no logic line is within 0.5 mm of them.
- [x] S6. The as-laid model's assumed device models: which could move a chain by a decibel. Done 2026-12-08, each
  assumption varied on the as-laid model: the step attenuator's reflection phase (assumed 0 at 16 dB return loss)
  moves the receive chain by up to 1.2 dB and the transmit by up to 1.7 dB at 4.9 to 6.0 GHz, and the modulator's
  output phase (its 7.4 dB return loss at 5.8 GHz with an assumed capacitive phase) the transmit by up to 1.8 dB;
  the attenuator's return loss at 10 dB 0.8 dB; its delay (60 to 180 ps), the demodulator's input (40 to 60 ohm,
  0.15 to 0.4 pF a pin) 0.4 dB or less. So C5's shortfall is within what those two parts' unknown phases could
  move; their measured files are on TO_FETCH (item 20).
- [x] S7. The arms' amplifiers into their comparators through 22 ohm; the amplifier's input range from the
  demodulator's 3.2 to 3.8 V common mode; the 2.40 V mid-point's buffer into 1 uF. Calculated:
  - 22 ohm against the THS4541 sheet's figure 7-11 (17 ohm for 22 pF at a gain of 2); each leg carries five
    comparator inputs and its copper, under 22 pF; the ADC's divider taps the amplifier's own pin, not the arm.
  - The input pins' common mode is Vocm x 200/602 + the source's x 402/602: 0.80 V + 0.668 x (3.2 to 3.8 V) =
    2.93 to 3.34 V, against the THS4541's (Vs+) - 1.3 V = 3.72 V at 5V0_A's lowest (5.02 V): 0.38 V to spare.
  - The mid-point: the OPA2388 drives 22 ohm before the 1 uF and takes its feedback at its own pin; at its 10 MHz
    crossover the load is the 22 ohm (the capacitor is 0.016 ohm there), so the phase lag of the capacitor sits
    near 2 kHz where the loop gain is about 70 dB. Its DC load is microamps (two Vocm pins through 1 kohm, the
    integrator's reference capacitor).
- [x] S8. With the module's rails off: the ADC's pins, the transmit pairs into an unpowered modulator. Now a rule of
  the model (see the S8 notes below), run in eight states including power-up; it found the window comparators and
  the Vocm pins, both changed; the ADC's outputs are on VADJ itself (DRVDD) and the transmit pairs' FPGA pins float
  until configured, and neither is flagged.

**Drawings and files**

- [x] D1. The schematic redrawn: each sheet a signal path from left to right, wired, with notes under the chips.
- [x] D2. The board's sheet its own size, the board inside its margins, a title block.
- [x] D3. A 3D model on every part that KiCad's viewer finds (`tools/models3d.py`).
- [x] D4. README: "rev A" is the earlier board everywhere, this board is rev B; shorter.
- [x] D5. PLAN.md, this file's early sections, SIMULATION_PLAN.md and the review prompt brought up to the board
  as built (the list of contradictions is in the record of this session). Done 2026-12-09: PLAN.md keeps its text and
  opens with the differences as built (no filter bank, limiter, couplers or cans; the self-test; the unfitted
  low-pass and narrow setting; the back face; power; the fan; telemetry), its status lines settled; here, 1.1's
  diodes, section 10's and 12's "not in the model yet", 1.1a's 15.1 V, 6.7's legs, 18.8's first board, 14's labels;
  SIMULATION_PLAN's chains table at the current board; the review prompt's brief, gate list and board history.
- [x] D6. The identity EEPROM's image and how it is written before first power-up (a ZCU102 gives no VADJ to a
  module whose EEPROM is blank).
- [x] D7. The release's order notes: thickness, copper, impedance control, via filling, finish, the end launches.

**Gates**

- [x] G1. Each gate tried on a board spoiled on purpose: does it fail when it should? (tools/gate_selftest.py on the
  shipped board, 2026-12-02: 6 of 6 caught their fault.) (17.10, 18.8: four gates
  have been found passing what they did not measure.)
- [x] G2. The check scripts that `tools/final_checks.py` does not run: run, mended or removed.
- [ ] G3. ~/OpticsPCBs/CLAUDE_PCB.md gone through rule by rule against this board. Gone through on 2026-12-01
  (19.2) and again on 2026-12-09 for the lessons added since (DroneChirp-TXR's and this board's): rows 9, 12, 18 and
  20 (a draft) closed that day, 6 measured, and 2, 7, 10, 14, 17 and 21 found done earlier and marked; two new gates (`tools/mask_dams.py`, `tools/pair_polarity.py`), launch_check's zero case (row 42). Still
  open: rows 1, 5, 6 and 24 in part; 25; and the low ones, 29 to 44. Row 20 as a draft. Rows 22 and 26, Jason's,
  done on 2026-12-09 (Prompts 69 to 71: the root sheet a block diagram, the far holes checked; 19.2's table).

**Where each stands** (2026-12-01, as the rev B route ran):
- C1 to C4: in the model (`gen/blocks.py`, `gen/blocks2.py`) and laid: CMP_EN gates the 2.5 V regulator and the
  -2.5 V pump; 5V0_TRIG behind FB1100 and 10 uF; I on channel B turned over, the two input pairs laid on In5 by
  `gen/fastpath.py adc()`; 24.9 ohm 0805s (Vishay RCS0805, 0.4 W, C4309448) at the comparators.
- C6: the gain blocks are on 5V5_GB_RX and 5V5_GB_TX, the 5.5 V switcher bus through a 600 ohm bead and 10 uF each
  (the model; section 10's table was stale). Right: the gain blocks' own data sheets ask 5 V at the pin through
  their chokes and 0 ohm, and the LDOs' noise is not needed there.
- C7: left unprotected: the LNA's absolute maximum is +19 dBm for 5 minutes and +16 dBm continuous, the module's own
  PA gives +20 only when PA_EN (resting low) is set; the limit is on the silkscreen and in the README's table.
- C9: the bias tee (6.8 nH, 100 pF, 1 uH 1008) is in `sim/aslaid/cascade.py`'s receive and transmit paths.
- L1: every regulator has a cell (`gen/floorplan.py` `_ldo94`, `_ldo20`, `CELLS["U210"]`) and stands by its load;
  the transmit synthesizer's 3.3 V regulator (U270) beside it.
- L2: `gen/stack.py` RAILS makes the router keep rails on In4 (In2 and In5 cost 3, the faces 9);
  `tools/rail_drop.py` fails a pin over 250 mOhm or 40 mV at the rail's whole current.
- L3: not done, on purpose: the two row-D window pairs are 78 and 83 ps against the others' 92; lengthening them
  would only make two decisions as late as the rest, and 14 ps is small beside the comparators' own spread. The sign
  comparator's pair was instead made the shortest (68 ps): it is the data bit.
- L5: `tools/pair_check.py` now fails a pair with another net's copper within 0.25 mm of it for more than 5 mm, or a
  via of it more than 2.5 mm from a ground via; `gen/copper.py` puts a ground via within 1.5 mm of every pair's via
  and a via in each of the FMC connector's ground pads.
- D1 to D4: the schematic drawn by hand from the model (`gen/sheet_*.py`); `tools/page_fit.py`; `tools/models3d.py`;
  the README's paragraphs tightened, rev A defined once (every section and figure kept in the README: Prompt 51
  undid a move of half of it to a separate tour page).
- G2: `tools/detour_check.py` and the new `tools/parity_check.py` added to the gates; `label_check.py`,
  `net_check.py`, `doc_check.py` (rev A's) and `power_path_ecp5.py` (the ECP5 board's) removed: none could run here.
- C5: not done: re-tuning the match needs the makers' measured S-parameters for every candidate value, and the files
  are those of the parts fitted. `sim/aslaid/cascade.py` on the board of d482f7c: receive 1.7 dB short of the
  makers' circuits less the line at 5.2 GHz, transmit 2.9 dB at 5.1 GHz, both within 0.2 to 0.6 dB at 5.8 GHz.
- C5, searched (2026-12-08, the board of 2b5f059). `sim/aslaid/match_search.py` varies each matching part over
  Murata's measured GJM1555 and LQW15AN values (receive: the antenna choke, both gain blocks' input shunts, the
  blocks, the balun's two capacitors; transmit: every block, the driver's input shunt, the PA's input shunt C774, its
  output place C775), each alone and then by coordinate descent. Receive: no part moves the band's worst point by
  more than 0.1 dB. Transmit: only C774 counts, and it trades one end for the other:

  | C774 | 5.0 GHz | 5.2 | 5.5 | 5.8 | 6.0 | short of the floor, worst |
  |---|---|---|---|---|---|---|
  | 0.3 pF (the maker's) | 33.7 dB | 34.1 | 35.3 | **34.0** | 34.2 | 2.9 dB at 5.1 GHz |
  | 0.1 pF | 34.6 | 34.8 | 35.2 | 33.3 | 33.2 | 2.0 at 5.1 |
  | unfitted | 34.8 | 35.1 | 35.1 | 32.9 | 32.7 | 1.7 at 5.1 |

  The shortfall is against the makers' circuits at the pins, which peak near 5.2 GHz (transmit 37.6 dB at 5.2 and
  34.4 at 5.8, a 3.4 dB spread over 4.9 to 6.0 GHz). The same circuits with ideal 50 ohm lines of the board's path
  lengths lose that peak to the stages' standing waves (transmit spread 1.6 dB; receive 36.0 dB at 5.0, 0.5 above as
  laid). As laid both chains are flatter than the makers' at the pins: receive 34.9 to 36.1 dB over 4.9 to 6.0 GHz,
  transmit 33.7 to 35.3. The makers' values keep the most gain at 5.8 GHz, the link's carrier, and the attenuator in
  each chain sets its level, so the low end costs margin, not function. The chains' gate still prints FAIL on it.
- S1, calculated (2026-12-08). `sim/thermal.py`: each part's dissipation from the model's typical currents (9.6 W of
  the 10.2 W in: the demodulator 1.22 W, the PA 1.15, the modulator 0.97, the 8 V regulator 0.58, each synthesizer
  0.40, the bucks 0.40 and 0.37, each gain block 0.33); the board a plate of 0.5 mm cells, its conductance the
  stack's copper at each layer's measured share (0.73 to 0.95) and FR-4; heat to the air from both faces
  (horizontal-plate convection iterated on the plate's rise, radiation at 0.9, the bottom face 10 mm over a carrier
  10 C above the room); each part's junction above the plate by its maker's figure (psi_JB or theta_JC, and its
  paddle's vias), the RF blocks' by Mini-Circuits' junction-to-ground-lead figure, whose lead is rated to 85 C (PA)
  and 105 C (gain blocks).

  | case | board, mean / hottest | PA ground lead (85 C) | PA junction (150 C) | demodulator's board (85 C) |
  |---|---|---|---|---|
  | still air, 25 C | 74 / 97 C | **99 C** | **153 C** | **87 C** |
  | still air, 40 C (a closed box) | 87 / 109 C | **111 C** | **165 C** | **99 C** |
  | air at 1 m/s, 25 C | 63 / 84 C | **86 C** | 140 C | 75 C |
  | air at 2 m/s, 25 C | 56 / 76 C | 78 C | 132 C | 68 C |

  The regulators keep 15 C or more under their junction limits in every case (the 8 V regulator 98 C in still air;
  from a 15 V jack it takes 1.0 W and reaches 109 C). At the limits together (the PA at its rated 1.4 W, the bus
  from a 15 V jack) 2 m/s leaves the PA's lead at 86 C and 3 m/s at 82 C, its junction at 146 C. What the model leaves out errs either way: heat into the carrier
  through the FMC connector and into the cables (it would run cooler), and the same film figures put rev A
  (5.3 W on 120 x 100 mm) at a mean of about 43 C where its thermistor read 48 to 56 C, on a PYNQ-Z2 that heats it
  too (it may run hotter). So: **a fan across the card, 2 m/s or more**, on the bench and in a box; the README says so. (On rev C's T outline: across at 2 m/s or more, or along at 3 m/s or more; the end of "S1, again" below.)
  Other ways, for Jason to weigh: the PA's bias (R771 / R772 set Iadj at 1.79 V, the maker's 1.7 V; lower is less
  current and less output) or its supply (it runs from 5 to 8 V); a heat spreader over the RF section.
  Swept 2026-12-08: the PA's lead reaches its 85 C at about 1.2 m/s (25 C room); 0.5 m/s leaves it at 93 C.
  Turning the PA down does little for the rest of the board, which carries 8.5 of the 9.6 W: at 0.6 W (half its
  typical) the board's mean falls 2 C, and in still air the PA's lead is still 88 C and the demodulator's board 85 C.
  So the air is for the whole card: a large fan at low speed beside it does more than a small one over the PA.
  Found on the way: the PA's 1.45 mm paddle had no via (the generator's tab_vias() offered it 2 x 2 at +-0.45 mm
  and found the cells taken), the three gain blocks one each, where Mini-Circuits' layout (98-PL-706) has nine
  plugged vias in it. Without them the PA's lead would reach 116 C in still air and 95 C even at 2 m/s.
  `tools/paddle_vias.py` (in tools/post_fixups.py and at the end of gen/board.py) now fills every chip's ground
  paddle that has fewer than four with 0.25 mm vias at 0.5 mm, where KiCad's shapes clear every other net on every
  layer: 58 vias on the shipped board, the PA nine, the first LNA seven. The driver (U760) and the second LNA (U830)
  have two each: FMC_GA1 on In2 and BIAS_U830 on In4 run under them (a re-route could clear them).
- **S1, again at 168 mm (2026-12-16, design review round 1: Kimi K3.1 Pro's G3-1 and G3-2, GPT-6.3 Astra's T1).**
  Two faults hid each other. The board grew from 120 to 168 mm, the route of 2026-12-16 laid the 8V0_PA trunk on
  In4 through the PA's paddle (two vias fitted, not nine), and `sim/thermal.py` still drew a 120 mm plate: nine of
  its sixteen parts (the PA, the driver, both LNAs, the modulator, the 8 V and two 5 V regulators, both bucks) were
  off it, their temperatures NaN, which no comparison calls over; and no gate ran the model. With the board's own
  outline, the PA's lead was 93 C at 2 m/s and 88 C at 3 m/s. Now: the trunk moved east of the paddle at 0.2 mm
  (`tools/hand_repair.py` 9), seven vias in the paddle; the plate read from Edge.Cuts, a part off it or a NaN an
  error, and the model a release gate at 2 m/s and more (`tools/final_checks.py`).

  | case (typical currents, 10.1 W on the board) | PA ground lead (85 C) | PA junction (150 C) | modulator's board (85 C) | demodulator's board (85 C) |
  |---|---|---|---|---|
  | still air, 25 C | **100 C** | **153 C** | **86 C** | 83 C |
  | still air, 40 C (a closed box) | **112 C** | **165 C** | **98 C** | **95 C** |
  | air at 1 m/s, 25 C | **90 C** | 143 C | 77 C | 74 C |
  | air at 2 m/s, 25 C | 82 C | 136 C | 70 C | 67 C |
  | air at 3 m/s, 25 C | 78 C | 131 C | 66 C | 64 C |

  At the limits together (the PA at its rated 1.4 W, the bus from a 15 V jack) the PA's lead is 91 C at 2 m/s and
  86 C at 3 m/s, its junction 156 and 151 C: a PA drawing its maximum current needs more than the fan. So at
  bring-up the PA's thermistor (telemetry channel 13) is read in the first minutes with PA_EN high (BRINGUP.md), and
  if it runs hot: more air on the RF end, its bias lower (R771 / R772), or a heat sink on the back under its vias
  (the back's ground there is under mask; a mask opening is a copper-free change for the next order).
- **S1, on rev C's real outline (2026-12-28).** The table above cooled a full rectangle; rev C is a T, and the PA stands at one of
  its missing corners. `sim/thermal.py` now takes the outline, and the air along the card or across it. The PA's lead (limit 85 C; 25 C air,
  12 V, everything on, 13.5 W on the board): along the card 87.2 C at 2 m/s and 82.4 C at 3 m/s; across it 74.4 C and 70.2 C; still air 103 C. The gate is
  a fan across the card at 2 m/s or more, or along it at 3 m/s or more. The temperatures above are rev B's. Simulated, not measured.
- Checks for the order (2026-12-08), beyond the gates before:
  - **JLCPCB's records** (`mfg/release_checks.py`, in the release): every land pattern fits, no part wants a hole
    the board lacks, the CPL simulated onto our pads for 93 parts on both sides, all 132 codes' values, numbers and
    packages read back. U310's rotation corrected; seven parts' rotations predicted from JLCPCB's drawings (by pin
    number, or by the polarity mark for the LEDs and the TVS); `PLACEMENT_CHECKS.txt` lists them for the preview.
  - **The back's heights** against VITA 57.1 at the 10 mm stack (4.7 mm on the face toward the carrier;
    `docs/research/FMC_FACTS.md`): the tallest are the SS34 in its SMA package (about 2.4 mm), the SOIC-8 (1.75 mm)
    and the through-hole jacks' legs.
  - **Ground under the lines** (`tools/ref_plane.py`, now a gate): every receive and transmit chain line on the top
    has In1 under it everywhere off its pads. Gaps elsewhere: the jacks' lines 0.5 to 1.4 mm at their legs, the
    self-test line 4.2 mm beside the 1 pps jack's legs, the transmit detector's input 1.9 mm.
  - **The renders** (`kicad-cli pcb render`, top and back) looked at: every jack, the connector on the back, the
    LEDs on the long edge, no part off the board.
  - **The DRC report** in build/drc dated 2026-12-02 20:52 (a short across U402) was a trial board's: the shipped
    board re-checked clean, and does after the paddle vias.
- S2, as an estimate only: the model carries typical currents (852 mA, 10.2 W from 12P0V). The part files do not yet
  carry each data sheet's maximum; at the usual 10 to 25 % of a maximum over a typical figure for the RF parts that
  draw most (the two synthesizers, the demodulator and modulator, the PA), the draw would be 0.95 to 1.05 A, at or
  just over the FMC's 1 A. So the carrier's 12 V is enough on the bench and marginal at the limit: the DC jack is the
  supply for a hot roof (the README says so), and the 12P0V eFuse trips at 1.25 A, not at 1 A. Done 2026-12-08
  (`sim/budget_max.py`): each part's current scaled by its own sheet's maximum over typical (the PA 175 / 144 mA,
  the gain blocks 94 / 77, the synthesizers 200 / 165, the comparators 26.6 / 20 each, the modulator 203 / 194, the
  clock buffer 58 / 40; the demodulator publishes no maximum, 10 % assumed; any other part and the pending loads
  25 %) and summed up through the regulators by the model's tree: **1020 mA**, 20 mA over the FMC's 1 A, with every
  part at its maximum at once. Unchanged: the carrier's 12 V on the bench, the DC jack at the limits.
- S8, found while checking it, and changed (C10): with the carrier's VADJ off and the module powered (from the DC
  jack with the carrier off, or a ZCU102 whose EEPROM is blank, which gives VADJ 0 V), CMP_EN turns the
  comparators' 3.3 V off, as it should (no LVDS into an unpowered FPGA bank). But the baseband amplifiers (5V0_A,
  always on) held their arms at 2.4 V and drove the nine comparators' inputs through 22 ohm, and the threshold DACs
  (5 V, always on) held their codes through 100 ohm: about 18 mA into each comparator's input clamp, where the
  TLV3801 allows its supply + 0.3 V and 10 mA (its sheet, L230 to L233). The model's power-state rule judges logic
  pins only, so it passed. Now: each THS4541's PD pin is on 3V3_CMP (on above 1.7 V, off below 0.7 V: its sheet
  L392 to L397), so the arms are on exactly when the comparators are; and the nine threshold resistors are 1 kohm
  (at most 4.4 mA, also when software writes a code above 3.6 V by mistake; the filter is then 1 ms). PD goes
  through 10 kohm (R869, R879): 3V3_CMP (a TPS7A20, up in about a millisecond) can lead 5V0_A (a TPS7A94 with a
  4.7 uF soft start: 5.1 V x 4.7 uF / (0.15 + 2.1 mA) = 11 ms, its sheet's equation 3) by about 10 ms, and PD's limit is Vs+ + 0.5 V and 20 mA (THS4541 L183 to L190).
  The model now checks it (gen/model.py _backpower, in every state): any source (a logic, LVDS or analog output,
  or a rail through resistors) into a pin whose supply is off, error past the pin's input current (10 mA where its
  definition gives none); the rails enabled from VADJ (3V3_CMP, 2V5, N2V5) are marked so (Circuit.gate), and a
  THS4541 whose PD can only be low drives nothing. tests/test_model.py wires the old fault and the rule catches it
  (13 of 13).
- S8, power-up: a state added to the model (the TPS7A20s' rails up in a millisecond, the TPS7A94s' 5 V still rising
  for some 11 ms, the FPGA not yet configured). It found VMID (3V3_A) pushing into each THS4541's Vocm through
  100 ohm while 5V0_A is not up, about 19 mA; R864 and R874 are now 1 kohm (2 mA; 0.7 mV of common-mode error).
- S8, the detector inputs, open: a source left driving a detector jack while 2V5 is off (VADJ off, or the module
  off) pushes, at 5 V DC, (2.5 - 0.65) V / 100 ohm = 18.5 mA through the clamps into the unpowered 2.5 V rail,
  shared by the BAV99 (rated 215 mA) and the two comparators' input diodes (TLV3801: 10 mA). A detector's pulse
  train averages far less (10 ns at 1 MHz is 1 %). Not changed: a Schottky clamp would take nearly all of it, but
  the low-capacitance ones are still 2 pF or more against the BAV99's 1.5 pF on the detector's 100 ohm node. On
  the bench: power the module before the detectors, or terminate the jack in the detector's own 50 ohm.
- The FMC standard's power limits, read again for Prompt 54 (docs/research/FMC_FACTS.md 2): 12P0V 1 A, and **a
  module dissipates 10 W at most** (VITA 57.1 rule 5.93). The model's typical draw is 852 mA from 12 V, 10.2 W: 2 %
  over the rule at typical figures, and more at maximum ones (S2). The rule is about a chassis's cooling; on the
  bench, or in a roof box sized for it, it costs nothing, but a carrier that enforces it would see this module as
  over. Not changed; to be measured at bring-up (12V_BUS and the FMC eFuse's current are telemetry channels 3 and 9).
  None of the three carriers' user guides gives its own 12 V figure; on the ZedBoard the 12 V input goes straight to
  the FMC pins.
- S4, calculated (2026-12-09, the board of 665d382). `sim/clk_edge.py`, its "as laid" table: each clock line walked
  pad to pad on the routed board (the transmit reference's 68.6 mm: 45 mm on the back and top at 72 to 75 ohm, 23 mm
  of In5 stripline at 62 ohm, four vias; the VCXO's 67.6 mm, 66 mm of it stripline on In5 and In2), then the 10 nF and
  the few millimetres to the pin, the 68.1 ohm 1.5 mm from it. The 74LVC1G17 from TI's own IBIS model (SCEM558, its
  -Q1 part: 20 to 80 % in 0.40 ns typical, 0.60 ns slow, 0.27 ns fast; 13, 18 and 9 ohm out; 9.4 pF), not the 1.0 ns
  and 20 ohm assumed on 2026-11-27, and the outer layers' lines from `sim/xsec.py` (0.10 mm beside the ground fill:
  72 ohm on the back, 75 on the top). At the pin: 1.10 V of swing; **1.53 and 1.49 V/ns typical, 0.97 and
  0.98 V/ns at the slow corner**, 2.3 V/ns fast; overshoot under 1 %, and no step back inside the 20 to 80 % span
  (the end's 68.1 ohm matches the lines, so the 25 to 68 mm hardly matter: the edge is the driver's).
  Judged against two of the sheet's rows: its LVCMOS row (1.5 V/ns) is for a 2.5 V swing with the threshold on the
  other pin, met at typical and 65 % of it slow; its differential row (0.75 V/ns, 0.3 to 1.6 Vpp, common mode 1 V to
  VCC - 0.3 V) describes this input as driven (a 1.1 V swing about VAC_REF, the - pin on VAC_REF), met at every corner.
  What a slower edge costs is additive jitter, the sheet's 0.3 ps RMS at 0.75 V/ns, on a clock whose one load is the
  FPGA's CLK0_M2C (its clock managers add tens of picoseconds). The slow corner's ramp is the model's at 3.0 V, applied
  at 3.3 V, so it is pessimistic. Not changed: a smaller driver resistor buys little (100 ohm: 1.24 V, +14 % on the
  edge) and takes the first edge after a rest to -0.23 V at the corners, past the pin's -0.2 V absolute limit.
- S3, calculated (2026-12-09). `sim/supply_spurs.py`: each path from a supply's ripple to a comparator's input as a
  chain of stages in dB, at the first ten harmonics.
  - **Sources** (as they were then; since 2026-12-29 they run at 1.66 MHz with 0.38 and 0.33 A, section 19.26, and every result below was computed again: still harmless). The two TPS62933F at 2.1 MHz: 0.30 and 0.26 A p-p in their 4.7 uH, into two 22 uF 1206 each, about
    0.2 mV at the fundamental and as much again at the next few harmonics (the capacitors are past their resonance
    there). The LM27761 at its own 2 MHz: 2 mV p-p on N2V5 (its figure 5-1).
  - **Stages.** The bead with its capacitor: TDK's simple model for the MPZ1608 series, at L from 0.5 to 3 uH, since
    the part's curve is not on disk yet; also the bound with the bead as a wire. The regulators' rejection read off
    their curves: TPS7A94 about 50 dB at 2 MHz and 35 dB at 10 MHz; TPS7A20 about 40 dB at the comparators' 80 mA.
    The circuit's own RC filters, computed. Where a part's sheet gives no rejection at MHz (the THS4541 to its
    output common mode, the TLV3801, the DAC60508, the OPA2388, the ADL5380), 0 dB, as a bound.
  - **Result, window comparators** (judged against a threshold step, 1.22 mV): 1.5 uV at most, through 5V0_A into
    an arm's common mode or 3V3_CMP into the comparator, with the beads as wires. With any bead in the range,
    0.02 uV or less. The thresholds (1 kohm and 1 uF) and Vocm (VMID's three filters) are 130 dB and more down.
  - **Result, detector comparators** (a step of 0.73 mV): through 2V5, 1.7 uV at most. The largest is N2V5's own
    ripple at the comparators' VEE: 1 mV peak if the TLV3801 rejected none of it, 10 uV at an assumed 40 dB (80 dB at
    DC); either is small against a detector's pulse of hundreds of millivolts. Through the threshold buffer's supply
    and its 100 ohm and 100 nF, 8 uV; through the BAV99's 1.5 pF into the input node, 2 uV.
  - **The beads' resonances**, bus to the node behind each bead:
    - with 10 uF (the TPS7A94s, the TPS7A47, the gain blocks, the trigger drivers): 38 to 92 kHz, Q 2 to 5, a peak
      of +6 to +13 dB;
    - with 1 uF (the six TPS7A20s): 103 to 252 kHz, Q 5 to 12, +14 to +21 dB;
    - with FB340's 4.7 uF (the pump's input): 55 to 134 kHz.

    Every regulator behind them rejects 60 to 75 dB at those frequencies. The gain blocks and the trigger drivers
    are fed straight from their beads, and a peak there amplifies only what the bus carries at 30 to 90 kHz (load
    steps), under 13 dB.
  - **The coils' magnetic field** (bounded 2026-12-29, `sim/aslaid/coil_field.py`: the coils taken as bare loops, every stretch of trace turned the worst way, no credit
    for shields or inner ground): at most 0.11 mV at the window comparators, against 290 mV for a step of the grid, and a spur of -74 dBc at 2.1 MHz on the receive carrier (at 1.66 MHz: -72 dBc). Harmless.
  - **Not covered.** The switching edges' ringing at 50 to 500 MHz, a layout effect for the bench: a spectrum analyser on an arm's leg (I_OUTP at R865) and on a
    detector threshold, with each switcher running. A damped bead network (a lossy capacitor at the TPS7A20s'
    inputs) is a BOM change if the bench finds the 100 to 250 kHz peaks.

**Only a person or the bench** (docs/TO_FETCH.md): the carriers' revisions and clearances, the 1:1 print with the
real jacks, JLCPCB's placement preview and its stack-up and via-filling pages, the stock of the parts with few
left, the detectors' real pulses, tests 1, 2, 7 and 8 of PLAN.md.


### 19.2 The audit of CLAUDE_PCB.md's failure lessons against rev B (2026-12-01)

Every lesson of `~/OpticsPCBs/CLAUDE_PCB.md` read against this project by a read-only agent (Prompt 46 asked for all
the ways earlier boards failed to be checked here). It listed 44 lessons not handled or only partly, by its own
numbering below, and some 90 handled (in CLAUDE_CODE_CHAT.md's record of the response). Found alongside it: the
demodulator's paddle and the four 5 V regulators' paddles had no via (now: a paddle's own sub-pads no longer keep its
vias out, and where the standard grid is blocked the makers' 0.635 mm pattern or two edge rows are tried).

| # | lesson | state |
|---|---|---|
| 1 | the RF layout gates measured on the routed board (fences, shunt vias, chokes, supply networks) | partly (2026-12-09): `tools/rf_width.py`, `tools/ref_plane.py` and pair_check's return vias (92, none without ground within 1.5 mm) gate the 50 ohm lines; the supply networks by circuit (S3); rev A's `sim/aslaid/gates.py` (fences, shunts, chokes) and the as-laid `pdn.py` not ported |
| 2 | width for current, vias for current | done: `tools/rail_drop.py` judges every track and via at the summed current beyond it (IPC-2221), `tools/widen_heavy.py` widens what is over (2026-12-02; made to see its neighbours 2026-12-09) |
| 3 | a TVS where a supply is plugged in on a cable | done: D351, an SMF20A (SOD-123FL, 20 V standoff) at JACK_IN |
| 4 | an inverted arm is a mirror: re-derive every sign | done: 16.1, and INTERFACES.md (channel B = -I; the arms were said to be inverted and are not) |
| 5 | fit the maker's drawing to every footprint; fail on unread parts | partly: `mfg/footprint_check.py` (rev A's) fits JLCPCB's land pattern for each code to the board's footprint, and the release places it as the CPL says; the makers' own drawings are fitted by hand for the RF parts and the end launch (APPLICATION_FACTS_RF.md), not by a gate |
| 6 | ground, never a supply, under accurate analog lines | measured 2026-12-09, not yet changed: the nets named (`gen/netclass.py` QUIET_PATTERNS, 67); on In5 (In6's ground 0.2 mm on one side, In4's supplies on the other) 295 mm of them run under supply copper, 199 mm of it the post-route pours, 95 mm the rails' own tracks (the ADC's inputs 52 mm, VCXO_VC 9 mm). Cutting the pours back 0.4 mm from them was tried and reverted: the cuts left pieces of pour that KiCad's island removal takes at the next refill (3P3VAUX's 213 mm2 along the edge, its EEPROM then 820 mOhm), and the pass's own fill does not see it. To do with the pour pass tested by a refill of its output |
| 7 | in stock is not free to order | the ADL5380: 3 in stock on 2026-12-02 (6 the evening before, 18 in October), 0 on 2026-12-08, 2 needed; noted in ORDER_NOTES (Jason: his timing); the release now lists every code short on the day (done) |
| 8 | the isolation budget; supply networks are RF circuits; shield cans | decided (Jason agreed, Prompt 52): unfitted can-clip footprints if the routed board has room, otherwise dropped and recorded: dropped, no room (19.3, 2026-12-08); C8 done; S3 done (2026-12-09) |
| 9 | terminations a generator can burn; DNP parts checked fitted | R650 and R680 now 0.25 W 1206 (done); the model's rules run with all eight unfitted places fitted (C775, C860 to C862, C870 to C872, R680): nothing new in any power state (2026-12-09, done) |
| 10 | prove every gate can fail | done: G1 (`tools/gate_selftest.py`, 6 of 6); each gate written since was tried on a case it must fail (mask_dams at 0.16 mm, 2026-12-09) |
| 11 | each RF net's length against its shortest path | done: detour_check takes netclass.RF_NETS and no longer the diode's D_SMA (the committed board: 0 RF nets detoured) |
| 12 | every pair's polarity, connector to chip, through series parts | done 2026-12-09: `tools/pair_polarity.py` (in final_checks) follows each of the 23 pairs on J101 through its series parts and arrays: every leg as documented (the 13 comparators' P on OUT-, the signal being on IN-); fails 13 of 23 if that swap is not documented |
| 13 | fiducials on each assembled side; panel rails | done: three on each side; ORDER_NOTES asks for rails on the long edges only |
| 14 | the end-launch slot is a thickness requirement; impedance table | ORDER_NOTES: thickness note, stencil, nitrogen (done); impedance control on the stack JLC08161H-7628, the lines and their targets in this file and `gen/stack.py` (JLCPCB's form asks only for the stack; done) |
| 15 | gate a part's supply and what drives its inputs | done (C10, the model's `_backpower`) |
| 16 | every shunt's signal pad nearer its chip, checked after placing | done: the placer's model of the back mirrors y where KiCad mirrors x and turns, so back-side parts at 0 or 180 degrees stood reversed (58 of 132); `face_pins()` turns them on the written board, and cell_pads.py judges every shunt |
| 17 | a ground via within about 1.5 mm of every layer change | done: the generator places return vias for every fast and RF net, and `tools/pair_check.py` counts them (92 vias, 0 without a ground via within 1.5 mm for RF, 2.5 mm for fast) |
| 18 | a keep-out round a sensitive input | measured 2026-12-09: no trigger or switching net runs beside a detector input on any layer; the nearest are DETA_IN's and DETB_IN's vias, 0.22 and 0.32 mm from a trigger line on In2 where each passes (no parallel run within 0.5 mm). No change |
| 19 | test access (MMCX for monitors, rails at a glance) | decided (Prompts 52, 53): no jacks; the telemetry ADC's 16 channels ranked by use (11 for operation, 5 for bring-up); 5V0_A and 3V3_CMP took the two switcher buses' channels; 3V3_PLL_RX/TX, 1V8_ADC, 2V5, N2V5 and the buses are probed at their capacitors |
| 20 | a bring-up plan, a connector test each, the experiment's gateware first | done as a draft 2026-12-09: `docs/BRINGUP.md` (no shorts, the jack alone, the carrier and VADJ's rails, telemetry's 16 channels with their expected readings, each connector once), then the system's order in `docs/EXPERIMENT_SETUP.md` 2; to be corrected at the bench |
| 21 | a gate fails on what a carrier enforces; budget in the worst state | done: S1, S2 (`sim/budget_max.py`: 1.02 A at maximum, over the FMC's 1 A, so the DC jack; 1.12 A with a fan) |
| 22 | no disappearing labels; the top sheet a block diagram | inter-sheet references tried and left off (570 overlapping words: "[]" at every name tag); done 2026-12-09 (Prompts 69, 71): the root sheet is a block diagram, every net two sheets share a wire on it between their sheet pins, in captioned bundles (section 19.7) |
| 23 | the vendor's low-pass at the PA | decided (Prompt 52): a harmonic estimate recorded against the licence when it is known; no filter added |
| 24 | extract and refit; vary the board as well as the parts | partly: S6 varied the as-laid model's assumed device phases (up to 1.8 dB at 4.9 to 6.0 GHz); the makers' S-parameter kits on TO_FETCH (C5, item 20) |
| 25 | one relation per row, enforced; labels against the model | to do |
| 26 | an overhang hung from its connector needs a bracket | done 2026-12-09 (Prompt 70): the far holes H5 and H6 checked on the board (2.7 mm plated and grounded like the standard's four, M2.5; 3.5 mm from the far edge, each midway between two jacks; no part within 3.2 mm on either face, so a 5 mm hex standoff fits). All six holes now keep every other net's copper 3.2 mm from their centres on both outer faces, under a standoff's corners and a screw's head or washer: the router stamps it and DRC checks it (rule "Standoff foot"; on the route before, the standard's H4 had 3V3_D and four control lines 2.4 to 3.0 mm from its centre and H3 a 2V5 via at 2.8: section 19.6); the line is `docs/BRINGUP.md` section 2 (one base plate under the carrier and the module, two standoffs of the measured length, SMAs tightened with the jack held), the person's item `docs/ORDER_NOTES.md`'s hardware list, and `docs/ROOF_AND_LAB.md` section 5 row 9 |
| 27 | trace every path; stale tools; the review brief | done: D5 (2026-12-09) |
| 28 | the makers' application circuits first | done: the gain blocks' NC pads grounded as on the makers' test boards |
| 29-44 | the low ones (ERC as a gate, frame test, silk widths, one identity, heights, decoupling at 1 mm, stitching measured, clock list, a fresh clone, common-file headers, launch_check's zero case, DRC of the planned copper, THT thermals, and smaller) | to do, in that order of use; since: 33's date and identity on the silkscreen (Prompts 54, 55; `gen/board_info.py`) done; 36 measured 2026-12-09 (`hardware/pin_distance.json`): 26 of 74 chips have no bypass capacitor within 1 mm of the pin it serves, the farthest 4.2 mm (U640); the two bucks' 100 nF were 2.7 mm from VIN and 3.7 mm from GND, behind the 10 uF, where TI's layout puts them at the VIN and GND pins for EMI: moved to the pins and the board routed again (Prompt 69, section 19.6), and `tools/pin_distance.py` now holds every switcher's 100 nF to 1.5 mm of both pins; 42 done 2026-12-09: `tools/launch_check.py` fails unless it measured both end launches (J1300, J1350), a through-hole SMA and a relieved pad (tried: an end launch the board lacks fails it) |

### 19.3 The module's transmitter in its own receiver: the budget (C8; rev A's REVB rows 10, 47, 49, 54, 57, 70)

PLAN.md requirement 5: with the two carriers 500 MHz apart, the module's own transmitter under the receiver's noise
in its own receive channel. The numbers (est., from README "Range" and this board's parts; each to be measured):

| quantity | value | from |
|---|---|---|
| the receiver's noise, referred to RX ANT | -88 dBm | a 200 MHz arm, 3 dB noise figure |
| the transmitter's carrier at TX ANT | +20 dBm | the PA |
| what reaches the arms | a 500 MHz beat in both I and Q | the demodulator mixes it down like the wanted carrier |
| the arms' rejection at 500 MHz against their passband | about 10 dB | the demodulator's baseband, the amplifiers at a noise gain of 3; the unfitted 2.2 pF across each demodulator pair adds about 1 dB (the demodulator's 25 ohm a leg and the 22 ohm against the amplifier's input, 76 ohm: a pole near 950 MHz, 0.17 ns; written as 3 dB and 500 MHz until 2026-12-16, Kimi K3.1 Pro's IO-08) |
| so the carrier allowed at RX ANT | -78 dBm | -88 + 10 |
| so the isolation needed, TX ANT to RX ANT | **98 dB** | the antennas' coupling, any filter and the board's own leak together. **For the decision 59 to 85 dB are enough, 61 to 88 with the edges of the own answers** (2026-12-29, `sim/concept/NOTES.md` section 7): 98 puts the carrier under the noise, for a clean measurement |

**What follows.** No board meets 98 dB by itself. Two dishes side by side, cross-polarized, give 40-60 dB (est.;
set by how they are mounted); a channel filter in front of RX ANT for each receive carrier of the plan (a cavity
filter 500 MHz off its centre) 40-60 dB more. Those two are the system's, outside the module (rev A's row 43: the
filters are per link and external). **Such a filter stands in the answer's path and adds 0.6 to 3.6 ns that the 11.9 ns do not contain; carriers further apart and better antennas make it
smaller or unnecessary** (computed 2026-12-29, `sim/concept/NOTES.md` section 7). The module's part is never to be the limit:

- **The board's target:** the transmitter's carrier from TX OUT to RX IN, both on 50 ohm, at least 100 dB under its
  own level with the receiver tuned 500 MHz away; and with the transmitter muted (time division: the modulator's
  output off, the PA off), its leak under -88 dBm referred to RX ANT at every carrier of 4.9 to 6.0 GHz (rev A's row
  54 asked the same). Measured at bring-up: TX OUT into a load, RX IN terminated, the receive attenuator stepped
  until the beat is at the ADC's noise; the FPGA's FFT reads it in both arms.
- **What the board does for it:** separate 5 V regulators for the two chains and separate synthesizer rails, each
  gain block's supply behind its own bead, ground planes on In1, In3 and In6, a return via at every RF via, the two
  synthesizers' references kept off the transmit baseband's layers (rev A's row 5, `tools/ref_clear.py`). The
  shield cans' clips (Prompt 52: where the routed board has room, otherwise dropped and recorded): **dropped**,
  2026-12-08. A search of every position round each synthesizer, 0.25 mm apart, found no can whose walls miss the
  parts: DroneChirp's Harwin S03-15100300 (15 x 10 mm) crosses three or four parts wherever it stands (a jack, the
  modulator, the synthesizers' output inductors and loop-filter parts), and even an 8 x 8 mm can, which would hold
  the chip alone and not its loop filter or output network, crosses R730 round the transmit synthesizer and L501
  and L502 round the receive one. A can needs a placement planned for it.
- **The 2.2 pF places stay unfitted.** About 1 dB at 500 MHz for 0.17 ns on the latency path is the wrong trade; the remedy
  is the receive channel filter. They are there if the bench finds a beat near the decision margin.
- **The leak through the board itself.** The rails are bounded (`sim/aslaid/rail_leak.py`, 163 dB), and the self-test's way is closed by two switches while a link runs (19.11). What goes over the pours and through the air
  has a 3D solve of its own (`sim/field/air_leak.py`, 2026-12-29, computed): from the TX jack to the first amplifier's pin 69 dB at the worst frequency (5.2 to 5.3 GHz) and 71 at 5.8, with 50 ohm on both jacks and no cans. So the air, not a
  switch or a rail, sets the card's own isolation, and 19.3's 98 dB cannot be had on this card without cans; the decision needs 60 to 85 (`sim/concept/NOTES.md`, section 7). A second card beside it on the same ZCU102 hears it 58 dB down. Rev A's bench (row 10) is the only measured figure: about -53 dBm at RX MON with its transmitter at +4 dBm. Since 2026-12-29 the self-test measures the whole of it on
  every card, 0.1 MHz from the carrier (`clfmc.py`, `own_leak`): each switch alone must lower the beat by 6 dB, and with both closed 60 dB or more must be left. (For some hours the limit was 80 with both closed, which no card could have passed:
  it had been set from the switches' figures before the air was solved.)

### 19.4 Rev A's rows still open, done (2026-12-02, Prompt 56)

`docs/REVA_ROWS.md` lists every row of rev A's `bringup/REVB.md` with what this board does. What it found open and
what was changed for it:

- **Row 5, the reference beside the transmit baseband.** Measured on the routed board: REF_TX 2.6 mm within 0.5 mm
  of TXQ_JP on In5. `tools/ref_clear.py` now fails a board where a reference net (netclass.REF_NETS) comes within
  0.5 mm of a baseband net on one layer, or across In4 and In5. A layer cost that keeps the references on the outer
  layers (gen/copper.py OFF_TXBB) was not enough: build/routeB7 ran REF_TX 0.34 mm from TXI_JP on the back and
  REFIN_SQ 0.36 mm from BBIP and BBIN on the top. What meets it is a halo (gen/routing.py `_halo`): while the router
  searches for a reference net, the baseband's tracks and vias stand 0.55 mm wider for it alone, and the other way
  round for a baseband net routed after a reference (build/routeB11: TRIM_IN came 0.40 mm from REF_TX). The layer
  cost was then dropped: with the halo it sent REF_TX 71 mm round the back for a 12 mm join (build/routeB11), and
  `tools/detour_check.py` now judges the reference nets as it does the 50 ohm ones.
- **Row 7 and U1, the LEDs.** Yellow-green AlGaInP (LTST-C191KGKT, 2.0 V) in place of an InGaN green whose 2.6 to
  3.6 V left 3.3 V through 1 k with little or no current. Seven in a row on the long edge, named on the silkscreen:
  power, the two synthesizers' lock, the link (the status line, set by the FPGA), and a three-step signal bar on
  the second expander's spare lines (P5 to P7, pulled down: off until software sets them). All on the one switched
  cathode line but the status LED, which is its own expander line. The LED switch went to the back under the row.
  The five resistors whose source is far sit in a row on the back 8 mm north of the LEDs: left to the placer they
  gathered at the expander, and build/routeB6 ended with one anode walled in there.
- **Row 53, stability.** `sim/aslaid/stability.py`: mu at least 1.22 over 3-6 GHz in every file of both gain blocks.
- **R1, current in narrow copper.** `tools/rail_drop.py` carries each part's current along its copper and judges
  every track and via; `tools/widen_heavy.py` (in the release run) widens what is over. On the shipped board: the
  FMC's 12 V into the eFuse through 2.6 mm of 0.15 mm, 852 mA against 604 mA; to 0.35 mm.
- **R2, the smallest bypass at its pin.** The demodulator's two 100 pF from the back (2.9 and 3.3 mm) to the top
  beside pins 13 and 24 (1.44 and 1.42 mm); the transmit detector's from 3.9 to 1.61 mm. Each chip's smallest
  capacitor, pad centre to pin centre: 45 of 73 chips within 1 mm, 59 within 2.5. Over 2.5: the two attenuators'
  and the receive detector's 100 pF (2.7 to 2.9 mm, about 2.3 edge to edge: inside rev A's 2.5 mm), the two bucks'
  100 nF (2.7; their 10 uF are at the pins), and logic parts' and the eFuses' (up to 4.2 mm).
- **C8:** section 19.3.
- **What the six routes after these changes found (build/routeB6 to B12, about an hour each):**
  - B6: two nets walled in where the placer had gathered the LED resistors at the expander. Now in a row on the back.
  - B7: an RF detour, from the detector's termination R840 placed past a gap the 50 ohm class could not take.
  - B7 and B8: the transmit synthesizer's LO pull-up inductor cut off its rail. The router had joined its pad
    through a track's edge, 0.04 mm over the pad, and the tidy pass trimmed that track by its centre line. It now
    trims by the track's width (gen/tidy.py `_touches`). Also a stacked pair of capacitors' ground pads with no via:
    C524.2 has a via in its pad.
  - B9: the integrator switch's IN pin walled in by its neighbours' fan-out: a via in its pad.
  - B10: R840, anchored north-west of the DC block, stood against RX_DEM's line. The router laid 6 mm of that line
    at 0.1 mm, and the receive chain lost 1.3 dB at 5.0 to 5.8 GHz; only the chains' gate, already failing for C5,
    showed it. R840 now sits at its load, beside C840. A new gate, `tools/rf_width.py`, fails any single-ended
    50 ohm net laid narrower than 0.30 mm on the top (the pairs and the detectors' inputs are narrower by design).
  - B11: every gate but C5 and one reference stretch (above).
  - B12: the halo both ways; REF_TX and SIG_BAR1 walled in (the expander's three signal-bar pins have vias in their
    pads since).
  - B13, B14: REF_TX 38 to 40 mm for a 12 mm join, TRIM_IN walled in at the DAC's pin. The transmit Q drive pair runs
    east on In5 at y 12 from x 59 to 74, just north of REF_TX's way, and in the general pass the corridor south of it
    was taken before REF_TX's turn. The trims left the halo's class (they reach the drive's node through 909 ohm,
    27 dB down); that alone changed nothing.
  - B15 (installed, 2026-12-02): the reference nets laid in the early pass with the latency nets, held within 5 mm
    of their pins' box, and frozen; a via in the DAC's TRIM_IN pad. Every net whole; every release gate met but C5
    (the chains toward 5.0 GHz, unchanged: receive 1.8 dB short at 5.2 GHz); gate_selftest 6 of 6.

### 19.5 The fan header (2026-12-08, Prompt 63)

Jason, on the cooling options (S1 above: the card wants 2 m/s of air): "add a fan header that's appropriate for a
60–80 mm 12 V fan. It would be good to turn this on and off under processor control, and good for the eventual case of
sticking this in a box on the roof."

- **The circuit** (`gen/blocks2.py` housekeeping; sheet hk). The 12 V bus through a TPS259470A (U1400), the mast
  feeds' eFuse, limited to 0.37 A (9.09 k, a value already on the board; since 2026-12-16 0.5 A with 6.65 k, because 9.09 k is outside the 549 to 6650 ohm the sheet allows, tps25947.txt L354: design review round 1; 0.5 A is the part's least limit. A shorted fan on the carrier's 12 V can now trip the FMC's eFuse too, 0.85 + 0.5 A against its 1.25 A, so the whole module goes off rather than the fan alone; from the DC jack it does not): a quiet 60 to 80 mm fan draws 0.05 to
  0.15 A running and about twice that starting, and the FMC's own eFuse (U200) trips at 1.25 A, 0.85 A of it the
  module's. Its fault joins the others on FLT_N. A B5819W Schottky from OUT to ground and 1 uF at OUT for the cable's
  inductance (tps25947.txt L3778, L3914). The header J1400 is a plain 1 x 4 pin header, 2.54 mm (JLCPCB C32713270):
  1 ground, 2 +12 V, 3 the tachometer (10 k to 3V3_D, for a probe), 4 PWM left open, so a 4-pin fan runs at its own
  full speed. Unkeyed: a plug put on the wrong way round finds no supply between its ground and +12 V pins.
- **The control line.** Every FMC user pin (LA00 to LA33) and all sixteen expander lines were taken; the telemetry
  ADC's one GPIO (ADS7953 GPIO0, pin 29) was not. GPIO0 is an input after power-up and after a reset (ads7953.txt
  Table 11), so a 100 k pull-up on FAN_EN runs the fan from power-up until software turns it off: a module whose FPGA
  is not loaded, or has hung, keeps its fan. The software that scans the telemetry turns it off by writing the GPIO
  program register once (DI15-12 = 0100, DI00 = 1: GPIO0 an output) and then a mode-control frame with DI11 = 1 and
  DI00 = 0 (Table 1: DI11 = 1 takes DI06-00 from that frame; DI11 = 0 keeps them, so the scan's own frames leave the
  fan as set); DI00 = 1 turns it on again. No line is left for the tachometer or for PWM: the module's own
  temperatures (the PA's and the demodulator's thermistors, on telemetry) say whether the fan is doing its work.
- **The 12 V budget** (`sim/budget_max.py`): without a fan 853 mA typical and 1020 mA with every part at its
  maximum; with an 80 mA fan 933 and 1120 mA, against the FMC's 1 A. A typical module and a quiet fan fit the
  carrier's 12 V; at the extremes the DC jack, as before. With a supply in the jack the fan sees the jack's voltage
  (15 V, and 17.9 V at the most before the lockout), where a 12 V fan is usually rated to 13.8 V: the README asks for 12 V there (since 2026-12-31; this line had said so before it did).
- **Where it went.** No 11 mm of the top was free on both faces. The one place is on the front edge between the DC
  jack's body and the 1 pps jack's, 6.2 mm, where the jack's label stood: the header's row of four pins points at
  the edge, pin 1 innermost (west), and a fan's plug (about 5 mm wide) stands between the two jacks' bodies with
  about 0.6 mm each side. The jack's diode D350 stood under that gap on the back; it is on end now just west of the
  header's pins (anode north to the jack's centre pin), its TVS D351 south-west of it, and U1400 on the back south
  of them. `gen/board.py`'s wrench-room rule for jacks leaves J1400 out (a plug is pushed on).
- **The labels.** The DC jack's label had stood in that gap; with the header there, no clear patch of 13 x 3 mm was
  left within 12 mm of the jack (`gen/jack_labels.py`'s search put it over pads, and the RX and 1 pps labels moved
  in turn). The jack's eFuse U350 went 0.85 mm west and its limit resistor and dV/dt capacitor (R352, C353) to the
  back, so that the 2.7 mm between U350 and the jack carries Jason's two lines on end at 0.75 mm. The fan's label,
  "FAN 12V / 1: GND", stands on end beside pin 1. Both places are set by hand (`jack_labels.AT`). The tachometer's
  pull-up R1402 is on the back beside the enable's: the header's pins and the jack's leave 1.3 mm between them.
- **The route.** Four resumes from the shipped board (`COSTASLINK_RESUME`, build/fanR1 to fanR4) each left a net or
  two in pieces and, from fanR2 on, shorts far from the fan: the shipped board's supply buses are pours since
  `tools/rail_pours.py`, so a resume from it has no bus tracks to keep, the planned stage lays the buses along new
  paths, and vias of other nets kept from the file stand on them (the check of kept copper against the board missed
  those). A resume wants a raw route as its source, not a post-processed board. Two changes to the resume came of it
  and stay: only the tracks that no longer fit are taken out (a net with more than a quarter of its copper hit
  whole, as before), and every bus stays as the planned stage lays it. The repair pass no longer takes up a 50 ohm
  net (fanR3 laid the transmit tap TX_TAP again at 0.10 mm). The board was then routed from scratch (build/fanF1,
  59 minutes at the lowest priority): one net in pieces, U790_TADJ (the TX detector's temperature trim: every place
  for a via beside its pin was taken by TX_TAP on In5 and a 3V3_A track on In4), and two clearances short by 0.03 and
  0.05 mm. `tools/hand_repair.py` mends the three by hand (its docstring has each edit: TXDET_V's pad 5 now joins
  pad 4 round the paddle's south side, which gives U790_TADJ its track and via), and DRC finds nothing after it.
- **Two post-route tools mended** (found by the release gates on that board):
  - `tools/widen_heavy.py` never saw a neighbour. It took the track's bounding box inflated by 1.5 mm from the value
    `BOX2I.Inflate` returns, which through KiCad's SWIG is a reference to a temporary and reads as garbage. Every
    track over its current was therefore widened blind. That is where fanR3's shorts between 12V_BUS and the other
    rails on In4 came from, and fanF1's 12V_BUS track 0.125 mm from OV_JACK's via. It now inflates the box in place,
    and also keeps 0.21 mm from other nets' holes: on an inner layer a via may have no land.
  - `tools/rail_pours.py` took a whole pour out for one piece of its fill that touched none of its rail's copper.
    3P3VAUX lost its 220 mm2 along its 100 mm run to the EEPROM that way, and read 820 mOhm against the 250 limit.
    Now only that piece is cut out of the outline, and the pours are refilled. A piece also counts as joined when it
    overlaps a track's or a via's body, not only its centre. 3P3VAUX runs 0.4 mm from the board's top edge, and the
    strip of pour beside it overlaps the track's side only: on the next run that strip was cut out as joined to
    nothing, and the rail read 766 mOhm.
  - The pours' priority puts the buses (12V_BUS, 5V5_SW, 3V8_SW) first, then the least copper first as before. By
    copper alone, the restored 3P3VAUX pour outranked the 12 V bus's near the FMC connector and cut it off from its
    vias. The bus's current was then judged through 0.4 mm tracks, over their 10 C limit.
  - With both changes, the 12 V drop to U330 is 12 mV (it was 41 mV, over the 40 mV gate). No rail is over, and
    only one track needs widening: the FMC's 12 V into U200 on the top, 0.15 to 0.35 mm.

### 19.6 The bucks' input capacitors at their pins, the mounting holes' foot, the EEPROM by its pins (2026-12-09, Prompts 69 and 70)

Jason: "You should do the re-route to put the input capacitors where they need to be" (row 36 above), and on the
overhang (row 26): "make sure that the screw holes are in the right place and are the right size. Basically, do your
recommendation."

- **The bucks' 100 nF.** U320 and U330 (TPS62933F, 1.66 MHz since 2026-12-29, SOT-583-8) switch their input current through the loop
  VIN (pin 3), the small capacitor, GND (pin 4). TI's layout (`tps62933.pdf` 12.1, 12.2) puts the 0.1 uF on end
  against those two pins, the 10 uF behind it, all on the top. On the shipped board C321 and C331 stood behind the
  10 uF, 2.7 mm from VIN and 3.7 mm from GND, and passed the general 5 mm bypass gate. Now (`gen/floorplan.py`
  `_buck`) each 100 nF stands on end against the chip's west side, its VIN pad level with pin 3 and its ground pad
  beside pin 4. Each 10 uF stands on end west of it with its VIN pad level with pin 3 too; U330's is the other way up,
  ground north, because the DAC U620 is south-west of it. To make room, J670 went 0.2 mm west and U620 0.3 mm south.
  `gen/copper.py` `buck_hot_loops()` joins each small capacitor's ground pad to the chip's GND pin with a 0.3 mm track
  on the top, so the loop closes on one layer and not only through two vias and the plane.
- **Its gate.** `tools/pin_distance.py` has a class of its own, "hot loop". A switcher's capacitor of 1 uF or less,
  whose supply pad lies at the switcher's supply pin, must be within 1.5 mm of that pin and of the GND pin. A switcher
  with no such capacitor fails. The shipped board fails it (3.7 mm); this board has both at 1.2 mm.
- **The mounting holes' foot.** Checking H5 and H6 for Prompt 70 (row 26) measured the standard's four too. On the
  shipped board TX_INH, SCLK and JACK_GOOD ran 2.45 to 2.5 mm from H4's centre, and a 3V3_CMP via stood 2.79 mm from
  H3's. On the first route with the capacitors moved (build/capF1) it was 3V3_D on the back at 2.40 mm, LE_ATT_TX's via,
  LOOP_HOLD_M, JACK_GOOD and TRIM_QP at H4, and a 2V5 via at H3. A 5 mm hex standoff's corners reach 2.89 mm on the
  back, and a screw's head (pan 5.0 mm, socket 4.5) or an M2.5 washer (6 mm) 2.25 to 3.0 mm on the top. Those tracks
  lay under them, with only solder mask between them and a grounded metal part that turns as it is tightened.
  - Now no other net's copper comes within STANDOFF_R = 3.2 mm of any hole's centre on the outer layers.
  - `gen/routing.py` stamps each hole's pad with 0.9 mm on F.Cu and B.Cu, which covers tracks of every class and
    vias.
  - `gen/copper.py`'s exact-geometry test `_clear()` honours an item's own keep-out, not only the nets' classes. A
    planned 3V3_D via had come out 3.12 mm from H4.
  - `gen/project.py`'s DRC rule "Standoff foot" checks it: 0.9 mm from the pads of `H*`, outer layers, last so that
    it wins. On capF1's copper the rule found 29 violations at H3 and H4 and none at the other four; on this board,
    none.
- **The identity EEPROM** (U101) stood on the overhang at (105.8, 13.2), 100 mm from its FMC pins (GA0, GA1, 3P3VAUX,
  SCL and SDA at x 5.7 to 7, y 16 to 22).
  - 3P3VAUX read 0.70 (capF1) and 0.82 ohm (fanF1) to pin 8 against `tools/rail_drop.py`'s 250 mOhm. It passed only
    when the pour along its 100 mm track survived (fanF1's third release run).
  - FMC_SCL and FMC_SDA crossed the transmit detector's corner to reach it. On capF1 an FMC_SCL via stood where the
    U790_TADJ repair's track went.
  - Its place came from floorplan shuffles (the regulators' row; the top beside REF IN kept for its label, Prompt 54),
    not from a reason.
  - First moved 12 mm east of the pins, to (19.8, 19.5). The eight transmit pairs (TXI0 to TXI3, TXQ0 to TXQ3) are
    routed first and frozen; they run diagonally across the back there and passed between the SOIC's rows of pins.
    That walled 3P3VAUX, FMC_SCL and EE_WC in (build/capF2, 55 minutes: four nets in pieces).
  - Now it stands on the back at (22.0, 4.4), in the patch between the board's edge and the pairs' run, about 20 mm
    from its pins. Its address resistors and 100 nF stand in a column west of it, the write-protect pull-down south.
    The back toward the carrier allows 4.7 mm, and the SOIC is 1.75.
  - Nine parts moved in all: U101's five, and four two-pin parts into the room it left (C450, C652, R652, R780).
    3P3VAUX now runs mostly as 0.3 mm on In4, and has no pour to lose.
- **The route** (build/capF3, from scratch, 54 minutes at the lowest priority). One net was in pieces: U790_TADJ, as
  on every route since fanF1. `tools/hand_repair.py` mends it as before, but the run north now goes on In4 to a via at
  (104.33, 21.13), because on this route ST_V2's via and track took the In5 path.
  - The first release run then failed the rails gate on one pin: 3V3_A to U820.3 at 269 mOhm (13 mV at the rail's
    current). The router had laid that feed from U280 as about 50 mm of 0.2 mm on In5 and In2. The hand repair widens
    its 32 segments to 0.3 mm (two to 0.25) where KiCad's shapes keep every neighbour's clearance.
  - That run also showed U1220.21 "unreached" in rail_drop's graph, though DRC joined it. A 3V3_A track on In5 ends
    on the very edge of another (0.1000 mm from its centre line, a 0.2 mm track). The tool's T-junction test wanted the
    end within the other's half width, and the float's last digit failed it. It now counts the two tracks' overlap
    (0.05 mm or more, as `tools/thin_joins.py` asks).
  - capF1 (79 minutes, the capacitors moved but neither of the other changes) also left only U790_TADJ in pieces, but
    its repair shorted the FMC_SCL via above. Its gates showed the EEPROM's and the holes' troubles.
- **The gates** (`tools/final_checks.py`, the third release run on capF3).
  - All are met but C5, the receive chain 1.7 dB short at 5.15 GHz, as on the shipped board.
  - DRC: no error, nothing unconnected, one dangling 0.03 mm stub (the shipped board had two).
  - The hot loops are 1.2 mm.
  - No rail is over. The highest pins are 3V3_D U1210.5 at 241 mOhm and 3V3_A U820.3 at 200; 3P3VAUX is no longer
    among the highest, and 134 chips are judged, U1220 now among them.
  - The latency path's copper is unchanged to within 3 ps on one net (the turnaround's copper is still 1.13 ns). The
    receive chain as laid is within 0.015 dB of the shipped board's.
  - The README's charts and renders are drawn again from this board, and its figures still read the same.
- (capF3 was shipped until 2026-12-10. The board in `hardware/` is now build/capF8, routed with the logic kept off
  the synthesizers' loop filters: section 19.8.)

### 19.7 The root sheet as a block diagram (2026-12-09, Prompts 69 and 71)

**Redrawn on 2026-12-29 (section 19.24):** the root now follows the signal from RX to TX, and only the signals are wires; the housekeeping nets are joined by flags. What follows describes the root as it was until then. The names
and the checks are as described here.

Row 22 of 19.2. Jason: "For 3, I would guess that a block diagram would be the top sheet, where each block is another
sheet", then "Yes, do the few hours of work." The standard is CLAUDE_PCB.md section 4: the sheets in signal-flow
order, every net between them one straight wire between facing pins, in captioned bundles.

- **What changed.** The eleven sheets had joined their 132 shared nets by global labels, and the root sheet was a
  grid of boxes with no pins. Now each sheet's labels of those nets are hierarchical labels where the global ones
  stood (`tools/kisch.py` `to_hier()`, after every sheet is drawn), and the root (`gen/sch_root.py`) wires them.
  - The 293 nets that stay on one sheet keep their global labels, as before.
  - Supplies are power symbols on every sheet and are not drawn on the root.
- **The layout.**
  - The FMC connector's sheet is the hub, on the left, as tall as the column beside it.
  - The other ten sheets stand in one column facing it. The order, searched: adc, io, clocks, power, hk, tx, trig,
    det, dac, rx.
  - 73 connector nets are straight wires to the sheet each one serves, in bundles: the fast path out, the fast path
    in, the detectors, the triggers, the ADC's bits, the slow lines, REF_CLK, I2C. SPI_SCLK and SPI_MOSI go to both io
    and adc and branch between them.
  - 27 nets between neighbours in the column are straight wires from one box's bottom edge to the next one's top
    edge (thresholds, detector thresholds, selects, status). Alternate gaps use two ranges of x, so a box's top and
    bottom pin names never meet.
  - The other 32 run on a channel of vertical rails to the right of the column, one rail a net, a dot where a sheet
    joins it. That covers the SPI bus to six sheets, MISO, FLT_N, the Q arm to the ADC and the VCXO's loop, and the
    selects, status and references that pass other sheets.
- **The search.**
  - Every order of the ten with io beside adc was ranked by the nets between neighbours. The best 1500 were then
    ranked by the stubs that cross a rail once the rails' order and each side's bundle order were searched too: 146
    for this order, 153 to 300 for the others.
  - io's selects and SPI, and hk's status lines, reach every part of the column, so no single-column order does much
    better.
  - A two-column layout was considered and not tried: the sheets the connector does not serve (dac, power) talk to
    the same sheets the others do.
- **Names.** A net joined only by sheet pins would be named "/NAME" by KiCad, and the board's nets are named "NAME".
  The root names each shared net once, with a small global label on a leader beside one of its wires; KiCad's ERC
  ignores a global label that appears once (`single_global_label`). `gen/draw.py` now also checks that every net's
  KiCad name is the model's.
- **Checked.**
  - KiCad's netlist is identical to the one before, compared as sets: 550 nets with the same names and pins, and the
    same 714 parts.
  - `gen/draw.py`: the drawing against the model, the same. ERC: the four pin-to-pin warnings it had before, nothing
    else.
  - `tools/sch_text_check.py`: 0 overlapping words in the PDF's 11310.
  - Every caption, sheet name and label is measured against the room it has (`gen/sch_root.py` `draw()` reports
    any that would run into a wire or a box).
  - A bottom-edge sheet pin's name had been drawn outside the box, through the wires below it. `tools/kisch.py` now
    justifies it as a left pin's.
- **Paper.** A1.

### 19.8 Everything brought up to the schematic, the board and the simulations (2026-12-09 and 10, Prompt 71)

Jason: "make sure everything is up to date and all information is consistent with the latest schematic and PCB and
simulations. If something is out of date or if a simulation needs to be rerun or something, do it."

- **The simulations rerun on the board of 19.6 (build/capF3).** Twelve: `sim/xsec.py`, `sim/pair_xsec.py`,
  `sim/aslaid/cascade.py`, `sim/tx_line.py`, `sim/tx_drive.py`, `sim/clk_edge.py`, `sim/supply_spurs.py`,
  `sim/thermal.py`, `sim/budget_max.py`, `sim/rf_lines.py`, `sim/lock/carrier_loop.py` and
  `sim/loop_filter_pickup.py`. Each one's output was compared with the committed one.
  - Ten were identical. Two of those, the clock edges and the temperatures, were identical because they did not read
    the board either (below).
  - The carrier loop's (`sim/lock/out/lock.json`) moved in its last digits, because it runs through the chains as
    laid. The README's three lock figures were redrawn from it; every number the README quotes from it still holds.
  - The loop filters' pickup came out identical too, and that was the warning: it never read the board. Its coupling
    table had been typed in from the board of 2026-11-27, four routes from scratch earlier.
- **The loop filters' pickup, made to read the board, and gated.**
  - `tools/loop_pickup.py` writes `hardware/checks/loop_pickup.json`: each charge-pump, filter and tuning node's
    neighbours within 0.5 mm, with the length and the closest gap. `sim/loop_filter_pickup.py` reads it.
  - The coupling per millimetre is now solved, not assumed: `sim/pair_xsec.py`'s 2D section of this stack, two 0.10 mm
    tracks at gaps of 0.1 to 1.0 mm. Between In2's planes it falls exponentially (0.030 pF/mm at 0.1 mm, 0.00003 at
    1.0); on the outer layers more slowly (0.033 and 0.0006). The assumed "a tenth of the line's own" had been half the
    truth at 0.1 mm and five times it at 0.5.
  - Each neighbour is classed by name: the synthesizer's own quiet nodes and rail, a quiet analog net
    (`gen/netclass.py`'s list), a supply, a clock, or a logic line. The gate is on the logic lines: none may step
    either LO by more than 0.5 degree at a 3.3 V edge (the 5 x 5 grid's corner moves 0.025 of a step). It runs in
    `tools/final_checks.py`.
  - On capF3 it failed: MISO_M ran 5.8 mm beside CP_TX at 0.30 mm on In2, about 0.033 pF, 2.2 degrees at each edge.
- **The router keeps logic off the loop filters.** `gen/netclass.py`: CP, LF and TUNE of each synthesizer and every
  signal net with edges keep LOOP_FROM_LOGIC = 1.0 mm apart, edge to edge, on one layer or across In4 and In5; the
  synthesizer's own nodes and the quiet analog nets may stand nearer. At 1.0 mm a 6 mm run is 0.2 degree at most.
  - It is a halo in `gen/routing.py`, both ways, like the references' from the transmit baseband.
  - build/capF4 (73 minutes) left four nets in pieces. A chip's fan-out via of HK_SCL and a filter resistor's via of
    CP_TX had been planned 0.6 mm apart before any routing, by `gen/copper.py`'s exact test, which knew the nets'
    classes but not the halo; the router then found each walled in by the other. The test now asks what the two
    nets' halos ask (`_halo_need()`).
  - build/capF5 (73 minutes) left two: U790_TADJ, as always, and CP_TX. HK_SCL had run 0.17 mm along the pads of
    CP_TX's two filter resistors, R524 and R525, which had no track yet for the halo to keep it off; CP_TX, routed
    after it, found its pads walled in. A net with edges now keeps the halo from the loop nodes' pads too (not the
    other way: a loop node may leave its own pin beside a chip's logic pin).
  - The cause was placement. The expander U1201's east pins (two signal bars, HK_SCL) stood 1.25 mm from those pads,
    so no escape from them could keep 1 mm. U1201 moved 1.5 mm west and 0.35 mm north (clear of J1050); the TCXO
    Y600 1.4 mm west and its switch U660 0.6 mm west to make room. A planning-only run found the one courtyard
    overlap (J1050) in minutes; on the second, 150 pins found no via in the pattern against capF5's 157, and the
    planned HK_SCL via stands 1.85 mm from the filter's pads.
  - `tools/loop_pickup.py` now counts pads and vias as well as tracks. On capF5's copper it found HK_SCL at 0.21 mm
    from CP_TX's pads, 0.64 degree; counting tracks only, it had seen nothing.
  - build/capF6 (73 minutes) left three: U790_TADJ, CP_TX and TRIM_QP.
    - CP_TX's filter end found no place for a via. Nets are routed shortest first, and CP_TX spans 12 mm: before its
      turn MISO_M had been laid on In5 right under the two filter resistors, and its halo covered every place a via
      could stand. The loop-filter nodes are now routed straight after the rails, before the other signals, so that
      it is the logic's halo that keeps off them and not theirs off the logic (`gen/copper.py` `negotiate()`).
    - TRIM_QP was walled in at its resistor on the back: CP_TX's track had passed 0.4 mm from that pad. The trims
      are a DAC's held levels (a code is 1.2 mV, and they move only when the DAC is written), not edges, and are now
      classed with the quiet nets beside a loop node (`gen/netclass.py` `HELD_PATTERNS`, and the same class in the
      pickup simulation). Their four 30 mm runs no longer have to cross the transmit synthesizer 1 mm clear.
    - And where a halo that covers pads stands over a net's own pad, it leaves 0.5 mm round that pad free, so that
      the net can always leave it (`gen/routing.py` `HALO_OWN_PAD`).
  - build/capF7 (68 minutes) left four: U790_TADJ, CP_TX again, and two quiet nets that had routed on every board
    before, VCXO_VC and VMID (the new order moved everything after the rails). CP_TX's walls were now only its own
    filter's pads and ground vias, and a search of every place for a via beside its pads, by exact geometry on the
    planned copper alone (build/capP7), found none: the reference clock REF_TX, laid and frozen with the latency nets
    before any routing, ran on In2 straight under the filter, and the expander's fan-out vias of SIG_BAR3 and HK_SCL
    stood within their halo of the rest. A reference clock under the charge pump's filter was wrong on its own
    account as well (its spur). The loop node that must leave its filter now gets its via before any chip's fan-out
    (`gen/copper.py` `loop_node_vias()`: at its passives' pad farthest from its chip pin, more than 4 mm). On the
    planning-only run build/capP8 CP_TX's via took (63.90, 15.55), beside R524; REF_TX went round the filter's
    north on the back; one pin more found no fan-out via (U1201.9, which the router reaches on the top).
- **The route** (build/capF8, from scratch, 59 minutes at the lowest priority). One net was in pieces, U790_TADJ, as
  on every route since fanF1; CP_TX, TRIM_QP, VCXO_VC and VMID all routed.
  - `tools/hand_repair.py` was redone for this board. U790_TADJ's run on In4 and TX_TAP_B's via are as on capF3:
    the copper round U790 came out the same to the micrometre. 3V3_A's feed to U820 and U840 is widened again, but the
    router had laid it its own way, so the 24 segments (on In2 and In5, along the path the rails' tool takes) were
    found by the same search again: 255 mOhm to U820.3 before, 203 after.
  - The loop filters as routed (`hardware/checks/loop_pickup.json`). CP_TX is 35.7 mm with four vias: 19.2 mm on
    In5, 12.5 on the back and 4.0 on the top, joining the pin, its via beside R524 and C531 on the back. On the
    board of 2026-11-27 it was 23 mm with three. CP_RX is 14.8 mm, the filters' middle nodes under 1 mm, the
    tuning nodes 3 mm.
  - No logic line comes within 0.5 mm of any of them. What does: the synthesizers' own rails and nodes; 3V3_D's pour
    on In4 over 5.0 mm of CP_TX on In5 (0.15 pF; the digital rail's ripple, 30 mV at 1.5 MHz, is -80 dBc, and a 30 mV
    bounce at a logic edge would step the LO 0.09 degree); TRIM_QP, a held level, across In4 and In5 for 1.5 mm at
    0.12 mm (0.035 pF); and the VCXO's control, VC_DAC (quiet), beside CP_RX and LF_RX.
- **The gates** (`tools/final_checks.py`, the second release run on capF8).
  - All are met but C5, the receive chain 1.7 dB short at 5.15 GHz, as before.
  - The loop filters: no logic line beside them, so none over 0.5 degree.
  - DRC: no error, nothing unconnected. There are five dangling stubs of 0.03 mm at the ends of ADC bits' tracks by
    the FMC connector (capF3 had one).
  - The hot loops are 1.2 mm.
  - No rail is over. The highest pins are 3V3_A U820.3 at 203 mOhm, after the widening, and 2V5 D1000.2 at 193; 134
    chips are judged.
  - The latency path's copper is as before to within 1 ps on one 1 mm net, and the turnaround's is 1.13 ns: its nets
    are laid and frozen before anything else is routed.
  - The receive chain as laid is the same as on capF3, and the transmit chain is within 0.001 dB of it.
  - The first release run found two more. One was the rails, before the widening. The other was the schematic's PDF:
    one word over another (below).
- **Other things found out of date and mended.**
  - The silkscreen's date: `gen/board_info.py` DATE is the release date, and `tools/post_fixups.py` (step 2b) now
    rewrites every date on the silkscreen to it.
  - The schematic's PDF had one word over another, on the transmit sheet. TX_INH's flag hangs at a wire's end under
    the modulator, pointing down, and it ran into the first line of the modulator's note. `tools/kisch.py` had
    recorded a label's text pointing down as standing above its point, so the notes' placer saw nothing there; a
    label pointing up it recorded 1.5 mm to the left. Both are now recorded past the flag, along the wire
    (`_flag_text()`). One note moved, the modulator's, 17.8 mm left; the netlist is the same.
  - The reference clocks' edges at the buffer (`sim/clk_edge.py`, S4). Its lines as laid had been typed in from the
    fan header's route (665d382) and carried through two routes from scratch, like the loop filters' couplings. It
    now walks each line through the routed board's copper, from the 124 ohm to the 10 nF and from the 10 nF to the
    buffer's pin, and it is a release gate at 0.75 V/ns. On capF8 CLK0_LINE is 66.5 mm with five vias (the typed-in
    line was 68.6 mm with four) and CLK1_LINE 65.9 mm. The slow corner is 0.96 V/ns (it was 0.97), typical 1.5.
  - The board's copper per layer in `sim/thermal.py` had been measured on the board of 2026-12-08 (2b5f059). Measured
    again on capF8, each layer is within 0.005 of it, and no temperature moves by more than 0.1 C.
  - The carrier loop (`sim/lock/carrier_loop.py`), which runs through the chains as laid, was rerun on capF8. It
    moved in the fourth digit; its three figures were drawn again, and the README's numbers from it hold.
  - The README's charts, renders and schematic PDF are drawn again from this board. Every number it quotes still
    holds: the latency nets are laid and frozen before anything else, and the chains moved by under 0.001 dB.
  - `docs/DESIGN_REVIEW_PROMPT.md` names this board and asks about the loop filters' rules.
    `docs/SIMULATION_PLAN.md` has the loop filters' pickup as row 14.

### 19.9 D+2 routed: the routes, what they found, and the input pairs laid as pairs (2026-12-15 and 16, Prompts 83 to 86)

The 168 mm board of D+2 (section 8, 9; `CLAUDE_CODE_CHAT.md` has each step) was routed from scratch four times.

- **build/d2r2** (4 h, with the middle standoff H7) left ten nets in pieces. Four causes, each fixed in the generator:
  - the tidy pass removed vias that were joints;
  - three of IN2's and IN3's 24.9 ohm resistors were spilled far from their pins;
  - IN2's and IN3's front ends had been fitted into the old, dense end;
  - six two-pad passives were walled in on their face.
- **build/d2r3** (2 h 53 min) left two nets in pieces, and DRC found a short and three spurs.
  - The short: a 50 ohm neck from U780.6 was laid into U780's ground paddle. `rf_necks()` judged "a pad ahead" by
    the other pads' centres. It now uses their outlines.
  - The spurs: the tidy can lay a track that repeats one already there, end for end. It now removes duplicates in
    every round.
  - The two nets, ST_V2 and MAST_RX_EN, were repaired by `tools/hand_repair.py`. MAST_RX_EN needed
    `tools/one_net.py`, a one-net router that works on the finished board's own geometry (0.025 mm raster, the
    board's clearances by distance transform, A* at 0.05 mm). When it finds no path it reports which layer refuses a
    via.
- **The release gates on d2r3: five not met.**

| gate | on d2r3 | the cause | now |
|---|---|---|---|
| 50 ohm lines at width | REFIN_TAP, TXDET_IN: runs of 0.10 mm on the top | the router's fallback width at a via | widened after the 50 ohm step and after routing (below) |
| pairs as pairs | IN2 to IN6: 0 % coupled, legs 1 to 9 mm apart | the five were routed leg by leg | laid as pairs by the generator (below) |
| pairs' pins | IN0's N leg "on IN+" | the check walked through the hysteresis resistor | the check stops at chip pins |
| rails | 3V3_CMP at U907: 275 mOhm, 50 mV | no supply pin in the comparators' column had a via | a via in each supply pad (below) |
| chains whole | the receive chain 1.7 dB short at 5.20 GHz | as on every board since capF8 | open |

- **The input pairs IN2 to IN6** (`gen/fastpath.py` inputs(), laid after the 50 ohm lines and before any fan-out).
  - Each comparator's outputs (pins 1 and 8, on opposite sides of the 2 x 2 mm chip) go by a stub on the top to a
    pair of vias 1.0 mm west of the pins, 0.7 mm apart. A ground via is laid beside them at once.
  - At the connector, each FMC pad gets a via in the pad. The connector's ground pads each get one too, later
    (`connector_grounds()`), and the planner holds those places at 0.13 mm.
    - Where the grid refuses a ground via, exact geometry at 0.13 mm now decides, as `paddle_rescue()` does for
      paddles. The grid applies a planned pair's 0.25 mm guard, meant against signals, to ground vias too.
    - On the first full route with the pairs (build/d2r4, stopped after six minutes) the grid refused five ground
      pads beside IN3's pair, which runs between the connector's G and H columns.
    - The first fallback had also asked for a cell with no via ban. Every pad bans vias in itself, this one too, so
      it never helped. Without that test, 59 of the connector's 62 ground pads have a via (d2r3: 51). The three left
      have another via within 0.56 mm.
  - Either grid row beside a connector pair's centre ends the search. Between two H-column vias the way for a
    G-column pair is one row wide, and it was not the row the centre snapped to.
  - Between those vias the two legs are 0.12 mm wide and 0.20 mm apart: 100 ohm on In2 between ground planes
    (`sim/pair_xsec.py`). They are offsets of one planned centre line whose corners are all 45 degrees. The line
    leaves and arrives heading west, so the legs come out the same length; laid, they are within 0.006 mm.
  - `tools/one_pair.py` plans each centre line on the board as it stands at that step. It searches with A*, with
    the heading in the state, and makes each turn one move of 45 degrees and 0.2 mm straight on. It keeps every
    clearance, halo and keep-out, the connector's future ground vias and the other pairs' ends. Its cost rises with
    depth into a fine-pitch chip's fan-out band: 1x at the edge, 10x 0.6 mm in.
  - `tools/plan_input_pairs.py` builds the board up to that step (COSTASLINK_STOP_AT=input_pairs), plans the five
    in order and writes `gen/input_pairs.json`. Run it again whenever the placement, or anything laid before the
    pairs, changes.
  - IN4, IN5 and IN6 all pass x 60 mm. There TXI_J comes down In2 from the north edge to y 12.3, and the I/O
    expander U1201 and the jacks stand below it. Two pairs fit: IN6 under TXI_J, and IN4 between U1201 and the
    jacks. IN5, which must lie between them, had to go 17 mm round.
    - IN5 runs on In5 instead, the stack's mirror of In2: the same geometry is 100 ohm there, between In4's
      supplies and ground In6. TXQ_J leaves In5 free north of the comparators.
  - On one layer pairs cannot cross, so the pads must run in the comparators' order. IN5 is on LA30 and IN4 on LA31
    (`gen/fmc_pins.py`; the model, schematic and constraint files rebuilt).
  - IN2's comparator U1020 stands 0.3 mm east of the rule, so that its vias clear H3's standoff foot.

| pair | layer | each leg | coupled | corners |
|---|---|---|---|---|
| IN2 | In2 | 80.3 mm | 97 % | 13 |
| IN3 | In2 | 111.9 mm | 98 % | 15 |
| IN4 | In2 | 60.2 mm | 96 % | 9 |
| IN5 | In5 | 74.4 mm | 97 % | 11 |
| IN6 | In2 | 93.6 mm | 98 % | 11 |

The legs are within 0.013 mm of each other, and each pair has a ground via within 1.4 mm of its vias (build/d2cg,
the generator stopped after the connector's ground vias).

- **3V3_CMP.** The nine window and sign comparators stand 3.1 mm apart in a column. The 1.2 mm between two chips
  holds one chip's ground pins and the next chip's supply pins, and no supply pin got a via. The rail ran chip to
  chip on the top and round through four layers.
  - Each chip's supply pin 7 now has a via in its pad (`floorplan.PAD_VIAS`). Pin 7 is 1.0 mm from the threshold's
    via in pin 5; pin 6, 0.5 mm from it, has no room.
  - 3V3_CMP is laid 0.5 mm wide (`gen/copper.py` HEAVY).
- **The 50 ohm runs.** `gen/copper.py` widen_rf() widens each routed run of a 50 ohm net on the top that is
  narrower than 0.30 mm, wherever exact geometry finds room. It runs after the 50 ohm step and again after routing.
  The router's grid test (Router.fatten) had found no room for the two runs that failed: at 0.1 mm cells it is up
  to half a cell pessimistic, at a 0.2 mm clearance.
  - On the board after the 50 ohm step it widened seven runs, and `tools/rf_width.py` passes there. The pairs and
    the detectors' inputs, narrower by design, are left as they are (`gen/netclass.py` RF_PAIRED, RF_NARROW, which
    the gate reads too).
- **Checked before the full route.** The generator was stopped after the input pairs and after the 50 ohm nets.
  - DRC finds nothing but the dangling copper the route will join.
  - On pair_check, the five pairs fail only for a ground via near their FMC pads' vias, which the connector's
    ground pads bring.
- **build/d2r5**: the full route with all of the above, 3 h 23 min.
  - The router left one net in pieces, EXP_RST_N, and five dangling spurs. DRC found nothing else.
  - The cause was the planned pairs themselves. IN4 on In2 and IN5 on In5 run stacked, west along y 18.15, between
    the two I/O expanders: U1200 lies south of that line and U1201 north. No via fits on the line from x 52 to 62,
    so every net between the chips crosses it on the top or the back.
  - U1200.1's pocket on the top was closed by three such crossings (LD_RX, MAST_RX_EN, LD_TX) and by ST_V1, and U651
    lies under it on the back. The pocket has room for two vias, and the router had given them to U651.2's ground
    and to LD_TX.
  - `tools/hand_repair.py` (rewritten for this board) makes the repair:
    - U651.2's ground via goes into its own pad;
    - LD_TX takes the ground via's place;
    - EXP_RST_N takes LD_TX's, crosses the line on the back, and runs 14.9 mm on In2 and In5 to a new via north of
      R1200 (`tools/one_net.py`);
    - the spurs are taken up.
  - Afterwards DRC shows no errors, no warnings and nothing unconnected.
  - For a later route: plan stacked pairs away from the gap between two chips that talk to each other, or offset
    them so that a line of vias stays open.
  - The release gates on the repaired board (tools/final_checks.py): 3 not met, against d2r3's 5.
    - pair_check: every pair laid as a pair (27 of 27, legs within 0.013 mm). Four vias of the input networks have
      no ground via within reach (IN0_IN, IN0_JACK, IN1_IN, REFIN_TAP); d2r3 had five.
    - The receive and transmit chains are as on d2r3 (receive 1.7 dB short at 5.20 GHz): nothing here touched them.
    - The rails were worse: 10 pins over, against d2r3's 4. In the negotiation 3V3_A and 5V0_A came out with
      nothing on In4 (d2r3: 194 and 150 mm there), at 0.2 mm on In2 and In5 instead: U651 at 470 mOhm, U931 at 448.
      3V3_CMP's 0.5 mm found no room along the comparators' column on the top: U907 at 292 mOhm, 53 mV.
  - A feeder on In4 laid after routing found no way. The other rails' pours fill the layer, and the buses wall in
    3V3_A's and 5V0_A's regulators. So the rails' trunks moved into the generator.
- **The analog rails' trunks** (`gen/copper.py`, `TRUNKS`): 3V3_A, 5V0_A and 3V3_CMP are laid on In4 at 0.5 mm after
  the fan-out and before the general routing, and held like planned copper.
  - Each chip pin of the rail gets a via first. A SOT-23 or SOT-89 is not fine-pitch, so the fan-out gives it
    none, and without one the trunk reached neither regulator.
  - The pieces that reach In4 are joined nearest first, at 0.5 mm or else 0.3. Where a bus is in the way (In4
    alone cannot cross one), the join may hop to another layer at the rails' layer costs.
  - On the stage board (build/d2tk): 3V3_A 25 pieces to 4 (228 mm), 5V0_A 11 to 3 (103 mm), 3V3_CMP 15 to 3
    (89 mm). The general route joins the rest.
- **build/d2r6**: the full route with the trunks, 2 h 46 min of routing (8811 tracks, 3091 vias).
  - The trunks did their work: the three rails' worst pins came down by half (3V3_A's U651 from 470 to 296 mOhm,
    5V0_A's U931 from 448 to 151, 3V3_CMP's U907 from 292 to 145).
  - But six nets were left in pieces, against d2r5's one: CLK_SEL_B, EXP_RST_N, LD_TX, MAST_RX_EN, U790_TADJ and
    VAC_REF. The trunks' fan-out vias took the only via places by U790.6, U640.2 and U651.1, and the 3V3_CMP trunk
    runs on In4 under U640's pins 1 to 4, where no via then fits.
  - `tools/hand_repair.py` (rewritten for d2r6) makes eight groups of repairs, each new run found by
    `tools/one_net.py`:
    1. U790_TADJ out by a via to the back;
    2. at U640, CLKIN1_P laid 0.2 mm further out, so that CLK_SEL_B reaches R668 on the back, and VAC_REF by a via in
       its pad;
    3. the knot between U1200 and U1201 (as on d2r5, worse): U651's two vias into its own pads, 5V0_A's feed laid
       again, a ground via in C1203.2's pad (its fill island on the top had none: DRC reported it only as "GND top
       against GND bottom"), then MAST_RX_EN (174 mm round the west and south, a static enable), EXP_RST_N, LD_TX
       and LD_RX, in the one order that leaves each a way out;
    4. C1000.2's ground, which had no connection, joined to C1002.2's on the back, MOSI laid again on the inner
       layers to make room;
    5. five 0.3 mm 3V3_CMP fan-out stubs 0.075 mm from the threshold vias narrowed to 0.2;
    6. the tidy's spurs taken up;
    7. a ground via beside IN0_IN's, IN1_IN's and REFIN_TAP's vias;
    8. feeders for the rails below.
  - The repairs keep the pairs' guard: MAST_RX_EN's and EXP_RST_N's runs beside IN4 were laid again 0.25 mm or more
    from it, and IN4_D's run moved 0.08 mm to make room.
  - DRC afterwards: no errors, no warnings, nothing unconnected.
- **Two gates corrected on the way.**
  - `tools/rail_drop.py` joined every via and pad inside any of a rail's pour on a layer to one node. A rail poured
    in pieces then read as one sheet. 3V3_D's pour on In4 is fifteen islands, and its far end showed a 35 mm jump for
    12 mOhm. Each island is now its own node, and the tracks that end in or cross one are joined to it. Seven pins on
    three rails then came out over the gate, on this board and so on every board before it: N2V5 at U1001 (323
    mOhm), U1030 and D1030; VADJ at U1150 (252); 2V5 at U650, U652 and D650 (53 mV at the rail's 230 mA).
  - `tools/pair_check.py` gives the jacks' 50 ohm lines for pulses and references (`netclass.PULSE_NETS`) a fast
    net's 2.5 mm to a ground via, not the 1.5 mm of a 5.8 GHz line: they carry edges, and get no via fence for the
    same reason. IN0_JACK's via changes layer beside the 3.8 V buck's switch node and IN1_JACK, with its ground via
    1.56 mm away and no place nearer.
- **The rails' feeders** (repair 8, on the outer layers' 1 oz where they could go):

| rail | feeder | worst pin before | after |
|---|---|---|---|
| N2V5 | 52.5 mm at 0.5 mm from U340's side to the south edge's west end | U1001, 323 mOhm | under 205 |
| N2V5 | 33.9 mm at 0.5 mm from the middle to the south edge's east end | U1030, 297 mOhm | under 205 |
| 2V5 | 88.4 mm at 0.8 mm from near U250 to the reference chips | D650, 231 mOhm (53 mV) | under 174 (40 mV) |
| VADJ | its one 5.1 mm In4 link between two pour islands by the FMC connector widened from 0.15 to 0.38 mm | U1150, 252 mOhm | 218 |

  A 34 mm VADJ shortcut on the back and a 76 mm one from the connector's end were tried and saved 1 mOhm or none
  (`rail_drop` follows the least-resistance path; a parallel run helps only if it is shorter).
- **The release gates on the repaired board** (`tools/final_checks.py`, build/d2r6h): 1 not met, against d2r5's 3
  and d2r3's 5.

| gate | d2r3 | d2r5 | d2r6, repaired |
|---|---|---|---|
| DRC, every net whole | met | met | met |
| pairs as pairs, and every RF or fast via's ground via | IN2 to IN6 not pairs; 5 vias | 4 vias | met: 27 of 27, legs within 0.013 mm |
| rails (each pour island its own node since d2r6) | 4 pins over | 10 over | met: 0 over, the highest VADJ's U1150 at 218 mOhm |
| chains whole | receive 1.7 dB short at 5.20 GHz | the same | the same |

  The receive chain's shortfall is C5 (above, and "C5, searched"): toward 5.0 GHz both chains as laid are flatter
  than the makers' circuits, whose amplifiers peak near 5.2 GHz, and no matching values lift 5.0 GHz without losing
  gain at 5.8. It costs margin at the band's low end, not function. Open, with the same figures as d2r3's: nothing
  routed here touches the chains.
- **The latency path's copper** grew with the board: 901 ps on the receive leg and 925 ps on the transmit leg, 1.83
  ns against the 122 mm board's 1.1. The turnaround estimate was then given as about 9 to 10 ns; its rows add to 8.3 to 8.7 ns, and
  9 to 10 ns is right only with a settle strobe of about 1 ns (corrected 2026-12-28, `docs/research/LATENCY_ESTIMATE.md`;
  11.9 ns, and about 13 with the strobe, since the ZCU102's own wires were measured on 2026-12-29).

### 19.10 The loop filters' 6.8 nF and 160 pF at ±5 % (2026-12-16, Prompt 95)

On 2026-12-16 JLCPCB had 4 of the 6.8 nF C0G ±2 % (C512, C532) and 6 of the 160 pF C0G ±1 % (C513, C533), each
under its minimum buy. Jason asked whether looser parts in stock keep the loops within specification, so that the
first boards need no consigned parts. They do. `sim/loop_tolerance.py` takes every corner of the five parts'
tolerances (the 390 pF and the resistors at 1 %) at VCO gains of 40 to 130 MHz/V:

| VCO gain | as first chosen (C2 2 %, C3 1 %) | C2 and C3 at 5 % |
|---|---|---|
| 40 MHz/V | 57.5 to 58.6 kHz, 47.9 to 49.5 degrees, peaking 3.2 dB at most | 57.2 to 58.8 kHz, 46.9 to 50.5 degrees, 3.3 dB |
| 60 MHz/V (the design point: 81 kHz, 49.7 degrees) | 80.3 to 81.8 kHz, 49.1 to 50.4 degrees | 80.1 to 82.1 kHz, 48.1 to 51.3 degrees |
| 80 MHz/V | 102.2 to 104.1 kHz, 47.6 to 48.9 degrees | 101.9 to 104.5 kHz, 46.7 to 49.9 degrees |
| 100 MHz/V (the sheet's one figure) | 122.8 to 125.2 kHz, 45.2 to 46.6 degrees | 122.3 to 125.8 kHz, 44.3 to 47.5 degrees |
| 130 MHz/V | 151.4 to 154.4 kHz, 41.1 to 42.7 degrees | 150.5 to 155.4 kHz, 40.2 to 43.5 degrees |

**Which VCO gain is real** (design review round 1, Grok 4.7's F9 and GPT-6.3 Astra's L1, 2026-12-16): the MAX2871's
electrical table gives only "VCO Sensitivity 100 MHz/V typical" and no range (max2871.txt L152). The 40 to 80 MHz/V
this note first said the sheet "promises" is rev A's reading of its typical curves across the band
(CostasLink-PYNQ-Z2 `sim/budget.py`). So 100 and 130 are swept too: 40 degrees or more at every corner. If bring-up
measures the loop at a band's top too fast, the charge pump's code (CP, 7 here) comes down in software: the loop
gain is Icp x Kvco.

The VCO's own spread moves the crossover from 58 to 103 kHz; the capacitors at 5 % move it by 1.3 % more, and the
phase margin by about a degree. The reference spur's filtering at 25 MHz changes by 0.6 dB. Both parts stay C0G, the
reason the loop asked for (no voltage coefficient, no piezoelectric pickup): Murata's GRM1555C1H682JE01D (C1518206,
14 638 in stock), the same part as before at the looser grade, and Yageo's CC0402JRNPO9BN161 (C576706, 8 347). The
footprints are 0402 as before, so the board does not change.

### 19.11 Design review round 1: what changed before the order (2026-12-16, Prompts 104 and 105)

Four outside reviewers and the author's own review read commit f66d640 (`design-reviews/`; the grading and every
finding's verdict in `design-reviews/EVALUATION.md`). Jason's word (Prompt 105): fix what should be fixed before the
order and note the rest. Changed:

- **The PA's paddle** (Kimi K3.1 Pro G3-1 and G3-2, GPT-6.3 Astra T1, the author's own review): seven ground vias,
  the 8V0_PA trunk on In4 moved east of it (`tools/hand_repair.py` 9); `sim/thermal.py` on the board's own outline,
  with parts off it and NaN as errors, and a release gate at 2 m/s and more. S1 above, "S1, again at 168 mm".
- **The DC jack's diode** (found while checking Kimi's G1-1): D350 (SS34, B.Cu) sat on bare pads with 0.2 mm tracks,
  though `gen/copper.py` HEAVY asks 1.2 and 1.0 mm for 12V_JACK and JACK_IN. The jack carries the card when it runs
  from the jack (about 1 A) and both mast feeds (0.5 A each): 2.5 A is about 1.25 W in the diode. Its 70 C/W is
  for 5 x 5 mm pads (ss34.txt L79) and its junction is rated to 125 C (L80). Now each pad has a pour of its own
  net on B.Cu, 19 and 20 mm2 besides the pad (`tools/hand_repair.py` 10; six stitching vias moved out of the way).
  By the sheet's figure that is about 30 C over the board at 1 A and 90 C at 2.5 A. **Measured at bring-up** with
  both feeds loaded (BRINGUP.md); if its case passes 100 C, keep the feeds under 0.25 A each. No gate saw it:
  the model feeds 12V_BUS from U200 alone and gives the jack's path no current (left for the next revision).
- **Power-good at 87 %** (Astra P2, Kimi P6): 2.3 above.
- **The fan's eFuse at 0.5 A** (Grok 4.7 F4, Astra P6): 6.65 k, inside the sheet's 549 to 6650 ohm (19.5).
- **No paste on the seven parts not fitted** (Kimi): `tools/post_fixups.py` 6f; the release fails on a DNP
  part's pad in a paste layer, and on a fitted part without an LCSC code.
- **`tools/final_checks.py` exits 1** when a gate is not met (C5 still is).
- **Documents:** the arms' gain (1.81), the VCO gain's source with 100 and 130 MHz/V swept (19.10), the cooling
  figures, the start-up wait for the DACs (2.3), the inputs' threshold range and pull (8), the inputs' limit while
  the module is off, the outputs' short, the back fiducial's place and the end launches' remark (ORDER_NOTES).

Left for the next revision, with what the bench does meanwhile (`design-reviews/EVALUATION.md` "Left for the next
revision" has every item):

- **The self-test path caps the isolation from TX OUT to RX IN** (Astra R1, Kimi B3-1). Through R775, the switch
  U780 off (18 to 24 dB, sky13370.txt L121), ST_LINE and R801 into the LNA's input: about 71 to 86 dB with ideal
  1 k resistors, 62 to 71 dB with an 0402's 0.06 pF across each, against 19.3's 100 dB. It enters behind the external
  channel filter. At +20 dBm out that is -51 to -66 dBm at RX IN against 19.3's -78 dBm. The path stays fitted: it is
  how a module measures its own delays and its cables (EXPERIMENT_SETUP 2, SYNCHRONIZATION row 7), and no part
  value lowers the leak without lowering the self-test by as much. The bench measures it (19.3's procedure, the switch
  in its detector state, then again with R801 lifted). If the beat nears the decision margin, R801 comes off for link
  runs and goes back for calibration. Software sets the switch's state whenever the transmitter is on: "00" is
  undefined (sky13370.txt L262). Next revision: a switched, terminated injection at the receive end.
  **Rev C has it, and it must be used** (2026-12-29). U1680 stands before R801 for the calibration tone. At rest it leads R801 to the self-test line, so U780 alone kept the transmitter out: 66 to 81 dB on the copper as laid,
  where a 3 x 3 link of 1 km with its carriers 500 MHz apart asks for 74 (`sim/concept/NOTES.md`, section 7). Turned to the tone's line, with the tone's supply off, U1680 adds 22 to 25 dB: 89 to 106. No part changes, it is a
  setting: CAL_RX_ARM on the expander, CAL_ON high from the FPGA, TONE_EN low (`apart()` in `gateware/bringup/sw/clfmc.py`). R801 need not come off. The bring-up program had also left both of U780's controls low while
  it sent, twice, which the sheet leaves undefined: `transmit()` now sees to it, and the simulated board complains.
- **The bias tees and the mast feeds' copper** (Kimi RF-04; Prompt 106, `sim/bias_tee_leak.py`). Round 1 noted
  that the 1 uH chokes' cold ends (L1301.2, L1351.2) have no RF bypass, and this section first proposed a 10 pF
  there. That would not help. The 1 uH is a molded power inductor: in the band, far above its self-resonance, it
  is a lossy capacitor of about 0.3 to 1.5 pF and isolates almost nothing. A capacitor at its cold end, with the
  0.6 to 1.4 nH its pads and via add, resonates with it: the model puts the change at 0.5 dB better in the median
  and worse in about a third of the cases, by up to 16 dB. The tee's isolation is the 6.8 nH against the 100 pF
  at node A (C1301, C1351). That capacitor hangs on the node by 1.2 mm of 0.10 to 0.15 mm track, about 1.0 to
  1.3 nH with its own ESL: about j40 ohm in the band. As routed, the line's carrier reaches the feed's copper at
  -15 to -48 dB (median -31) across the parts' unknowns. The feeds join through the two eFuses and JACK_IN, which
  are only partly opaque at 5.8 GHz, so this is a second path from TX OUT to RX IN: about -85 dB at the median,
  and -55 with both tees at their worst, the same order as the self-test path's. Halving node A's inductance (wide,
  short copper and a second capacitor with its own via) gains 7 dB in the median; there is no room for that
  second capacitor without moving the 6.8 nH. What removes the path is not fitting the 1 uH (L1301, L1351). The
  feeds then put no DC on the cables until a 1008 inductor is soldered on. The model and its rules accept it
  (checked 2026-12-16). **Decided (Jason, Prompt 108): L1301, the transmit side's, not fitted.** That takes the
  transmitter's +20 dBm off the feeds' copper, the strong source, and keeps the receive feed for a masthead LNA.
  The receive feed's copper can still bring other RF on the board into the receive input at the same -31 dB,
  nothing as strong, not modelled. To use the transmit feed, fit a 1 uH 1008 at L1301 and measure the leak again
  (BRINGUP.md). Next revision: node A's capacitor at the 6.8 nH's pad on wide copper, two in parallel, checked
  in EM.

### 19.12 What the later boards taught, applied here (2026-12-24)

Between 2026-12-22 and 24 Jason's other boards added some four hundred rules to ai-pcb-design. `docs/RULES_2026-12-24.md` holds
each against this board. What it changed, each with a check that failed first. Everything here is computed; no board exists.

- **The antenna jacks' launch: 29 dB, not 23.1, and it was 17.** The old solve (`sim/launch/endlaunch.py`) took the line's
  impedance from a two-dimensional figure, and its mesh drew the line higher than that, which hid part of the launch's own
  reflection. `sim/field/launch.py` solves the jack, the pad, the taper, the vias, all eight layers and the bends of the ground
  beside them, reads the line's impedance off the model (51.3 ohm on both meshes, 50.6 by `sim/xsec.py`) and states S11 in 50 ohm.
  Worst return loss, dB:

  | In1's ground at the edge | 0.3 to 6 GHz | 5 to 6 GHz | 10 GHz | 11 | 12 | S21 at 10 / 12 GHz |
  |---|---|---|---|---|---|---|
  | none (as routed) | 17.2 (fine mesh 17.3) | 17.2 | 12.9 | 13.2 | 14.4 | -0.48 / -0.59 dB |
  | 0.30 to 0.45 mm | 30.3 | 32.2 | 16.9 | 11.8 | 7.6 | -0.29 / -1.15 |
  | 0.30 to 0.50 mm | 30.2 (29.8) | 32.3 (31.6) | 14.0 | 9.3 | 5.6 | -0.38 / -1.93 |
  | **0.30 to 0.55 mm** | **30.2 (29.0)** | **30.9 (29.0)** | 13.2 | 8.7 | 5.1 | -0.41 / -2.05 |
  | 0.30 to 0.65 mm | 26.0 | 26.0 | 10.5 | 6.6 | 3.6 | -0.59 / -3.04 |

  0.55 mm is the middle of what works: a strip 0.1 mm wider or narrower, by the layers' registration, still gives 26 dB. With
  the dielectric constants at JLCPCB's 4.4 (prepreg) and 4.6 (cores) it is 28.3 dB. The strip resonates above the band. At the
  transmitter's second harmonic, 10 to 12 GHz, it reflects more than the bare void did and passes 0.1 dB more at 10 GHz and 1.5 dB less at 12. What is
  reflected goes back into the power amplifier's output and not to the antenna, so this costs nothing that matters here.
  The strip lies in the filled planes of the board at both jacks (`tools/ground_check.py`) and in the plotted Gerbers
  (`tools/launch_check.py`). No track or via moved.
- **The analog fallback loop could not lock.** Its integrator had lost rev A's zero: two integrators in a row, the VCXO and
  U635, and a phase margin of -14 to -30 degrees. R632 and R633, 1.2 kohm in series with C636 and C637, put it back, and R635 and R636 are 49.9 kohm
  (they were 10): 48 to 55 degrees for an idle of 0.15 to 0.9 V between the arm's outputs (`sim/lock/analog_loop.py`). The normal
  path, the FPGA's loop through the DAC, was not affected. LOOP_HOLD resets this integrator (the VCXO goes to the middle of its
  range); it never held it, as `docs/INTERFACES.md` used to say.
- **A 15 V supply in the DC jack could stay locked out.** The overvoltage lockout let go below 13.3 to 14.3 V at the eFuse, a supply
  rings past the trip as it is plugged in, and the label says 11 to 15 V. R357 is 30.1 kohm (34.8 before): out above 16.7 to 17.9 V,
  back below 15.2 to 16.3 V (`tools/jack_range.py`). The mast feeds' switches have no lockout: section 19.15.
- **The FMC's eFuse (U200) had no capacitor at its IN or OUT pin**; the bus's two 22 uF stand 130 mm away beside the other eFuse. C208 (100 nF)
  and C207 (1 uF) are at its pins, as its data sheet asks.
- **The synthesizers' lock pins drove their LEDs through 1 kohm**, 1.4 mA from a logic output whose data sheet gives no drive at all, on the same wire the expander
  reads. R1212 and R1213 are 3.3 kohm.
- **Three regulators' input vias met their capacitor's pad by 0.075 mm of copper** (`tools/etch_check.py`: 3V8_IN_A, 3V8_IN_D, 3V8_IN_PLL_RX). A
  track lies across each now.
- **Paste on the antenna jacks' ten lands.** They are soldered by hand; paste reflowed without the part leaves domes that keep its legs
  off the pads. None is printed now.
- **The Gerber job file described another board:** seven equal dielectrics, no finish, revision "rev?". `tools/board_facts.py` writes the
  ordered stack-up, the finish, the revision and the date into the board file, and the release stops when the plotted files say anything else.
- **The order.** `mfg/release/FABRICATION_NOTES.txt` follows JLCPCB's form line by line, both remarks are under 200 characters, the
  impedance table is in the Gerber zip, and the release fails when a part is short for two boards, asked within the hour, or when the notes do not
  follow the form. Two parts that ran out have a stand-in on the same pads (`mfg/stand_ins.json`).
- **The six new parts and their copper** were put onto the routed board by `tools/add_parts.py`; a new route takes them from the model.

- **The two converters' coils saturated at 2.5 A**, under the chip's own limit of 4.2 to 5.8 A: in an overload nothing would have slowed the current. L320 and
  L330 are SLO0420T4R7MTT now, the same size and land, 6.3 A (`tools/coil_limit.py`).
- **The serial clock could be counted twice.** SCLK runs some 280 mm in a tree to nine chips from an SN74AXC8T245 whose edge takes under a nanosecond, with no resistor: solved
  as laid, its edge steps back up to 1.2 V between a DAC60508's thresholds (0.3 V with a typical driver at another), so a chip could see a clock twice and take
  a wrong word. R405 and R406, 330 ohm, stand in the clock and the data at the translator now: 0.12 V at the worst (`sim/slow_lines.py`, a gate; 33 ohm would leave 0.9 V). The price is an edge of
  40 ns: the bus runs at 5 MHz at most, and the carrier loop writes its DAC every 6 us (section 16 has what that costs: 11° of phase margin). The FPGA's side of it leaves with DRIVE 4 and SLEW SLOW. The select and latch lines still overshoot for a nanosecond
  or two; nothing counts their edges. The next route: 100 ohm at each output of U402 and U403.
- **Tracks ran under the grounded metal bodies of the vertical jacks** with solder mask alone between: 54 tracks and vias of 13 nets, PA_EN,
  SPI_SCLK and MOSI among them. A square of silkscreen ink lies under each body now, a second coat (`tools/shell_ink.py`), which nobody rates as an insulator: the mask is the insulator (19.15). The next route is to keep these squares
  free of other nets on the jack's face.

What was looked at and left as it is:

- **The receive attenuator guards the demodulator.** The ADL5380 takes +15 dBm; the PMA3-83LN+ before it (U830) gives about +18 dBm in saturation, about +17 after the
  balun. With U820 at 0 dB a jack level over about -20 dBm gets there. After power-up U820 stands at 31.75 dB (its data sheet), and from 20 dB up no
  level the first amplifier survives can do it. The program that sets U820 has to keep to this: never under 20 dB while the detector (RXDET_V) reads over +10 dBm
  at the demodulator. Next revision: a 3 dB pad between C833 and T850. (The pad is on the board since the 24th; the rule stays: 19.19.)
  **Corrected 2026-12-28:** at +16 dBm in the jack 20 dB leave no margin at the worst corner (+15.1 dBm at the demodulator, computed; 23 dB would leave 2 to 3 dB), and the comparators' inputs
  reach their rating before the demodulator does. The rule to use is the end of 19.19.
- **A 15 V supply plugged in live rings.** Into C350 with D351 across it the eFuse's input reaches 20 to 24 V over an ordinary cable (0.5 to 1 uH, 0.15 ohm)
  and 27 to 31 V over a stiff one (0.05 ohm), against 28 V absolute (a sum in Python, not SPICE). Plug the supply in first, then switch
  it on; or use 12 V, which stays under 26 V in every case tried. Next revision: 47 uF of electrolytic beside C350.
- **The outputs' inhibit was pulled up to 5V0_TX, not to the drivers' own 5V0_OUT.** Left at first; put right on 2026-12-29 (19.28), since rev C has an inhibit line for the outputs alone.
- **IN0 to IN6 with the termination off and 5 V held on them** put the comparator's input a diode's drop above its supply, over its
  rating. The README's limit for the jacks, about 2.5 V held, covers it.
- **Two nets of the transmitter have no path to ground at DC:** TX_OUT with TX_TAP, between C773, C776 and C1300; and TX_ANT with
  MTX_RF, since L1301 is not fitted. The first can creep to the amplifier's 8 V at most, 0.8 nC in C1300, on 50 V parts. The second is
  the antenna's own centre: on the roof use an antenna whose feed is a short at DC, or fit L1301 (R1300, 10 kohm, is behind it).
  Next revision: 100 kohm from MTX_RF to ground.

### 19.13 The board simulated from its own netlist, with a bring-up program (2026-12-24)

`gateware/bringup/` holds gateware for a first evening on a ZedBoard, a program for the PC, and a simulated board that is wired from KiCad's netlist
([README](../gateware/bringup/README.md)). The program and the gateware of the bitstream run against that board from power-up to a closed carrier loop and
through every connector. **It found no fault in the board's wiring.** All of this is simulation, and the chips' models have the program's author.

What it settled or corrected:

- **The modulator's bias with the trims in** (6.2): their converters wake at 0 V and take 0.04 V off it. The program sets them to 0.5 V.
- **An input's threshold is at the tap** between the two 24.9 ohm resistors: with the 50 ohm on, half of the jack's voltage.
- **Signs, from the netlist:** the converter's channel A is +Q and its channel B is -I; IW1, IW2, QW1 and QW2 watch the arms' negative legs; a higher DAC code raises the
  VCXO and lowers the beat. The analog loop closes with the sign it has (U635, the arms, the VCXO) and holds Q at zero.
- **The expanders wake with every output high**, PA_EN among them, while their pins are still inputs. The program writes the values first and the directions after.
- **Eight of the converter's fourteen bits reach the connector.** A beat that stands still sits on one code and its size reads in coarse steps, so the program
  measures levels with a moving beat.
- **What the first runs caught in the program and not in the board:** the pair links' bits taken from the wrong port pins; the analog loop let go by the command
  that switches the transmitter; the comparators' lines expected as if all of them watched positive legs. And from the first build: constraints that Vivado dropped with
  no more than a warning.

**The sweep of planted faults** (`tb/test_faults.py`: each pin the models use open, neighbours exchanged, connector lines held, resistors doubled and missing): of 1565 faults the
acceptance run stops on 1134 and names the place; 20 more break a rule that only the simulated board sees; **411 pass unnoticed**. The first run, with the self-test alone,
had stopped on 732 of 1449. The trims' test came after this count. What passes unnoticed is mostly:

- one of several supply pins of a chip, and pull-ups or pull-downs of twice the value: the board works;
- the "good" output of a supply, which shows only when that supply fails;
- a regulator's own dividers: the simulated supplies have fixed voltages, so telemetry would see on the real board what the model does not;
- the radio's matching coils and one leg of a synthesizer's output: a few dB that the wide limits of a first test let through;
- LEDs, which an eye has to see.

**The same evening, a second round.** The simulated supplies now follow their dividers, the loops their own resistors, the self-test's path R801 and the power amplifier's bias its two resistors; the acceptance
run got tests for the trims, the lamps and the thermistors, and nineteen more kinds of miss have a written reason, each true for that fault. **Of 1596 faults the run stops on 1223; 278 have a reason; 20 only the simulated board
sees; 75 pass unnoticed without one.** The count joins runs: a fault that an earlier program had caught was not tried again on the last one. The simulated board's own 29 tests and 24 starting phases pass on the last one.

What the round changed for the bench: a missing R323 or R333 puts 12 V on an enable pin that bears 6 V, and no program notices; BRINGUP now has both among the parts to look at before power. The 75:

- 16 resistors of 68.1 ohm at the transmit modulator, of twice the value: the limits of 0.12 let them through (0.08 might not; not tried);
- 21 neighbours exchanged in the wiring, most at a regulator's enable, "good" and output-setting pins: mistakes of a schematic, which a reader checked there, and not of an assembly;
- the 50 ohm termination of REF IN (Q650, R651, P03 of U1202), which no run tries; the seven trigger inputs' are tried on and off, and one 24.9 ohm of twice the value passes;
- the coils to ground on three radio lines; the direction pins of U405 and U407 open, which may work or not from day to day.

Read, not run: none of the 75 looks able to destroy a part.

### 19.14 Five doubts of the netlist's reader, settled (2026-12-24)

| doubt | read | verdict |
|---|---|---|
| **T850's pin order** (HHM1907B1) | TDK's sheet of 2015-04-21, page 2, top view: 1 lower left (unbalanced), 2 lower right, 3 upper right (balanced), 4 upper left (ground), land 0.30 x 0.35 mm, 0.80 x 0.90 mm over all. The footprint and the board file have the same four places and nets RX_DEM, BAL_1, BAL_2, GND | **right.** JLCPCB's rotation 0 is the one rev A was built with, and JLCPCB asked about it before that production |
| **J350's pin order** (DC-005-5A-2.0) | XKB's drawing: 1 the centre pin at the back, 2 the spring that takes the sleeve, 3 its break contact; the table of materials gives phosphor bronze, a spring's metal, to 2 alone. Holes 7.7, 10.6 and 13.6 mm from the face, rows 4.7 mm apart: the footprint within 0.05 mm, so is JLCPCB's drawing by its pin numbers | **right:** 1 = 12 V, 2 = ground, 3 open. A supply with its centre negative meets D350 |
| **The AD9251 with CSB high** | "When CSB is tied high ... this mode turns on any SPI pin secondary functions": SCLK is then the data format and SDIO the duty-cycle stabilizer, and both lines carry other chips' words here | **no harm to the board; a rule for the program:** write registers 0x14 (offset binary) and 0x09 over the serial port before believing a sample. `clfmc.py` does so first. The sheet does not say whether the pins stay out of it once CSB has been low; at the bench a format that flips while the loop writes would show as a jump of half the scale |
| **FB1160's current** | MPZ1608S601A: 1 A, 0.15 ohm. Its load is the six trigger drivers alone: six outputs held high into 50 ohm take 0.58 A, pulses far less. The others carry 0.26 A at most | **enough.** At 0.58 A it drops 0.09 V, and U1160 keeps 0.24 V of headroom |
| **C4309448's power** | RCS0805, 24.9 ohm, 0.4 W to 70 C, falling to nothing at 155 C. 5 V held on a terminated input puts 0.25 W into each of the two | **enough** up to a board of 100 C there. 6.3 V held is its limit at 70 C |

**The 12 V budget** (rev B's; rev C's is in 10.2). 974 mA is the typical sum with the PA (144 mA) and an 80 mA fan running all the time. By source: the 5.5 V converter 379, the 3.8 V converter 369, the PA 144,
the fan 80. Nothing of it is a duty cycle but the PA and the fan; the outputs' load comes on top, 0.3 A x duty. With every part at its maximum it is 1172 mA (`sim/budget_max.py`), which can meet
U200's lowest limit of 1.1 A: the bus would sag, not break. So **the carrier's 12 V is for the bring-up, the DC jack for full use.** Start-up asks for no more than running (estimated by hand): U200
raises the 66 uF of the bus at 0.2 V/ms, 13 mA; the converters start at 9.4 V and charge about 120 uF each in 1.5 ms, 0.3 and 0.13 A at the bus, while the 5 V loads come 10 ms later.

### 19.15 A review by eye, and why no gate had seen the thin switch nodes (2026-12-24)

A reviewer that had only the files looked at the board, the schematic and both assembly sides: nothing that stops the board, six findings worse than they should be.

- **The switch nodes were 0.10 mm wide where `gen/copper.py` (HEAVY) plans 0.8.** U320.5 and U330.5 reach their coils over the bootstrap capacitor's pad in two pieces of track, 0.6 mm
  of each free of the pads, with 0.75 and 1.05 A. They are 0.35 mm at the chip and 0.5 mm at the coil now, as wide as the copper round them allows (the pin itself is 0.30 mm).
  - *How it came about:* the stage that joins near pads laid them first, at its own width, before the stage that knows HEAVY; that stage then found the net joined.
  - *Why nothing said so:* `tools/rail_drop.py` judges the nets that the model calls supplies, and a switch node is none. It also leaves out tracks under 0.5 mm. The model gave the jack's path no
    current. So the rule had a table and no check of the finished board against the table.
  - **`tools/neck_check.py`** is that check: for each net in HEAVY, from its source to each load, the widest strip of copper that gets through (all layers, zones and vias), against the
    planned width and the load's largest current. On the board as reviewed it found these two and the jack's eFuse. It is a gate of `final_checks.py` with a planted fault in `gate_selftest.py`.
- **The DC jack's eFuse U350** had one 0.25 mm via and 0.45 mm of 0.15 mm track at its input (1.4 A at most for the module). A pour on the top and two more vias are there now. Its output still leaves by
  one via: 3V3_A and 5V5_GB_TX leave no place for a second (13 K at 1.4 A by IPC-2221).
- **The mast feeds are 0.20 mm wide over 28 and 33 mm, where HEAVY plans 0.5.** The eFuses let 0.575 A through at the most: 17 K by IPC-2221's outer curve on 17.5 um of copper, and
  about 2 K by a hand sum with the ground planes 0.2 mm away. 85 mV of the 12 V is lost. They stay.
- **A 20 V supply in the DC jack reaches the mast switches.** From the netlist: U1301 and U1351 take JACK_IN, and their OVLO pins are on ground. The module itself locks out and the carrier feeds
  it, so software could put 19.6 V on RX IN's cable (TX OUT's L1301 is not fitted). Nothing on the board is hurt (28 V parts, 50 V capacitors). An amplifier at the mast would be.
  `clfmc.py` now refuses a feed unless the module runs from the jack, which is so only from 10 to 17.9 V; simulated both ways (`test_board.py`, feeds_refused). Another program must do the same. Next
  revision: a divider at each OVLO pin.
- **Ink is not an insulator anybody rates.** Neither JLCPCB nor the maker of the jacks says anything about it. The solder mask insulates the tracks under the jacks, and BRINGUP
  section 0 has an ohmmeter check of the thirteen nets.
- **For the next revision:** three vias under C745 cut a 2.45 mm slot into the ground below the transmit line (at (152.1, 31.8), (152.2, 30.2) and (152.8, 30.0) on the page; about -18 dB, the reviewer's
  estimate): move each 0.5 mm outward. REF IN's LVDS pair (U650 to U651, 103 and 95 mm) is not laid as a pair: put U651 beside U650.
- **Notes on the schematic that were wrong** and are mended: the converters' 2.1 MHz, how the TPS7A94's output is set, what FLT_N gathers, the length of the demodulator's pairs.

### 19.16 The amplifier in the package that is in stock: a copy of the board, routed (2026-12-24)

*Since 22:12 of the same day this is the board in `hardware/` and the one to order: Jason chose it (19.19). The text below was written before; "`hardware/`" in it is the first version, now the branch `amplifier-irun`.*

The THS4541IRUNR (2 x 2 mm) is out of stock and four are needed; of the same chip as THS4541QRGTRQ1 (3 x 3 mm, C2868716, $5.54 where the other is $11.68) JLCPCB lists 3216. **A copy of the board carries that
part and passes the release's own stock check.** It is the branch `amplifier-3x3` of this repository, and nothing of it is in `hardware/` here: a new package and a pad in the receive chain are
Jason's to accept. `tools/variant_3x3.py` and `tools/variant_more.py` on that branch are the steps, with the finishing router between them.

What differs from the board in `hardware/`:

| | what | why |
|---|---|---|
| U860, U870 | the 3 x 3 mm package, turned so that the outputs look at the comparators; the twelve parts round each laid again by hand | the stock. The inputs' copper is now 4.0 mm without a via on all four legs (before: 4.5 mm, and 5.6 mm with two vias); amplifier to comparator as before |
| R836, R837, R838 | 18, 300 and 300 ohm between C833 and T850: a 3 dB pad | the demodulator takes +15 dBm at the most, the amplifier before it gives up to +18 (19.12). It takes 3 dB off that. The rule "never under 20 dB of attenuation with a strong signal" stays (19.19) |
| R1306 | 100 kohm from MTX_RF to ground | the transmit antenna's centre had no way to lose a charge |
| the jacks | 47 tracks and vias of eleven nets taken out from under thirteen jacks' metal bodies and routed again; ST_LINE and REFIN_TAP stay, being 50 ohm lines | ink and mask are no rated insulator (19.15) |

What the pad costs: 3.0 dB of the receive gain, computed on the copper (`sim/aslaid/chains.py`). By hand: 0.02 dB of noise figure with U820 at 0 dB, about 0.8 dB with it at 20 dB. The bring-up program's limits
for the receive levels were not moved, and need not be: **the simulated board built from the branch's netlist passes the whole acceptance run** and the carrier's short one, with the pad's loss counted from its
three resistors. (The first try stopped at the comparators. That was the model: this package brings each output out twice, joined inside the chip, and the simulator did not know it.)

Two things of the list for the next route are not on the copy. **47 uF beside C350:** no can fits there without moving other parts, and "plug in first, switch on second" costs nothing. **100 ohm at U402 and
U403:** no room without a wide re-route. Nor are the three vias under C745 (19.15) moved.

**The gates side by side** (`tools/final_checks.py`, both runs on 2026-12-24, 45 steps each):

| gate | `hardware/` | the branch |
|---|---|---|
| KiCad's rule check | 0 errors, 0 open links | 0 errors, 0 open links |
| the release | **refused: THS4541IRUNR, 0 free, 4 needed** | passes: 0 codes short for two boards, 126 parts land on JLCPCB's drawings |
| the chains whole (C5) | receive 1.9 dB short of the maker's circuits at 5.25 GHz, transmit 3.2 dB at 5.1 GHz: accepted long ago | receive 4.9 dB, of which 3.0 dB are the pad; transmit the same |
| every net of power (`neck_check`, 19.18) | 48 ways of the 13 heavy nets and 184 of 58 others, 0 too narrow | 48 and 190, 0 too narrow |
| supplies (`rail_drop`) | 166 chips, 0 over 250 mOhm or 40 mV | the same |
| antenna and other launches | 17 launches, 96 windows in the ground as designed | 17 and 100 |
| the turnaround's copper | 1.83 ns | 1.82 ns |
| etching 0.04 mm off every edge | 631 nets, 0 faults | 632 nets, 0 faults |
| temperatures at 2 m/s | within limits | within limits |
| every other gate | met | met |

**The amplifier's stability, for both boards** (402 ohm of feedback, 247 ohm of source with the demodulator's 25), from the data sheet's curves of open-loop gain and phase and not from TI's SPICE model,
which leaves out a plateau of 7 dB near 700 MHz (found on another board the same day): 46 to 49 degrees of margin at about 300 MHz with 0.5 to 0.9 pF of board on each input, and
5 to 7 dB below oscillation where the phase turns over. Computed; the curves are read by eye to about 1 dB. The 0.5 pF across the feedback, fitted since 2026-12-29 (19.20), makes it 63 degrees.

*What the work on it found:*

- JLCPCB draws the two packages a quarter turn apart. The rotation written down by analogy was wrong, and the release's check, their drawing laid on our pads, refused it.
- The chain's model left out both of the pad's resistors to ground and said nothing: each stands in the middle of a track, and the model joins copper only at a track's ends. The pad looked like 1.4 dB. The
  line ends at each pad now, and the model gives 3.0 dB. On the board in `hardware/` every part of the chains was then taken out of the model in turn: each one changes the result.
- A router's loose ends are to be cut back to the last joint, not deleted: other tracks join in their middle.

### 19.17 The module's lines in Vivado, on all five carrier slots (2026-12-24)

Until now only the ZedBoard's pins had been through the FPGA maker's program. With a licence for the ZC706's and the ZCU102's parts, `tools/pins_vivado.py` tries them all: from each file in
`gateware/constraints/` it writes a small design that uses every line as the module does (pairs through differential buffers, the converter's lines through double-rate registers on the converter's own clock,
both clocks through global buffers), places and routes it, and runs the bitstream's rule check. Then it holds Vivado's pin report against the constraint file.

| slot | FPGA | ports | banks | REF_CLK | the converter's clock | result |
|---|---|---|---|---|---|---|
| ZedBoard | xc7z020clg484-1 | 71 | 34, 35 | L18, clock-capable (MRCC) | D18, MRCC | passes |
| ZCU102 J5 (HPC0) | xczu9eg-ffvb1156-2 | 71 | 66, 67 | AA7, GC | T8, GC | passes |
| ZCU102 J4 (HPC1) | xczu9eg-ffvb1156-2 | 63 | 65, 66, 67 | AE7, GC | P10, GC | passes; the lines this slot does not have are missing, as known |
| ZC706 J37 (HPC) | xc7z045ffg900-2 | 71 | 11, 13 | AE22, MRCC | U26, MRCC | passes |
| ZC706 J5 (LPC) | xc7z045ffg900-2 | 71 | 10, 12 | AG17, MRCC | AC28, MRCC | passes |

Every pin, partner, bank and standard is the constraint file's; every standard asks for that carrier's VADJ (2.5 V; the ZCU102 1.8 V). The rule check has no errors. The one warning on the Zynq-7000s is that
the test design leaves out the processor. **Nothing asks for a change of the board.** What Vivado cannot say is whether the constraint file has the right ball for a connector pin: that rests on
`tools/fmc_carriers.py` and its two or three sources for each carrier.

**The bring-up gateware builds for the ZCU102 too** (`gateware/bringup/zcu102/`, J5, Vivado 2022.1): timing met with 0.50 ns, the converter's bus with 0.50 ns of setup and 2.5 ns of hold. (Its successor ran on a bare ZCU102 on 2026-12-29: `gateware/bringup/README.md`.) It has run on nothing, not
even on the simulated board, which is the ZedBoard's; the core is the same. One trap was found on the way: a ZCU102 has two I2C multiplexers at address 0x75, on two buses, and channel 0 of the other one leads to the
carrier's supply monitors. `clfmc_io` took the first that fits. It refuses now when two fit, and takes the bus's number.

### 19.18 Every net of power against its current, none left out (2026-12-24)

On another board a supply of 3 A stood at 0.13 mm, and no check held it: its list of rails was kept by hand. `tools/neck_check.py` here had such a list too, the thirteen nets of `gen/copper.py`'s HEAVY.
Now every net that touches a coil, a ferrite, a power switch, a regulator, an eFuse, a supply jack, or that the circuit model calls a supply has a current and passes, or a written reason, or the gate
fails and names it. The currents are the circuit model's typical ones times 1.75 (`sim/budget_max.py` has 1.1 to 1.7 between typical and largest), and for what the model does not know a table with its grounds. The nets
that HEAVY does not plan may warm by 10 K.

71 nets with 232 ways are judged, 70 nets of control pins are excused by their kind. **The regulators' inputs behind the ferrites are 0.15 mm wide and carry little:** at 1.75 times the typical current
5V5_IN_RX 0.46 A (5 K), 3V8_IN_2V5 0.43 (5 K), 5V5_IN_TX 0.37 (3 K), 3V8_IN_CMP 0.32, the two synthesizers' 0.30, 3V8_IN_ADC 0.18, 3V8_IN_NEG 0.16, 5V5_IN_A 0.11, 3V8_IN_A 0.09, 3V8_IN_D 0.02 (2 K and
less); 12V_PA 0.20 A. They stay. Three were too thin and are wider now, copper only, no net moved:

- **5V5_IN_OUT**, the six trigger drivers' supply: 0.66 A if all six hold 5 V on 50 ohm loads, 12 K on 0.15 mm. 0.3 to 0.5 mm, but for less than 1 mm at the chip's pins.
- **MTX_RF and MRX_RF**, the mast feeds between their two coils: 0.10 mm for the eFuses' 0.575 A, 17 K. The feeds were in the old list under their first name only. 0.3 to 0.5 mm; one piece of 2 mm on MRX_RF is
  0.15 mm beside wider copper.
- **CP_C1P and CP_C1N**, the charge pump's flying capacitor, 0.17 A in the mean: 0.10 mm. 0.20 and 0.25 mm.

Every gate ran again on a copy (`tools/trial_checks.py`) and only the two known ones are unmet: the THS4541IRUNR's stock and C5. The self-test plants two faults for this gate, a switch node back at 0.10 mm and a
ferrite on a net that nobody knows; both are caught.

### 19.19 The board to order carries the 3 x 3 mm amplifier (2026-12-24, 22:12)

Jason's decision: "Switch the CostasLink-FMC to the alternate." The branch `amplifier-3x3` is merged. The board before it, with the THS4541IRUNR, stays as the branch `amplifier-irun` (288d253); its order files are not
in `mfg/release/` any more.

**What the 3 dB pad does not do.** The first notes took the last receive amplifier (U830, PMA3-83LN+) for +18 dBm in saturation, and with that the pad alone would have kept the demodulator under its +15 dBm. The maker's
table says more: +19.7 dBm at 1 dB of compression at 5.8 GHz and 5.0 V, +20.8 at 6.0 V, so about +20 at the 5.4 V it has here, and some more when driven harder. With 0.4 dB of line and about 0.8 dB of balun (est.), and for the first line the gain as laid at 5.8 GHz (32.0 dB with the pad):

| at the demodulator, U820 at 0 dB | without the pad | with it |
|---|---|---|
| -20 dBm at the jack | +15.6 dBm | **+12 dBm** |
| U830 at 1 dB of compression | +19 dBm | +16 dBm |
| its maximum (ADL5380) | +15 dBm | +15 dBm |

So the README's -20 dBm at 0 dB is right now, with 3 dB in hand; before, it was just over. **The rule of 19.12 stays: at least 20 dB of attenuation before anything over -20 dBm reaches the receive jack.** U820 wakes at
31.75 dB. The program counts the pad: it refuses to go under 20 dB when the demodulator would get more than +10 dBm (over about -23 dBm at the jack; the detector is good to 2 or 3 dB).

**That rule is not enough (2026-12-28).** It protects the demodulator, and the comparators give way first. The TLV3801 on 3V3_CMP takes 3.6 V at an input (supply + 0.3 V, its data sheet, 6.1). -20 dBm at the jack with 0 dB is +12 dBm at the demodulator, which gives
2.46 V of peak between its pins if it did not compress. The amplifier's 402/222 makes 4.45 V of that, 2.22 V on a leg, about a 2.40 V mid-point: 4.6 V. With the demodulator's compression (its 1 dB point is +8.3 dBm) it is 3.9 to 4.0 V (computed, `sim/circuit/rx_levels.py`, and again by hand).
The amplifier on 5.1 V can put that out, and only 22 ohm, shared by the two or three comparators on the leg, stand between. A leg passes 3.6 V at about -25 dBm with 0 dB and -5 dBm with 20 dB (a decibel lower since 19.23's match). **The rule now: 0 dB up to -30 dBm at the jack, 10 dB up to -20, 20 dB up to -10, 31.75 dB above that** (`docs/BRINGUP.md`
section 3). `clfmc.py` does not know it yet.

*If the rule is ever to go:* a pad of 6 dB, 36 ohm for R836 and 150 ohm for R837 and R838, on the same pads. It leaves +13 dBm with U830 at 1 dB of compression and +14 a decibel above that, for 3 dB more of the receive gain. Not taken: it is a
change of the parts list that nobody asked for.

**The bring-up on this board, simulated:** the board from the merged netlist passes its 29 tests and 24 starting phases. The sweep of 19.13 ran again for what is new here and for what had passed unnoticed: of 1598 faults the run
stops on 1218, 286 have a written reason, 20 only the simulated board sees, and 74 pass unnoticed without a reason. The other 1502 results are those of the first version, whose wiring there is the same.
The pad's three resistors are not among the planted faults.

### 19.20 The received edge: rev A's cause found, and 0.5 pF across the arms' feedback (2026-12-28 and 29)

**Rev A's edge.** 11.5 to 15.8 ns from 10 to 90 % were measured where its model had 6.6. The model had 3 pF at the 240 ohm node of the transmit ladder and 10 pF on each
header line; the board has 133 and 59 mm of track on the nodes and 37 to 151 mm on the lines. With that copper in it the same model gives 14.2 to 14.6 ns (`sim/concept/edge.py`,
computed). Its RF chains as laid change the edge by 0.2 ns, so the resonance at its LNA's input is not the cause. On this board the same nodes are 12 to 13 mm long and driven
from 22 to 153 ohm.

**What the same look found here.** Every simulation had taken the arm's amplifier for a 320 MHz pole, 850 MHz over its noise gain. A pole cannot overshoot. The THS4541's sheet has
500 MHz and 10 % of overshoot at a gain of 2, and says why: the capacitance at its summing nodes. The transmit drive rings too, 12 % (its joined node is a 78 mm line,
where `sim/tx_line.py`'s table had stopped at the 30 mm of an earlier layout). So with the four places C860, C861, C870 and C871 empty a step at the comparators goes 19 to 29 % too far.
On the 5 x 5 grid a message two steps out then comes back 0.6 of a step past the idle, and the threshold there is at 0.5: 2804 of 4800 simulated messages showed another pattern on the
far side after their return.

**How big the capacitor may be is not the step's question alone.** This part's own gain levels off at 7 dB from 600 to 800 MHz, just where its phase passes -180 degrees (its figures
66 and 67; TI's SPICE model does not have it, 19.16). A capacitor across the feedback brings more of that back round the loop. For part of the evening this board had 1 pF
here, picked for the step; by the sheet's curves that leaves 2.6 dB before it oscillates.

| computed, `sim/baseband.py` | places empty | **0.5 pF, fitted now** | 1 pF | 1.5 pF |
|---|---|---|---|---|
| gain margin near 750 MHz (the maker's own gain-of-2 circuit: 5.3 dB) | 6.3 dB | **5.0 dB** | 2.6 dB | 0.8 dB |
| phase margin | 48 degrees | **63** | 71 | 73 |
| overshoot of a step at the comparators, amplifier fitted to the sheet's margins | 29 % | **17 %** | 9 % | 4 % |
| the same over 150 draws of the tolerances | 17 to 47 % | **11 to 28 %** | 5 to 16 % | 1 to 7 % |
| the same with the amplifier's gain curve as drawn | 19 % | **10 %** | 6 % | |
| noise, against what the documents count | +2.5 dB | **+0.9** | -0.3 | -1.2 |
| 10 to 90 % | 0.9 ns | **1.05** | 1.25 | 1.5 |
| 5 x 5 at an idle of 25 dB: returns that show the far side, plain table | 2804 of 4800 | **98** | 0 | |

What 0.5 pF leaves is the settling delay's (`gateware/fastpath/settle.v`), which the 5 x 5 grid needs anyway: with 0.9 ns of it none of 1440 messages was wrong, their returns included
(`gateware/fastpath/settle_check.py`). The part is Murata's GJM1555C1HR50WB01D, +-0.05 pF, because the two halves of each amplifier should match.

**How far this can be trusted.** Two models of one amplifier. One is an integrator with a delay, fitted to the crossover and phase margin its sheet tabulates for three gains; it then gives
the sheet's bandwidths within 16 %, its peaking within 0.3 dB and its overshoot within 1 % at the gains it was not fitted to, but it has no plateau. The other is the sheet's gain and phase curves, read by
eye to about 1 dB: right for the margins (its table 2 to 1 degree), too wide for the closed loop (778 MHz where the sheet measures 500). The simulations use the first; the choice of the capacitor uses the
second. Guessed: 2 pF in the modulator's pin, 0.1 pF across an 0402, the demodulator as one pole at 390 MHz.

**On the first board:** sweep a window's threshold over a repeated step (17.4) and read the overshoot, and look for a line at 600 to 900 MHz at the arms' outputs with a spectrum analyzer. More than
0.5 pF is not the cure for an overshoot; a longer settling delay is, or the 2.2 pF places C862 and C872 in front of the amplifier, which do not touch its loop.

**A trap on the way:** `tools/post_fixups.py` takes the solder paste off the pads of parts that are not fitted, and did not put it back when one became fitted. It does now, and stops on a fitted
chip part without paste.

**Rev B's frozen files** have the four places empty. If rev B is ever built, 0.5 pF goes on by hand (0402, beside U860 and U870).

### 19.21 The receiver's two amplifiers share a rail, and could have oscillated through it (2026-12-29)

**What was wrong.** Each PMA3-83LN+ is stable into any passive load, by its maker's own files (`sim/aslaid/stability.py`), and row 53 of `docs/REVA_ROWS.md` had concluded from
that that the pair is too. But the pair has one more path: U830's output, its choke, its bias strip, the 5.5 V rail, U810's bias strip and choke, and so U830's input again. On
the maker's test board the choke's cold end has 10 pF and 10 nF side by side. Here the 10 pF stands at the choke and the 10 nF 10 mm further on, on the back. The 10 pF
and that strip's inductance are a parallel resonance near 800 MHz. There the choke's cold end is not cold, and each amplifier still has 21 dB.

**What it would have done.** `sim/aslaid/rail_loop.py` meshes the two bias strips and the rail from the board's own copper on In4 and takes the pair as one two-port:

| computed, the maker's six files | least mu | where it is under 1 |
|---|---|---|
| two rails of no impedance | 1.035, at 100 MHz | nowhere |
| **10 pF at the chokes, as rev B and rev C were until now** | **-0.22 to 0.28** | **755 to 915 MHz** |
| 10 pF, and 4.7 ohm in R810 and R830 | 0.37 | 765 to 780 MHz |
| 100 pF | 0.25 (hot, 6 V: -0.38) | near 290 MHz |
| **1 nF, fitted now** | **1.037** (1.002 since 19.23, at 100 MHz, where the pair loses 12 dB or more) | **nowhere** |

Under 1 means that some passive antenna or load makes the pair oscillate; at zero and below, one near 50 ohm is enough. An antenna for 5 to 6 GHz, or a jack with nothing on it, can be anything at 800 MHz.
A second count (Nyquist's, of the loop through the rail) says when it really starts: with 50 ohm on the antenna's side and nominal parts it does not; with the maker's 85 C file and a capacitive antenna, or 0.8 nH more in each 10 nF, it does. So some boards would have worked on some days.

**What was done.** C810, C830 and, to have one value for one job, the transmitter's C760 are 1 nF (C1523, on the board already). At 5.8 GHz nothing changes: a 0402 is an inductor there whatever its value.
The check is a gate of `tools/final_checks.py`, and plants the 10 pF at each run to see that it would find it.

**How far this can be trusted.** The strips' inductance, the vias and the capacitors' 0.2 nH of ground are closed forms, good to perhaps 30 %. The fault survives planes at 0.10 and 0.25 mm in place of 0.16, and so does the cure. Not in it:
the coupling between strips that run side by side, and what goes through the air, which the missing shield cans would have stopped. **On the first board** the bring-up program asks the receive detector with nothing sent (`clfmc.py selftest`, "the receiver alone"): an oscillation puts +10 to +18 dBm on its line, a quiet receiver less than the
detector can see. It does so with whatever hangs on RX IN: do it with the jack open, shorted and on its antenna. A loop of wire over U830 and a spectrum analyzer from 100 MHz to 2 GHz see a weaker one.

**Rev B's frozen files** have the 10 pF. If rev B is ever built, 1 nF goes on by hand in place of C810 and C830.

### 19.22 Three taps on 50 ohm lines, and a guard that would not have guarded (2026-12-29)

The receive attenuator's guard (19.19's rule, in `clfmc.py`) reads the receive detector and refuses to open the attenuator when the comparators' inputs would pass their rating. It took the detector's reading for the
level of the line. The detector hangs on that line by 1 kohm into 51 ohm, so it reads far less, and **on a real board the guard would have let some 20 dB too much through.** Its test passed, because the simulated board had
the same mistake in it. The simulated board had two more, 10 dB in the self-test's way and 10 dB the other way in the demodulator, which hid each other at the converter.

`sim/aslaid/selftest_path.py` now computes the three taps on the copper as laid, at 5.0 to 6.0 GHz and with 0.02 to 0.05 pF across the 1 kohm resistors (what an 0402 has; at 5.3 GHz 0.03 pF passes as much as the 1 kohm):

| | dB |
|---|---|
| the receive detector, under the demodulator's own power | 18 to 22 |
| the transmit detector, under the TX jack | 23 to 33 (22 to 32 until the parts of 19.23) |
| the self-test's way, TX jack to RX jack | 44 to 58 (41 to 54 until the parts of 19.23) |

- The guard starts from 25 dB, on the safe side, and the self-test then **measures** the figure on the board at hand, from a beat that the converter and the detector both see. A tap outside 12 to 30 dB stops the program.
- With the levels right, the acceptance run's look for the calibration tone failed on a good board: -84 to -88 dBm at the receiver moves the converter by about a tenth of one of the eight-bit steps that reach the connector, and
  the limit stood above that. The program now takes the line's size from eight records, each with the converter's own offset register an eighth of a step further on. The mean is true to 0.2 % on the simulated board, with the
  tone at 60 dB and nothing at 100 dB under full scale. Both lines, 5.25 and 5.75 GHz, are measured: the check that `docs/BRINGUP.md` asks of every board.
- **The lesson:** a program and the model it is tested on must not take a number from the same head. Each level in the model now names the script that computed it.

Computed and simulated; no board exists.

### 19.23 The antenna jacks returned a tenth of the wave: 1.5 pF and 2.7 nH (2026-12-29)

**What was wrong.** The launch at each antenna jack is good: 29 dB of return loss by itself, solved in 3D. What stands behind it had been judged by the gain of the whole chain only. Taken by itself, the stretch from the RX jack
to the first amplifier (the bias tee's 6.8 nH, a block, the self-test's 1 kohm, the amplifier's shunt coil, 13 mm of line) returned 10 to 14 dB, and the one from the power amplifier to the TX jack 9 to 10 dB. Seen from the cable, with every device
in place, the card returned -10 dB at 5.25 GHz and -7 dB at 5.8 at RX, and -7 and -9 dB at TX. `sim/aslaid/chains.py` had computed each stretch since rev A's days and would have said so, but it was no gate, and a track's end 0.1 mm beside another
track's axis had since made it read an open line.

**Why it matters.** Gain is not the point: it cost 0.5 dB. A wave that comes down the antenna's cable goes back up it, meets the antenna, which returns some 14 dB by its sheet, and comes down again. That is a copy of every message, one round trip of the cable late,
and both ends of the link make one. The clockless decision had been checked against copies in the air, never against this one (`sim/concept/cable_echo.py`, computed):

| antenna 14 dB, 1 m of LMR-400 at each end, 5.8 GHz | the two copies | in step, at most | eats of the half step, 3 x 3 / 5 x 5 |
|---|---|---|---|
| 100 pF and 18 nH, until now | -21.5 and -23.8 dB | -16.5 dB | 0.41 / 0.72 |
| **1.5 pF and 2.7 nH** | -25.3 and -25.1 dB | **-19.2 dB** | **0.34 / 0.58** |
| the same, both jacks' stretches from the 3D solve | -28.6 and -21.4 dB | -18.3 dB (-17.8 at 5.25 GHz) | 0.36 / 0.62 |
| the same with 20 m of cable | -38.6 and -38.4 dB | -32.5 dB | 0.19 / 0.31 |

0.50 is the whole of the half step, and 0.15 / 0.24 of it go to the chain's own ringing (0.18 / 0.29 with the old parts, which rang a little more by themselves). So the 3 x 3 grid has room, and the 5 x 5 grid still wants one of: thresholds set on received messages with silence after an answer (both cures of
`sim/concept/NOTES.md` section 5, which leave this echo harmless), an antenna that returns 20 dB or better, the module at the dish with under 5 cm between them, or a long cable.

**What was done.** The first parts behind each jack are now the match of that stretch: **C1350 and C1300 are 1.5 pF (not 100), L811 is 2.7 nH (not 18)**. No copper moved, and one line was added to the bill (C412269; 1.5 pF was on it). Computed on the
routed board, in 50 ohm, over 4.9 to 6.0 GHz:

| | RX jack to the first amplifier | PA to the TX jack |
|---|---|---|
| return loss, before | 10.9 dB or better | 9.1 dB or better |
| return loss, now | 22 dB or better | 13.3 dB or better |
| loss at 5.8 GHz, before and now | 1.0, 0.5 dB | 1.4, 0.9 dB |

- The receive loss saved stands in front of the first amplifier, so it is noise saved: about 0.2 dB. The chain has 0.3 to 1.0 dB more gain.
- The amplifiers' stability is not touched where it counts: the receive pair's least mu is 1.002 or more from 0.1 to 8 GHz (`rail_loop.py`). At 100 MHz that is what 2.7 nH to ground leaves of any mu: the gain there is now -12 dB, not +4.
- Below 1 GHz the input is now a high-pass: 9 to 15 dB off the phones at 700 to 900 MHz, 65 dB off FM radio. At 1.8 to 2.6 GHz it takes nothing off.
- **What is left is not on this stretch.** The amplifiers themselves return 9 to 13 dB by their makers' files, so the card as seen from the cable is -16 dB (5.25 GHz) and -11 dB (5.8) at RX, -8 and -10 dB at TX. With the 3D solves of the two stretches in it: -12 and -14 at RX, -7 and -7 at TX. Read RX as 11 dB or better and TX as 6.7. 3 dB of pad at an antenna's foot takes 6 dB off its echo.
- The driver's stretch to the power amplifier returns 8 to 10 dB and stays so: the 0.3 pF its maker puts at the PA's input makes that, and without it the stretch returns 19 dB but the chain loses 1.1 dB at 5.8 GHz.

**3D field solves of both sides confirm it** (`sim/field/chain_check.py`, the board's own copper, both ends driven, 2026-12-29): the power returned at 5.8 GHz falls from 10 % to 2 %, and what goes through rises by 0.4 dB. It also corrects the
table above: the return loss of the new receive stretch is 16 dB or better over the band, not 22. The transmit stretch returns 14 dB or better (13.3 above) and loses 0.4 dB at 5.8 GHz. The circuit model is too hopeful about a good match by a wave of about 0.11 ([`sim/field/CHAIN_CHECK.md`](../sim/field/CHAIN_CHECK.md)).

**A gate asks it now**: `chains.py`, every stretch of both chains and the four LO legs against its maker's circuit, 18 dB at the RX jack's stretch and 12 dB at the TX jack's, with the old 100 pF planted at each run.

### 19.24 The schematic redrawn to be read (2026-12-29, Prompt 146)

Jason: "Make sure that the schematics are laid out nicely, and that they are annotated with helpful boxes about what each section does and why this is the correct way to do. They are laid out nicely in GPSDO-PYNQ-Z2 and ECP5-2ADC-2DAC, so
look there to see what I'm talking about." No part, value, net or pin changed: `gen/draw.py` reads the drawing back through KiCad and compares it with the model pin by pin.

- **Each sheet is a page of its own size**, as wide as its longest chain needs and no wider, so that it fills a screen. The title says in one line what the sheet does.
- **Dashed frames, one for each section**, with a name and the chain in it, in words: "GAIN: first amplifier -> attenuator -> second amplifier -> 3 dB pad". Inside a frame the signal runs from left to right on real wires.
- **Four colours of box, one meaning each**, with a key under every title: yellow says what a part is and what its pins are set to; blue says why it is done this way and not in the obvious other way; green gives the level or the voltage at one node, with
  a pointer to it; red is a limit that a person can break.
- **The first page is the card as a block diagram**: the receiver at the top left, the FPGA's side at the right, the transmitter at the bottom left, the fast path in one colour through all three. Signals are wires. The housekeeping nets (SPI, selects, status)
  end in flags that carry the name of the sheet they lead to: as wires they had been half of all lines on the page and told a reader nothing.
- **What is checked**: `gen/sch.py` refuses frames that overlap, a box over a part or a wire, a wire through a heading, a pointer that ends beside its node. `gen/draw.py --only NAME` draws one sheet in seconds, as a picture to look at.
- The README's PDF had still been rev B's. `docs/readme_figures.py` writes it and a picture of each page (`docs/images/schematic/`) from the drawn sheets.

### 19.25 A short plugged on to a live antenna feed would have hurt its switch: two diodes (2026-12-29)

Two rules had stood open since 2026-12-24 (SIM10, SIM11: what may a user hang on an outlet, and what does a short there do). `sim/circuit/mast_feed.py` works both out for the receive antenna's 12 V feed.

- **The fault.** Behind the switch U1351 stand 1 uF and then the bias tee's 1 uH (L1351). Many dish feeds are a short for DC. Plugged on to a live feed, a short lets the current in that coil rise for the 0.5 us that the switch needs to open, to
  10 A behind some metres of cable and 18 A at the jack. The coil goes on drawing it: first from the 1 uF, then from below ground, out of the switch's output pin, which may stand 0.3 V below ground at the most. **Computed: 10 to 18 A and 25 to 44 uC out of that pin.**
  TI's sheet asks for a Schottky diode from the output to ground wherever the output sees inductance (SLVSFC9C, 8.3.1). The fan's switch had one (D1400), the two antenna feeds did not.
- **The cure.** D1301 and D1351, SS34, the DC jack's own part. They stand on the back at the coil's foot and not at the chip: the feed's 0.2 mm track lies between, and its 0.1 ohm keeps the current out of the chip. **1 to 5 A and 1 to 3 uC are left for the pin**, at most
  a ninth of the charge. D1301 is fitted although L1301 is not, so that soldering the coil is all that the transmit feed needs.
- **The first amplifier is safe in every case**: a cable with nothing on it plugged on, a short, a cable pulled off that carries 1 A (the coil then throws 112 V on to the 100 pF behind it), a mast unit still charged. At most 3 nJ and 1 A for a nanosecond get through
  the 1.5 pF; its ESD class allows 104 nJ.
- **The radio goes on**: the switch takes 5 to 15 uC before it opens, and the 57 uF at the DC jack sag by 0.3 V (by hand).
- **How it got on to the board**: `tools/revc_feed_diodes.py`, after `revc_review.py`, with no new route. Nothing else moved. The model, both sheets and the order's files follow.
- **What would find a missing diode?** The assembler's own inspection. The bring-up program cannot: the diode does nothing until somebody plugs a short on.

### 19.26 Every chip against its sheet's own demands, once more (2026-12-29)

Three readers took the data sheets one by one (radio and analog, jacks, supplies and logic) and asked of each sentence with "must", "required", "do not" and "absolute maximum": does the board do it? What was right is not listed.

**Changed on the board** (`tools/revc_sheet_round.py`; two parts more, seven values, no new route):

| what | before | now | why |
|---|---|---|---|
| R324, R334, the converters' frequency | 9.09 k, 2.16 MHz | 12 k, 1.66 MHz | The converter steers by its coil's current and needs a ripple of some 0.30 A to do it steadily (tps62933.txt L1860). It had 0.29 and 0.26 A; now 0.38 and 0.33. At the comparators its ripple stays under 2.7 uV with the bead taken for a wire, two thousandths of a threshold's step (`sim/supply_spurs.py`) |
| D340, B5819W, N2V5 to ground | none | fitted | At switch-off the pump stops first, and seven comparators would lift -2.5 V above ground until +2.5 V is empty. Their sheet allows VEE no more than ground |
| C1502 (and C1592, C1662, the same circuit) | 4.7 uF | 1 uF | 3V3_ST took 46 ms to come up; the station clock's buffer wants 0.1 to 20 ms (lmk1d1204.txt L514). Now about 10 |
| C1240, C1241 | 100 nF | 1 uF | the telemetry converter's sheet calls 1 uF at each supply "required" |
| R1719, 100 k, behind R1720 | none | fitted | the T/R switch's ANT jack had no way to ground for a charge: an open antenna's cable fills in dry wind. The other two antenna jacks have one. Behind 1 k the line does not see it |

**Looked at and left:**
- **The synthesizers' ground pins.** The MAX2871's sheet wants its seven ground pins at the board's ground and not at the paddle. Here each also has a short track to the paddle, and three of seven on either chip have a via of their own outside. For five of the other eight a search
  of the board found no place for one, and for a sixth none nearer than 2.7 mm; two have room at 0.6 mm (U500 pin 18, U520 pin 11), a list for the next spin. The paddle stands on its own field of vias. Rev A's synthesizers, on the same kind of land, locked and were measured. A spur at the comparison frequency would be the sign; for a next spin, room for the vias.
- **SN74LVC1G06 at RAILS_PG** (U401) sees an edge slower than its sheet's 10 ns/V. It has one job at power-up and drives an open drain: a few extra edges there change nothing.
- **LM27761's EN stands above its supply for a moment at switch-on**: 0.1 to 0.2 mA through 10 k.
- **The regulator of 5V0_A has 0.2 V of headroom at the worst corner of both dividers**, less the bead. Its own dropout is 0.14 V whatever the load (tps7a94.txt L328); the 12 mV that stood in `gen/blocks.py` was wrong. Bring-up measures it.

**Rules for the program and the bench** that came of it: the antenna feeds go off when the program ends (`clfmc_io.c`; until then a fault left 12 V on the jack); the acceptance run throws the T/R switch at about +20 dBm (7 dB) and not at full power; what each jack takes is a table in
`docs/EXPERIMENT_SETUP.md`, section 9. One for gateware that reads the telemetry by itself: 1 ms on a channel before its value counts.

### 19.27 The idle reads 0x00, and the card can time itself (2026-12-29)

- **The settling delay would never have answered.** `settle.v` waits until the lines have left the idle's pattern, and took that pattern for 0x33. On this card two of each axis's four comparators watch the arm's negative leg, so at the idle all eight lines are low. Every check of the module had taken the pattern
  from the module's own header and passed. It came out when the same logic was put behind the bring-up's simulated card, whose lines are read from the netlist. Corrected everywhere, all checks run again, both designs built again and measured again on a real ZU9EG (`docs/research/FASTPATH_TIMING.md`).
- **The ring.** With the answer led back into the receiver and a table that says "low" to high and "high" to low, the card oscillates, and half the period is once round: comparator, FPGA, modulator, amplifiers, demodulator. No other instrument is needed. `sim/concept/ring.py` puts the method's own error
  at 2 ps, and at 3 ps for a threshold 0.4 of a step off. `clfmc.py turnaround` does it for each comparator, each transmit pair and each gate of the settling chain, then over a cable from jack to jack. Simulated only; the ZCU102's bitstream has the table and met its timing.
- **The self-test would have stopped at a good board.** The simulated card's transmitter gave 17 dBm at 0 dB of attenuation. By the chain as laid it gives 27 (-6 dBm for a full I at the modulator, 33 to 34 dB to the jack), less what the last amplifier bends (1 dB at +25). With that level the search for the beat went from 10 dB at
  the receiver, where it was a little too small, straight to 0 dB, which the demodulator's guard refuses. Now the self-test sends 5 dB less, in the straight part of the amplifier, and the receiver steps by 5 dB. The acceptance run throws the T/R switch at 7 dB, +20 dBm of one axis alone.

### 19.28 Every comment held against the circuit, the board and the README (2026-12-29, Prompt 147)

Six readers took the 14 sheets, the silkscreen and the README, about 1000 statements, and asked of each: is it so on this board, by the netlist, the copper, the data sheet or the script that computed it? No wrong pin, polarity
or connection was found, and some 70 sentences were not true or not true any more. Five times it was not the sentence that had to change but the board, its silkscreen or the drawing:

| what the comment said | what the board did | now |
|---|---|---|
| "the PA's, the demodulator's and the oscillators' thermistors" (`docs/BRINGUP.md`) | the three stood side by side at the converter that reads them, 20 to 40 mm from the parts they are named for: an amplifier without air would have been noticed late | each on the back under or beside its part (U770, U850, Y610), 0.6 to 3.2 mm from its middle; the converter end keeps its resistor and capacitor. `tools/pin_distance.py` asks for the places |
| "Low at rest: no calibration tone runs into the receiver until the FPGA asks for it" (CAL_ON); "The 10 kohm on both sides hold the line low" (OUT0 to OUT5) | an FPGA that is not loaded pulls its pins up with as much as 0.22 mA at 1.8 V (Zynq-7000; UltraScale+ 0.12). Over 10 k that is no low | 2.2 k. The model's rule for lines that must rest low now counts that current at every pin of the connector |
| "With no supply for the logic, no program, or a broken line the outputs are off" (OUT_INH) | the pull-up hung on 5V0_TX, the modulator's supply, and the drivers on 5V0_OUT: with one regulator dead the pin stood at a low or above its supply | the pull-up is on 5V0_OUT, at one of the drivers |
| the limits and "NOT ZCU102 J4" at IN4 and IN5, on the silkscreen | the words stood nearer to the 5 V outputs beside them than to their own jacks | under their own jacks, and CLK OUT and PPS OUT say it too. A label whose arrow finds no way, with another jack as near, stops the build |
| the sheets' four 68 ohm resistors a leg | R700A to R700D and their like on paper, RN700 to RN721 on the board | drawn as on the board: units A to D of four arrays (`gen/arrays.py`). The count of parts is 1097, as on the board, not 1109 |

- **One change was tried and taken back.** The 51 ohm that ends the transmit detector's line stands 13 mm behind the detector. At the detector it looks better on paper. Computed on the copper as laid the reading would then move by 7.7 dB
  from 5 to 6 GHz, and by 5.4 where it is. `docs/BRINGUP.md` gives the figure for each carrier instead: 26, 27, 30, 32 and 30 dB at 5.0, 5.25, 5.5, 5.8 and 6.0 GHz.
- **Two gates came of it.** `tools/sch_words_check.py`: every part, net and chip that a comment names must be in the netlist; the loop filter's box still had another board's R2, R3 and C3. `tools/sch_text_check.py` now also asks for a gap
  between any two boxes, and judges upright words as upright words.
- **The corrections were then read themselves,** by a seventh reader who had only the changed sentences, about 120 statements. Twelve more had to be put right, and two of them were corrections of the same day that had made a true figure
  false: -19 dBm at the transmit driver's input, and the DC jack's 17.5 V. Two were instructions for the bench: the inputs take +5 V only with their 50 ohm on, and the T/R switch takes +27 dBm, not +24.
- **Known and left for the next spin:** TCXO_OUT runs 140 mm without a gate at the oscillator (some 24 pF, and its sheet specifies 15); ECK_N has a side branch of 4 mm; when the comparators' supply is switched off their threshold
  capacitors empty into the inputs (7 to 9 mA for 0.1 ms, of 10 allowed); RAILS_PG does not see a dead 5.5 V converter.
- **The lesson:** a gate that has a list of exceptions passes whatever is on the list. The schematic's four resistors, the thermistors' distance and the inhibit's pull-up were each an entry in such a list, with a reason that had been true. So every list was read once more: nine of the distance gate's 27 entries
  excused nothing any more, one of them under a number that had gone to another part, and three of the fault test's reasons were for parts that are never planted. All are deleted, and both programs now fail on an entry that nothing needs.

### 19.29 An outside review of the whole release, and what it changed (GPT-6.3 Astra, 2026-12-31, Prompt 151)

110 findings, 12 of them major, none of those wrong; no fault that would have kept every board from working. Each finding with its answer is in `design-reviews/EVALUATION_ROUND3.md`. What changed on the board, by `tools/revc_astra_round.py` on the finished copper and
without a new route of the fast path:

| what | before | now | why |
|---|---|---|---|
| R358, R359, the jack's "I am good" | 402 k, 56.2 k | 51 k, 10 k | Once the jack's eFuse U350 is on, this divider has to hold the carrier's eFuse U200 off, which takes up to 1.223 V. It gave 1.12 V at U350's lowest threshold (computed, with the pin's 3 uA of leakage), so from 9.7 to 10.8 V behind the diode both could be on. Now 1.53 V |
| R320, R321, R330, R331, the converters' dividers | 1 %, 5.52 and 3.79 V | the feet 0.1 %; 5.52 and **3.86 V** | with the reference's own tolerance 1 % parts could pass the 5.7 V that the regulators behind them take. 70 mV more on the 3.8 V bus pay for the 136 mV that its pour loses on the way to the tone's regulator |
| R242; R1502, R1592, R1662, the set-points of 5V0_A and the three 3.3 V rails | 1 % | 0.1 % | the DACs' gain of two needs 5.0 V, and the Si549's bus shifter 0.6 V over VADJ |
| C1502, C1592, C1662 and R1503, R1593, R1663 | 1 uF; 162 k | 1.5 uF; 174 k | the regulator wants 1 uF that is there in truth, the clock's buffer a rise of 20 ms at the most: now 1.35 uF at the least and 19.6 ms at the most, by the tolerances. The fresh reader of this change added what I had left out: FB_PG's 100 nA make it 20.7 ms, unless the capacitor loses 4 % or more at 3.3 V; and X5R's 15 % over temperature leave 1.15 uF. Kept so: both limits cannot be met with every worst case at once |
| R1302, R1352, R1401, three current limits | 6.65 k | 6.49 k | 6.65 k is the end of the sheet's range, and 1 % over it was outside |
| C517, C518, C537, C538 | none | 100 nF | pins 28 and 32 of the two synthesizers, the digital supplies, were 9 to 12 mm from a capacitor |
| U1220's digital supply, C1241, C1244, C1245 | on 3V3_D; none; none | on 3V3_A; 1 uF; 1 uF | its sheet wants the digital supply not over the analog one, 1 uF at each of three pins, and the reference's capacitor beside its pins |
| R420, 2.2 k from SPI_CS_STROBE to ground | none | fitted | an FPGA without a bitstream pulls the line up, and the slow ADC would then be selected |
| R1724, the monitor mixer's bias | 1.8 k | 1 k | the sheet's table goes by the output's frequency, and ours is DC |
| MTX_FEED, MRX_FEED, the mast feeds inside the board | 0.20 mm | 0.25 mm | 22 K warmer at the limit, with the copper as thick as the stack really has it |
| the via behind U350 | 0.25 mm | 0.4 mm | it carries the whole card from the jack, 1.9 A at the most |
| a via of TONE_RX beside the DC jack | its rim 1.9 mm from the middle line of the jack's live foot | 3.8 mm; the jack's nearest metal is 0.9 mm away, 0.65 with its play | the foot may move by 0.25 mm in its slot |

- **The models were wrong in the same direction as the hope.** Loads that no part's definition carried were in the current and not in the heat; the jack's own path was in neither; inner copper was 15 % too thick. Put right, the card takes 1.31 A instead of 1.28, and the power amplifier's lead is 3 to 4 °C warmer. **Air along the
  card at 3 m/s, which the README had offered, is over the limit.** `sim/thermal.py` now stops when the watts on the plate are not the watts that come in, and a gate runs it from 15 V at the jack as well.
- **Ten of the twelve majors were in the program that tests the card,** and it had passed 51 tests on the simulated one and found 1523 of 2046 planted faults there. (The whole list again, on the corrected simulator, program and board: 1523 of 2050, the same number by chance.) They had one thing in common: the simulator was kinder than the bench. Its waits fed the watchdog, the real helper's did not. It took a threshold as it was asked for, without the comparator's own
  feedback. It knew no pause of a person at a cable. So the simulator learned each of these first, the old program then failed on it, and only then was the program changed.
- **A cure is a change like any other.** The first new divider for the jack was still too low, because it reckoned with 1 uA of leakage and the sheet allows 3; the gate that had just learned this divider said so within a minute. A guard read the thermistor through the serial bus while the carrier loop was writing to it. A faster calibration of
  the windows passed on one simulated card and failed on the next; it has been run on 64 since.
- **Two fresh readers went over the cures the same night,** one over the board, one over the program and gateware. Neither found anything serious. What the board's found is in the table above and in this list. The other's: a forgotten
  20 dB pad would have been noticed only after the 50 ohm were off (now it is proved first); Ctrl-C reached the helper too, and could leave an input without its 50 ohm (now the helper puts them back in every case); a helper whose reader had
  stopped could hang with the PA on (now it gives up after its 15 s); two helpers could fight (now one at a time). `gateware/bringup/tb/test_io.py` runs the real helper on a stand-in for the board: 12 tests.
- **An older fault, found on the way:** the MMCM that makes the station's clocks was never reset after its reference had gone away, which its sheet asks for (`gateware/timing/rtl/relock.v`).
- **Another, found in a picture:** two corrected currents (the tone's divider, the double op-amps) had been entered in `gen/parts/`, whose files are copies that each build writes anew from `gen/parts/a/`. The gates had therefore judged the board with the
  old ones, 1299 mA in place of 1313. They were run again, and `tools/compare_parts.py` now refuses a copy that somebody edited.
- **Left as it is on this revision:** nothing on the card switches the amplifier and the mast feeds off when the carrier stands still (an independent cut-off belongs on the next one); the clock drivers' shared capacitors; the trigger drivers' capacitors on the back; a short on a live mast feed, which takes the eFuse past its sheet for some
  microseconds even with the diode; and with a dead regulator for 3V3_D alone the slow ADC, now wholly on 3V3_A, may be selected and drive the bus's return line into chips without supply (RAILS_PG is low then, and the self-test stops there).
