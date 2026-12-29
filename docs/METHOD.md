# How this board is designed

Jason, 2026-11-25 (Prompt 6): "You are a more powerful LLM than was used on the others, so you should pick techniques
that are most appropriate and only fall back on the others' techniques if you find that they are better than what
you would have come up with."

This says what is chosen, what is taken from the earlier boards because it is better than starting again, and what
is not taken and why. It is a working document: a choice that fails is changed here first.

## 1. What went wrong on the earlier boards, by kind

Read from their rev B lists and from CLAUDE_PCB.md. Each kind gets a method below.

| kind of fault | examples | how it was caught |
|---|---|---|
| a pin on the wrong voltage, a pair swapped, a connector mirrored | the ECP5 board's dead USB port; its Pmod sockets; rev A's inverted I arm | on the bench, after the order |
| a level or a state nobody computed | rev A's reference DAC able to take a modulator pin past its maximum; a colleague's Pockels lines rising together at power-up | by a reviewer, or by arithmetic done late |
| analog behaviour that was not the model's | rev A's edge at twice its model (its own wires' capacitance, found two months later); its two mid-points 13.7 mV apart; the saturated transmitter | on the bench |
| copper that changed the circuit | rev A's LNA input branch (20 to 30 dB lost); a monitor line routed 115 mm; shunt arms of a filter joined through 8 to 11 mm of track | on the bench, or by extracting the layout after it was drawn |
| a drawing that did not say what was meant | stubs that met each other's ends and merged a label with ground | by a checker written afterwards |

Two things stand out. The drawing was the source of the circuit, so a drawing slip was a circuit fault. And the
checks ran after the design, on a list someone had to keep complete by hand.

## 2. The method

**2.1 The circuit is a model first, and the schematic is a view of it.** `gen/model.py` holds the parts, each with
its pins typed and its limits quoted from its data sheet, and the nets. The blocks of the board are functions that
add parts and connect pins by name. From this one model come the netlist, the bill of materials, the power budget,
the interface document and the drawn schematic. The drawn schematic is read back through KiCad and compared with the
model, pin by pin, so a drawing slip cannot change the circuit.

**2.2 The electrical rules run on every pin and every net, in every state, with nothing to list by hand.** Because
each pin knows its kind, its supply and its limits, the model checks itself:

* every supply pin's rail inside the pin's range, at the rail's tolerance, for every state of the board: VADJ at
  1.8 V, at 2.5 V and off; the carrier's supplies alone; the auxiliary jack alone; each optional part fitted and
  not;
* every driver against every receiver on its net: levels, and what flows into a pin whose own supply is off. A
  driver's level into inputs alone is its data sheet's light-load row, not the row at its rated current, and two
  pins on one rail are compared with that rail at one voltage: a rule that fails correct circuits gets ignored,
  so it is made right rather than loose;
* every pin held only by resistors to supplies: the voltage they put on it, against its maximum;
* every source (logic, LVDS and analog outputs, rails through resistors) into a pin whose own supply is off: the
  current its series resistance allows, against the pin's input current (since rev B, 2026-12-01: the window
  comparators' rail followed VADJ while their amplifiers and threshold DACs stayed on, and the logic-only rule
  passed it). Rails a regulator's enable takes from VADJ are marked so, and a part held off by its enable pin
  drives nothing;
* every output that must rest low at power-up, solved as a resistor network with the FPGA's pins floating;
* every pair's polarity from the pin that drives it to the pin that receives it;
* every pin connected or marked unconnected on purpose; no net with one pin;
* every regulator's input far enough above what it makes, in every state, and every regulator inside its rated
  current, from a power tree the model computes from its own parts.

The earlier boards' pin audit (`~/OpticsPCBs/tools/pin_audit`) is kept as a second, independent check on the netlist
KiCad exports.

**2.3 Every part's pins and limits have two witnesses, compared by program.** A part's definition (pins, supply
ranges, logic levels, absolute maxima, currents, each with the data sheet's line) is the one place a reading error
enters. `tools/check_part.py` confirms that every quoted citation is on the line it names. For the pins, the supply
ranges and the absolute maxima, which are what the rules consume, `tools/compare_parts.py` then wants a second
witness made by someone else from the same data sheet: a symbol in KiCad's library, a symbol in an earlier board's
library (rev A's were built into boards that work), or a second reading by a reader who has not seen the first.
Only a definition with a witness and no unsettled difference is used as verified; the model lists the others as
provisional. (First written as "transcribed twice"; narrowed on 2026-11-25 to what the rules consume, and widened
to witnesses that are more independent than a second reading: `docs/DESIGN_NOTES.md` section 11.)

**2.4 Analog blocks are simulated before they are drawn, with the parts' own models, and their tolerances varied.**
(The first: the transmit drive's five levels from the FPGA maker's IBIS driver models, `sim/tx_drive.py`.)
The baseband (drive network, arms, thresholds, comparators, loop) as SPICE netlists written from the same model,
with the makers' macromodels; the link end to end (drive, modulator, channel, demodulator, arms, comparators,
decoder) as a sampled model with noise, for the edge, the thresholds and the decision time. Each requirement of
PLAN.md section 4 is a test of one of these before it is a test on a bench.

**2.5 RF is laid out as cells copied from the maker's own board, and the copper is simulated before the order.**
Each RF part with its matching, bias and bypass parts is one cell whose pads, tracks and vias are placed by
coordinates taken from the maker's evaluation board, never by a placer. Parts matched to 50 ohm inside are preferred,
so there is less to copy wrong. The cells' cascade is checked with the makers' S-parameters, and the launches and
any printed structure by a field solver on the copper as it will be made.

**2.6 The layout is a floorplan of cells; the critical copper is planned; a general router does only what is
left.** Which router is decided by trial on this board's own netlist: the earlier boards' router against
Freerouting, judged by KiCad's design-rule check and by the detour and fence checks.

**2.7 KiCad checks the result.** ERC on the drawn schematic; the design-rule check on the board, with schematic
parity; the plotted Gerbers, not the board file, for the launches.

## 3. Taken from the earlier boards, because it is better than rewriting

| what | from | why |
|---|---|---|
| `tools/kisch.py`, the writer of KiCad 10 schematic files, and `tools/sexp.py` | DroneChirp-ECP5 | it already knows KiCad 10's quirks (CLAUDE_PCB.md section 11); rewriting it buys nothing |
| `tools/kienv.py`, `sch_check.py`, `render_sch.py`, `render_pcb.py`, `fit_pdf.py` | the same | finding KiCad, running its checks, rendering and fitting pages |
| the pin audit | OpticsPCBs | an independent second check |
| `tools/jlc_api.py` and the data-sheet fetchers | rev A | JLCPCB's stock, prices and documents |
| the RF launch study, the as-laid RF model, the fence and detour checks | rev A, DroneChirp-TXR | each is a fault found once and now a tool |
| the laminate-and-etch Monte Carlo | DroneChirp-TXR | section 36 of the rules |
| rev A's radio circuits, its gateware core and its bench record | rev A | they are measured |

## 4. Not taken

| what | why not |
|---|---|
| sheets written as coordinates, with the netlist read from the drawing | 2.1: the drawing must not be the source |
| a pin audit that lists the parts and pairs by hand | 2.2: the model already knows them |
| a placer that pushes parts apart until they fit | 2.5, 2.6: it put a capacitor 12 mm from its regulator and parts between filter rows |
| forking a whole generator and deleting what does not apply | two boards built that way drifted within hours (section 43 of the rules); this board shares tools, not sheets |

## 5. Where agents are used

For reading and transcription only: data sheets into part definitions (2.3, two independent copies), stock and
price surveys, standards. The circuit, the choices and the checks are the coordinator's.
