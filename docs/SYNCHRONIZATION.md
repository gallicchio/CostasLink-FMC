# Synchronizing the verifiers

Jason, 2026-11-25 (Prompt 3): "Is there a way to get a 10 MHz GPSDO and 1pps in somewhere for synchronization. The
accuracy of 1pps at different locations is probably not good enough to be the only source of synchronization, so the
network of verifiers needs to synchronize itself to the required QPV accuracy without trusting the prover. (The plan
is to have these RF links between Verifier #0 and the other verifiers, although this might not be possible depending
on the geometry.)"

This extends `~/pcbs/CostasLink-PYNQ-Z2/docs/SYSTEM.md` section 4 (frequency from the carrier, time from two-way
exchanges) with the GPS inputs and with what to do when two verifiers cannot see each other. Nothing here is
measured; the numbers marked **est** are to be replaced on the bench.

## 1. The answer

**Yes: every module takes 10 MHz and 1 pps on SMA jacks, and the stations synchronize in three layers, none of which
involves the prover.**

| layer | from | gives | good to |
|---|---|---|---|
| frequency | each station's GPSDO, 10 MHz into the module | every FPGA clock and every time stamp on GPS frequency, so clocks do not drift apart between measurements | 1e-11 or better averaged, the GPSDO's own figure |
| coarse time | each GPSDO's 1 pps, time-stamped by the FPGA | which second it is, and the offset between stations | 10 to 20 ns between two receivers; a few ns with timing receivers and their correction (est) |
| fine time | **two-way time transfer over a radio link between two verifiers**, using these modules | the offset between the two stations' clocks, continuously | 100 to 200 ps (est: section 3) |

A nanosecond of disagreement between verifiers is 15 cm of position. The coarse layer alone leaves 1.5 to 3 m; the
fine layer brings it under the prover's own timing spread.

## 2. Two-way time transfer on these links

Verifier A sends an event at its time t1. Verifier B stamps its arrival t2 and sends its own event at t3. A stamps
that at t4. Then

    offset of B from A = ((t2 - t1) - (t4 - t3)) / 2          path delay = ((t2 - t1) + (t4 - t3)) / 2

The path cancels from the offset, and nothing about either clock is assumed. The events are ordinary link symbols,
launched on the FPGA's clock and stamped by the same time stamp the QPV decisions use (21 ps a code on an ECP5,
measured on the ECP5-2ADC-2DAC board). A thousand exchanges a second average to a few picoseconds of noise (est); the
errors that remain are systematic.

**It does not trust the prover**: the link runs between two verifiers.

**It does not trust the path either, within a bound.** Nobody can make a signal arrive early, but someone could
delay one direction and shift the offset by half the delay. Half of it appears in the path delay too (the path is
the mean of the two directions' times), the same amount the offset moves, and the path between two fixed dishes is known from a survey and from the first calibration. So the stations **check the
measured path delay against its known value every second**, and an unexplained change is an alarm, not a clock
correction.

**GPS is the second witness.** GPS can be jammed or spoofed, and a radio link can fail. Each second the stations
compare the offset from the radio link with the offset from the two 1 pps stamps. They must agree within the coarse
layer's error. If they do not, the round is not trusted.

## 3. What limits the fine layer (est)

Superseded by `TIME_TRANSFER.md` (Prompt 110), simulated on the board's chains: 5 to 15 ps across a room with one
antenna a station and both directions on one carrier in turn, 50 to 200 ps as the link is built (two antennas, two
carriers), the difference being reflections. The table below is the first estimate, kept for its list of terms.

| term | size | what is done about it |
|---|---|---|
| the time stamp | 21 ps a code | averaged |
| the comparator's crossing moving with the level | 1 ns per halving of the signal on rev A (measured, REVB row 65) | the level held within 1 dB by the module's own loop; then about 0.15 ns, constant |
| transmit and receive delays that differ between the two modules | the two modules are the same design, so they cancel to first order; unit to unit perhaps 100 ps | each pair calibrated side by side over a short cable before it goes out |
| the two directions on different carriers, 500 MHz apart | the filters' delays differ by direction | part of the same calibration, per frequency plan |
| cables that are not shared by the two directions | 50 ps a centimetre of mismatch | at a roof station the jumpers are short; at a lab station each long coax is measured (the module's self-test path does it: section 5) |
| temperature | the cables' and the filters' drift | the path delay is measured every second, so slow drift is seen |

## 4. If two verifiers cannot see each other

| way | what it needs | good to |
|---|---|---|
| **a chain** | time transfer is transitive: any connected set of links among the verifiers will do. V1 to V2 and V2 to V0 serves as well as V1 to V0 | as section 3, added in quadrature |
| **a relay the verifiers own** | a station with two modules on a mast or a tall building that both can see. It is verifier equipment, so trusting it is trusting oneself | as a chain of two links |
| **GPS alone, in common view** | timing receivers at both ends, antennas with a clear sky, antenna cables of measured delay. Over a few hundred metres the atmosphere and the orbits are the same for both ends, so most of GPS's error cancels | a few ns with 1 pps stamps; perhaps under a nanosecond with averaging or carrier phase (est, not measured). **And it is one witness, not two** |
| a fibre, if one ever exists between the sites | the same events over a fibre pair, or White Rabbit | under a nanosecond |

The prover's links are never used for this, however convenient: the prover is the party under test.

**Which links to plan.** Verifier 0 has three modules in the baseline plan (to the prover, to V1, to V2). If V0
cannot see V2, V1 takes a third module instead and the chain runs V0, V1, V2. The carrier needs three sites at
whichever verifier is the hub.

## 5. What the module needs

| # | on the module | why |
|---|---|---|
| 1 | **REF IN**, SMA: 10 MHz (or 25 MHz), sine or square, DC coupled, squared up on the module | the station's GPSDO |
| 2 | a multiplexer, set from software, that sends **REF IN, the TCXO, or the recovered VCXO** to the carrier's clock pair (CLK0_M2C) | the FPGA's clock, and so every time stamp, on GPS frequency at a verifier; on the recovered carrier where that is wanted |
| 3 | REF IN can replace the TCXO as the transmit synthesizer's reference | the far receiver then finds the carrier within a hertz or so of where it expects it, instead of several kilohertz off: no search |
| 4 | **PPS IN**, SMA, to an FPGA pin through a fast buffer with a threshold | time-stamped like any other edge |
| 5 | **REF OUT**, SMA: the chosen reference, buffered | a second module on the same carrier, and the station's other instruments |
| 6 | a pulse per second out, on one of the four trigger jacks when it is not driving a Pockels cell | the station's other instruments; comparing two stations on a scope during calibration |
| 7 | the self-test path's delay known and stable | it measures the sum of the module's transmit and receive delays, and with a short at the far end of a coax, the cable's |

The pin plan changes by one line: PPS IN takes the pin that was the integrator's reset, which moves behind the I/O
expander (it is used once in a recovery, not in a fast path). `PLAN.md` section 3.1 has it.

**One GPSDO serves a whole station**: REF OUT of the first module feeds REF IN of the next, and the 1 pps goes to
one module only, since all the modules on a carrier share its FPGA.

## 6. To calibrate, once per station

* The GPS antenna's cable delay, and the GPSDO's own 1 pps offset. Jason's GPSDO-PYNQ-Z2 board compares up to
  thirteen 10 MHz references in 12 ps steps and their 1 pps on a 10 ns counter, which characterizes the GPSDOs side
  by side before they go to their sites.
* Each module pair's delay asymmetry, side by side over a short cable, at the frequencies it will use.
* Each long coax, by the self-test path.
* The path delay of each verifier-to-verifier link on its first day, as the reference for section 2's check.

## 7. Open

* Whether verifier 0 can see verifiers 1 and 2 at the real sites (`TO_FETCH.md`).
* Which GPSDOs go to the sites, and whether they are timing receivers with a published correction for the 1 pps.
* How the synthesizer's loop filter behaves with a 10 MHz reference in place of 25 MHz: to check in the parts
  survey, or the reference is doubled first.
* The first number for section 3, from two rev A boards with REF OUT into TRIG IN (rev A's stage 4.8, never run).
