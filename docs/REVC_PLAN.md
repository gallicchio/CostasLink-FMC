# Rev C: what is decided before the schematic (option D)

2026-12-26. Nothing here is drawn or tried. *Computed*, *data sheet* and *guess* are marked. The reasons behind option D are in `TIME_TRANSFER_OPTIONS.md`, sections 3, 4 and 10. Rev B stays frozen in `mfg/revB-potential-release-2026-12-26/`.

## 1. Pins: three lines change their use, none is added

| FMC line | rev B | rev C | cost |
|---|---|---|---|
| CLK1_M2C_N (G3) | held low by R101 | **Si549 bus clock**, slow edges, a resistor in series | none: it is a plain pin on all five carrier connectors (`build/fmc_carriers.json`) |
| LA11_P (H16) | ADC_D4, the ADC's lowest bit used | **Si549 bus data** | the ADC has 7 bits instead of 8. A phase that stands still at half of full scale: 0.4 ps at the worst place instead of 0.2 (computed) |
| LA20_N (G22) | LOOP_HOLD | **TX_ON**: transmit when high, receive and mute when low | none: LOOP_HOLD, a slow line for the fallback loop, moves to U1202 P17 |

- GBTCLK0_M2C (D4, D5) was open and carries the second clock. The ZCU102 has capacitors of its own there. This card has them too, because not every carrier must have them.
- The notes put TX_ON on LA11_P and the bus data on LA20_N. Exchanged here: LA20_N already goes through a channel of U400 to 3.3 V, which is what TX_ON needs.
- TX_ON at rest is low, so a card whose FPGA is not loaded does not transmit. **Gateware written for rev B must hold it high.** On a rev B card the same line is LOOP_HOLD and must be low: gateware has to know the revision.
- The clean CLK and PPS outputs take their data from OUT4 and OUT5 (LA33). OUT0 to OUT3 would also reach connector J4 of the ZCU102, which has no LA33, but a tap on them is a change to the fast path. **So the two clean jacks do not work on J4**, and each shares its pattern with its 5 V jack.

## 2. The clock tree

```
Si549 250 MHz --> LMK1D1204 --> GBTCLK0_M2C (FPGA)
VCXO 25 MHz ----> (select)  --> flip-flop clocks, in a chain: divide-by-2, CLK, PPS
                            --> tone gate (own switched supply) --> pad --> R801 at the receive end

divide-by-2 (125 MHz) --> LMK00105 --> transmit mux, receive mux, REF OUT mux
CLK flip-flop (D = OUT4) --> LMK00105 --> CLK OUT jack, and a separate output to the watch
PPS flip-flop (D = OUT5) --> LMK00105, outputs joined --> PPS OUT jack, and a separate output to the watch

transmit synthesizer <-- TCXO | REF IN | VCXO | 125 MHz
REF OUT              <-- TCXO | REF IN | VCXO | 125 MHz
receive synthesizer  <-- VCXO (rest) | 125 MHz (one-carrier mode)
CLK0_M2C (FPGA)      <-- TCXO | REF IN, as in rev B
```

- **125 MHz to the synthesizers, not 250:** the MAX2871 takes 210 MHz at most (data sheet). Its R = 5 makes 25 MHz, and 5.25 and 5.75 GHz are whole multiples of 25 MHz: 210 and 230.
- **Which 25 MHz edge a synthesizer locks to does not matter at those carriers,** because 125 MHz edges are a whole number of carrier cycles apart (42 and 46). Nor does the divide-by-2's start: 4 ns is 21 and 23 cycles (computed).
- **A reference that is not in use is stopped at its source,** not only deselected. A leak of one reference into another is multiplied by the synthesizer's 210 to 232: 46 to 47 dB (computed). The selectors are logic multiplexers with drive, one set for each destination, not shared passive switches.
- **Everything new is off at power-up,** and the selects rest at rev B's choices.

## 3. Transmit, receive and the outputs

- **T/R switch on three jacks of its own.** The fast path does not pass it. Control is TX_ON.
- **Mute:** the modulator's DSOP pin gets NOT (TX_EN AND TX_ON). Nothing is added to the RF chain. Off in 100 ns, on in 220 ns, 84 dB down (data sheet, typical); the carrier that leaks past an ADL5375 is not measured here.
- **The outputs leave the transmitter's inhibit.** OUT0 to OUT3 share an enable; OUT4 and OUT5 have one each, off at rest. At 125 MHz a 5 V driver would lose about 0.8 W (computed), so OUT4's stays off while CLK OUT is used.
- **IRIG-B:** the DC form goes out at 5 V on any OUT jack and in at any IN jack with its threshold. The AM form can be read by a threshold. **There is no AM output.**

## 4. New parts

JLCPCB, asked 2026-12-26 09:02 to 09:12 Pacific with `tools/jlc_api.py`. *Free* is what is not held for others.

| part | code | places | stock (free) | price at 2 |
|---|---|---|---|---|
| Si549, 250 MHz, LVDS, 3.3 V | consigned | 1 | - | see CONSIGNMENT.md |
| LMK1D1204RGTR | C2985730 | 1 | 224 | $5.27 (at 20) |
| MC100EP52DG | C603229 | 3 | 52 (33) | $9.86 |
| LMK00105SQX | C962537 | 3 | 451 (438) | $5.08 |
| NB7L1008MNTXG, the tone gate | C899920 | 1 | 33 (33) | $10.71 |
| PE42423B-Z, T/R switch | C2654718 | 1 | 3963 (3946) | $6.48 |
| 74LVC1G157GW, 2:1 | C135822 | 7 | 6626 (6469) | $0.22 (at 20) |
| SN74LVC1G34, SN74LVC1G00, PCA9306, TMP1075, TCA9555 | | | over 10,000 each but TCA9555 (not asked today) | under $0.40 |

- **T/R switch:** the PE42423 has 41 dB at 5.8 GHz and settles in 0.5 us (data sheet, typical). The HMC8038 has about 60 dB, but its maker's site did not answer and no data sheet was read. The transmitter is muted in receive as well, so 41 dB is enough.
- **Tone gate:** 45 ps edges (data sheet, typical), 265 mA. It is switched off by its supply.

## 5. What each fitting does

| fitted | what works |
|---|---|
| **D complete** | all of the above |
| **D without the tone** (gate, its supply switch, pad) | everything but the calibration tone |
| **C** (also without Si549, flip-flops and their buffers) | references from TCXO, REF IN or VCXO; VCXO on GBTCLK0; T/R, mute, OUT0 to IN2, thermometers. No 125 MHz, no clean jacks |
| **no new part at all** | works as rev B only if the reference multiplexers and the mute gate stay: they replaced U660 and stand in the transmitter's lines. These two groups are therefore fitted always |

## 6. Power

Rev B's worst case is 974 mA of the FMC's 1000 mA at 12 V (computed). The station clock and the tone add about 600 mA at 3.3 V, some 215 mA at 12 V (guess, from the data sheets' typical currents). **D at full transmit power therefore needs the DC jack.** In rev B's mode the new rail is off and the draw is as before.

## 7. Where it goes

- The antenna jacks J1300 and J1350 stay at the front edge, so the fast path keeps its copper.
- Between them a tongue, about 41 mm wide and 30 to 50 mm long, carries the new clocks, the CLK, PPS and T/R jacks.
- REF IN (J650), REF OUT (J670) and the DC jack (J350) stand in the tongue's way. They become vertical ones near their present places.
- The old copper is kept and only the changed nets are routed again. `tools/fastpath_same.py` will compare the fast path with rev B's, net for net.
