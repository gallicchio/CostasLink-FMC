# The inputs and outputs, for the people who will connect them

This page is for collaborators who will connect single-photon detectors, Pockels-cell drivers and other instruments
to a CostasLink-FMC module. It describes the circuits of version 1 (option D+2 of `docs/IO_OPTIONS.md`, chosen in
Prompt 83) as rev C has them: six single-threshold inputs (rev B had a seventh, IN3) and six single-ended outputs, on a board 213 mm long. Most of the likely
answers to the questions at the end only change a part's value at assembly, with no new layout.

Sources: the circuit is `gen/blocks2.py` (`front_end()`, `outputs()`). The reasons are in `docs/DESIGN_NOTES.md`
sections 8, 9 and 14. Every figure below is from the parts' data sheets (`docs/DATASHEETS.md`) and is typical unless
it says otherwise.

| | inputs | outputs |
|---|---|---|
| on every carrier site | IN0, IN1, IN2 (the 1 pps by convention) | OUT0 to OUT3 |
| not on ZCU102 J4 (its silkscreen says so) | IN4, IN5, IN6 | OUT4, OUT5 |
| in the fast path (nearest the connector) | IN0, IN1 | OUT0 to OUT3 |

## Six single-threshold inputs (IN0 to IN2, IN4 to IN6)

| | as fitted |
|---|---|
| jack | SMA, vertical |
| input | DC coupled; nothing is driven back into the cable |
| termination, set from software | **50 ohm** (the default at power-up): two 24.9 ohm 0805s in series to ground through a switch; their midpoint halves the pulse. **Or AC terminated:** an edge still sees 50 ohm, a level sees no load |
| range at the jack | -2 to +5 V without damage or misreading (50 ohm). Two diodes behind 100 ohm clamp the comparator to +-2.5 V. **While the module is off, +-1.5 V at most**: its termination is off then, and a 5 V source would put 30 to 50 mA through the 100 ohm and the clamp (design review round 1, Kimi K3.1 Pro's IO-02) |
| polarity | either: a positive TTL-like pulse, or a negative NIM pulse (0 to -0.8 V into 50 ohm) |
| comparator | one TLV3801 per input, with an LVDS output straight to the FPGA |
| threshold | set from software, -2 to +4 V at the jack (50 ohm), in steps of 1.5 mV (a 12-bit DAC) |
| hysteresis | 20 mV at the jack (50 ohm), set by a resistor. The gateware can also ignore an input for a set time after each edge |
| delay, comparator alone | 225 ps; 5 ps of change with overdrive from 20 to 100 mV |
| narrowest pulse seen | 240 ps at the comparator; the board's input filtering is not yet measured |
| a differential source | IN0 and IN1, or IN4 and IN5, can be joined from software into one input with 100 ohm across the pair |

### What can change by fitting different parts (no new layout)

Input n's parts are numbered from 1000 + 10n: IN0's are R1000 and R1001, IN6's R1060 and R1061.

| the detector gives | change | then |
|---|---|---|
| small pulses (under about 1 V) | R10n0 to 0 ohm, R10n1 to 49.9 ohm | 50 ohm, no halving: -1 to +2.5 V at the jack, thresholds in steps of 0.73 mV |
| a large DC baseline | a 0805 capacitor in place of R10n0, and R10n1 at 49.9 ohm | AC coupled, still 50 ohm. The baseline then moves with the count rate |
| slow or noisy edges | R10n7 (100 ohm) to 330 ohm | 64 mV of hysteresis at the jack, and 6 mV more offset |
| clean, fast edges, where every millivolt counts | R10n8 to 6.8 k, or left off | 10 mV, or the comparator's own 4 mV, at the jack |

## Six single-ended outputs (OUT0 to OUT5)

| | as fitted |
|---|---|
| jack | SMA, vertical |
| driver | the FPGA pin goes through a level translator (SN74AXC1T45, to 3.3 V) to an LMG1025 on its own 5 V regulator, then 2 ohm into the cable |
| level | about 4.8 V into a 50 ohm load. Into an input that does not terminate the cable, the far end overshoots toward 10 V and rings, because the source is 2 ohm: fit 47 ohm (below) |
| edge at the driver | 650 ps rising, 850 ps falling (the data sheet's figure, measured into 220 pF) |
| shortest pulse | 1.25 ns |
| delay, FPGA pin to jack | translator 0.5 to 5 ns (its data sheet gives a minimum and a maximum only), then driver 2.6 ns rising (1.5 to 4.1 ns) |
| at power-up | low: pull-downs on both sides of the translator hold it low while the FPGA is unconfigured |
| gating | each is held low until its own enable is set (OUT0 to OUT3 share OUT_EN; OUT4_EN and OUT5_EN are off at rest); on rev C the transmitter's inhibit does not touch them (`docs/REVC_PLAN.md` section 3) |
| cable | rated for 20 m of foam coax into 50 ohm, with 3 V or more at the far end |
| pairing | the plan is for the gateware (not yet written) to treat two outputs as one cell's "on" and "off" lines and never let both be high at once. That gives three cells with separate on and off lines, or six cells with one line each. The board has no interlock in hardware |
| not allowed | a 50 ohm load only, and never driven from outside. Held high into a short, 2.5 A flows through the 2 ohm part |

### What can change by fitting different parts (no new layout)

| the Pockels driver's trigger input is | change | then |
|---|---|---|
| 50 ohm | none | about 4.8 V at the far end of 20 m |
| high impedance (TTL, 1 kohm or more) | R1102, R1112, R1122, R1132, R1142, R1152 (2 ohm, 0603) to 47 ohm | the cable is back-terminated at the source: a step of about 5 V at the far end, without ringing |
| expecting a negative or NIM trigger | none here; the polarity is set in the gateware, but no output goes below ground | needs a different driver: tell us |

## What we need to know before ordering

1. **Detectors.** For each detector: its maker and model; the polarity of its output and its amplitude into 50 ohm;
   its rise time and pulse width; its baseline; the largest count rate. A scope capture into 50 ohm is best (this
   repository's `docs/TO_FETCH.md` item 5). These set the hysteresis and whether an input is halved.
2. **Pockels drivers.** The maker and model (the plan assumes BME's PCD-dpp). For its trigger input: its impedance;
   the voltage that counts as high; the shortest pulse it accepts; the slowest edge it accepts; its delay from the
   trigger to optical switching, and that delay's jitter (`docs/TO_FETCH.md` item 6). Does each cell take separate
   "on" and "off" triggers?
3. **Anything else** that should come off the module electrically: a gate, a marker, or a clock for a time tagger.
   Any output can carry the pulse per second.
