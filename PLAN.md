# CostasLink-FMC: the plan

One low-latency radio link on an FMC card, for quantum position verification: the successor to CostasLink-PYNQ-Z2
rev A. Started 2026-11-25. This file is the design's specification. Every agent building it works from it, and every
deviation is written back into it.

> **The board as built (2026-12-09).** This plan was written before the board was drawn (2026-11-25 to 12-01) and is
> kept for its reasons. The board is drawn, routed and checked (rev B, `hardware/`), and where it differs from what
> follows, `docs/DESIGN_NOTES.md` and the board govern. The differences, each with where it is decided:
> - **No filter bank, no limiter** before the LNA (two SP3T switches would cost 1.8 dB of noise figure for filters
>   not chosen; RX IN's limit is the LNA's own +16 dBm): DESIGN_NOTES 13, C7.
> - **No couplers**: a 1 kohm pick-off at each chain's end feeds its log detector (AD8317): DESIGN_NOTES 13.
> - **The self-test** is one absorptive switch that sends the transmit pick-off, 26 dB down, into a 1 kohm injection
>   at the LNA's input; it does not terminate the jacks: DESIGN_NOTES 13.
> - **The baseband low-pass (3.3)** is an unfitted place (2.2 pF across each demodulator pair): DESIGN_NOTES 13. **The arms' narrow
>   setting (3.4)** was one until 2026-12-28 (0.5 pF across each amplifier's feedback); those four places now hold their 0.5 pF, which halves the overshoot (DESIGN_NOTES 19.20).
> - **No shield cans**: no room on the routed board (DESIGN_NOTES 19.3, Jason's agreement in Prompt 52).
> - **A trigger cell's "on" and "off" lines are interlocked in the gateware** (section 5), not in hardware.
> - **The back face over the carrier carries chips** (about 410 of the 830 parts are on the back, the clock buffer and the
>   transmit reference's switch among them), not passives alone: DESIGN_NOTES 17.9, 18.5; `docs/ORDER_NOTES.md`.
> - **Power** (3.8), rev C: 1313 mA and 15.8 W from 12 V typical with everything on and the fan, 1.61 A with every part at
>   its maximum (`docs/MODEL_CHECKS.md`, `sim/budget_max.py`); as the radio alone about 1000 mA. About 15 W becomes heat on
>   the board. A fully used card runs from 12 V at its DC jack (DESIGN_NOTES 10.2), with a fan across it at 2 m/s or more, or
>   along it at 3 m/s or more (`docs/BRINGUP.md` section 2).
> - **A 12 V fan header** (J1400, Prompt 63), on at power-up and off from software: DESIGN_NOTES 19.5.
> - **Telemetry** (3.9) is one 16-channel ADS7953: DESIGN_NOTES 4, 13.
> - **The turnaround** is estimated at 11.9 ns (9.9 to 15.1) with the plain decision table and at about 13 ns with a settle
>   strobe of 1 ns (`docs/research/LATENCY_ESTIMATE.md`). Requirement 10 asks for 15 ns.

Where a number comes from: **measured** (rev A's `bringup/REVB.md` row or `BRINGUP_LOG.md` entry, in
~/pcbs/CostasLink-PYNQ-Z2), **map** (`docs/research/CARRIER_PIN_MAPS.md`, generated from the carriers' own files),
**standard** (`docs/research/FMC_FACTS.md`), **est** (an estimate to be replaced by a test in section 7).

The study behind it is `~/pcbs/CostasLink-PYNQ-Z2/docs/NEXT_BOARD_PLAN.md` (the constellation, the latency of
multi-level symbols, the carrier comparison, ten tests to run first). It is not repeated here.

## 1. Jason's decisions (2026-11-25; CLAUDE_CODE_CHAT.md prologue A, B and Prompts 1, 2)

| question | answer |
|---|---|
| architecture | **an FMC module with no FPGA**, one receiver and one transmitter; the FPGA is on the carrier. "Then a carrier would be a large board that would accept a Kria SOM and break it out into 3 FMC ports ... this seems like a reasonable plan" |
| carriers to test on | "I can test one or two on my ZCU102 board ... I think I have a second ZCU102, and I know that I have a spare ZC706 and ZedBoard to test these as links across the lab or even outside" |
| comparators | "I'd go with four comparators per axis" |
| detectors and triggers | on every module: "so that we could test those on the ZCU102 or other FMC-capable boards before investing in the carrier"; "4 outputs for the BME Pockels Driver and some number of inputs for APDs or SNSPDs" |
| the carrier loop | "Whatever would be best": closed in the FPGA, the analog loop fitted as the fallback |
| "no click" | may be the idle, "although there are often subtle security reasons for the protocol to be more explicit": both in gateware, explicit by default |
| the band | "be creative": the module stays at 3 to 6 GHz; another band is a converter at the mast (`docs/research/BANDS_AND_ANTENNAS.md`) |
| roof and lab | "some of these boards can go on the roof, right next to the antennas. For stations where there is quantum optics ... there needs to be a viable plan to get signals between the lab and the roof, which may be 10 or 20 meters ... latency needs to be minimized, so probably no transceivers and fiber optic connection": `docs/ROOF_AND_LAB.md` |
| synchronization | "Is there a way to get a 10 MHz GPSDO and 1pps in somewhere ... the network of verifiers needs to synchronize itself to the required QPV accuracy without trusting the prover": REF IN and PPS IN on every module; GPS for frequency and coarse time, two-way time transfer over verifier-to-verifier links for fine time (`docs/SYNCHRONIZATION.md`) |
| LEDs | "it would be good to be able to turn the LEDs off": one software switch for all of them (3.9) |
| rules | [ai-pcb-design](https://github.com/gallicchio/ai-pcb-design) (until 2026-12-22, ~/OpticsPCBs/CLAUDE_PCB.md), with new lessons written into it as they are learned |

## 2. What is reused, and from where

| from | what | how |
|---|---|---|
| ~/pcbs/CostasLink-PYNQ-Z2 (rev A, built, 15 days on the bench) | the generator (`gen/`: schematic sheets, parts, placement, router, board writer, RF launches), `tools/` (checks, renders, JLCPCB queries), `sim/` (budget, constellations, trajectories, the as-laid RF model), the gateware core and its test benches, the Python driver, link daemon, page and self-test | fork. The radio sheets carry over with the changes of section 3; the PYNQ header sheet is replaced by the FMC sheet |
| the same, `bringup/REVB.md` | 72 rows of what to change, R1-R5, Q1-Q11, U1-U4 | every row with what this board does and where, or why not: `docs/REVA_ROWS.md` |
| ~/pcbs/DroneChirp-TXR (2026-11) | the generator's later improvements: planned RF copper and arm placement, shield cans that JLCPCB places, fences checked from the built copper, the laminate-and-etch Monte Carlo | port the modules, not the pod |
| ~/OpticsPCBs/tools/pin_audit | the power-pin, pair-polarity and standard-connector audits | a board file for this module from the first schematic |
| ~/pcbs/ECP5-2ADC-2DAC (board A brought up) | experience of a dual pipeline ADC on an FPGA bus, and of a carry-chain time stamp (21 ps a code, measured) | the ADC's capture and the time stamp's calibration, as gateware |
| a colleague's SyzygyRadioBoard (reviewed six times, not yet built) | the level-shifter-and-agreeing-pulls scheme for defined power-up states on the Pockels lines; its reviews' findings on the BME driver | the ideas. Its detector inputs are logic buffers and are not copied |
| Analog Devices' FMC pin tables and Vivado's board files (on this machine) | where each FMC pin lands on the ZCU102, ZC706 and ZedBoard | `tools/fmc_carriers.py` reads both and compares them; neither is copied into the repository |
| open FMC designs (FMC_FACTS.md section 7) | CERN's FMC DIO 10i8o: fast comparators with DAC thresholds and LVDS to the FPGA at 1.8 and 2.5 V. A KiCad LPC template that JLCPCB has built. Analog Devices' EEPROM circuit and identity image | read before the detector sheet and the FMC sheet are drawn; the outline and footprint checked against them |

**Dropped from rev A:** the PYNQ header and its 200 ohm problem, the T/R switch, the two-bit ladders, the jumpers
(every one becomes a software setting), and the U.FL monitor jacks (MMCX or SMA: CLAUDE_PCB.md section 44).

**Kept, on a faster bus:** DACs still set every comparator threshold and every trim, and ADCs still measure the
board. What changes is how they are reached. Rev A's were I2C parts on a bus shared with everything else: a
threshold took about a millisecond to write, the one ADC read 860 samples a second, and the page, the link daemon
and the tests waited on each other for it (measured, REVB rows 29 and U3). Here the threshold and trim DACs are
serial (SPI) parts the FPGA writes in microseconds, a fast ADC watches I and Q (3.5), and **a slow multi-channel
ADC still reads the telemetry** (the loop's control voltage, the log detectors, the rails, the DACs' outputs), read
round-robin by the FPGA into registers (3.9).

## 3. The module

### 3.1 The FMC interface

**What the carriers allow (map).**

| site | fast bank | second bank | missing |
|---|---|---|---|
| ZCU102 J5 (HPC0) | LA00-16 and CLK0 on bank 66 | LA17-33 and CLK1 on bank 67 | none |
| ZCU102 J4 (HPC1) | LA00-16, LA22-25 and CLK0 on bank 65 | LA17-21 on bank 66; LA26-29 and CLK1 on bank 67 | **LA30-33 are not connected** |
| ZC706 J37 (HPC) | LA00-16 and CLK0 on bank 11 | LA17-33 and CLK1 on bank 13 | none |
| ZC706 J5 (LPC) | LA00-16 and CLK0 on bank 10 | LA17-33 and CLK1 on bank 12 | none |
| ZedBoard | LA00-16 and CLK0 on bank 34 | LA17-33 and CLK1 on bank 35 | none |

Three rules follow, and the pin plan obeys them:

1. **Each latency path stays inside one FPGA bank.** Rev A lost 3.5 to 4 ns to a path that crossed the die between
   banks (measured, REVB row 16). The challenge leg (window comparators in, outputs OUT0-OUT3 out) is on LA00-LA16;
   the answer leg (inputs IN0 and IN1 in, transmit pairs out) is on LA17-LA29. On the ZCU102's second site, which puts LA17-LA29
   in three banks, each axis's four transmit pairs are still in one bank. What the crossing costs where there is
   one is in `docs/research/FASTPATH_TIMING.md`.
2. **Nothing the module needs is on LA30-LA33.** A module on the ZCU102's second site does without what is there:
   inputs IN4 to IN6 and outputs OUT4 and OUT5 (D+2, Prompt 83; until then the ADC's low four bits and the
   detectors' qualifying thresholds).
3. **Clocks go on the clock pairs**: the recovered reference on CLK0_M2C, the ADC's data clock on CLK1_M2C.

**The pin plan** (60 of the 60 pins that every site has). The table itself is `gen/fmc_pins.py`, which checks these
rules on all five sites and writes `docs/INTERFACES.md` and a constraint file for each site; all its checks pass:

| group | signals | pins | where |
|---|---|---|---|
| window comparators | IW1-IW4, QW1-QW4, LVDS, module to carrier | 16 | LA00-LA16 |
| sign of I | SGN_I, LVDS | 2 | LA00-LA16 |
| single-ended outputs | OUT0-OUT3, carrier to module | 4 | LA06, LA10 |
| ADC, top eight bits | D4-D11, both channels multiplexed on one bus | 8 | LA11-LA14 |
| single-threshold inputs (IN2 is the 1 pps) | IN2, IN3, LVDS | 4 | LA15, LA16 |
| | | **34 = all of LA00-LA16** | |
| single-threshold inputs | IN0, IN1, LVDS | 4 | LA17, LA18 |
| transmit drive | TXI0-3, TXQ0-3, **LVDS pairs**, carrier to module (3.4) | 16 | LA17-LA29 |
| serial bus and chip-select strobe (the select's address comes from an I2C expander) | SCLK, MOSI, MISO, CS_STROBE | 4 | LA17-LA29 |
| loop and transmit | LOOP_HOLD, TX_ENABLE | 2 | LA17-LA29 |
| | | **26 = all of LA17-LA29** | |
| the station's reference: REF IN, the TCXO, the recovered VCXO or the station clock's 125 MHz, chosen by software | LVDS | pair | CLK0_M2C |
| ADC data clock | | pair (one leg used) | CLK1_M2C |
| single-threshold inputs | IN4-IN6, LVDS | 6 | LA30-LA32 |
| single-ended outputs | OUT4, OUT5 | 2 | LA33 |

The ADC's lines in the comparators' bank are inputs to the FPGA: they add no switching outputs to it.

* The slow devices behind the serial bus: two synthesizers, the two step attenuators, three 8-channel DACs, the
  VCXO's DAC, the fast ADC's configuration, the telemetry ADC. The I/O expanders for the static settings (the
  integrator's reset among them) and the sensors are on the module's I2C segment, the identity EEPROM on the FMC's
  own I2C (DESIGN_NOTES.md 4).
* **One pin was in dispute and is settled**: on ZCU102 J4, LA18 lands on balls Y8 / Y7 by Analog Devices' table and
  AB9 / AC9 by Vivado's board file. The board's schematic (rev 1.0) and UG1182 (table 3-50) both say Y8 / Y7.
  AMD's note 68050 explains the other answer: it is where the pin was on **revision D** boards. So the constraint
  files here are generated from the checked map, never from a board file.
* **The ZCU102's revision changes four pairs.** Between revision D and 1.0, LA01 and LA09 changed places on both
  sites, LA18 and LA26 changed places on J5, and LA18 moved on J4 (note 68050). Each stays in its bank, and this
  plan uses none of them as a clock, so the module does not care; the constraint file does. Jason's board's
  revision is `docs/TO_FETCH.md` item 1.

**Voltage.** The module's I/O runs at whatever VADJ the carrier gives, **1.8 V or 2.5 V**.

* The ZCU102's FMC banks are HP banks: its VADJ is 1.2, 1.5 or 1.8 V. The ZC706's and ZedBoard's are HR banks, which
  terminate an LVDS input on the chip only at 2.5 V; the ZC706's VADJ is fixed at 2.5 V and the ZedBoard's is set
  by a jumper (FMC_FACTS.md sections 3 and 6). The comparators' 1.2 V common mode is inside every bank's input
  range.
* The comparators' LVDS outputs do not depend on VADJ. Everything that does (the ADC's output drivers, the serial
  parts, the transmit drive's levels) is specified at both voltages in the power-pin audit, at each rail's tolerance.
* The transmit level is set by the LVDS drivers' own swing, not by VADJ (3.4). It differs between FPGA families
  (a level is about 117 mV at the modulator from a ZCU102 and 144 mV from a ZC706, by the makers' models), and the
  transmit attenuator makes it up. Calibrated by the self-test loopback, never assumed.
* **The module's own supplies do not depend on VADJ.** A carrier that leaves VADJ off for a card whose EEPROM it
  cannot read must still find a module that powers up, answers on I2C and can be given its identity.

**Power, identity, presence** (standard: FMC_FACTS.md sections 2, 3 and 6; the budget is in 3.8).

* **Limits:** 12 V at 1 A, 3.3 V at 3 A, VADJ at 2 A, the auxiliary 3.3 V at 20 mA, and 10 W for a module.
* 12 V feeds every rail of the module, through two buck converters and an LDO for each rail; the carrier's 3.3 V
  is not used for power (`docs/DESIGN_NOTES.md` section 1). **The regulators do not wait for the carrier's
  power-good line.** On a ZCU102 that line is the VADJ regulator's, and it stays low for a
  card whose EEPROM is blank. The module does not read it (PG_C2M is left open, `gen/blocks.py`; this line said it
  did until 2026-12-16, Kimi K3.1 Pro's MC-06): the rails that need the carrier follow VADJ itself (CMP_EN, R281 /
  R282), and the transmitter and triggers rest off until software enables them (DESIGN_NOTES 2.4).
* **A blank EEPROM gives 0 V of VADJ on a ZCU102.** JLCPCB fits the EEPROM blank, so the first power-up of every
  module is in that state, and the module must be writable in it:
  - the EEPROM is a 24C02 on the auxiliary 3.3 V alone, address pins from GA1 and GA0 (GA1 to A0, GA0 to A1),
    nothing else on that rail;
  - its image is built by a script here from one table and written through the carrier's I2C (on a ZCU102, a file
    under `/sys/bus/i2c/devices/`), then the carrier is power-cycled;
  - the VADJ record says 1.8 V nominal with a range that reaches 2.5 V; the ZC706 and ZedBoard do not read it.
* The module has no JTAG device: TDI is joined to TDO, and PRSNT_M2C_L is grounded.
* **Only CLK0_M2C, CLK1_M2C and LA00 are clock-capable on all five sites**, which is why the two clocks are where
  they are and nothing else is treated as a clock.

### 3.2 Mechanics

* **Single width, drawn at 68.5 mm.** Two modules must sit side by side on a ZCU102, whose two sites are 70.0 mm
  apart if they follow the standard (inferred; not published). That leaves a millimetre, so the board is drawn half
  a millimetre under the standard's 69.0 and **no jack or part may overhang a long edge**.
* **The connector end follows the standard exactly** (FMC_FACTS.md section 4): the connector's centre 8.9 mm from
  the rear edge, the mounting holes at their four places, grounded. The outline and the connector's place are
  checked against a KiCad template that JLCPCB has built and against CERN's files.
* **Length is free beyond the carrier's edge.** The ZCU102's sites are on its edge with the modules pointing
  outward, so the RF runs in a line away from the connector and overhangs the edge on its own standoffs, with the
  antenna jacks at the far end.
* **Parts go on the outer face.** The face toward the carrier is allowed 4.7 mm, and the carrier is allowed 4.7 mm
  under it, but the ZCU102 has parts that broke that for the FMCOMMS5. Over the carrier, the inner face carries
  nothing taller than a passive. The standard's limit for the outer face (about 1.3 mm of parts) is for cards in a
  rack and is not kept: cans and jacks stand on it.
* **The connector's paste apertures are Samtec's, 0.89 mm on a 0.15 mm stencil**, larger than the pads. KiCad's
  footprint has pad-sized ones, so the generator overrides them and the release gate measures them.
* **The ZCU102 decides the outline.** A double-width FMCOMMS5 does not fit Jason's board without spacers. Before
  the outline is drawn, the tall parts beside and between J5 and J4 are measured on the board itself
  (`docs/TO_FETCH.md` item 1). CLAUDE_PCB.md section 36 has the rule: read the carrier's own mechanics, not the
  standard's width.
* **Layers:** eight since 2026-11-26, on JLCPCB's JLC08161H-7628 (F.Cu parts and 50 ohm lines, In1 ground, In2
  signals, In3 ground, In4 the supplies, In5 signals, In6 ground, B.Cu parts and signals; signal tracks 0.10 mm with
  0.10 mm between them; DESIGN_NOTES.md 17.5, `gen/stack.py`), with ground on layer 2 under every RF and baseband line, on the stack-up whose launches and
  lines are solved again for this board (CLAUDE_PCB.md section 14: a new stack or connector means the launch study
  is run again).
* **Cans** over the receive chain, each synthesizer and the detector front end, of the kind JLCPCB places.
* **Jacks:** SMA for everything a cable reaches in service (two antennas, seven inputs with the 1 pps, six outputs,
  reference in and out): seventeen. MMCX for the bench monitors. With 68.5 mm of width and nothing past the long
  edges, where they go is the floorplan's first question. Since D+2 (Prompt 83) the thirteen inputs and outputs
  stand vertical, 16 mm apart at least: five inputs and the six outputs in two rows, and IN2 (the 1 pps) and IN3
  along the receive side's edge. The board is **168 mm long** (it was 120 mm): `docs/IO_OPTIONS.md` "Version 1".

### 3.3 The radio

Receive, from the jack: DC feed and static drain; limiter; a three-position filter bank (two sub-bands and a through
path, the filters chosen when the frequencies are); LNA; step attenuator; gain; a coupler to a log detector;
demodulator; a low-pass on each baseband output.

Transmit, to the jack: the drive networks; modulator; gain; PA; a coupler to a log detector and to the self-test
path; DC feed and static drain.

| part | rev A | here | why |
|---|---|---|---|
| modulator, demodulator, synthesizers, attenuator | ADL5375, ADL5380, 2 x MAX2871, PE43711 | **kept** | they work; $98 a radio; on JLCPCB's shelf |
| LNA and its input | SKY65404-31, with a 0.5 pF shunt on a 4 mm branch | **PMA3-83LN+** (0.5 to 8 GHz, matched to 50 ohm inside), so there is no input network to lay out wrong | the branch cost 20 to 30 dB at 5.8 GHz (measured, rows 8, 13); `docs/research/PARTS_SURVEY.md` |
| gain blocks | ADL5611, poorly matched at 5.8 GHz, 0402 pads over ground | **the PMA3-83LN+ again** (20.0 dB and a noise figure of 1.8 dB at 5.8 GHz; its stability factor stays above 1 from 0.02 to 20 GHz by its S-parameter file); the SKY65017-70LF is conditionally stable from 4.0 to 5.7 GHz by its own file and is not used; ground voided under the pads; fewer DC blocks | rows 11, 53; `gen/parts/a/` |
| PA | none: +3.8 dBm at 5.8 GHz | +20 dBm peak, linear to the 5 x 5 grid's corner, 11 dB above the idle. **PMA3-83MP+** (0.4 to 8 GHz): the WiFi front end chosen on 2026-11-02 (QPF4519) has no stock at JLCPCB, and a wide-band amplifier does not tie the module to the WiFi bands. Its data sheet: +26.2 dBm at 1 dB of compression at 5.8 GHz and 24.4 at 5.0 (the maker's data view, 8 V, 25 C), so the peak is 5.3 and 3.6 dB under it; **8 V** at 144 mA (175 at most, which at 8 V is its 1.4 W absolute maximum), from its own LDO on the 12 V bus | rows 6, 35, 44; `docs/ROOF_AND_LAB.md` requirement 4; PARTS_SURVEY.md; `gen/parts/a/pma3_83mp.json` |
| transmit level | fixed by resistors | **a step attenuator after the modulator** (a second PE43711: 0.25 dB steps, and at its greatest attenuation at power-up), then the PMA3-83LN+ as driver, then the PA: transmit power is a setting | DESIGN_NOTES.md 6.4 |
| supplies | one 5 V island under both chains | a 5 V island per chain, each choke bypassed on its own pad | row 10 |
| synthesizer outputs | second outputs outside the RF net class, pull-ups on stubs | every output a planned line, pull-ups at the pins; the synthesizers apart and under cans | rows 4, 12, 49, 57 |
| baseband after the demodulator | 390 MHz wide into the arms | a low-pass of about 400 MHz | the board's own transmitter 200 MHz away was decided as a reply (measured, row 70) |
| antenna switch | HMC536 | **none** | two antennas, or one two-port dish, per link |
| at each antenna jack | a 6.8 nH shunt to ground | a DC feed: switched, current-limited, measured; the static drain through it | a mast amplifier or converter powered up the coax |
| self-test | cables and pads by hand | switches that join the transmit coupler to the receive input through a pad, and that terminate both jacks | REVB Q7; the board reads its own transmitted constellation |

**The band.** 4.9 to 6.0 GHz flat, with nothing but the filter bank and the PA that would stop it working from
3.3 GHz. The parts are chosen in the parts survey against JLCPCB's stock on that day, with prices
(CLAUDE_PCB.md section 39).

### 3.4 The baseband and the comparators

* **Arms.** One fully differential amplifier per axis, its bandwidth switched between about 100 and 250 MHz, each
  output through 22 ohm to its comparators (the amplifier's sheet asks it for a capacitive load; DESIGN_NOTES.md 13). Every
  common mode comes from one buffered mid-point (rows 17, 59). The amplifier is chosen after test 1 has found why
  rev A's edge is twice its model: until then the THS4541 is the baseline and a faster part the alternative.
* **Eight window comparators**, four on each axis, at -1.5, -0.5, +0.5 and +1.5 steps about the idle: the two upper
  ones on one leg of the arm and the two lower on the other, so all eight thresholds are voltages of one sign.
  **One sign comparator** on I for bit streams. LVDS outputs straight to the connector.
  - **TLV3801** (225 ps; its delay moves 5 to 15 ps with overdrive, where the TLV3604's moves 350 ps). On 3.3 V
    its inputs must sit between 1.5 and 3.3 V, so the arms' outputs are centred at 2.4 V. 2 mV of hysteresis is
    built in and fixed. The reasons and the figures: DESIGN_NOTES.md section 7.
  - An RC at each threshold pin.
* **Thresholds and trims** from three 8-channel, 12-bit serial DACs (DAC60508 on 5 V: 1.2 mV a step over 5 V,
  0.6 mV over 2.5 V; its 16-bit sibling fits the same footprint at twice the price): eight windows, the sign
  comparator's offset, four detector thresholds, the arms' offsets, and the transmit drive's four trims.
* **Calibration: each window comparator's own threshold DAC is swept, comparator by comparator** (2026-12-28). The windows sit on one
  leg each, and the legs' common level differs by about 21 mV (one sd, simulated) from board to board; the ADC reads the
  difference of the legs and cannot see it, and one sweep shared by all does not find each window. The steps:
  `docs/BRINGUP.md` section 2.
* **The transmit drive.** Four equal **LVDS pairs** per axis, their P legs joined on the module through 68 ohm
  each and their N legs likewise: five levels, differential by construction, set by the drivers' own regulated
  swing and not by VADJ, and no step can pass through a wrong level whatever the pairs' skew. A divider brings
  each joined node to the modulator's 0.5 V bias; DAC channels add the offset that puts the idle carrier on +I and
  null the carrier leak. By the FPGA maker's driver models the five levels are straight to 0.5 % and no leg carries
  more than 7 mA (`sim/tx_drive.py`, `docs/research/TX_DRIVE.md`: a model, not a measurement). Rev A's
  single-ended drive leaked 15 % of one axis into the other (measured, row 66); whether this removes it is test 8.
  The same copper can be populated as complementary CMOS lines or as rev A's single-ended drive
  (DESIGN_NOTES.md section 6).

### 3.5 The loops

* **ADC:** a dual converter at 80 MS/s with 500 MHz or more of input bandwidth and a multiplexed bus that works at
  1.8 and 2.5 V, on its own crystal oscillator. First choice the AD9251-80 (14 bits, of which the top 12 are
  wired; 393 at JLCPCB, where its 12-bit sibling has one), to check against its data sheet. Its clock is deliberately
  unrelated to everything else: with each sample tagged by its time since the last event, the unrelated clock is
  what fills in the edge (NEXT_BOARD_PLAN.md section 6).
* **The carrier loop in the FPGA**: the idle's Q driven to zero through a 16-bit DAC on the VCXO.
* **The analog loop, fitted**: rev A's integrator, with a reset switch across its capacitor (REVB U4) and its
  reference on the same mid-point as the arms. An analog switch chooses which loop drives the VCXO.
* **Level:** the FPGA steps the attenuator from the ADC's idle level. A log detector after the LNA reads the antenna
  locked or not, and drives a signal bar.

### 3.6 Inputs and outputs

Version 1 is option D+2 of `docs/IO_OPTIONS.md` (Prompt 83): seven single-threshold inputs and six single-ended
outputs. Four inputs and four outputs reach the FPGA on every site; IN4 to IN6, OUT4 and OUT5 not on ZCU102 J4.

**Seven single-threshold inputs** (IN2 is the 1 pps by convention). SMA; DC coupled; clamped; -2 to +5 V at the
jack. Two 24.9 ohm in series, a FET at their foot set by firmware: 50 ohm to ground, or a high impedance. One
TLV3801 on each, on +2.5 and -2.5 V so that a pulse below ground is inside its range, its threshold from a DAC.
Its hysteresis is set on the board, 10 mV at the pins (20 mV at the jack, terminated) as fitted; firmware adds a
hold-off after each edge. Two inputs of a pair can be linked by a second pair of FETs. The values wait for scope
captures of the real detectors (`docs/TO_FETCH.md` item 5); DESIGN_NOTES.md section 8.

**Six single-ended outputs.** SMA; each drives 50 ohm cable of 20 m and more to 3 V or more at the far end. Low at
power-up and while the FPGA is unconfigured, by pulls that agree on both sides of the driver. The "on" and "off"
lines of a cell are interlocked in the gateware (section 5), not in hardware. Fitted: an SN74AXC1T45 from VADJ to
3.3 V, then an LMG1025 (2.6 ns, about 4.5 V into 50 ohm) through 2 ohm; the LMG1025's input may need 2.6 V to read
high, which no FPGA pin here gives. The two faster ways in DESIGN_NOTES.md section 9 stay on paper until the BME
driver's own delay and edge requirement are measured (item 6). For an input that does not terminate the cable,
the 2 ohm becomes 47 ohm at assembly (`docs/OPTICS_IO.md`).

### 3.7 Clocks

A 25 MHz TCXO for the transmit synthesizer and a 25 MHz VCXO, steered by the loop, for the receive synthesizer, as on
rev A. Added for synchronization (`docs/SYNCHRONIZATION.md`):

* **REF IN**, an SMA jack for a GPSDO's 10 MHz (or 25 MHz), squared up on the module: a sine of +7 to +13 dBm, or
  3.3 V logic from a 50 ohm source such as a Leo Bodnar LBE-1420 or LBE-1421 (Jason, Prompt 35). Since D+2 its
  front end is a single-threshold input's (3.6) whose output stays on the module, in the clock tree. From software
  it can replace the TCXO as the transmit synthesizer's reference.
* **A multiplexer** sends REF IN, the TCXO or the recovered VCXO to the carrier's clock pair, so the FPGA and every
  time stamp can run on GPS frequency.
* **The 1 pps** comes in on a single-threshold input, IN2 by convention (3.6; until D+2 it had a jack and a buffer of
  its own).
* **REF OUT**, an SMA jack with the chosen reference, for the next module and for other instruments. A pulse per
  second can leave on a trigger jack.

The reference's copper is kept away from the transmit baseband (measured, row 5: -38 dBc sidebands).

### 3.8 Power

The tree is `docs/DESIGN_NOTES.md` section 10 and is in the model: the 12 V bus from the FMC or the jack through
an eFuse each; a 5.5 V and a 3.8 V buck converter at a fixed 1.66 MHz; an LDO for each of three 5 V rails, five
3.3 V rails, 1.8 V and +2.5 V; the PA's 8 V from its own LDO on the bus; -2.5 V from a charge pump. **The model's
own budget** (`docs/MODEL_CHECKS.md`, typical data-sheet currents): **1313 mA at 12 V, 15.8 W** for rev C with everything on
and the fan on J1400 (1233 mA without it; as the radio alone about 1000 mA; rev B was 974 mA and 11.7 W); 1.61 A with every part at its
maximum and the fan (`sim/budget_max.py`); against the FMC's 1 A and the standard's 10 W for a module. What that means and what is done about it: DESIGN_NOTES.md 10.2.

Rev A drew 1.37 A at 5 V with everything on (measured), 6.9 W.

* **The heat.** About 15 W is dissipated on rev C's board with everything on. The standard's 10 W is an allowance for a card in a rack, and no carrier enforces it. The hot
  parts (the PA, the demodulator, the regulators) go on the half of the board that overhangs the carrier in free
  air, each on copper with vias through to the far side (rev A's demodulator ran 75 to 79 C without them: REVB
  row 3); their temperatures are read by the board; and requirement 15 is tested with the board at full power.
* **A mast unit's 0.4 A at 12 V does not fit beside the radio on the FMC's 12 V pins.** **An auxiliary DC jack**
  feeds the mast switch, and can feed the whole module: off a carrier, and on a ZedBoard, whose 3.3 V regulator gives
  3 A to the entire board.

### 3.9 Housekeeping

Every setting from software and read back; a slow multi-channel ADC for the analog telemetry (the loop's control
voltage, both log detectors, the rails, the DACs' outputs), read round-robin by the FPGA; a current monitor on each
rail; temperature at the PA, the demodulator and the oscillators; a multiplexed test jack; LEDs for lock,
searching, no carrier and interference; a signal bar that works before any gateware is loaded (REVB U1, Q1 to Q11).

**Every LED can be turned off** (Jason, Prompt 3: "In an optics lab, it would be good to be able to turn the LEDs
off"). All the LEDs and the signal bar take their current through one switch, set from software and readable back.
They are on at power-up, since that is when they are needed, and dim (rev A's were too bright: REVB row 7). A
carrier such as the ZCU102 has dozens of LEDs of its own that this does not reach: a cloth over the carrier is
still needed there, and the module at least adds nothing to it.

## 4. Requirements as numbers

Each is a bring-up test. Rev A's figure is beside it where there is one.

| # | requirement | target | rev A, measured |
|---|---|---|---|
| 1 | received edge at the comparators, 10 to 90 %, wide setting, two modules cabled | 4 ns or less | 11.5 to 15.8 ns |
| 2 | transmit linearity: every point of the 5 x 5 grid within 5 % of the grid's extent of its place, at full power | 5 % | saturated: every point at one amplitude |
| 3 | one axis's drive appearing on the other | 2 % or less | 15 % |
| 4 | I and Q steps at the receiver | within 0.5 dB | Q half of I at one level |
| 5 | the module's own transmitter in its own receive channel, carriers 500 MHz apart | under the receiver's noise. **The card alone does not do it:** 69 to 71 dB between its own jacks' stretches leave the transmitter some 30 dB over the noise at 1 km, and no filter outside mends that (computed). For decisions alone the 3 x 3 grid is well served and the 5 x 5 wants 74 dB at 1 km; for clean measurements the directions go in turn | every event decided as a reply at 200 MHz apart |
| 6 | level at the receive jack over which it locks and decodes without a hand | a peak of -57 dBm (3 x 3 grid; -53 for the 5 x 5) to -3 dBm, the top with the attenuator up. The idle held within 1 dB from a peak of about -27 dBm up; below that the attenuator is at 0 dB and the grid shrinks with the signal (computed, `sim/circuit/NOTES.md`; until 2026-12-28 the target said -75) | clean within about 6 dB of its setup level |
| 7 | the loop | one lock point; locked within 0.1 s of a carrier appearing; no false lock in 1,000 trials | two points; false locks; 2 to 3 s by software |
| 8 | transmit power at the jack, 5.8 GHz, peak, linear | +20 dBm | +3.8 dBm |
| 9 | receive gain across 4.9 to 6.0 GHz | within 2 dB of flat | 30 dB short at 5.8 GHz |
| 10 | receive jack to transmit jack, clockless, 1 of 8, on a ZCU102 | 15 ns or less (est 11.9; about 13 with a settle strobe of 1 ns) | 20.4 to 25 ns at 1 of 4 |
| 11 | receive jack to output jack (OUT0-OUT3), 1 of 8 | 12 ns or less (est 13 to 14 with the 5 V drivers fitted: **missed by 1 to 2 ns**; the ZCU102's own wires take 3 of them, measured 2026-12-29) | no outputs |
| 12 | input jack (IN0, IN1) to transmit jack | 8 ns or less (est 9, the same 3 ns in it: **missed by 1**) | no inputs |
| 13 | time stamp of any edge | 50 ps rms or better | 1.25 ns samples |
| 14 | trigger at the far end of 20 m of foam coax into 50 ohm | 3 V or more, edge under 4 ns, no pulse at power-up | |
| 15 | unattended, with every trim automatic | -20 to +60 C | trimmed at one temperature |
| 16 | two verifiers' clock offset by two-way transfer over one link, against a cable of known delay | known to 200 ps, with the path delay checked each second | not built: REF OUT into TRIG IN was the plan |
| 17 | every LED and the signal bar off from software | no light | none could be turned off |

Requirements 1, 10, 11 and 12 are estimates until tests 1 and 2 of section 7 replace them. The estimates'
pieces are in `docs/research/LATENCY_ESTIMATE.md`.

## 5. Gateware and software

* **Targets, in order:** the ZedBoard (rev A's chip family, so the first port is small), then the ZCU102 (where the
  latency numbers are taken), then the ZC706. One core, a top level and a constraint file per site, the constraint
  files generated from `build/fmc_carriers.json`.
* **Kept from rev A:** the register map and bus, the serial masters, the synthesizer start-up, the sequence
  generators and checkers, the capture buffer, the event engines, the Morse identification, their test benches.
* **New:** the unary transmit mapper; the grid decoder with a settle strobe made from delay elements instead of
  clock periods (**needed on the 5 x 5 grid**: 1.6 ns with the idle 25 dB over the noise, 1.0 ns at 38 dB, for one wrong decision in 1e9, simulated;
  the 3 x 3 can do without it while the comparators' paths match to 0.3 ns. `gateware/fastpath/settle.v`, written and simulated after routing:
  `docs/research/FASTPATH_TIMING.md`); the sweep that calibrates each window (3.4); the ADC's capture and the equivalent-time store; the carrier loop, the level loop and the
  threshold tracker; the time stamps; the detector and trigger logic with its interlock and its two answer modes;
  the EEPROM writer.
* **The driver** keeps rev A's bus class, so the link daemon, the page and the self-test move with it. A simulated
  board runs every bring-up step before a real one has power (CLAUDE_PCB.md sections 30 to 32).

## 6. Stations and first experiments

`docs/ROOF_AND_LAB.md`: boards without optics at the antennas; the prover and verifier 0 in the lab with two foam
coax per link.

1. One module answering itself through its self-test path, on the ZedBoard.
2. Two modules as a link across the lab: a ZCU102 and the ZC706.
3. A prover on the ZCU102 with a detector and a Pockels cell, one verifier.
4. Two modules on the ZCU102: a two-verifier prover.
5. Our own carrier, for a third radio at the prover and for a box on a roof.

## 7. Before the schematic: what gates what

| gate | settles | blocks |
|---|---|---|
| test 1 (NEXT_BOARD_PLAN.md section 10): where rev A's edge goes | the arm's amplifier, the comparator, requirement 1 | 3.4 |
| test 8: the axis leak, the Q step, the I x Q term | the transmit drive's topology; whether 5 x 5 is reachable | 3.4 |
| test 7: the centred grid with a strong pilot, the loop as a plain phase lock | the loop's primary form | 3.5 |
| test 2: pin to pin on the ZCU102, ZC706 and the ECP5 board | requirements 10 to 12; the later carrier's FPGA | nothing on the module |
| TO_FETCH 1: the ZCU102's clearances | the outline | 3.2, placement |
| TO_FETCH 5, 6: detector pulses, the BME driver | the detector front end, the trigger driver | 3.6 |
| the parts survey at JLCPCB (LNA, PA, gain, filters, DACs, ADC, comparators, the FMC connector) | every "candidate" above, with price and stock | the schematic |

The schematic of everything not gated (the FMC sheet, power, synthesizers, housekeeping) can start now.

## 8. Order of work

1. **This plan, the FMC facts, the carriers' maps** (done 2026-11-25).
2. **The parts survey** and the power budget (first pass done 2026-11-25: `docs/research/PARTS_SURVEY.md`; the
   budget now comes from the model, `docs/MODEL_CHECKS.md`; the
   interface table `gen/fmc_pins.py` with its checks and constraint files). Next in this step: each chosen part's
   data sheet into `datasheets/`, and its figures into the survey and the budget.
3. **The circuit as a model** (`docs/METHOD.md`): the FMC, power, synthesizer and housekeeping blocks, each
   checked by the model's rules in every power state and drawn as a sheet that KiCad reads back (the FMC block
   done 2026-11-25).
4. **The gated sheets** as their tests come in.
5. **Outline, floorplan, placement; planned RF and baseband copper; the as-laid model; DRC.**
6. **The author's review, then outside reviews** (`design-reviews/DESIGN_REVIEW_PROMPT.md`: each
   reviewer's report, scripts and copy of the project in its own folder under `design-reviews/`).
7. **Release; two or three boards.**
8. **Gateware on a simulated board in parallel from step 3.**

## 9. If the boards came back dead, the likely causes

| cause | what guards against it |
|---|---|
| The FMC connector's footprint mirrored, or its rows in the wrong order | check 3 of CLAUDE_PCB.md run from the placed pads against Samtec's drawing and against a known-good FMC card's files; a paper print of the board's connector end laid on the ZCU102 before the order |
| The module collides with the carrier | TO_FETCH item 1; a card-stock mock-up of the outline on the real boards |
| VADJ stays off, or comes up at a voltage the module's parts cannot take | the module's supplies independent of VADJ; every VADJ-fed pin audited at 1.8 and 2.5 V; the EEPROM image generated and written by script |
| LVDS inputs unterminated on a carrier | the constraint files generated per site with the termination the bank allows; stated per carrier in FMC_FACTS.md |
| A supply pin at the wrong voltage, a pair swapped | the pin audit, as scripts that fail the build |
| The RF repeats rev A's layout faults | matching, bias and bypass parts anchored by hand and the distance measured by the build; the as-laid model run before the order, not after |
| The digital loop does not lock | the analog loop is fitted |
| The transmit drive's levels are wrong | the offset and reference come from DACs; the self-test path measures every point |
| The Samtec connector's joints | Samtec's own paste apertures (3.2); JLCPCB's X-ray inspection ordered for it; the connector is on JLCPCB's shelf (C2830435), so nothing is consigned. Samtec recommends nitrogen reflow, and whether JLCPCB uses it is not known: ask before the order |
| The module never gets VADJ on the ZCU102 | 3.1: the EEPROM on the auxiliary supply, written by script through the carrier, and the SCUI program as the manual way |
| A second module does not fit beside the first | 3.2: 68.5 mm, nothing past the long edges; two outlines cut from card and tried on the board |

## 10. Open

* Which REVB rows are not applied, and why: listed in `docs/REVA_ROWS.md` (2026-12-02).
* **Ten ADL5380 demodulators in stock at JLCPCB** on 2026-11-25; none on 2026-12-08. Buy or source them before the
  design depends on a date (PARTS_SURVEY.md section 1; `docs/ORDER_NOTES.md`). Still none on 2026-12-10.
* The PA: 54 PMA3-83MP+ in stock at JLCPCB on 2026-11-25, 13 on 2026-12-10. Buy before the design depends on a date.
* The module's name on its silkscreen and in its EEPROM: CostasLink-FMC, rev B (settled; `docs/FRU_EEPROM.md`).
* Whether the repository is the agent's alone to commit to: it is under git, github.com/gallicchio/CostasLink-FMC
  (settled).
