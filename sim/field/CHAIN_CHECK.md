# The circuit model against a 3D field solve: a plain line and one 0402 part

Everything here is **simulated or computed; nothing is measured**. 2026-12-28.

The two RF chains are predicted by a circuit simulation (`sim/aslaid/`): each track a transmission line, each pad a capacitor, each part its
maker's file. This checks two of its building blocks against openEMS, which solves the fields in the copper itself.
**The real chains' sections were set up but not solved**, so this does not say whether the chains' predictions are within 1 dB.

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

- The receive front (J1350 to U810) and the transmit output (U770 to J1300), on any mesh: `rx_*`, `tx_*` in the script. Their geometry was drawn
  and looked at, and the meshes build (3 to 6 million cells); they have never been run, so that part of the script is untested.
- The part over whole In1 on the 0.05 mm mesh.
- Shunt parts, branches, vias, the pads left empty, the jack together with what follows it. The jack alone is in `launch.py`.

## What the longer part does to the chains

[`chain_sens.py`](chain_sens.py), computed: each of the 18 series parts of the two paths gets the field solve's extra 0.075 pF a pad and 0.20 nH, and half
and one and a half times that.

| the extra, for every series part | receive at 5.8 GHz | worst short, receive | transmit at 5.8 GHz | worst short, transmit |
|---|---:|---:|---:|---:|
| none: the circuit model | 32.1 dB | 4.8 dB at 5.25 GHz | 33.9 dB | 2.9 dB at 5.15 GHz |
| half | 32.5 | 5.0 at 5.25 | 34.1 | 3.2 at 5.10 |
| **as the field solve has it** | **32.9** | **5.2 at 5.20** | **34.5** | **3.5 at 5.00** |
| one and a half times | 33.1 | 5.3 at 5.15 | 34.9 | 3.7 at 4.95 |

"Short" is against the makers' own circuits joined by plain line, over 4.9 to 6.0 GHz; 3.0 dB of the receive chain's is the pad put in on purpose. The gain
moves by -0.4 to +0.8 dB (receive) and -1.1 to +0.8 dB (transmit) across the band; its spread over the band goes from 1.0 to 1.3 dB and from 1.5 to
2.6 dB. **So the circuit model's gains are good to about 1 dB, as far as the length of its parts goes**, and the upper half of the band, where the link
runs, gets better. The values of one part on an ideal line stand here for all 18.

## What a reader must not conclude

- **Not that the chains are verified.** The 1 dB gate of `docs/SIMULATION_PLAN.md` is still checked by the circuit model alone.
- **Not that the errors stay small in every respect.** The section above moves the parts' length alone; the branches, the vias and the shunt parts keep the
  circuit model's values.
- **Not that the board needs a change.** Nothing here is a fault in the copper.
- **Not that the pad model should be fitted to these numbers** from one part on an ideal line.
- Nothing about a real board: no measurement is involved.

## To run it

    PY=~/.local/micromamba/envs/em/bin/python
    LIM="systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 nice -n 19"
    $LIM $PY sim/field/chain_check.py run line_90 line_70 line_50 part_relief_90 part_relief_70 part_relief_50 part_solid_90 --threads 6
    $LIM $PY sim/field/chain_check.py result

One drive took 1 to 2 minutes for the line and 1 to 21 minutes for the part, the longer ones on a heavily loaded machine.
