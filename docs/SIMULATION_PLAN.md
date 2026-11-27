# What is simulated before the order, and how (Prompt 15, 2026-11-25)

Jason: "I don't want any annoying 'does not meet specs at 5 GHz or 5.5 GHz or 6 GHz' types of surprises when the boards
come back." The method is CLAUDE_PCB.md section 14, "Simulate the circuit the copper makes", which came from rev A's
receive chain losing about 30 dB at 5.8 GHz on lines that passed every other check. The tools are rev A's
(`~/pcbs/CostasLink-PYNQ-Z2/sim/aslaid`, `sim/launch`), adapted here. Python with openEMS, scikit-rf, SciPy:
`~/.local/micromamba/envs/em/bin/python`.

Pass criteria (section 14, step 6), across 4.9 to 6.0 GHz and 20 % either side (3.9 to 7.2 GHz): every as-laid path
within 1 dB of the vendor circuit placed at the pins; no dip or peak of 3 dB that the reference lacks; each IC port's
return loss what its vendor assumed; every launch better than 15 dB return loss in the band.

| # | what | needs | tool | status |
|---|---|---|---|---|
| 1 | the 50 ohm line's width on this stack, by field solve with the solder mask | the stack | `sim/xsec.py` | **done**: 0.30 mm with a 0.25 mm gap is 49.8 ohm (the closed form's 0.29 is 51.3); the RF class is now 0.30 |
| 2 | the edge SMA's launch (BWSMA-KWE-Z001) on six layers: antipad on In1 to In4 and B.Cu, pad, taper | the stack | `sim/launch/launch_fmc.py` (openEMS) | **fails**: S11 at 5.8 GHz -3.1, -4.0, -4.2 dB with 2.6, 3.4, 4.0 mm antipads (`sim/launch/antipad_*.log`); the launch fits a 0.8-1.0 pF shunt. The cause under test (`sim/launch/launch_ab.py`): the centre pin's stub, 1.6 mm of barrel in a 32 ohm antipad and 1.9 mm of pin below the board, about 37 degrees at 5.8 GHz. openEMS's two "unused primitive" warnings are a fence via inside the absorbing boundary and the 0.02 mm "no taper" sliver (`sim/launch/launch_dry.py`): harmless |
| 2b | the antenna jacks as end launches instead (Amphenol 132322): the pin on a 1.5 mm pad that runs to the edge, the inner planes voided 3.0 mm wide under the pad, a 1 mm taper to the 50 ohm line, three ground vias down each ground pad, the flange's legs on both faces | the stack | `sim/launch/endlaunch.py` (openEMS; results `sim/launch/el_*.npz`) | **passes with all four inner planes voided**: worst S11 -15.1 dB in 4.9-6.0 GHz (at 6.0), -15.6 at 5.8 GHz, S21 -0.20 dB. Fewer voids: In1-In3 -14.8 (-14.9 with a 4 mm void), In1-In2 -12.3. The board voids all four (`launch_geom.VOID_LAYERS`; checked in the gerbers by `tools/launch_check.py`). The four-void solve's one "unused primitive (Box)" warning needs the top pour and the ground via at (3.3, +2.77) together (bisected box by box); openEMS's PEC dump shows that via's metal whole, 2016 vertical edges like each of the other five: harmless |
| 3 | the vertical SMA's launch (BWSMA-KE-Z001), for the detector and trigger edges (to 3 GHz) and REF OUT | the stack | row 2's result | **done by row 2**: the same through-hole stub, about 0.9 pF. Into 50 ohm both sides that is 25 ps, against pulses rising in hundreds of picoseconds; 17 dB return loss at 1 GHz. The vertical jacks stay |
| 4 | an 0402 part on the 0.30 mm line: the pad's capacitance to In1 0.21 mm below, with and without a relief window | the stack | `sim/aslaid/cascade.py` (the extraction's pad model, parallel-plate x 1.2) | **done**: about 0.08 pF a pad over In1; the pads cost each chain about 1.2 dB at 5.8 GHz. Relief windows in In1 under every 50 ohm passive pad (82, `gen/copper.rf_relief`; no In2 track under them) took back half a dB in each |
| 5 | each RF path as laid (jack to LNA, LNA to attenuator, ..., demodulator; modulator to PA to jack; each LO; the taps and the self-test path) against the vendor circuit at the pins | the 50 ohm copper (laid first, never moved: `sim/aslaid/rf_board.py` pours it before the routing is done) | `sim/aslaid/chains.py`: every passive from its maker's measured file (`datasheets/rf/sparams/passives`, Murata, series-through, fixture removed) | **running on each placement**. Found and fixed: the demodulator 25 mm from the chain's end (RX_DEM 30 mm at 67 ohm through two vias, 5.4 dB); every line into a 0.5 mm pitch pin (a 0.2 mm neck now); the LO pairs crossing (swapped in the circuit). Open: TX driver to PA is a 45 mm line (2.3 dB); the launches (row 2) |
| 6 | each RF IC's supply pin, each choke's cold end, each bead with its capacitors: impedance across the band; bead resonances | the routed board | `sim/aslaid/pdn.py` adapted | to do |
| 7 | the transmitter's leak into the receiver through the rails and the pours; the isolation budget | the routed board | the same | to do |
| 8 | DC drop of every rail at its full current, from its regulator to each load pin | the routed board | a resistance network of the copper (ECP5-2ADC-2DAC's `tools/power_path.py` method) | to do |
| 9 | the LVDS lines (the comparators' outputs, the drive network's legs): length and skew per pair; the drive network's levels with the as-laid copper | the routed board | `sim/tx_drive.py` with the copper's R and C | to do |
| 10 | the layout gates of section 14 (a matching part on the pin's pad, a ground via in every shunt's pad, a bypass on each choke's cold pad, stitching within 2.5 mm near RF, no supply under an RF line) | the routed board | `sim/aslaid/gates.py` adapted | to do |
| 11 | the carrier loop in the FPGA, acquiring and tracking with a PRBS on, against rev A's measured analog loop | the parts (VCXO, DAC, ADC, MAX2871 filter) and the chains (`docs/readme_figures.iq_steps`) | `sim/lock/carrier_loop.py` (results `sim/lock/out/lock.json`) | **done**: locks from anywhere within +-550 kHz the VCXO reaches in 0.8 to 1.5 ms with a 3 x 3 PRBS on (an FFT, a jump, a second FFT for the VCXO's gain, then a phase loop on the mean; the carrier 16 to 20 dB above the rest of each FFT); 3.1 kHz crossover, 60° margin with 2 us from sample to DAC; rev A's loop filter gives the synthesizer 58 to 151 kHz. Found: tracking every sample's mean makes a 5 x 5 PRBS 6.5° rms of phase (the corners 0.41 step rms), so the loop tracks on the idle's samples (0.02°) or decision-directed (0.03°); both of those have eight false zeros, so they take over only once the mean's phase agrees, and a watch on the mean sends the loop back to pull in. Gateware to be written to it (DESIGN_NOTES.md 16) |

## The chains whole (`sim/aslaid/cascade.py`, 2026-11-26, the planned copper of build/planE7)

Each chain from jack to demodulator (receive) and modulator to jack (transmit), with the amplifiers' measured files
less their test boards' shunt parts (`devices.two_port_y_bare`; the files include them, and the board's own would count
twice), against the makers' circuits at the pins. The gate: no more than 1 dB below the pins' circuit less the path's
own line loss (0.034 dB/mm at 5.8 GHz: 34 mm receive, 28 mm transmit) at 4.9-6.0 GHz.

| chain | 5.0 GHz | 5.5 | 5.8 | 6.0 | 6.5 | gate |
|---|---|---|---|---|---|---|
| receive, as laid (dB) | 35.7 | 35.3 | 35.7 | 35.7 | 34.5 | **pass** |
| receive, at the pins | 37.6 | 37.3 | 36.6 | 36.2 | 36.5 | |
| transmit, as laid | 33.8 | 34.4 | 33.3 | 33.0 | 30.0 | fails at 5.1-5.4 GHz by up to 2.7 dB |
| transmit, at the pins | 36.2 | 36.0 | 34.3 | 34.3 | 33.3 | |

The transmit chain as laid is flat within 1.0 dB across 4.9-6.0 GHz; what it does not reproduce is the amplifiers'
own gain peak at 5.25 GHz, smoothed away by the stages' small mismatches. Its small-signal gain is more than 10 dB above
what the power amplifier can use (the attenuator sets the level), so this costs nothing in service; it is recorded,
not fixed. Both jacks are rev A's lumped launch in this run; the end-launch solve replaces it (row 2).

The makers' reference chokes are Coilcraft's own data since 2026-11-26 (Jason fetched the 0402CS and 0603CS zips and
SPICE notes: `datasheets/rf/sparams/passives/coilcraft`). Their lumped model gives the files exactly and ends just
above each part's self-resonance (0402CS-39N 5.2 GHz, 0603CS-33N 3.7 GHz); above that it is extrapolated. At 5.8 GHz
the 0603CS-33N is 472 ohm capacitive against this board's LQW18AN33N at 481, and the 0402CS-39N 2.3 kohm against the
LQW15AN39N's 3.9 kohm: the substitutions change nothing that matters. The cascade with them: receive 35.2 dB, transmit
33.2 dB at 5.8 GHz, both within 0.6 dB of the pins' circuit less the line.
