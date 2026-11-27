# Design notes: the decisions and their reasons

Each block's decisions as they are made, before the block goes into the model (`gen/blocks.py`). A decision that a
check or a data sheet later overturns is changed here first. PLAN.md is the specification; this is why the circuit
is the way it is.

## 1. Power

**1.1 Every rail of the module comes from one 12 V bus.** The bus is the FMC's 12 V or the auxiliary jack, joined
by two Schottky diodes so neither feeds the other. The carrier's 3.3 V is not used for power.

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
  the module; it shuts off above a set voltage if someone plugs a laptop supply into the jack (it stands 28 V);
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
* **The jack's eFuse locks out above 15 V and lets go below 13.7 V.** The thresholds are 9 % apart, so a lockout
  set just above a 12.6 V supply would never release. A 20 V laptop supply in the jack is therefore ignored, and
  the carrier goes on feeding the bus (a state the model checks).
* **A series diode at the jack** (SS34). The eFuse stands a reversed input, but only to 21 V below the bus: with
  the bus at 12.6 V from the carrier, a reversed 12 V plug would be 24.6 V below it.
* **Limits**: 1.25 A from the carrier (2.67 k on ILM), 2.5 A from the jack (1.33 k). The same pin gives 0.18 mA
  per ampere for the telemetry ADC: no more than 50 pF may hang on it, so the ADC reads it through a resistor.
* **100 uF on the bus**, charged at 20 mA through the eFuses' slew limit: a changeover from jack to carrier takes
  about 90 us, and the bus sags under a volt.
* **Because the bus can be anything up to 15 V from the jack, the mast feed's switch is the unclamped TPS259570**,
  not the TPS259540 read for it, whose input must stay under its 13.3 V clamp. Its rows are still to read.
* **To draw**: the TPS259470's footprint (TI's RPW0010A, ten pads on an uneven pitch). KiCad has none.

**1.2 Two buck converters, then an LDO for each rail.** One to 5.5 V for the 5 V rails (receive, transmit,
analog). One to about 3.8 V for the 3.3 V rails (each synthesizer with its oscillator; the comparators; the DACs
and detectors; the logic), the ADC's 1.8 V, the detectors' +2.5 V and, through an inverting charge pump, their
-2.5 V. A single buck with the 3.3 V rails dropped from 5.6 V would put 12 V over 1 A. The tree with its parts and
currents is section 10.

**1.3 A switching converter is new on this radio, and its ripple lands in the baseband.** Rev A ran from a bench
supply through LDOs. A buck's fundamental and harmonics (hundreds of kilohertz to tens of megahertz) are inside the
arms' 0 to 250 MHz, where the comparators decide on millivolts. So:

* the converters switch at 2.1 MHz, where a ferrite and a capacitor take 40 to 60 dB and the loop (3 kHz) does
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

**2.4 Outputs that act on the world rest off.** The transmit enable and the four trigger lines have pull-downs on
the module's side that beat any pull-up an unconfigured FPGA applies; the trigger drivers and the PA also need the
transmit enable. The model checks the resting level of each as a resistor network (`must_rest_low`).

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

The modulator wants 0.5 V of bias and gets it from the divider with no trim. Without the 68 ohm in each leg, a leg
opposing the other three would carry 12 to 21 mA for as long as the level is held: that is why they are there.

**6.3 The divider and the trims.** From each joined node 174 ohm to the modulator's pin and 124 ohm from the pin to
ground. A DAC channel through about 900 ohm into each of the four pins adds the offset that puts the idle on +I and
trims the carrier leak on both axes: 46 uV a step. The corner of the 5 x 5 grid is then about -3 dBm at the
modulator's output, 8 dB under its compression (est, from its data sheet's -1.36 dBm at 1 V peak to peak).

**6.4 The gain after the modulator**: a step attenuator (the same PE43711 as the receiver's, which powers up at its
greatest attenuation), the PMA3-83LN+ as driver (20 dB), the PMA3-83MP+ (18 dB). +20 dBm at the jack needs about
13 dB set on the attenuator, and transmit power becomes a setting in 0.25 dB steps.

**6.5 What is known from the maker's guides, what is not, and the fallbacks on the same copper**
(`docs/research/PART_QUESTIONS_2.md` section 1).

* The guides call the driver "a true current source", which seemed to contradict the model's 40 ohm legs. They
  do not: on UltraScale, "The internal differential termination (100 ohm) is turned on in the driver" (UG571
  p. 132). A current source across its own 100 ohm is the model's source of about 86 ohm between the legs. For the
  7 series the guide does not say, and the IBIS model is the only evidence.
* Because every pair is the same linear source, the five levels are equally spaced whatever that resistance is;
  what could differ on a real FPGA is the size of a level, and the transmit attenuator has 13 dB in hand for that.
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

## 8. The detector inputs

A detector's pulse may be positive (a TTL output from an APD module, an amplified SNSPD pulse) or negative (a NIM
output: 0 to -0.8 V into 50 ohm). The inputs are DC coupled and put no voltage on the detector's cable.

* **Two TLV3801 on each input, on +2.5 V and -2.5 V**: the input range is then -1.0 to +2.5 V at the pins. The
  LVDS outputs are referred to ground and go straight to the FPGA.
* **A divide-by-two at the jack, fitted by default**, as two 25 ohm resistors that are also the 50 ohm
  termination: -2 to +5 V at the jack. For small pulses the divider is bridged.
* **Clamp diodes to both rails behind 100 ohm** at each comparator.
* **Thresholds from -1 to +2.5 V**, from a DAC channel through an op-amp that scales and shifts.
* **The -2.5 V rail** is an LM27761, a charge pump with its own regulator (12,566 at JLCPCB), from the 3.8 V bus.
  Its data sheet is being read.

The values wait for captures of the real detectors' pulses (TO_FETCH item 5). The rails and the architecture do
not.

## 9. The trigger outputs

The requirement is 3 V or more into 50 ohm at the far end of 20 m. The LMG1025 can do that (4.5 V into 50 ohm
through 2 ohm, 2.6 ns) but its input may need 2.6 V to read high, which no FPGA pin at 1.8 or 2.5 V gives.

| way | added delay | note |
|---|---|---|
| a single-gate translator (SN74AXC1T45) from VADJ to 3.3 V, then the LMG1025 | its delay, to read from its sheet, plus 2.6 ns | the baseline: every part is characterized for it |
| eight outputs of an SN74AXC8T245 in parallel at 3.3 V, no driver | the translator's alone | about 2.6 to 3 V at the far end: enough only if the Pockels driver triggers on a TTL level |
| a fast current-feedback amplifier with a gain of 2.5 from the FPGA's pin | about 1 ns | the level follows VADJ; needs the 8 V and -2.5 V rails; 0.6 W for four |

Which one is chosen when the Pockels driver's trigger threshold and its own delay are measured (TO_FETCH item 6).
All three rest low with the FPGA unconfigured, by a pull-down at the input, and all are gated by the transmit
enable.

## 10. The power tree

The tree is in the model (`gen/blocks.py`, `power`), and `gen/build_model.py` computes each rail's current from
the parts' own data-sheet figures and writes it to `docs/MODEL_CHECKS.md`. This table says what each rail is for.

| rail | from | part | loads |
|---|---|---|---|
| 12 V bus | the FMC's 12 V or the jack | 2 x TPS259470A (not in the model yet) | everything |
| 8 V PA | the 12 V bus | TPS7A4700, set to 8.0 V by grounding two of its program pins | PMA3-83MP+ |
| 5.5 V | the 12 V bus | TPS62933F at 2.1 MHz, 4.7 uH | the three 5 V rails |
| 5 V receive | 5.5 V | TPS7A94 | LNA, gain, demodulator |
| 5 V transmit | 5.5 V | TPS7A94 | modulator, driver |
| 5 V analog | 5.5 V | TPS7A94 | arms, DACs, trigger drivers, log detectors |
| 3.8 V | the 12 V bus | TPS62933F at 2.1 MHz, 4.7 uH | the rails below |
| 3.3 V receive synthesizer | 3.8 V | TPS7A2033 | MAX2871, VCXO |
| 3.3 V transmit synthesizer | 3.8 V | TPS7A2033 | MAX2871, TCXO |
| 3.3 V comparators | 3.8 V, enabled by VADJ itself | TPS7A2033 | nine TLV3801 |
| 3.3 V analog | 3.8 V | TPS7A2033 | telemetry ADC, switches, op-amps |
| 3.3 V logic | 3.8 V | TPS7A2033 | translators, expanders, decoder, LEDs |
| 1.8 V ADC | 3.8 V | TPS7A2018 | AD9251 |
| +2.5 V | 3.8 V | TPS7A94 | four TLV3801, the reference's buffer |
| -2.5 V | 3.8 V | LM27761, 105 k and 100 k | four TLV3801, the threshold op-amps |

**10.1 The TPS7A94 is a 5.7 V part.** I had it down, from memory, as an 18 V part and gave it the PA's 8 V rail
from the 12 V bus. Its data sheet says 1.7 to 5.7 V in, 6.0 V absolute maximum. So:

* the PA's 8 V comes from a TPS7A4700 (36 V in), set by grounding its 6.4 V and 0.2 V program pins;
* the 5 V rails' bus is **5.5 V, not 5.6**: with the converter's tolerance it is 5.38 to 5.66 V, under the 5.7 V
  limit and above 5.05 V plus the 0.24 V dropout. The margin at the bottom is 40 mV with every tolerance against
  it; the model's headroom rule holds it.
* Its quiescent current is 15 mA (41 mA at 1 A), which the tree counts.

**10.2 The module draws about 0.85 A from 12 V: 10.2 W** by typical figures (`docs/MODEL_CHECKS.md`, 852 mA with the
loads not yet modelled counted at their estimates; 0.9 A and 10.8 W before the parts were all chosen). The FMC allows
1 A, and the standard's allowance for a module's heat is 10 W.

* By typical figures it fits the 1 A with 15 % to spare; by maximum figures it will not. The FMC's eFuse is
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

Not in the model yet. Written down so the next step starts from facts, not memory.

**Carried from rev A's generator** (`gen/sch_blocks.py`, `synthesizer()`, and `gen/levels.py` in the rev A
repository; that circuit locked and was measured):

* MAX2871 on its own 3.3 V rail: supply pins 6, 10, 16, 17, 28, 32, each with its capacitor; CE (pin 4) and
  RFOUT_EN (pin 26) pulled up through 10 k; SW (pin 5) open; RSET (pin 22) 5.1 k; 1 uF on each of pins 19, 23, 24.
* Reference into pin 29 through 100 nF. It needs 0.7 V peak to peak or more, 10 to 210 MHz.
* Loop filter, 80 kHz at a 25 MHz phase detector: CP_OUT (pin 7) to 390 pF, and to 820 ohm in series with 6.8 nF
  (C0G); then 2 k to TUNE (pin 20), with 160 pF there.
* Each RF output pin: 27 nH to the rail and a 1.5 pF block. Output A to the modulator or demodulator's LO.

**Changed from rev A** (PLAN.md 3.3): each pull-up at its pin, never on a stub (REVB rows 12, 49); the two
synthesizers apart and under cans (row 57); the second output is not taken across the board to a jack (row 4).

**Still to design:**

* the reference tree. Sources: the TCXO, the VCXO (the receive synthesizer's reference, always), the REF IN jack.
  Takers: the transmit synthesizer (TCXO or REF IN), the FPGA's clock pair (any of the three, as LVDS), the REF OUT
  jack. One leg of an LVDS pair is about 0.35 V peak to peak, under the synthesizer's 0.7 V: the synthesizers take
  their references in CMOS, before any LVDS buffer;
* REF IN's squarer (a 10 MHz sine of +7 to +13 dBm into a logic level; section 14 for the bias that guarantees +7);
* the VCXO's control: the FPGA's loop through the DAC8551, or the analog integrator, chosen by an analog switch;
* what the second RF output of each synthesizer does: off, or the self-test path's LO.

## 13. The rest of the circuit (2026-11-25, night)

`gen/blocks2.py`. Every block of PLAN.md section 3 is in the model; the rules pass in all seven power states.

* **Synthesizers**: rev A's circuit (section 12); output B tied to VCC_RF as the MAX2871's sheet asks for an unused
  output; lock detect on an LED and an expander pin.
* **References**: the TCXO or REF IN (squared by an SN74LVC1G17 biased at 1.5 V; +7 to +13 dBm of sine) through an
  SN74LVC1G3157 to the transmit synthesizer and, buffered, to REF OUT; a CDCLVD1204 on 2.5 V sends that or the VCXO to
  the carrier's CLK0 as LVDS, its 3.3 V inputs divided and AC coupled onto VAC_REF (its pins' limit is VCC + 0.2 V);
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
* **Arms**: THS4541 at a gain of 2 (402/200 ohm) on 5.10 V, Vocm from the mid-point, DC coupled from the
  demodulator. Places for a feedback capacitor and an input capacitor are left unfitted.
* **Comparators, ADC, DACs**: as sections 7 and 3; the AD9251's serial lines and select on the carrier's side of the
  translator, because its pins are limited to DRVDD + 0.3 V (APPLICATION_FACTS_BB.md); its inputs through dividers
  that take the arms' 2.40 V to its 0.9 V. **5V0_A is 5.10 V**: the DAC60508's gain of two needs VDD of 5.0 V or more.
* **Detectors and triggers**: sections 8 and 9's baseline (translator and LMG1025, 2 ohm into the cable). TX_INH,
  an open-drain inverter of the transmit enable pulled up to 5 V, holds the modulator's DSOP and every driver's IN-.
* **Housekeeping**: two TCA6408A behind a TCA4307 hot-swap buffer (their sheet asks for VCCP before VCCI, which the
  carrier's auxiliary rail would break); 16 telemetry channels on an ADS7953 (the VCXO's control, both log detectors,
  six rails, the four eFuses' currents, three thermistors); four LEDs, all off from one bit.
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
| J1300, TX antenna (end launch) | TX OUT +20dBm / DC OUT 10-15V | out: 5-6 GHz from the PA (PMA3-83MP+) through 100 pF; and the mast feed's DC through 1 uH | +20 dBm peak (PLAN.md requirement 8): an instrument needs an attenuator. **With the feed on, the jack carries the DC jack's 10 to 15 V** (0.5 A limit, a TPS259470A switched from software, off at rest): an instrument without a DC block must not be connected then, and no DC may be fed into it |
| J1350, RX antenna (end launch) | RX IN +16dBm MAX / DC OUT 10-15V | in: to the LNA (PMA3-83LN+) through 100 pF; the mast feed as TX | **+16 dBm continuous at most** (the LNA's absolute maximum, its data sheet L144; +19 dBm for 5 minutes, L142). It works from -75 to -15 dBm (requirement 6). The feed as TX |
| J1000, J1050, detectors A and B | DET A IN / -2..+5V | in: 50 ohm (two 24.9 ohm, a divide-by-two), clamped, to two TLV3801 each | **-2 to +5 V at the jack** (PLAN.md 3.6; the clamps behind 100 ohm hold the comparators' inputs). The terminations are 0402s of 62.5 mW: pulses to +5 V, but held DC only to about ±2.5 V |
| J1100 to J1130, triggers 0 to 3 | TRIG0 / OUT 5V | out: an LMG1025 on 5 V through 2 ohm | about 4.5 V into 50 ohm (its data sheet), for 20 m of foam coax to a Pockels driver's trigger. Into 50 ohm only, and never driven from outside: held high into a short, 2.5 A would flow through the 2 ohm 0603 |
| J650, REF IN (edge) | REF IN 10MHz / +7..+13dBm | in: 10 MHz sine, 49.9 ohm to ground, AC coupled into an SN74LVC1G17 | **+7 to +13 dBm of sine.** The squarer's Schmitt window at 3.23-3.37 V runs from VT- as low as 0.84 V to VT+ as high as 2.24 V (its sheet's 3 V and 4.5 V rows, L221-L230, interpolated); biased at 1.47-1.53 V by 12k over 10k (R651, R652), a sine of 0.71 V peak (+7.0 dBm) crosses both in the worst part. At half the rail, as first drawn, it took +8.1 dBm. Above +13 dBm the input clamps; the 0402 termination's 62.5 mW is +18 dBm |
| J670, REF OUT | REF OUT / 3.3V CMOS | out: an SN74LVC1G17 on 3.3 V through 33 ohm | 3.3 V CMOS, about 2 V into 50 ohm; REF IN's 10 MHz or the TCXO's 25 MHz, as selected |
| J680, 1 PPS in (edge) | 1PPS IN / 2.5-5V | in: 49.9 ohm to ground, 100 ohm into an SN74LVC1G17 on 3.3 V | **2.5 to 5 V at the jack**: VT+ is up to 2.24 V; the input takes 5.5 V (6.5 V absolute). The 0402 termination takes 0.5 W at 5 V: a pulse of up to about 100 ms a second keeps its average at 50 mW, under its 62.5 mW |
| J350, DC jack | DC IN + / 11-15V (0.8 mm text: the only clear patch; 11, not the true 10.5, so that a leading 1 clipped by C205's pad cannot read 0.5) | in: centre positive, through an SS34 (a reversed plug sees a diode) and an eFuse (TPS259470A, U350) | **10.5 to 15 V at the jack**: on above 10 V at the eFuse (402k over 54.9k, VUVLO 1.20 V), locked out above 15.1 V there (402k over 34.8k, VOV 1.20 V), about 0.5 V more at the jack; 2.5 A limit (1.33k on ILM). Survives 28 V, the eFuse's absolute maximum (its pins' dividers stay inside theirs; C350 is 50 V, D350 40 V). It feeds the mast feeds and can feed the whole module |
| J101, FMC LPC (back) | FMC LPC / IN 12V, VADJ 1.8/2.5V (on the back) | in from the carrier: 12P0V, VADJ, 3P3VAUX; the fast LVDS both ways | 12 V at 852 mA typical against the standard's 1 A; VADJ 1.8 V (ZCU102) or 2.5 V (ZC706, ZedBoard), set by the carrier from the EEPROM |

How the labels are placed: beside their own jacks, nearer each than any other jack by 2.5 mm, over no pad and as
little as possible of any part's body; where the parts round a jack leave no room, the label stands off and a silk
arrow points to its jack. Reference designators give way (28 hidden on the current board; the jacks' own among them),
and the board's name and revision went to the back.


## 15. Basic parts where they are good enough (2026-11-26)

JLCPCB charges $2.70 to load each Extended part code, per order, plus 35 % duty on it. Jason, Prompt 27: switch to
Basic parts where the Extended ones are not needed. Every Extended passive was searched again on JLCPCB that day, and
each line kept or changed for a stated reason (`gen/passives.json`'s "why" for each).

| line | was | now | why it is good enough |
|---|---|---|---|
| 10 pF 0402 (4, the RF amplifiers' bias decoupling) | Murata C0G ±1% | Basic C32949, C0G ±5% | at the chokes' cold end, which a 39 nH choke isolates from the line |
| 47 pF 0402 (3, self-test and detector taps) | Murata C0G ±1% | Basic C1567, C0G ±5% | DC blocks behind 1 kohm or into the detector's 51 ohm; past self-resonance both makers' 0402s are about 0.35 nH |
| 2.2 pF 0402 (2, the demodulator's baseband outputs) | ±0.05 pF | Preferred C1559, ±0.25 pF | a pole near 1.4 GHz, far above the 250 MHz arms |
| 4.7 pF 0402 (2, the fast ADC's input) | ±0.05 pF | Preferred C1569, ±0.25 pF | baseband |
| 470 pF 0402 (1, the telemetry ADC's input) | C0G | Preferred C1537, X7R | it reads slow DC |
| 2.2 nF 0402 (4, the eFuses' ITIMER) | C0G | Preferred C1531, X7R | their sheet asks a 4 V rating only (L353); the 2 ms overload blanking becomes about 1.6 to 2.4 ms |
| 52.3 ohm (2, the log detectors' match) | Extended | 51 ohm, Preferred C25125 | with the AD8317's own input, 48.9 ohm: under 0.1 dB, which calibration takes out |
| 390 pF 0402 (2, the synthesizers' loop filters) | Murata C0G ±1%, short at JLCPCB | Yageo C541474, C0G ±1% (still Extended) | the same part class; the Murata line had 446 in stock against a 645-piece feeder minimum |

Kept Extended, each because a Basic part would change what the circuit does: the RF chain's high-Q capacitors and
wire-wound inductors (their makers' measured files are in the cascade) and its 100 pF DC blocks; the regulators',
eFuses' and power-good dividers (no Basic part at those E96 values; the nearest change a rail or a threshold, and
5V0_A must stay at 5.0 V or more for the DACs); the THS4541's 402 ohm, the ADC driver's 604 ohm, the PA's bias, the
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
  divided by the measured VCXO gain so the bandwidth does not depend on the part. One write to the DAC a microsecond;
  2 us from the samples to the new code.
- **Track.** On the idle's own samples: each sample within +-0.5 step of the idle on both axes with both neighbours
  there too. The loop holds through every symbol by itself. Decision-directed (each sample against its nearest point)
  works as well when locked. Either takes over only once it has read under 0.2 rad for 50 us and the mean's phase over
  ~128 us is under 0.15 rad: both trackers have eight false zeros (36 to 135° away), the mean has none.
- **Watch.** While tracking, the mean's phase over ~0.5 ms; past 0.35 rad, back to pulling in. This is the false-lock
  check PLAN.md 3.5 asks for, done by the gateware in a millisecond instead of rev A's 2 s by software.
- **What not to do.** Track on every sample's mean with the 5 x 5 grid: its messages' Q becomes phase, 6.5° rms at a
  3 kHz loop (2.4° at 300 Hz), moving the corner points 0.41 step rms against +-0.5 step windows.
- **Still open.** The VCXO's and the TCXO's phase noise (neither data sheet gives any) sets how narrow the loop may be;
  measure it on the first board with the loop held. Interferers: the FFT takes the strongest line within +-2 MHz,
  so a CW stronger than the carrier there would be acquired; the lock watch does not see that. Check the far end's
  modulation (the idle's place and the messages' spacing) before declaring lock.
