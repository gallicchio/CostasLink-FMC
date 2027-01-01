# The bring-up gateware, its PC program, and a simulated board to run them against

For the first evening with a CostasLink-FMC rev C on a ZedBoard. No board exists yet: **everything here has run against a simulated board only.** The gateware is the
one the bitstream is built from; the PC program is the one that will be used at the bench.

| folder | what |
|---|---|
| `rtl/` | the gateware: registers, one serial engine for the module's eight selects, counters and pulses for the jacks, clock counters, the converter's captures, the carrier loop. The register map is at the head of `clfmc_core.v` |
| `sw/clfmc.py` | the PC's program: steps with what was read, what it should be, and on a fault the parts to look at |
| `sw/clfmc_io.c` | the small program on the carrier's Linux that the PC's starts over ssh. The simulator is compiled from the same file |
| `zedboard/` | the build for the ZedBoard (Vivado 2022.1 or 2024.1, a free licence is enough) |
| `zcu102/` | the build for the ZCU102, connector J5 (HPC0), VADJ 1.8 V (Vivado 2022.1, with a licence for the xczu9eg) |
| `nocard/` | the same core on a ZCU102 without the card, against a stand-in inside the FPGA; what it showed on the board |
| `sim/` | the simulated board (`board.h`), wired from KiCad's netlist by `prepare.py` |
| `tb/` | `test_board.py`: does it work, also at the corners. `test_faults.py`: is a wrong board noticed |

## At the bench

1. The ZedBoard runs a Linux with ssh; the user is root or may use sudo (any with `/dev/mem`; the serial and I2C lines are driven from the bitstream, no driver is needed). VADJ SELECT (J18) at 2.5 V.
2. Copy `sw/clfmc_io.c` there and compile it (the line under "Building"). It takes the registers at 0x43C00000.
3. Load `build/out/clfmc_zed.bin` from Linux (`fpgautil`, or `/dev/xdevcfg` on the older images): the kernel's loader opens the way between the processor and the logic and ends the port's reset.
   This `.bin` has the bytes of each word turned round, as that loader wants them; Vivado's own has not. JTAG takes the `.bit` and does neither of the two, so use it only when the board booted
   with a bitstream. A read of a port that is not open hangs the processor. Not tried on a real board.
   The registers and the port run on the board's own 100 MHz oscillator (pin Y9). **A bitstream built before 2026-12-25 took FCLK0 from the processor: build it anew.** Linux switches FCLK0 off
   unless `fclk-enable` in its device tree names it, and `clfmc_io` cannot notice before its first read. The kernel's own device tree for the Zynq-7000 names none; AMD's tools name those that the
   boot image's design uses.
4. On the PC, `python3 gateware/bringup/sw/clfmc.py`, with numpy; `--host` is what ssh takes. If sudo on the carrier asks for a password, give it in the environment, never on the command line:
   `read -rs CLFMC_SUDO && export CLFMC_SUDO`. It goes to the carrier through ssh's standard input.
5. `acceptance` prints commands that the simulator understands, such as `cable OUT0 IN0 10`. At the bench that means: a cable from OUT0 to IN0 with a 10 dB pad in it. At the bench the program says the same in words and waits for Enter. **The pads count:** 20 dB wherever it switches an input's 50 ohm off, 10 dB from REF OUT to REF IN. Without them an open input sees 5 V, and takes 2.5. `none` means take it off;
   `set ref_in 10000000` a 10 MHz sine of about +7 dBm round 0 V; `set feed_rx 0.25` a load of 0.25 A (47 ohm, 10 W, at 12 V) from the feed to ground. The transmit feed's load goes to C1302, as L1301 is not fitted.
   For rev C's tongue: `cable REFOUT REFIN 10` a cable from REF OUT to REF IN with 10 dB in it. `set tr_cable 1` moves the load from TX OUT to the T/R switch's ANT jack and joins TX OUT to its TX jack by a short cable
   (the jacks' names are on the card); up to +20 dBm goes that way. `set tr_cable 2` adds a second short cable, from the switch's RX jack to RX IN. `set tr_cable 0` takes both off and puts the load back on TX OUT.

```
clfmc.py --host root@zedboard check                    the receive side and everything slow; nothing is transmitted
clfmc.py --host root@zedboard selftest --load          the module hears itself. A 50 ohm load must stand on TX OUT: --load says that it does
clfmc.py --host root@zedboard windows --load FILE      the self-test, then each window comparator's own zero and slope, written to FILE (docs/BRINGUP.md section 2)
clfmc.py --host root@zedboard turnaround --load        after the windows: the card answers itself by the clockless table, and the ring's period says how long once round takes. With a number: the
                                                       delay in ns of a cable with 40 dB of pads from TX OUT to RX IN, for the time from jack to jack
clfmc.py --host root@zedboard acceptance --load --jack  a new board, 12 V in its DC jack: the self-test, then every connector in turn. It says what to plug in
```

- **On a ZCU102:** the module on J5, its identity EEPROM written before (`docs/FRU_EEPROM.md`: a blank one gets no VADJ), `build/out/clfmc_zcu102.bit`, and
  `clfmc.py --host root@zcu102 --base 80000000 --bus mux:1-0075:0 --vadj 1.8 check`. The carrier's Linux reaches the module's I2C through channel 0 of the multiplexer
  at 0x75 **of I2C bus 1** (UG1182, table 3-24; bus 0 has another at the same address, and its channel 0 holds the carrier's supply monitors). The registers and the port run on the board's own
  125 MHz oscillator, because Linux may switch the processor's PL0 clock off, and a read then hangs the processor. **A bitstream built before 2026-12-25 has that fault: build it anew.**
  **This very file ran on a bare ZCU102 on 2026-12-29** (`zcu102/run_bare.py`, both FMC connectors empty): 6000 words written and read back and 4700 reads of all 47 registers without a fault, nothing sent after the load, the watchdog, the serial engine and
  64 fillings of the clockless table right, and Linux well afterwards. Started like that, `check` stops at the EEPROM and asks whether the card is seated. With nothing on its pins the reference clock's counter reads some 44 MHz: an open clock input swings by itself, so a number there
  does not prove a clock; `check` wants 25.00. No card has been on it yet.
- **`selftest` begins with the receiver alone**, at 10 and 31.75 dB of attenuation: a level at its detector with nothing sent is an oscillation of its own amplifiers (or a real signal in the jack). It then measures how far
  the detector stands under the line (18 to 22 dB computed, 25 assumed until then) and uses that figure for the attenuator's guard.
- `--jack` when 12 V comes from the DC jack (**plugged in first, switched on second**; only then do the mast feeds work, and the program refuses them otherwise); `--vadj 1.8` for a carrier with 1.8 V.
- **The clockless table (`rtl/fast_answer.v`)** is in the core only where its top sets the parameter `FAST` (1 for UltraScale+, 7 for the 7-series; 0, the default, leaves it out, and `turnaround` then says so).
  **Both bitstreams have it** (built 2026-12-31, from the source after Astra's review). From a comparator's pin to a transmit pin: 4.87 ns at the slow corner and 1.91 at the fast one on the ZCU102 (`zcu102/zcu_fast.xdc`), 10.47 and 2.79 on the ZedBoard (`zedboard/zed_fast.xdc`), whose chip is
  the slower: what a ring should read on each is in `docs/BRINGUP.md`, section 3. Neither of these two builds has run on a board; the ZCU102's of 2026-12-29 had, without a card.
- **`feed`** switches a mast feed off when the program ends, also by a fault or Ctrl-C. Under 7 dB at the transmit attenuator the program asks for a load on TX OUT.
- **A run ends in one of three ways.** `done`: every step passed (exit code 0). `STOPPED`: a step failed; its line names the parts to look at (1). `ONE DOUBT LEFT`: every step passed, and one reading was odd all the same (2): the receive detector
  under 16 dB below the demodulator, where a good board gives 18 to 22. An open leg of the receive oscillator (L501, L502) does that and gets through everything else, because the self-test's signal is strong.
- **What goes off, and when** (new on 2026-12-31): `clfmc_io` withdraws the transmitter, sets the T/R switch to receive, opens the tone's switch, and switches off the PA, the tone's supply and **both mast feeds** when the program ends, at a signal, after 15 s without a word from the PC, and when it is itself killed. Inputs that stood
  without their 50 ohm get them back. Only one `clfmc_io` runs at a time: a second one waits up to 30 s for the first to put things down, then says so and ends. It reads the pins afterwards and says so if one stays up. The watchdog in the gateware (500 ms) does the FPGA's own pins by itself. **When the whole carrier stands still, nothing switches the PA and the feeds off:** take the jack's plug out.
- **A pad in the cable is proved, not believed:** before an input's 50 ohm go off, the program looks through the cable with them still on and stops if the 20 dB (at REF IN 10 dB) are not there.
- **Ctrl-C belongs to `clfmc.py`:** it switches off in order, and a second one does not cut that short. With nobody at the keyboard (input closed), a question stops the run.
- **`clfmc.py`, `clfmc_io` and the bitstream belong together.** The program refuses a `clfmc_io` from before 2026-12-31 and a bitstream without the look at the card's strap.
- **While the carrier loop runs it owns the serial bus.** `select()` refuses any other chip then: switch the loop off (`loop_off`) or borrow the bus (`quiet_bus`).
- The PA's own thermistor is read each time the transmitter is switched on and when the program borrows the bus from the carrier loop, at most once a second: over 80 C, or no reading, and the PA goes off. Nothing reads it in between. It is off whenever the program asks for hands at the jacks.
- An input's threshold is given where its comparator sits, at the tap between two 24.9 ohm resistors. **With the 50 ohm on, that is half of the jack's voltage.**
- The four trim converters wake at 0 V and pull the modulator's bias down by 0.04 V. The program sets them to 0.5 V.
- The attenuators, the synthesizers and the VCXO's converter cannot say what they were set to. The program judges them by their effect.
- Loading the FPGA again is no power cycle: the chips keep their settings. `check` sets all of them.

## Building

```
gcc -O2 -Wall -o clfmc_io clfmc_io.c                   on the carrier, in the folder with sw/clfmc_io.c
gateware/bringup/sim/build.sh                          the simulator, into build/bsim (Verilator and g++)
python3 gateware/bringup/tb/test_io.py                 12 tests of the real clfmc_io on files in place of the board's memory and bus, 3 s
JOBS=14 python3 gateware/bringup/tb/test_board.py      72 tests, about four minutes with 14 at once. **Build the simulator again after every change to the board or the gateware:** the tests run on what is in build/bsim
python3 gateware/bringup/tb/test_faults.py -j 5        about 15 minutes; not together with a build. --again FILE runs only what an earlier faults.txt has as not caught
vivado -mode batch -source gateware/bringup/zedboard/build.tcl          the ZedBoard's bitstream, into build/out
vivado -mode batch -source gateware/bringup/zcu102/build.tcl            the ZCU102's
python3 tools/pins_vivado.py                                            every line of the module on all five carrier slots, placed, routed and checked: ten minutes
```

The build stops at any critical warning. Vivado drops a constraint that it does not understand (here a `foreach`) with such a warning and builds on.

## How the simulated board works

- `prepare.py` reads KiCad's netlist and nothing else about the wiring. Resistors, op-amps and differential amplifiers become linear maps, solved per net.
- `board.h` has a model of each chip with pins on those nets: serial words and their framing, two outputs on one line, floating inputs, power-down pins, supplies with
  their own rise and set-points computed from the resistors round them (one over a part's absolute maximum destroys it), the levels along the two radio chains, the arms' common level and each comparator's own error, the filters at their thresholds, the two oscillators, the analog loop, cables and terminations at the jacks. It keeps a list of
  complaints; a clean run ends with none.
- Slow things (supplies, the fan, waits) go 50 times faster than on the board. A wait of 10 us to 1 ms passes in full, and gives the slow things no more time than the board would (since 2026-12-28; until then a wait of 0.2 ms was 10 ms to them, which hid that the program did not wait for the thresholds). The loop, the serial bus and the converters run at their real speed.
- The registers are used by a bus master that keeps to the AXI standard and is otherwise as awkward as it can be: random order, random delays.

## What it cannot show

- **A wrong board is noticed in about three cases of four**: the acceptance run stops on 1523 of 2046 planted faults of rev C (2026-12-29). In 33 more only the simulator complains. 490 have a written reason in `test_faults.py`, most of them pull-downs that count only
  before the program's first word, and supply pins that have a twin; the test ends with an error while one has none. The list was run in parts on 2026-12-29: 1857 faults on the program of that noon, 189 on the one of 08:39 (the changes between do not touch them); after the board's change that afternoon the 117 faults at the changed parts were planted again, with the same outcome.
  **Not planted at all:** faults at parts whose nets the model does not compute: every capacitor, 87 of the 401 resistors (among them the synthesizers' loop filters, the comparators' series resistors, the RF pads, the current limits) and 21 of the 144 chips (among them the threshold buffers, the detectors, the station clock's fan-out). Three in four is of the planted ones, not of all that can be wrong.
- **The models and the program have one author and the same data sheets.** A data sheet misread by one is misread by both. Only the wiring is independent.
- The receiver has thermal noise, and the oscillators a random starting phase and error (`BSIM_SEED=n`; 24 seeds passed). The modulator leaks a quarter of a full I of its carrier until the program trims it (since 2026-12-29; before, it had no leak, which hid that the program judged the points before the trim: a good board would have failed). No phase noise, no quadrature error (both are in `sim/concept/points.py`), no harmonics, no reflections. The radio levels are the data sheets' typical gains.
- The converter's data bus arrives at the ideal moment. Its timing is in Vivado's constraints instead (6.25 +- 0.6 ns after the clock's edge).
- Vivado's timing says nothing about the board: FMC pins and placement are checked, a module on the connector is not.
- Nothing about heat, about a supply's ripple or stability, or about a solder joint that is only poor.
