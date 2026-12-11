# The detector inputs and trigger outputs, for the people who will connect them

This page is for collaborators who will connect single-photon detectors and Pockels-cell drivers to a CostasLink-FMC
module. It describes these circuits as they are on the board ready to order (rev B, route capF8). Three answers decide
whether the board can be ordered as it is (see "What we need to know" below). Most of the likely answers only change a
resistor's value at assembly, with no new layout.

Sources: the circuit is `gen/blocks2.py` (`detectors()`, `triggers()`). The reasons are in `docs/DESIGN_NOTES.md`
sections 8, 9 and 14. Every figure below is from the parts' data sheets (`docs/DATASHEETS.md`) and is typical unless
it says otherwise.

## Two detector inputs (DET A, DET B)

| | as fitted |
|---|---|
| jack | SMA, vertical |
| input | 50 ohm to ground, DC coupled; nothing is driven back into the detector's cable |
| how 50 ohm is made | two 24.9 ohm 0805s in series (0.4 W each); their midpoint halves the pulse |
| range at the jack | -2 to +5 V without damage or misreading. Two diodes behind 100 ohm clamp the comparator to +-2.5 V |
| polarity | either: a positive TTL-like pulse, or a negative NIM pulse (0 to -0.8 V into 50 ohm) |
| comparators | two TLV3801 per input, with LVDS outputs straight to the FPGA |
| what the two comparators do | the low threshold times the pulse; the high threshold qualifies it (for example, it can reject large pulses) |
| thresholds | each set from software, -2 to +4 V at the jack, in steps of 1.5 mV (a 12-bit DAC). Hysteresis is 4 mV at the jack |
| delay, comparator alone | 225 ps; 5 ps of change with overdrive from 20 to 100 mV |
| narrowest pulse seen | 240 ps at the comparator; the board's input filtering is not yet measured |

### What can change by fitting different parts (no new layout)

| the detector gives | change | then |
|---|---|---|
| small pulses (under about 1 V) | R1000 / R1050 to 0 ohm, R1001 / R1051 to 49.9 ohm | 50 ohm, no halving: -1 to +2.5 V at the jack, thresholds in steps of 0.73 mV |
| an output that must not be loaded | leave R1001 / R1051 off | high impedance (100 ohm and the clamps); the cable is then unterminated |
| a large DC baseline | a 0805 capacitor in place of R1000 / R1050, and R1001 / R1051 at 49.9 ohm | AC coupled, still 50 ohm. The baseline then moves with the count rate |

## Four trigger outputs (TRIG0 to TRIG3)

| | as fitted |
|---|---|
| jack | SMA, vertical |
| driver | the FPGA pin goes through a level translator (SN74AXC1T45, to 3.3 V) to an LMG1025 on 5 V, then 2 ohm into the cable |
| level | about 4.5 V into a 50 ohm load. Into an input that does not terminate the cable, the far end overshoots toward 10 V and rings, because the source is 2 ohm: fit 47 ohm (below) |
| edge at the driver | 650 ps rising, 850 ps falling (the data sheet's figure, measured into 220 pF) |
| shortest pulse | 1.25 ns |
| delay, FPGA pin to jack | translator 0.5 to 5 ns (its data sheet gives a minimum and a maximum only), then driver 2.6 ns rising (1.5 to 4.1 ns) |
| at power-up | low: pull-downs on both sides of the translator hold it low while the FPGA is unconfigured |
| gating | all four are held low while the transmitter is not enabled (TX_INH) |
| cable | rated for 20 m of foam coax into 50 ohm, with 3 V or more at the far end |
| pairing | the plan is for the gateware (not yet written) to treat two outputs as one cell's "on" and "off" lines and never let both be high at once. That gives two cells with separate on and off lines, or four cells with one line each. The board has no interlock in hardware |
| not allowed | a 50 ohm load only, and never driven from outside. Held high into a short, 2.5 A flows through the 2 ohm part |

### What can change by fitting different parts (no new layout)

| the Pockels driver's trigger input is | change | then |
|---|---|---|
| 50 ohm | none | about 4.5 V at the far end of 20 m |
| high impedance (TTL, 1 kohm or more) | R1102, R1112, R1122, R1132 (2 ohm, 0603) to 47 ohm | the cable is back-terminated at the source: a step of about 5 V at the far end, without ringing |
| expecting a negative or NIM trigger | none here; the polarity is set in the gateware, but no output goes below ground | needs a different driver: tell us |

## What we need to know before ordering

1. **Detectors.** For each detector: its maker and model; the polarity of its output and its amplitude into 50 ohm;
   its rise time and pulse width; its baseline; the largest count rate. A scope capture into 50 ohm is best (this
   repository's `docs/TO_FETCH.md` item 5). Is two inputs per module enough?
2. **Pockels drivers.** The maker and model (the plan assumes BME's PCD-dpp). For its trigger input: its impedance;
   the voltage that counts as high; the shortest pulse it accepts; the slowest edge it accepts; its delay from the
   trigger to optical switching, and that delay's jitter (`docs/TO_FETCH.md` item 6). Does each cell take separate
   "on" and "off" triggers?
3. **Anything else** that should come off the module electrically: a gate, a marker, or a clock for a time tagger.
   One way out already exists: a trigger jack can carry the pulse per second.
