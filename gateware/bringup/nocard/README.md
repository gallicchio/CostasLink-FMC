# The bring-up gateware on a ZCU102 without a card

`../rtl/clfmc_core.v`, unchanged, on the real processor bus and real clocks, against a small stand-in for the card inside the FPGA (`card_emu.v`). No FMC pin, no transceiver, and not the
processor's PL0 clock. Simulated, and run on a ZCU102 on 2026-12-25: every step inside its limit.

| file | what |
|---|---|
| `card_emu.v`, `emu_tables.v` | the stand-in: a chain of 72 bits, the VCXO's converter, an attenuator, the ADC's chip number; a carrier that beats against the VCXO, with noise and phase noise |
| `nocard_core.v` | bus slave, core and stand-in, without vendor parts |
| `nocard_top.v`, `nocard.xdc`, `nocard_cdc.xdc`, `build.tcl` | the ZCU102: registers from CLK_125, the converter's 80 MHz from the USER_SI570's 300 MHz, the AXI port M_AXI_HPM0_LPD at 0x80000000. Everything goes to `build/zcu102_nocard/` |
| `nsim.cpp`, `build_sim.sh` | the simulator of all that but the top |
| `run_nocard.py` | the steps with their limits, against the simulator or a board: `preflight`, `load`, `run`, `dies`, `clean` |

**Measured on the board** (the stand-in takes the card's place, so these are numbers of the gateware, the bus and the program, not of the card):

| what | result |
|---|---|
| registers written and read back over the processor's bus | 12 000 words, 0 wrong |
| frames through the 72-bit chain; codes to the VCXO's converter | 300 and 204, 0 wrong |
| the watchdog takes TX_ENABLE low | 39 ms after the last feed at a setting of 40; and 1 s, the setting, after the carrier's program was killed outright; 3.2 s after the last word when the connection fell silent |
| the loop pulls in | from +150, -380 and +90 kHz; then 0.3 deg rms, 1.6 to 1.8 with 8 steps of noise and a walking phase |
| a walking phase | 4.98 to 5.05 deg rms left in four runs, 4.98 computed from the loop with its delay. This shows the loop's bandwidth to about -30 and +60 % |
| held for 600 s | 1.1 deg at most in 600 looks, no slip, 156 250 writes a second |
| the eight transmit pairs, the four corners | a quarter each; within 0.03 of their places |

**What the board found that the simulator had not:** while the loop is held, the VCXO stands on one code, up to 23 Hz off, and the point turns by 360 deg x beat x time held. Over 150 points held for
0.8 to 11 ms the slope was 0.998 of that, with 0.2 deg rms left over. `clfmc.py` waited for an answer over ssh after each write, about 0.9 ms in all. It now sends the whole step in one piece, with 50 us
for the card to settle: 0.55 deg rms and 1.6 at most over 720 points. The card has the same loop and the same program.

**What it does not show:** the card, any FMC pin, the ADC's timing at the pins, the card's I2C. `card_emu.v` has the same author as the gateware.
