# Time transfer on rev C: the assumptions checked

Four simulations of what rev C adds, an audit of README.md's rows on time transfer, and the six `t2_` figures of the tutorial.
Kinds of number: **M** measured, **S** data sheet, **X** simulated (script), **C** computed, **G** guess. No web page was used.
Nothing on the board has to change for time transfer. Three things need care on the bench: the clock's duty cycle, the leak while listening, the antenna's cable.

## What was found, most serious first

1. **The tone's two lines can vanish (bench).** The 21st and 23rd harmonics are zero at a duty cycle of 47.6 % and 47.8 % (or 52.4 %, 52.2 %): 95 and 87 ps off the middle of a 4 ns period (C). The sheets of the Si549, the LMK1D1204 and the NB7L1008 each allow 45 to 55 % (S), and nothing on the board corrects it. The gate's typical 49 % costs 2.0 and 2.5 dB; 48 % costs 12 and 18 dB. The chance that a line is 10 dB down or more is 0.1 % for a spread of 0.5 % rms, 8 % for 1 %, 22 % for 1.7 % (the spreads are G). Even 18 dB down, one second gives 0.07 to 0.15 ps. Measure both lines on every board. The transmit monitor uses the same comb.
2. **The leak while listening is larger than the plan's 0.04 and 0.13 ps.** Those need both stations at full power; the idle and the pilots are 11 dB lower, which alone makes it 3.5 times more. The mute's -53 dBm is a figure at 2.15 GHz (S); ordinary feedthrough is 20 dB worse at 5.8 GHz (S), and if the muted leak follows it (G) the error is 1.5 ps at 300 m and 5 ps at 1 km. See (iii).
3. **"Reflections cancel exactly" with one antenna and one carrier is not quite so.** An echo to and fro on the antenna's own cable meets the power amplifier when sending and the receiver when listening. With 14 dB return loss at the antenna and 10 dB at the amplifiers (both G) the marks move 22 ps rms with 0.3 m of cable, 18 ps with 1 m, 0.3 ps with 3 m; the carrier's phase 0.5 to 1 ps. It stays constant while cable and antenna stay. A calibration with a cable in place of the antennas misses it: calibrate with the antennas on.
4. **The monitor's data must be balanced, not only scrambled.** Random data add 0.1 ps in 1 s at 10 % pilots and 1.0 to 1.2 ps at 1 %.
5. **The station clock is good enough,** if B is steered at 20 Hz or faster.

## Audit of README.md's rows

| README.md | says | where it comes from | does rev C change it | reproduced here |
|---|---|---|---|---|
| between two timescales | 5 to 15 ps | G: a sum of guesses on calibration and temperature | the T/R switch is on the board; the cable's echo (3) is not in it | no script gives it |
| noise in 1 s | under 1 ps | X | no | yes: 0.05 to 0.07 ps for the marks |
| temperature | 1 to 3 ps/°C, transmit less receive | G, summed from a table of guesses | the tone can follow the receiver's part | table sums to -3.5 to +2.1 ps/°C; half of one module's change moves the clock: 0.5 to 1.5 ps/°C |
| reflections, two carriers, indoors | 5 to 15 ps | X, `multipath.py` | carriers 5.25 and 5.75 GHz | yes: dishes 5.5 median, 15.4 worst; horns 52 and 178 |
| the same, outdoors | 50 to 200 ps | X | same | yes: antennas 10 m high 79 median, 195 worst; 30 m 50 and 170; 3 m 0.3 and 25 |
| one mark at 38 dB | 14 ps (17 until the evening of 2026-12-28, with the plain poles) | X, `edge_timing.py` | the switches and four cables take 3 dB | yes: 14.3 ps; **19.2 ps** through the switches (35 dB) |
| marks averaged | 1.4 ps in 1 ms, 0.05 in 1 s | X | same | 1.4 and 0.045; 1.9 and 0.061 through the switches |
| frequency transfer | 0.1 to 0.4 ps rms | X, `servo.py` | a quieter station clock | yes: 0.37 quiet; 0.69 with sway, 0.72 in fades |
| clock comparison | 0.1 ps in 1 s, Allan 2e-13 | C | no | yes: 1.7e-13. "A few ps over hours" is G |
| a dropout of 1 s | up to 1 ns | X, from a guessed drift | not known for the Si549 | servo.py 1.38 ns at most; 0.85 ns from the drift alone |
| time stamp | 6 ps on a ZCU102, 12 on a Zynq-7000 (est.) | now **M** for the ZCU102: 4.6 to 5.4 ps, an edge at a random time 11.5 to 12.3 ps (`gateware/timing/nocard/BOARD_TEST.md`) | no | not run here; the Zynq-7000's 12 is G |
| 1 pps and 10 MHz at B | 5 to 10 ps/°C | G | no | not checked |

## The older scripts, run again

| script | time | do the documents' numbers come out |
|---|---|---|
| `ref_noise.py` | 0.7 s | the same as the stored JSON; docs/TIME_TRANSFER.md lines 221 and 222 say 0.39 and 0.22 ps, the script 0.42 and 0.24 |
| `edge_timing.py` | 1.9 s | nearly: 16.3 ps a mark (17), 38 at 30 dB (39). **Line 178's 54 ps between 5.3 and 5.8 GHz is now 25.5**; 200 ps over 5 to 6 GHz is 183. Its inputs in `sim/aslaid/out/` changed after its results were stored, so `sim/twtt/out/edge_timing.json` and its pictures are old |
| `multipath.py` | 62 s | yes, within 5 % (outdoors 87 and 199 ps for 84 and 202) |
| `servo.py` | 8.8 s | yes (0.39 for 0.40; 0.83 for 0.85) |

## (i) The station clock: `station_clock.py`

| | typical | worst |
|---|---|---|
| 250 MHz at the FPGA, 12 kHz to 20 MHz | 113 fs | 160 fs |
| CLK OUT jack, and the synthesizers' 125 MHz | 174 fs | 592 fs |
| 250 MHz at the FPGA, 20 Hz to 3 kHz | 255 fs | 370 fs |

- It adds 0.29 ps to a time stamp of 5 ps: not seen. On the carrier it brings 0.21 to 0.23°, the MAX2871 itself 0.56 to 0.60°; together 0.60 to 0.64° rms.
- Two station clocks steered together differ by 7.1 ps rms with a 1 Hz loop, 1.4 at 5 Hz, 0.39 at 20 Hz (0.25 to 1.0 for other slopes), 0.17 at 100 Hz.
- The synthesizers' flicker leaves 0.02 ps that does not average down.
- The plan gives no number for the jitter, so there is none to hold.
- Uncertain: below 100 Hz the oscillator's curve is extrapolated at -30 dB per decade (G). The sheet's table is for the smaller package. Its jitter holds with the I2C lines quiet, and steering uses them.

## (ii) The calibration tone: `tone.py`

| | plan | here |
|---|---|---|
| lines at the gate, typical edges | -27 and -29 dBm | -27.0 and -28.7: holds |
| with the slowest edges | -33 and -36 | -33.5 and -36.5: holds |
| at the receiver | -79 and -81 | **-83.7 and -85.3** at 50 % duty: the plan leaves out two switches (2.3 dB) and 91 mm of track (3.1 dB). Stray 0.03 to 0.04 pF across the pad's resistors (G) would bring it to about -79 |
| noise in 1 s | under 0.001 ps | 0.001 ps with the tone always on; **0.017 ps** as used, 5 % of the time with the converter's folding. Far below what is needed |
| the gate with temperature | 0.5 ps/°C (G) | 0.025 ps/°C from its sheet (S) |

## (iii) Taking turns: `tdd.py`

20 µs slots; the guard is the flight time, 220 ns for the switch and mute (S) and 50 ns of margin (G).

| | 8 m | 300 m | 1 km | 3 km |
|---|---|---|---|---|
| guard | 0.30 µs | 1.27 µs | 3.61 µs | 10.28 µs |
| time in use | 99 % | 94 % | 85 % | 66 % |
| one mark | 2.0 ps | 5.1 ps | 16.4 ps | 49.2 ps |
| marks over 1 s | not run | 0.003 ps | 0.010 ps | 0.033 ps |

(24 dBi dishes, 5 million marks a second while sending.) Taking turns adds 0.003 to 0.010 ps of noise a frame. Slots of 20 to 100 µs suit 1 km; 50 µs or more, 3 km. The mute's push on the synthesizer (7 to 16 ppb, M on rev A) costs at most 0.013 ps at 1 km in the order A B B A.

The leak, ps rms over its phase (twice that at most), at 300 m / 1 km:

| leak into the listening receiver | other station at full power | on its idle |
|---|---|---|
| the plan's arithmetic | 0.04 / 0.13 | |
| muted as at 2.15 GHz (S), switch 51 dB | 0.04 / 0.16 | 0.15 / 0.52 |
| muted, 20 dB worse at 5 GHz (G), 51 dB | 0.44 / 1.6 | **1.5 / 5.2** |
| the same, switch at its 40 dB minimum | 1.6 / 5.5 | 5.2 / 18 |
| not muted, not nulled, 51 dB | 2.1 / 7.3 | 6.9 / 24 |

The 20 dB was a guess. The modulator's own sheet has the curve (Figure 27, read off the plot on 2026-12-29): the muted leak is -51 dBm at 5.25 GHz and -45 at 5.8, 2 to 8 dB above the -53 dBm of the second row. At 5.8 GHz that makes 0.4 / 1.3 ps on the idle; the third row does not come true.

Without a board change: a receiver hears only its own leak during the flight time, so the gateware can measure it there and subtract it; and pilots can go out at more power than the idle.

## (iv) The transmit monitor: `monitor.py`

| | plan | here |
|---|---|---|
| signal at the mixer | 8 mV | 7.8 to 10.8 mV at 5.25 GHz, 6.5 to 9.0 at 5.75: holds. 1.4 to 2.0 mV with the slowest edges and least swing |
| converter's noise in 1 s | 0.02 ps at 10 % pilots, 0.2 at 1 % | 0.016 and 0.16: holds |
| data | "scramble, or count and correct" | scrambling alone leaves 0.1 and 1.0 to 1.2 ps: count and correct |
| works above | +17 dBm at the TX jack | the pilots reach +14.9 dBm there at the usual setting, so -8.8 dBm at the mixer against its -6 dBm minimum (S). The sheet's gain is flat to -12 dBm at 1.8 GHz; 5 GHz is not given. A bench risk |

- The mixer limits, so it follows a symbol's direction and not its size: docs/REVC_PLAN.md line 55 ("the comb line times the symbol") does not hold.
- With the idle's trim on, the Q pilots point at ±63°, not ±90°. `monitor()` in `gateware/bringup/sw/clfmc.py` assumes 90°: it reads off by up to 3.2° (1.7 ps), and a change reads 0.89 to 1.12 of itself. A software correction.
- The mixer's own 1/f noise is in no sheet. Its corner would have to be 268 kHz to matter.

## Figures: `figures.py`

`t2_precision_vs_averaging`, `t2_error_budget`, `t2_station_clock`, `t2_tone_comb`, `t2_tdd_slots`, `t2_state_of_art` in docs/tutorials/img; what each shows is in `figures.json`.
The state-of-art figure takes others' numbers from docs/TIME_TRANSFER.md section 14 and does not check them again. GPS is this project's estimate, the White Rabbit cable is its own measurement, and the published averaging times differ.

## To run

With `~/.local/micromamba/envs/em/bin/python`, in this order: `station_clock.py` (0.3 s), `tone.py` (1 s), `tdd.py` (57 s, 0.5 GB), `monitor.py` (0.2 s), `audit.py` (59 s), `figures.py` (about 10 s).
