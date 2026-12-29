# The transmit/receive switch's three lines in 3D

2026-12-28, `sim/field/tr_switch.py`. Everything here is computed; nothing is measured.

**The board as it now is: all three lines pass the 15 dB gate** used for the antenna jacks. In1 is cut away under eight pads of the parts on them (`tools/post_fixups.py`, step 3c):
C1616, C1617 and C1618 at both ends, R1720 and R1721 at the line's end.

| line, driven at its jack | 5.25 | 5.75 | 5.8 GHz | worst, 4.9 to 6.0 | jack to switch pad at 5.8 GHz |
|---|---|---|---|---|---|
| ANT (J1615) | 21.7 | 22.3 | 22.4 | **21.4** | -0.70 dB, 0.55 of it into the two pick-off resistors |
| TX IN | 25.8 | 23.7 | 23.6 | **23.6** | -0.07 dB |
| RX OUT | 26.6 | 21.4 | 21.0 | **19.9** | -0.08 dB |

Return loss in dB into the coax as meshed (48.3 to 48.5 ohm). Into 50 ohm at the port's plane the worst are 21.9, 21.6 and 18.7. The copper and laminate have no loss in the model.

- **Without the cuts the ANT line had about 13.5 dB**, short of the gate: the solid ground under those pads is the main cause in the model. TX IN and RX OUT were not solved without them.
- **A finer mesh gives the same**: the ANT line again with 6.3 million cells returns 21.5 dB at the worst instead of 21.4 (`ant_fine`, 2026-12-29).
- **The copper leaks less than the switch does.** All three lines in one model (`whole`, 10.1 million cells), the TX jack driven, the worst of 4.9 to 6.0 GHz:

| from the TX jack to | dB |
|---|---|
| the ANT jack | -56.4 |
| the RX jack | -59.9 |
| the switch's own RX pad | -64.2 |
| the switch's own ANT pad | -62.1 |
| the monitor's mixer, the tone's switch | -58.2, -72.6 |

The switch itself leaks -51 dB (typical, its data sheet). Were the two to add in step, TX to RX would be -48 dB. This run's energy had fallen by 27 dB when it was cut off, so these are good to 1 or 2 dB; the shield, the lids of the parts and what stands over the board are not in it.

What follows is how the ANT line's fault was found, on the board before the cuts.

## What was modelled

- The routed copper of all eight layers in a 17.5 x 14 mm window, the end-launch jack, and the parts as bodies: C1616, R1720 (1 kohm), R1721 (499 ohm), C1720, C1721.
- The switch is absent. Its ANT pad ends in 50 ohm to the paddle. The monitor's mixer input (U1720 pin 15) and the tone switch's output (U1683 pin 4) end in 50 ohm too.
- Steps of 0.09 mm at the switch's, mixer's and tone switch's pads and 0.15 mm elsewhere (`launch.py`'s usual mesh), 4.0 million cells. Copper and laminate have no loss.
- The model's plain 0.30 mm line comes out at 51.3 ohm, and the 2D solution is 50.6 (`sim/xsec_result.json`). It reflects less than -34 dB over 4.9 to 6.0 GHz, and so does one with a 45 degree piece (cases `check_*`).

## The ANT line, driven at the jack

Return loss, dB (case `ant` is the board as laid, `ant_relief` has In1 cut):

| case | reference | 5.25 | 5.75 | 5.8 GHz | worst, 4.9 to 6.0 |
|---|---|---|---|---|---|
| `ant` | the coax as meshed, 48.5 ohm | 13.6 | 13.4 | 13.3 | 13.2 |
| `ant` | 50 ohm, at the port's plane | 14.2 | 14.0 | 13.9 | 13.7 |
| `ant` | 50 ohm, at the board's edge | 13.8 | 13.8 | 13.8 | 13.7 |
| `ant_relief` | the coax as meshed, 48.5 ohm | 20.1 | 20.4 | 20.5 | 20.0 |
| `ant_relief` | 50 ohm, at the port's plane | 21.0 | 21.8 | 21.9 | 20.5 |
| `ant_relief` | 50 ohm, at the board's edge | 20.2 | 21.0 | 21.1 | 19.7 |
| `ant_fine`, `ant_noR` | | not solved | | | |

Through the line, dB at 5.25 / 5.75 / 5.8 GHz:

| case | jack to switch pad | to the monitor's mixer | to the tone's switch |
|---|---|---|---|
| `ant` | -0.79 / -0.81 / -0.81 | -21.3 / -21.4 / -21.4 | -25.0 / -25.0 / -25.0 |
| `ant_relief` | -0.69 / -0.70 / -0.70 | -20.7 / -20.6 / -20.6 | -24.2 / -24.0 / -24.0 |

From `tr_switch_result.json`, record cut at 1.0 ns. The line's own loss, some 0.3 dB (0.034 dB/mm at 5.8 GHz, `sim/aslaid/cascade.py`, over about 8 mm), comes on top of the jack-to-switch figures.

**Which reference.** The coax's dimensions give 49.1 ohm by the formula, and the steps of the mesh make it 48.5. The first row of each case is what the board reflects into a cable matched to the model's coax, and is the one to use. In 50 ohm the model's own coax error is added: up to 0.015 in |S11|, with a sign that depends on the plane. That moves the board as laid by 0.2 to 0.6 dB and never to 15 dB.

**The In1 cut-outs modelled**, x and y in mm in the design frame (the board's corner at 0, 0; add 25 to each for the KiCad file's coordinates). Each is the pad and 0.10 mm all round, `gen/copper.py`'s rule; In2 under all six is ground with no track:

| pad | x | y |
|---|---|---|
| C1616.1 | 205.01 to 205.77 | 33.84 to 34.66 |
| C1616.2 | 205.97 to 206.73 | 33.84 to 34.66 |
| R1720.1 | 206.88 to 207.72 | 34.37 to 35.11 |
| R1720.2 | 206.88 to 207.72 | 35.39 to 36.13 |
| R1721.1 | 206.88 to 207.72 | 33.39 to 34.13 |
| R1721.2 | 206.88 to 207.72 | 32.37 to 33.11 |

R1720.2 and R1721.2 are on the far side of the resistors. The board has the other four cut, not these two, and is as good (the table at the top).

**Where the 0.8 dB goes, as laid.** The mismatch takes 0.2 dB. The other 0.5 dB (11 % of the power) leaves by the two resistors: by hand, 549 and 1049 ohm across a matched 50 ohm line cost 0.6 dB and reflect -24 dB. So the resistors explain most of the loss, and their resistance alone does not explain the reflection.

**What reflects.** `launch.py`'s idealised launch of the same shape, with a centred line and no parts, has 29 to 31 dB at 5 to 6 GHz (cases `s55`, `s55_fine`), so the jack's shape is not the main cause. The solid In1 under the parts' pads is: C1300 and C1350 have it cut away, these parts have not. The 20 dB that is left was not taken apart. It has the resistors (-24 dB by themselves, by hand), the side branch to R1721, the line meeting the jack's pad 0.40 mm off its axis, and 6 ground vias beside the jack's pad where the board's antenna jacks have 18.

## How far to trust it

- **The runs do not die out.** They ring at 11.5 GHz (Q about 70, fitted to the late signal at the switch's pad, case `ant`). `model.py` notes a resonance of the jack on the board near 11.3 GHz; this is probably the same one, but no field picture was made. `ant` was stopped by hand at 1.33 ns, `ant_relief` ended by itself at 1.0 ns.
- **The ringing does not touch 5 to 6 GHz.** Cutting the record at 0.8 instead of 1.0 ns moves the return loss by 0.01 dB as laid and 0.02 dB with the relief.
- **The mesh was not checked on this line.** `ant_fine` was started and stopped after 3 minutes, before it gave anything. On the idealised launch the two meshes differ by 0.007 to 0.009 in |S11| from 5 to 6 GHz. The same change here would be 0.3 to 0.4 dB as laid and about 0.7 dB with the relief, less than either distance from 15 dB. That is an inference, not a test.
- The capacitor is a metal block and the solder mask on top of the copper is left out.

## The three launches' copper (read from the board, no solve)

The In1 to In6 voids and the In1 strip (0.30 to 0.55 mm from the edge) are those of J1300 and J1350, except that In5 at J1615 is open to 5.1 mm on the axis instead of 4.25. The TX line meets its pad 0.20 mm off axis, the RX line 0.10 mm. C1617 and C1618 also have solid In1 under their pads.

## What not to conclude

- Not that the board isolates by 60 dB: the switch's 51 dB (typical, 4 to 6 GHz, data sheet table 1) comes first, and only the TX jack was driven.
- Not that the link would have failed. 13.4 dB of return loss is 0.2 dB of mismatch loss, and the real switch is not the 50 ohm assumed here (18 dB typical return loss, on state, same table).

## To run it again

`ant`, `tx` and `rx` take about an hour each with two threads and 1 GB. Every run ends by itself at 1.0 ns and keeps its port records. `TR_BOARD=FILE` solves another board file; `keep_board` writes its numbers into
`tr_switch_result.json` under a name of your own. Not solved: `ant_noR`, the resistors' share of the reflection that is left.
