# The circuit model against a 3D field solve: a plain line, one 0402 part, and both antenna stretches as laid

Everything here is **simulated or computed; nothing is measured**. 2026-12-28; the two stretches at the antenna jacks 2026-12-29.

The two RF chains are predicted by a circuit simulation (`sim/aslaid/`): each track a transmission line, each pad a capacitor, each part its
maker's file. This checks two of its building blocks and two of the board's own sections, RX jack to first amplifier and power amplifier to TX jack, against openEMS, which solves the
fields in the copper itself. **On both the two agree to 0.25 dB in what goes through, and the circuit is too hopeful about a good match:
where it says -29 dB, the field solve says -17.** So the circuit can promise a match down to about -19 dB and no further.

Script: [`chain_check.py`](chain_check.py). Every "field" and "circuit" number below is in [`chain_check_result.json`](chain_check_result.json).

## What was compared

- **Line:** 10 mm of the board's 0.30 mm line with 0.25 mm gaps, 0.21 mm above In1. One width only.
- **Part:** a 100 pF 0402 in the middle of that line, on 0.56 x 0.62 mm pads, taken from one pad's outer edge to the other's (1.52 mm). Once with
  the board's relief (In1 cut away 0.1 mm beyond each pad, `gen/copper.py`), once with In1 whole.
- **Meshes:** 0.09, 0.07 and 0.05 mm finest cell across the line. These are cell sizes, not line widths.
- Neither side has loss. Return loss is each piece alone between 50 ohm ends.

## Results

Finest mesh solved: 0.05 mm for the line and the relieved part, 0.07 mm for the part over whole In1.

| | circuit | field | field less circuit |
|---|---:|---:|---:|
| **Line**, impedance | 49.84 ohm | 51.41 ohm | +1.6 ohm |
| delay of 10 mm | 60.84 ps | 59.28 ps | -1.6 ps |
| return loss at 5.25 / 5.75 / 5.8 GHz | 50.5 / 51.5 / 51.6 dB | 31.8 / 32.6 / 32.7 dB | -18.7 / -18.9 / -18.9 dB |
| **Part over the relief**, capacitance per pad | 0.040 pF | 0.114 pF | +0.075 pF |
| series inductance | 0.290 nH | 0.491 nH | +0.20 nH |
| impedance of the piece, sqrt(L / 2C) | 60.5 ohm | 46.3 ohm | -14 ohm |
| delay | 4.88 ps | 10.68 ps | +5.8 ps |
| return loss at 5.25 / 5.75 / 5.8 GHz | 30.2 / 29.4 / 29.3 dB | 34.2 / 33.3 / 33.2 dB | +4.0 / +3.9 / +3.9 dB |
| **Part over whole In1**, capacitance per pad | 0.077 pF | 0.136 pF | +0.059 pF |
| series inductance | 0.290 nH | 0.378 nH | +0.09 nH |
| impedance of the piece, sqrt(L / 2C) | 43.4 ohm | 37.2 ohm | -6 ohm |
| delay | 6.76 ps | 10.57 ps | +3.8 ps |
| return loss at 5.25 / 5.75 / 5.8 GHz | 30.4 / 29.7 / 29.7 dB | 20.7 / 19.9 / 19.8 dB | -9.7 / -9.8 / -9.9 dB |

## What it shows

1. **The line is right to 3 %.** Return losses above 30 dB are tiny reflections: the 19 dB between the two is 0.002 dB of transmission.
2. **The relief window works.** In the field solve it takes one part's return loss from 20 to 33 dB at 5.8 GHz. The circuit model gives 29 to 30 dB
   either way, so it cannot show that benefit.
3. **The circuit model makes a series part too short**, by 5.8 ps over the relief: about 12 degrees at 5.8 GHz for each part. It leaves
   out the line's length under the pads and the part. One part's own mismatch loss is under 0.01 dB in both models over the relief; what the missing
   length can move is where the ripples between stages fall in frequency.
4. "About 0.08 pF a pad" (`docs/SIMULATION_PLAN.md` row 4) is the circuit's value over whole In1; over the board's relief it uses 0.040. The
   field values are larger partly because they include the 1.52 mm of line-like path itself: they are totals, not excess.

## The receive front as laid, in 3D

From the RX jack to the first amplifier's input pin: the board's own copper on all eight layers with its vias, the jack, and every part on the way,
once with the parts it had until 2026-12-29 (100 pF and 18 nH) and once with the ones that match it (1.5 pF and 2.7 nH, DESIGN_NOTES 19.23). Mesh 0.09 mm,
both ends driven. "Circuit" is `sim/aslaid`'s model with the same parts and, like the field solve, no loss in the copper.

| | 4.9 GHz | 5.25 | 5.8 | 6.0 |
|---|---:|---:|---:|---:|
| **new parts**, through: field / circuit (dB) | -0.34 / -0.25 | -0.37 / -0.26 | -0.43 / -0.28 | -0.46 / -0.29 |
| returned at the jack: field / circuit (dB) | -19.5 / -29.7 | -18.6 / -37.2 | **-16.8** / -28.9 | -16.0 / -25.6 |
| **old parts**, through: field / circuit (dB) | -0.58 / -0.48 | -0.67 / -0.55 | -0.84 / -0.68 | -0.91 / -0.73 |
| returned at the jack: field / circuit (dB) | -12.4 / -13.1 | -11.4 / -12.1 | **-9.9** / -10.7 | -9.5 / -10.3 |

- **The change does what it was made for.** The power returned at 5.8 GHz falls from 10 % to 2 %, and 0.4 dB more goes through.
- **The match is less deep than the circuit has it.** The two models differ by a small wave of 0.11 of the incident one, the same with the old parts and with
  the new. Beside an echo of 0.3 nobody sees it; beside one of 0.04 it is most of what is left. **So a return loss better than about 19 dB is not to be
  believed from the circuit alone.** The gate in `chains.py` asks 18 dB of this stretch, in the circuit model; the field solve gives 16 dB or better over 4.9 to 6.0 GHz.
- **What the antenna's cable sees is the amplifier behind the stretch, more than the stretch** (`chain_check.py card`): with every device in place the circuit gives -16.8 dB at 5.25 GHz and
  -11.0 at 5.8; with the solved stretch in it, -12.3 and -15.5. The worst of the two bands is 11 to 12 dB either way.
  Which frequency is the better one, neither model can say.
- Another value of either part was not looked for: the values step by 0.1 pF and 0.3 nH, the parts' own tolerance is as large, and the network analyzer will show the
  real board's match in a minute.

## The transmit output as laid, in 3D

From the power amplifier's output pin to the TX jack, solved in the same way: 134 x 259 x 111 cells, mesh 0.09 mm, both ends driven, the parts of today (C1300 1.5 pF). The old 100 pF was not solved here.

| | 4.9 GHz | 5.25 | 5.8 | 6.0 |
|---|---:|---:|---:|---:|
| through: field / circuit (dB) | -0.51 / -0.35 | -0.63 / -0.38 | **-0.41** / -0.45 | -0.46 / -0.48 |
| returned at the jack: field / circuit (dB) | -14.4 / -14.5 | -14.0 / -14.1 | **-15.4** / -13.2 | -15.9 / -12.8 |

- **It confirms the stretch**: 14 dB or better over 4.9 to 6.0 GHz, where the gate in `chains.py` asks 12, and the loss agrees to 0.25 dB.
- **The whole card's output is matched worse than the circuit says** (`chain_check.py card`, [`chain_card.json`](chain_card.json)). With the power amplifier behind the stretch the circuit gives -8.4 dB (5.15 to 5.35 GHz) and -10.4 (5.725 to 5.85);
  with the solved stretch in it, **-6.9 and -6.7**. The stretch sends back as little as before, but at another phase, and the amplifier's own 8 to 10 dB then adds to it and does not cancel. Which of the two the board will show is open: the difference is one of phase, and
  the amplifier's maker's file has its own.
- **What it costs:** a wave that the antenna returns meets this output and goes out again. With 14 dB at both antennas and 1 m of cable the copies come to at most -17.8 dB, where the circuit's figures gave -19.2 (`sim/concept/cable_echo.py`). The 3 x 3 grid stands that by itself, the 5 x 5
  does not and did not before; with thresholds set on received messages and silence after an answer neither notices it.
- **Neither solve changes a chain's gain by much** (`chain_check.py card`: the 3D stretch in place of the circuit's, with the same device at its end): the receive chain gains 0.0 to 0.5 dB over 4.9 to 6.0 GHz, +0.46 at 5.8; the transmit chain
  moves by -0.1 to +0.2 dB. So the gate's figures (4.5 and 2.6 dB short at the worst) stand, a little on the safe side.

## How sure

- **Mesh:** line, three meshes: 51.34, 51.34, 51.41 ohm and 59.24, 59.27, 59.28 ps. Relieved part, three meshes: 0.116, 0.112, 0.114 pF; 10.8, 10.5,
  10.7 ps; 33.0, 34.3, 33.2 dB at 5.8 GHz, so read it as 33 to 34. Whole In1, two meshes: 0.137, 0.136 pF; 19.9, 19.8 dB.
- **The line's impedance moved between models** although the line is the same: 52.8, 52.5 and 51.5 ohm in the part models (coarse to fine), because
  the part's own mesh lines displace the line's. Each solve is reduced with its own value.
- **Delay constant:** taken from the phase over 10 mm between the ports' true planes (eps_eff 3.16). openEMS's own estimate at the port, over 0.1 to
  0.2 mm, reads 3.42 to 3.45 and was not used; with it the relieved part would read 0.09 pF, 0.38 nH and 8.2 to 8.7 ps, and its return loss 32 to
  33 dB. The longer delay and the return loss survive either choice; the split into picofarads and nanohenries is good to about 25 %.
- **Left out:** the solder mask on top of the copper (it is in the gaps) in the field model; the circuit's line table has it. That is one likely
  reason for the line's 1.6 ohm; it was not tested.
- **The capacitor** is a plain metal block in the field solve and the maker's measured reactance in the circuit. Part of the inductance difference may
  be that, not the copper.
- **One drive only** for whole In1 at 0.07 mm: the second is supplied by the model's mirror symmetry. The same step on two cases that have both drives
  gives their result back to 0.001 dB.

## Not solved

- Either stretch on a finer mesh than 0.09 mm; the transmit output with its old 100 pF.
- The part over whole In1 on the 0.05 mm mesh.
- Shunt parts, branches, vias, the pads left empty, the jack together with what follows it. The jack alone is in `launch.py`.

## What the longer part does to the chains

[`chain_sens.py`](chain_sens.py), computed: each of the 18 series parts of the two paths gets the field solve's extra 0.075 pF a pad and 0.20 nH, and half
and one and a half times that.

| the extra, for every series part | receive at 5.8 GHz | worst short, receive | transmit at 5.8 GHz | worst short, transmit |
|---|---:|---:|---:|---:|
| none: the circuit model | 33.0 dB | 4.5 dB at 5.20 GHz | 34.2 dB | 2.6 dB at 5.10 GHz |
| half | 33.4 | 4.7 at 5.15 | 34.4 | 2.8 at 5.05 |
| **as the field solve has it** | **33.6** | **4.9 at 5.10** | **34.8** | **3.0 at 5.00** |
| one and a half times | 33.7 | 5.1 at 5.10 | 35.2 | 3.2 at 4.90 |

"Short" is against the makers' own circuits joined by plain line, over 4.9 to 6.0 GHz; 3.0 dB of the receive chain's is the pad put in on purpose. The gain
moves by -0.5 to +0.6 dB (receive) and -0.9 to +0.8 dB (transmit) across the band; its spread over the band goes from 0.6 to 1.3 dB and from 1.5 to
2.5 dB. **So the circuit model's gains are good to about 1 dB, as far as the length of its parts goes**, and the upper half of the band, where the link
runs, gets better. The values of one part on an ideal line stand here for all 18.

## What a reader must not conclude

- **Not that the chains are verified.** The 1 dB gate of `docs/SIMULATION_PLAN.md` is still checked by the circuit model; the field solves stand behind its two stretches at the jacks, not behind those between the amplifiers.
- **Not that the errors stay small in every respect.** The section above moves the parts' length alone; the branches, the vias and the shunt parts keep the
  circuit model's values.
- **Not that the board needs a change.** Nothing here is a fault in the copper.
- **Not that the pad model should be fitted to these numbers** from one part on an ideal line.
- Nothing about a real board: no measurement is involved.

## To run it

    PY=~/.local/micromamba/envs/em/bin/python
    LIM="systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 nice -n 19"
    $LIM $PY sim/field/chain_check.py run line_90 line_70 line_50 part_relief_90 part_relief_70 part_relief_50 part_solid_90 --threads 6
    $LIM $PY sim/field/chain_check.py run rx_90 rx_90_100p tx_90 --threads 5
    $LIM $PY sim/field/chain_check.py result
    $LIM $PY sim/field/chain_check.py card

One drive took 1 to 2 minutes for the line, 1 to 21 minutes for the part and up to an hour for a section of the board, the longer ones on a heavily
loaded machine.
