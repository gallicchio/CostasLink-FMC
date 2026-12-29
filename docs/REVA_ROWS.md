# Rev A's "what rev B should change", row by row

[CostasLink-PYNQ-Z2](https://github.com/gallicchio/CostasLink-PYNQ-Z2)'s `bringup/REVB.md` (rows 1 to 72, the design
reviews' R1 to R5, the remote controls Q1 to Q11, the unattended-operation items U1 to U4) against this board, each
with what rev B does and where. Written 2026-12-02 (Jason, Prompt 56: "make sure that all things that needed to be
addressed in revB are addressed with this board. Then do those remaining things"). PLAN.md section 2 promised this
table and cited 13 of the rows; this is all of them.

**State:** **done** (on this board, where named) · **architecture** (rev B's design removes the cause) · **gateware**
or **firmware** (rev B's hardware gives what it needs; the code is to write) · **bench** (to measure on rev B) ·
**open** (to do, see the end) · **declined** (with the reason).

## Found on the bench (rows 1 to 38, 48)

| # | rev A's finding, in short | rev B | state |
|---|---|---|---|
| 1 | the TX ladders' references could drive the ADL5375's baseband pins past 2 V | no ladder references: the FPGA's LVDS pairs through 68.1/174/124 ohm; the carrier-null trims (U932) through 909 ohm reach at most 0.9 V at a pin at full code, 0.6 V with the FPGA unconfigured, and step 0.09 mV (10x finer than rev A asked) | done |
| 2 | the 5 V input path dropped more than budgeted | 12 V in through eFuses, bucks, LDOs at their loads; `tools/rail_drop.py` (250 mohm, 40 mV) in the release gates; the 12 V bus on telemetry | done |
| 3 | a hot spot at the demodulator; its paddle not reaching the planes | 6 vias in the ADL5380's paddle (it had none until 2026-12-01; the maker's board has 9), the paddle-via report in the generator; an NTC at the demodulator on telemetry | done; thermal estimate open (S1) |
| 4 | LO TX MON detoured 115 mm; RFOUTB and the taps outside the RF class | both LOs laid by hand as equal-leg pairs (`gen/fastpath.py lo()`), the 27 nH pull-ups at the pins, RFOUTB off; no LO monitor taps; `tools/detour_check.py` in the gates, judging every RF net of the model | done |
| 5 | +-25 MHz sidebands: the reference's trace 0.14 mm from a ladder net | measured on the first routed board: REF_TX 2.6 mm within 0.5 mm of TXQ_JP on In5. Now every reference net keeps 0.5 mm from the transmit baseband's drive (a halo in the router, both ways; the references laid early and frozen); `tools/ref_clear.py` and `tools/detour_check.py` judge it on the routed board (DESIGN_NOTES 19.4) | done |
| 6 | the TX made +3.8 dBm against +9.8 planned | a PA (PMA3-83MP+, +20 dBm) after a driver; the as-laid chain 33.7-35.3 dB over 5.0-6.0 GHz | done; C5 (the low end) open |
| 7 | the power LEDs too bright and too red | yellow-green AlGaInP (LTST-C191KGKT, 2.0 V) at about 1.3 mA from 3.3 V through 1 k, all off from software | done |
| 8 | the RX gain fell 28-32 dB under plan at 5.8 GHz (the LNA's input shunt on a branch) | different gain blocks (PMA3-83LN+, matched), no shunt on a branch; the as-laid chain 34.9-36.0 dB over 5.0-6.0 GHz; the mast-feed chokes in the model (C9) | done |
| 9 | the loop locked 90 degrees round: an inverted I arm is a mirror | the signs end to end in DESIGN_NOTES 16.1: the arms are not inverted, the ADC's channel B is -I (the gateware undoes it); the loop in the FPGA | done |
| 10 | a TX leak entering the receiver after the DSA | separate 5 V regulators for RX and TX, the gain blocks' rails behind their own beads, ground planes on In1, In3 and In6, return vias at every RF via; the budget in DESIGN_NOTES 19.3: the board's own path at least 100 dB, measured at bring-up | budget done; bench |
| 11 | 0402 RF pads over In1 cost 2-8 dB | a relief window in In1 under every two-pad RF part's pads (74, checked in the gerbers by `tools/launch_check.py`) | done |
| 12 | the MAX2871 outputs' pull-ups far from the pins | pull-ups and blocks at the pins, the LO pairs on the top over ground | done; APWR -4 is firmware |
| 13 | the LNA's VCC pin saw 2.6 nH | different parts; every bypass at its pin by `tools/pin_distance.py` | done |
| 14 | the CPWG 53.7 ohm, not 49.8; the couplers' quarter wave off | the line width from a 2D field solve on this stack (`sim/pair_xsec.py`, 49.8 ohm); a resistive 1 k pick-off instead of a printed coupler | done |
| 15 | the fast I arm's offset trim at the top of its range | the windows' thresholds from 12-bit DACs per comparator, each found by sweeping that comparator's own DAC until it trips, with the carrier off and again on a known signal (`docs/BRINGUP.md` section 2). The arms' offsets read by the ADC and subtracted, as this row had it until 2026-12-28, are not enough: the ADC cannot see the legs' common level, which differs by about 21 mV from board to board (simulated) | the parts are on the board; gateware and software to write |
| 16 | the fast path's pins on both sides of the Zynq | the comparators' pairs on LA00-LA16 and the transmit pairs on LA17-LA29, mapped and timed per carrier site (`gen/fmc_pins.py`, `gateware/constraints`) | done |
| 17 | two mid-points | one buffered VMID drives both amplifiers' Vocm and the integrator's reference | done |
| 18 | the unlocked loop drifts | the loop in the FPGA (FFT acquisition, one lock point); one mid-point for the analog fallback | architecture |
| 19 | the carrier feedthrough and its null per frequency | linear drive; trims 10x finer (row 1); a null table per frequency | firmware |
| 20 | the end-to-end edge 10-13 ns | 4 ns or less required: LVDS straight to the FPGA, the drive network at the modulator, the arms at a noise gain of 3 | done by design; bench |
| 21 | loss of lock is the failure mode; no lock detector | the ADC on I and Q to the FPGA, a 16-bit DAC on the VCXO, the integrator's reset switch | gateware |
| 22 | `tx_engine.v`'s message source | rev A's gateware | gateware |
| 23 | the TX null's defaults | row 19 | firmware |
| 24 | a held loop loses its phase across a TX gap (the TCXO pushed by the modulator's load) | the TCXO on the TX synthesizer's rail (3V3_PLL_TX), the modulator on its own 5V0_TX regulator; the loop in the FPGA | architecture; bench |
| 25 | no lock detector | as row 21 | gateware |
| 26 | a narrow, lopsided capture window | FFT acquisition from anywhere the VCXO reaches (sim/lock) | gateware |
| 27 | an interferer drags the VCO | the loop's detector is the ADC's samples, filtered in the FPGA as narrow as wanted | gateware |
| 28 | the BER check's frame | rev A's gateware, fixed there | done (rev A) |
| 29 | the loop's state reaches the FPGA only through I2C | the ADC at 80 MS/s, the DAC8551 on SPI, the integrator's reset switch (U638) | done |
| 30 | the I comparator's duty-cycle distortion | thresholds per comparator from DACs; faster edges | done by design; bench |
| 31 | a carrier gap costs the lock | the FPGA holds the DAC on no carrier | gateware |
| 32 | decisions a fixed delay after the first comparator | the arms' pairs equal to 0.00 mm, faster edges; the settled decision | gateware |
| 33 | the windows are absolute voltages | the receive DSA on SPI and the RX log detector on telemetry: a level loop in the FPGA | gateware |
| 34 | I/Q MON were 1 k into a scope | the ADC is the monitor (constellation, edges); no analog monitor jacks (Prompt 52: no test jacks) | done by design |
| 35 | the TX saturated | linear: five levels per axis, the 5 x 5 corner at the PA's linear reach (DESIGN_NOTES 6) | done |
| 36 | the data check and the symbols share the windows | eight windows and a sign comparator, and the ADC for anything else | done; FSK not provided (declined) |
| 37 | nothing could reset a hung PYNQ | the carrier is the host now: its own reset; out of this board's reach | declined (the carrier's) |
| 38 | a second-order corner error | the operating points checked (S7: the amplifiers' common mode 2.93-3.34 V against 3.72 V) | bench |
| 48 | the corner error is dynamic, the loop's error in the arms | the loop's error path is the FPGA's, not the arms' | architecture |

## The design reviews (R1 to R5)

| # | rev A | rev B | state |
|---|---|---|---|
| R1 | the 5 V current through one 0.25 mm via and necks | heavy nets have widths of their own (gen/copper.py HEAVY); `tools/rail_drop.py` carries each part's current from the model along its copper and judges every track and via (IPC-2221, 10 C); `tools/widen_heavy.py` widens what is over where there is room. It found one on the shipped board: the FMC's 12 V into the eFuse through 2.6 mm of 0.15 mm (852 mA; widened to 0.35) | done |
| R2 | no decoupling within 2.5 mm of RF supply pins | `tools/pin_distance.py`, 5 mm for bypass parts; the demodulator's and the transmit detector's 100 pF moved beside their pins (1.4 to 1.6 mm, from 2.9 to 3.9). Every RF chip's smallest capacitor within 2.5 mm edge to edge (2.9 mm centre to centre at most); 45 of 73 chips within 1 mm (DESIGN_NOTES 19.4) | done |
| R3 | high outputs into an unpowered Zynq's clamps | the comparators' rails follow VADJ; translators with Ioff; the model's `_backpower` rule in every power state | done |
| R4 | the RF lines' corners; no anti-pads under wide RF pads | relief windows under RF pads (row 11); lines laid straight | done |
| R5 | no RC on the thresholds | 1 kohm and 1 uF at each threshold pin | done |

## Remote control (Q1 to Q11)

| # | rev A by hand | rev B | state |
|---|---|---|---|
| Q1 | the loop's sign jumpers | the loop in the FPGA; the analog fallback selected by LOOP_SEL from software | done |
| Q2 | the LNA on and off | the gain blocks have no enable pin; the receive DSA (31.75 dB) and the self-test switch cover the bench's question | declined |
| Q3 | the TX synthesizer's reference by jumper | REF_SEL from the expander (U660) | done |
| Q4 | TRIG IN's termination and path | no TRIG IN; detector inputs with their own termination | not applicable |
| Q5 | the demodulator's ADJ | ADJ open: its common mode sits inside the amplifiers' range (S7) | declined (not needed) |
| Q6 | comparator hysteresis | the TLV3801 has none to set; RC at the thresholds | not applicable |
| Q7 | loopback by cable | the self-test switch (SKY13370): the TX tap into the receiver or the TX detector | done |
| Q8 | analyzer and scope moved by hand | both log detectors and the ADC; no RF or analog monitor mux (Prompt 52) | declined |
| Q9 | the PYNQ's 5 V jumper | not applicable | not applicable |
| Q10 | DC levels by probe | 16 telemetry channels, ranked for operation and bring-up (Prompt 53) | done |
| Q11 | one current for the board | current monitors on both 12 V inputs and both mast feeds (the eFuses' ILM); not per rail | partly (declined per rail: space) |

## Unattended operation (U1 to U4)

| # | Jason's request | rev B | state |
|---|---|---|---|
| U1 | "LEDs to indicate lock status and signal strength with a bar of LEDs or something" | seven LEDs on the long edge, named on the silkscreen: power, both synthesizers' lock, the link (the carrier loop's state, set by the FPGA: on locked, blinking searching) and a three-step signal bar on the expander's spare lines (pointing a dish without a laptop) | done (gateware sets the link and the bar) |
| U2 | an ADC on I and Q into the FPGA | AD9251, 80 MS/s, both arms | done |
| U3 | the FPGA owns the slow ADC | the ADS7953 on the FPGA's SPI | done |
| U4 | a switch to dump the integrator | U638 across C636, from LOOP_HOLD | done |

## The last pass (rows 39 to 47, 49 to 72)

| # | rev A's finding, in short | rev B | state |
|---|---|---|---|
| 39 | a stronger carrier made QPSK decide wrong | a level loop (row 33) | gateware |
| 40 | QPSK's latency tail (chattering windows) | RC at the thresholds | done |
| 41 | two lock points with different levels | one lock point (the idle on +I) | architecture |
| 42 | 1 of 8 wanted | eight window comparators, five TX levels per axis | done |
| 43 | no selectivity after the LNA | cross-polarized dishes and a frequency plan 500 MHz apart; a place for a 400 MHz low-pass across each demodulator pair (C862, C872) | partly; channel filters declined (external, per link) |
| 44 | +20 dBm needed | the PA; RX IN's +16 dBm limit on its label (C7) | done |
| 45 | the carrier's clock for the verifiers | REF OUT, REF IN, 1 PPS in, the reference to the carrier's clock pins | done |
| 46 | software on the carrier's Linux | software | software |
| 47 | a second radio near the receiver | DESIGN_NOTES 19.3: 98 dB from TX ANT to RX ANT at 500 MHz apart, mostly the antennas' and an external channel filter's | budget done; system |
| 49 | the TX synthesizer reaches the receiver | separate synthesizer rails; cans (Prompt 52: clips where room); 19.3's target | done; cans dropped, no room (DESIGN_NOTES 19.3) |
| 50 | the antenna switch block's loss and leak | two antennas, no T/R switch | architecture |
| 51 | TX ANT's match | end launches by 3D field solve (23 dB return loss); the as-laid chain | done |
| 52 | the monitor couplers unmeasured | a resistive 1 k pick-off of known factor | done |
| 53 | out of band the chain collapses when driven | both gain blocks unconditionally stable in every one of the makers' files (each supply, -45/25/85 C): mu 1.22 or more over 3-6 GHz, over 1 from 20 MHz to 20 GHz (`sim/aslaid/stability.py`); the stages joined only by passive parts. **Corrected 2026-12-29:** the two receive stages are also joined through the rail that feeds them, and with 10 pF at their chokes the pair was not stable near 800 MHz (computed, `docs/DESIGN_NOTES.md` 19.21); 1 nF there cures it, and `sim/aslaid/rail_loop.py` is a gate | done, twice |
| 54 | the board's leaks have no requirement | DESIGN_NOTES 19.3: TX OUT to RX IN at least 100 dB at 500 MHz apart; muted, under -88 dBm at RX ANT at every carrier 4.9-6.0 GHz | done (a number); bench |
| 55 | a fast quiet TX mute | two antennas; the modulator's DSOP and the PA's enable; the baseband null | partly; bench |
| 56 | a held loop moves | the DAC holds the VCXO | architecture |
| 57 | the RX synthesizer modulates the TX carrier | separate rails and regulators | done by design; bench |
| 58 | withdrawn | | |
| 59 | a weak pilot locks on either side | no pilot: the loop locks to the idle | architecture |
| 60 | a false lock after events | row 26 | gateware |
| 61 | the decoder overruns above 500 kHz | gateware; faster edges | gateware |
| 62 | Q 10-1000 times worse than I | the two axes' drives alike (pairs equal to 0.00 mm) and linear | done by design; bench |
| 63 | the dish link stronger below 5.2 GHz | the TX flat over the band as laid; C5 at the low end | partly (C5) |
| 64 | WiFi in band | the frequency plan | firmware (the plan) |
| 65 | the sign comparator's dispersion | TLV3801: 2 ps over its common-mode range | done |
| 66 | the ladder's drive leaks into the other axis | separate drive networks per axis; the null calibrated with the drive on | bench |
| 67 | the loop's side after a gap | one lock point | architecture |
| 68 | 80 ns of gateware pipeline | the fast path (`gateware/fastpath.v`) | gateware |
| 69 | TRIG IN pairs only forward | not applicable (no TRIG IN) | not applicable |
| 70 | own TX events in own receiver at 200 MHz apart | the plan 500 MHz apart; 19.3's budget (98 dB together; the low-pass place gives 3 dB, left unfitted) | budget done; system |
| 71 | a narrow capture range | row 26 | gateware |
| 72 | the pin audit | the model's rules on every pin in every state | done |

## Open, from this table

- None. Row 49's shield cans were dropped on 2026-12-08: no can, not even 8 x 8 mm, stands round either
  synthesizer without its walls crossing parts (DESIGN_NOTES 19.3).
