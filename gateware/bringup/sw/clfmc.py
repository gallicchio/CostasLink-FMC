#!/usr/bin/env python3
"""clfmc.py - brings one CostasLink-FMC module up, from a PC. It talks to clfmc_io on the carrier over ssh, or to the simulator (sim/bsim.cpp), which answers the same.

    clfmc.py --host root@zedboard check            the receive side and everything slow: nothing is transmitted
    clfmc.py --host root@zedboard selftest --load  the module hears itself: TX OUT must stand in a 50 ohm load, which --load confirms
    clfmc.py --host root@zedboard telemetry | fan on|off | feed rx|tx on|off | thresholds | cable OUT0 IN2 | refin 10
    clfmc.py --host root@zedboard acceptance --load --jack    a new board, 12 V in its DC jack: the self-test, then every connector in turn; it says what to plug in
    clfmc.py --sim build/bsim check                the same against the simulated board

If the user on the carrier is not root and sudo there asks for a password, put it into the environment variable CLFMC_SUDO, never on the command line:
    read -rs CLFMC_SUDO && export CLFMC_SUDO

Every step prints what it read, what it should be, and on a fault the parts to look at. docs/BRINGUP.md is the procedure on the bench; its numbers are the ones here.
What goes off when this ends, or when nothing is heard of it for 15 s: clfmc_io withdraws TX_ENABLE, puts the T/R switch to receive, and switches the PA, the tone and both mast feeds off. It
looks at the pins afterwards and says so if something stays on. If clfmc_io dies, the gateware's watchdog does what hangs on the FPGA's own pins (the modulator, the T/R switch, the tone's switch).
If the carrier itself stands still while the DC jack goes on, nothing switches the PA and the mast feeds off: take the jack's plug out.
"""
import argparse
import contextlib
import math
import os
import select
import shlex
import signal
import subprocess
import sys
import termios
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import max2871                                                                    # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
# the expanders' pins (gen/blocks2.py; the netlist is compared with this by tb/test_board.py)
E0, E1, E2, E3, E4, EEPROM, MONITOR = 0x20, 0x21, 0x22, 0x23, 0x24, 0x50, 0x4B
SI549_250 = [(255, 0), (69, 0), (17, 0), (23, 0x2C), (24, 0), (26, 0x34), (27, 0x1F), (28, 0x79), (29, 0x15), (30, 0x48), (31, 0), (7, 8), (17, 1)]      # 250 MHz: the sheet's table of settings; the order is table 5.6's
TEMPS = {"transmit chain": 0x48, "receive chain": 0x49, "station clock": 0x4C, "T/R switch": 0x4D}      # U1690 to U1693
ST_V1, ST_V2, LOOP_SEL, PA_EN, LED_EN, REF_SEL, CLK_SEL, LED_STAT = (1 << k for k in range(8))
# rev C: U1203 at 0x23 and U1204 at 0x24, sixteen bits each, port 0 the low byte
(ST_EN, TONE_EN, ST_SEL, DIV125_OE, CLK_OE, PPS_OE, TX_ST, TX_GRP, RO_SEL, RO_ST, RO_GRP, RXREF_SEL, TR_ARM, OUT_EN, OUT4_EN, OUT5_EN) = (1 << k for k in range(16))
CAL_ANT_ARM, CAL_RX_ARM, W_CLK_EN, W_PPS_EN, LOOP0_EN_N, VCXO_B_EN_N, PG_ST, PG_TONE = (1 << k for k in range(8))
DRIVER = (OUT_EN, OUT_EN, OUT_EN, OUT_EN, OUT4_EN, OUT5_EN)                        # OUT0 to OUT5: the enable of its driver
TX_ENABLE, TX_ON, EDGES, CAL_ON, CARD_C = 1, 2, 8, 16, 32                          # the gateware's register 014. CARD_C: it may drive the lines that a comparator drives on a rev B
LOOP_HOLD = 0x80                                                                  # U1202, port 1
AT_REST = [0x7F, LOOP_HOLD | 7]                                                   # U1202: nothing selected, the loop rests, and the seven inputs keep the 50 ohm that they wake with: 5 V may hang on a jack, and an input takes them only so
MAST_TX, MAST_RX, FLT_N, LD_RX, LD_TX = (1 << k for k in range(5))
SEL = {"rx_synth": 0, "tx_synth": 1, "rx_att": 2, "tx_att": 3, "thresholds": 4, "vcxo": 5, "adc": 6, "telemetry": 7}
LINE = {n: k for k, n in enumerate(["IW1", "IW2", "IW3", "IW4", "QW1", "QW2", "QW3", "QW4", "SGN_I"] + ["IN%d" % k for k in range(7)]) if n != "IN3"}      # its bit in the gateware. Rev C has no IN3
LINES = list(LINE)
DAC = {n: divmod(k, 8) for n, k in LINE.items()}                              # line -> chip in the chain, output: U930 0 to 7, U931 0 to 7
DAC["REFIN"] = (2, 4)
EDGE = {"IW1": -0.5, "IW2": 0.5, "IW3": 1.5, "IW4": 2.5, "QW1": -1.5, "QW2": -0.5, "QW3": 0.5, "QW4": 1.5, "SGN_I": 0.0}      # each window comparator's edge, in steps from zero; the idle stands at I = 1. The 3 x 3 grid uses 0.5 and 1.5 on I, -0.5 and 0.5 on Q
ATT_STEPS = ((0.05, 0.6), (0.4, 1.6), (3.2, 4.8), (8.8, 11.2))                       # dB that 0.25, 1, 4 and 10 dB more may measure at 5.8 GHz: the PE43711 is right to 0.25 dB + 6 % of its setting, at both ends of a step. Each bit still has to show
LINKS = {"IN01": 3, "IN45": 4}                                         # U1202, port 1
VMID = 2.402                                                                      # V, the arms' rest: 3V3_A x 0.7278
# telemetry: channel -> name, volts per volt at the converter, lowest, highest (docs/BRINGUP.md section 2)
# channel 3 reads 15.1 V at the converter's end: more than that is a broken divider (R1226, R1227), not a voltage
# The limits are the rail's own tolerance (1 to 2 %) and the meter's: its reference is the 2.5 V rail, 1 % of set current and 1 % of R252, and the dividers' 1 % parts add 1.3 %. Until 2026-12-31 they were the rail's alone,
# and a good card at the end of the meter's spread would have been called faulty. 5V0_A must be over 5.0 V for the DACs: their own alarm tells that (dacs()), not this meter
RAILS = {3: ("12V_BUS", 6.1, 10.0, 15.05), 4: ("5V0_A", 3.0, 4.90, 5.32), 5: ("3V3_CMP", 2.0, 3.14, 3.46), 6: ("5V0_RX", 3.0, 4.78, 5.20), 7: ("5V0_TX", 3.0, 4.78, 5.20)}
VREF = 2.475
DET_DB = 25.0                                                                     # the demodulator's power over what the receive detector reads (15 dBm less 22 mV per dB): 18 to 22 dB computed on the copper as laid (1 kohm into 51 ohm, the 3 dB
                                                                                  # pad), 3 more for the detector's own spread. selftest() measures it against the converter and puts its own number here
TONE_LEAST = 2e-4                                                                 # of full scale: -92 dBm at the receiver and the chain at its weakest; -84 to -88 dBm is expected (docs/BRINGUP.md, 5)
DET_RANGE = (0.10, 2.0)                                                           # V: what a working AD8317 can say, +10 to -76 dBm. Outside it the line is on ground or on a supply
RX_BLIND_DB = 10.0                                                                # the least at U820 until the receive detector has been proven against the converter: right for up to -20 dBm at RX IN (docs/BRINGUP.md section 3)
FMC_MOST = 1.05                                                                   # A, as the meter says it, from the carrier's 12 V: the FMC standard's 1 A and some of the meter's error, which is up to 10 % (tps25947.txt: 165 to 200 uA/A). So near the limit a good card may be
                                                                                  # refused: then the jack feeds it. U200 may stop at 1.1, and takes every supply with it
TX_TAP_DB = 31.0                                                                  # TX OUT over what the transmit detector reads, at 5.8 GHz, where it is used: 28 to 33 dB, computed by the same script as DET_DB (at 5.0, 5.25, 5.5 and 6.0 GHz: 26, 27, 30 and 30)
FULL_DBM = 7.4                                                                    # at the demodulator, for a beat that just fills the converter (sim/circuit/rx_levels.py)
CMP_SAFE_DBM = 6.0                                                                # at the demodulator. A full-size grid peaks at +5 dBm there; a leg of an arm passes the TLV3801's 3.6 V at about +7 (sim/circuit/NOTES.md, 2)
TX_LEAST_DB = 7.0                                                        # U750, unless TX OUT stands in a load
TRIMS = {"IP": 0, "IN": 1, "QP": 2, "QN": 3}                                      # U932's outputs, through 909 ohm to the modulator's four baseband pins
SUDO = "CLFMC_SUDO"                                                               # the environment variable with the password that sudo on the carrier asks for, if it asks
LVDS_MID, HYST = 1.2, (200.0, 3300.0)                                             # the middle of a jack comparator's outputs; ohms from its threshold's buffer to its pin, and from its output to that pin (R1003 + R1007, R1008)
PA_HOT = 80                                                                       # C at the PA's thermistor (docs/BRINGUP.md section 2)
TH_MS = 7                                                                         # ms from a word to a threshold's converter until its comparator has it: 1 kohm and 1 uF at an arm's, 6 kohm and 100 nF at a jack's
BIAS = 0.5                                                                        # V at the trims that leaves those pins alone; they wake at 0 V and pull the bias 0.05 V low


class Fault(Exception):
    """A step that did not come out as it should; the text says what to look at."""


class Link:
    bus = "pins"                                                                  # the FMC's I2C: the gateware's own pins, or the processor's ("mux:...")
    HELLO = 30                                                                    # s to wait for the first word when a password was sent

    def __init__(self, cmd, password=None):
        """password: the first line on standard input, which the carrier's sudo takes; the program gets the rest.
        Ctrl-C goes to this program alone, not to ssh or the emulator: what is half done is put back over this same line first, the 50 ohm of an input or a mast feed."""
        self.owed = 0                                                             # answers that were asked for and not read, because Ctrl-C came between
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_IGN))
        hello = ""
        try:
            if password is not None:
                self.p.stdin.write(password + "\n")
                self.p.stdin.flush()
                if not select.select([self.p.stdout], [], [], self.HELLO)[0]:      # after a wrong one sudo waits for another, for ever
                    self.p.terminate()
                    raise Fault("nothing came from the carrier in %g s: is the password in %s the right one?" % (self.HELLO, SUDO))
            hello = self.p.stdout.readline()
        except OSError:
            pass
        if hello.startswith("clfmc_io 1"):
            raise Fault("the clfmc_io on the carrier is from before 2026-12-31: it leaves the T/R switch and the tone on. Copy the new sw/clfmc_io.c there, compile it, and load the bitstream that goes with it")
        if not hello.startswith("clfmc_io 2"):
            raise Fault("the carrier's program did not start: %r. Is the bitstream loaded (it checks register 0)? Does sudo there want a password (%s)?" % (hello.strip(), SUDO))

    def ask(self, line):
        return self.asks([line])[0]

    def asks(self, lines):
        """Several lines sent in one piece. The carrier's program does them within microseconds of one another; their answers come after the last."""
        try:
            while self.owed and self.p.stdout.readline():
                self.owed -= 1
            self.owed += len(lines)
            self.p.stdin.write("\n".join(lines) + "\n")
            self.p.stdin.flush()
            a = []
            for _ in lines:
                a.append(self.p.stdout.readline())
                self.owed -= 1
        except OSError:
            a = [""]
        if not all(a):
            raise Fault("the carrier's program is gone. The gateware's watchdog turns the transmitter off. **A mast feed or the PA may still be on: take the 12 V away at the DC jack, and measure before you touch an antenna's cable**")
        return [x.strip() for x in a]

    def close(self):
        """True if the carrier's program ended and says that everything is off."""
        try:
            self.p.stdin.close()
            return self.p.wait(10) == 0
        except (OSError, subprocess.TimeoutExpired):
            self.p.terminate()
            return False

    def person(self, text, every=1.0, look=lambda: None):
        """Waits for the Enter key. Meanwhile the carrier's program hears a word a second, so that its lease runs on, but the watchdog is not fed: nothing is sent while hands are at the jacks.
        An Enter that was pressed before the question stood there does not answer it; and with nobody at the keyboard the run ends."""
        if sys.stdin.isatty():
            termios.tcflush(sys.stdin, termios.TCIFLUSH)
        print("    %s, then Enter " % text, end="", flush=True)
        while not select.select([sys.stdin], [], [], every)[0]:
            self.ask("k")
            look()
        if not sys.stdin.readline():
            raise Fault("nobody is at the keyboard (the input has ended), and this step needs a hand: %s" % text)


def in_words(s):
    """What a hand has to do, from the line that tells the same to the emulator."""
    w = s.split()
    jack = {"TXOUT": "TX OUT", "RXIN": "RX IN", "REFOUT": "REF OUT", "REFIN": "REF IN"}
    if w[0] == "cable":
        a, z = (jack.get(x, x) for x in w[1:3])
        return "take the cable off %s" % z if a == "none" else "a cable from %s to %s%s" % (a, z, " with %s dB of pads in it" % w[3] if len(w) > 3 else "")
    if w[:2] == ["set", "ref_in"]:
        return "%g MHz, a sine of +7 to +10 dBm, into REF IN" % (float(w[2]) / 1e6) if float(w[2]) else "take the source off REF IN"
    if w[0] == "set" and w[1].startswith("feed_"):
        where = {"rx": "the RX antenna jack, through a DC-pass tee", "tx": "the transmit feed's eFuse at C1302 (its choke L1301 is not fitted)"}[w[1][5:]]
        return "%.0f ohm, 10 W on %s" % (12 / float(w[2]), where) if float(w[2]) else "take the load off %s" % where
    return s


def monitor_fit(v, idle=0.0):
    """Phase (radians) and size (volts) from the transmit monitor's four readings at the pilots +I, -I, +Q, -Q, the rest point moved along I by `idle` of a full I.
    Each reading is a cos(angle) - b sin(angle) + c, with a + jb the size times exp(j phase) and c the mixer's offset: least squares over the four."""
    th = [math.atan2(q, i) for i, q in ((1 + idle, 0), (-1 + idle, 0), (idle, 1), (idle, -1))]
    rows = [(math.cos(t), -math.sin(t), 1.0) for t in th]
    n = [[sum(r[j] * r[k] for r in rows) for k in range(3)] for j in range(3)]    # the normal equations, 3 by 3, by Cramer's rule
    y = [sum(r[j] * x for r, x in zip(rows, v)) for j in range(3)]

    def det(m):
        return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    d = det(n)
    a, b = (det([[y[j] if k == col else n[j][k] for k in range(3)] for j in range(3)]) / d for col in (0, 1))
    return math.atan2(b, a), math.hypot(a, b)


def carrier(host, base, bus):
    """clfmc_io on the carrier, as root, over ssh. A password for sudo comes from the environment and goes to the carrier on standard input, so it stands in no command line.
    Where sudo asks for none, or the user is root, the carrier's shell takes that line away: clfmc_io must not read a password as a command."""
    password = os.environ.pop(SUDO, None) or None                                 # taken out, so that ssh does not inherit it
    run = shlex.join(["./clfmc_io", base] + bus.split(":"))
    if password is None:
        there = '[ "$(id -u)" = 0 ] && exec %s; exec sudo -n %s' % (run, run)
    else:
        there = '[ "$(id -u)" = 0 ] && { read -r x; exec %s; }; sudo -k -n true </dev/null 2>/dev/null && read -r x; exec sudo -k -S -p "" %s' % (run, run)
    link = Link(["ssh", host, "exec sh -c " + shlex.quote(there)], password)
    link.bus = bus
    return link


class Volts(dict):
    def __missing__(self, k):
        raise Fault("U1220 never answered for its channel %d. Look at: its serial lines, the translators U400 and U401 and their direction pins" % k)


class Module:
    def __init__(self, link, say=print, vadj=2.5):
        self.l, self.say, self.vadj = link, say, vadj
        self.out = {E0: 0, E1: 0}
        self.wide = {E3: 0, E4: LOOP0_EN_N | VCXO_B_EN_N}                         # U1203, U1204: what start() leaves there
        self.port = [7, 0]                                                        # U1202: the select, REF IN's and IN0-2's terminations; IN4-6's and the pairs'
        self.fan = 1
        self.felt = 0.0                                                           # when the PA's thermistor was last read
        self.offset = 0
        self.det_db = DET_DB
        self.doubt = ""                                                             # something read oddly but within its limits: a later stop names it as well
        self.att_rx = 31.75                                                       # as U820 wakes
        self.det_ok = False                                                       # selftest() has seen it follow a signal that the converter saw too
        self.jack_wanted = False                                                  # --jack: the supplies' step then asks that the jack really carries the card
        self.side = 1                                                             # the beat is the transmitter less the receiver's own carrier
        self.kv_sign = 1                                                          # the VCXO Y610 goes up with its control
        self.gate = self.khz = None
        self.osc_at = 0                                                           # the station oscillator's address, once it is found

    # ---- registers, I2C, the serial bus
    def rd(self, off, n=1):
        a = [int(x, 16) for x in self.l.ask("r %x %d" % (off, n)).split()]
        return a[0] if n == 1 else a

    def wr(self, off, v):
        self.ok("w %x %x" % (off, v & 0xFFFFFFFF))

    def ok(self, line):
        a = self.l.ask(line)
        if a != "ok":
            raise Fault("%r was answered with %r" % (line, a))

    def wait(self, ms):
        self.ok("s %d" % round(ms * 1000))

    def i2c(self, addr, data=(), n=0):
        a = self.l.ask("i %x %d %s" % (addr, n, " ".join("%x" % b for b in data)))
        if a == "nak":
            return None
        return [int(x, 16) for x in a.split()[1:]]

    def part_number(self):
        """The part number in the identity EEPROM's board area (tools/fru_image.py writes it); None if there is no such area, as in a new part."""
        b = []
        for k in range(0, 256, 16):
            b += self.i2c(EEPROM, [k], 16) or [255] * 16
        k = 8 * b[3]
        if b[0] != 1 or sum(b[:8]) & 255 or not 0 < k < 240 or b[k] != 1 or k + 8 * b[k + 1] > 256 or sum(b[k:k + 8 * b[k + 1]]) & 255:
            return None
        k += 6
        for _ in range(3):                                                        # maker, product, serial
            k += 1 + (b[k] & 63)
        return "".join(chr(x) for x in b[k + 1:k + 1 + (b[k] & 63)])

    def direct(self, addr, values, inputs, who):
        """An expander's outputs, read back, and only then its directions: its output registers wake as ones, and a pin made an output before its zero has arrived would switch its load on."""
        out, way = (1, 3) if len(values) == 1 else (2, 6)
        for reg, v, what in ((out, values, "output registers; its pins stay inputs, and everything on them off"), (way, inputs, "directions")):
            if self.i2c(addr, [reg] + v) is None or self.i2c(addr, [reg], len(v)) != v:
                raise Fault("%s (0x%x) does not keep its %s. Look at: the I2C bus, its buffer U1205, that chip" % (who, addr, what))

    def expander(self, addr, value):                                              # TCA6408A: the output register, read back
        self.out[addr] = value
        if self.i2c(addr, [1, value]) is None or self.i2c(addr, [1], 1) != [value]:
            raise Fault("the expander at 0x%x does not keep its output register" % addr)

    def pins(self, addr):
        a = self.i2c(addr, [0], 1)
        if a is None:
            raise Fault("the expander at 0x%x stopped answering" % addr)
        return a[0]

    def bits(self, addr, on=0, off=0):
        self.expander(addr, (self.out[addr] | on) & ~off)

    def bits16(self, addr, on=0, off=0):                                          # TCA9555 of rev C: both output registers, read back
        v = self.wide[addr] = (self.wide[addr] | on) & ~off
        if self.i2c(addr, [2, v & 255, v >> 8]) is None or self.i2c(addr, [2], 2) != [v & 255, v >> 8]:
            raise Fault("the expander at 0x%x does not keep its output registers" % addr)

    def pins16(self, addr):
        a = self.i2c(addr, [0], 2)
        if a is None:
            raise Fault("the expander at 0x%x stopped answering" % addr)
        return a[0] | a[1] << 8

    def hold(self, on):
        """The analog loop's integrator held (rev B had a line of its own for it, LOOP_HOLD)."""
        self.port[1] = self.port[1] & ~LOOP_HOLD | LOOP_HOLD * bool(on)
        if self.i2c(E2, [3, self.port[1]]) is None:
            raise Fault("U1202 (0x22) does not take LOOP_HOLD")

    def degrees(self, addr):
        """One of the four thermometers on I2C, in C. They answer while the carrier loop has the serial bus."""
        a = self.i2c(addr, [0], 2)
        if a is None:
            raise Fault("the thermometer at 0x%x does not answer. Look at: U1690 (0x48), U1691 (0x49), U1692 (0x4c), U1693 (0x4d)" % addr)
        return ((a[0] << 8 | a[1]) ^ 0x8000) / 256 - 128

    def cal(self, on):
        """CAL_ON: the FPGA's own fast switch of the tone. It counts only for the way that the expander has armed."""
        self.wr(0x14, self.rd(0x14) & ~CAL_ON | CAL_ON * bool(on))

    def currents(self):
        """(from the carrier, from the jack), A. Both sensors have to answer, and together they have to show the card's own current, 0.6 A or more: a dead one reads 0, and 0 is what the other supply's reads when all is well."""
        t = self.telemetry([9, 10])
        fmc, jack = t[9] / 0.48, t[10] / 0.24
        if fmc + jack < 0.3:
            raise Fault("the card runs, and neither current sensor says so: %.2f A from the carrier, %.2f A from the jack. Look at: ILM of U200 and U350, R1238, R1240, C1229, C1230 at U1220's channels 9 and 10" % (fmc, jack))
        return fmc, jack

    def room(self, more, what):
        """Before a load of `more` amperes goes on, and after it (more = 0): is there a supply for it? The jack's gives 2.5 A. From the carrier the card takes FMC_MOST at most: the clock and the tone with the PA off come to 1.1 A, with
        it to 1.25 (docs/MODEL_CHECKS.md). Nothing goes on while the currents cannot be read, as while the gateware's loop has the serial bus."""
        if self.rd(0x0C) & 64:
            raise Fault("%s: the carrier loop has the serial bus, so the supply's current cannot be read. Switch the loop off first" % what)
        fmc, jack = self.currents()
        if fmc > 0.1 and fmc + more > FMC_MOST:
            raise Fault("%s: the carrier's 12 V %s %.2f A, over the FMC's 1 A%s. 12 V in the DC jack takes it off the carrier; or switch the PA off first" % (
                what, "gives" if not more else "would go to", fmc + more, " (the jack gives %.2f A: its eFuse does not hold the carrier's off)" % jack if jack > 0.1 else ""))

    def tone(self, on, where="rx"):
        """The calibration tone, armed and switched on. rx: at the receiver's input over R801; ant: at the ANT jack, behind the T/R switch. The gate may oscillate by itself without a clock: the station clock comes first, and at the end the gate's supply goes first."""
        if on:
            self.room(0.10 if self.pins16(E4) & PG_ST else 0.26, "the tone and its clock")
            self.station_clock()
            self.bits16(E3, TONE_EN)
            self.wait(600)
            if not self.pins16(E4) & PG_TONE:
                raise Fault("3V3_TONE does not come up. Look at: U1660")
            self.room(0, "the tone is on")
            self.bits16(E4, *((CAL_RX_ARM, CAL_ANT_ARM) if where == "rx" else (CAL_ANT_ARM, CAL_RX_ARM)))
            self.cal(True)
        else:
            self.cal(False)
            self.bits16(E4, 0, CAL_RX_ARM | CAL_ANT_ARM)
            self.bits16(E3, 0, TONE_EN)

    def apart(self):
        """The state for a link: two switches between TX OUT and RX IN. U780 leads the transmitter's tap to its detector, and U1680 leads R801 at the receiver to the tone's line, whose supply is off. The self-test's way then loses 89 to
        106 dB, computed; with U780 alone 66 to 81, and a link of 1 km asks for 74 or more (sim/aslaid/selftest_path.py; sim/concept/NOTES.md, section 7). A gateware of its own for a link holds CAL_ON high for it."""
        self.bits(E0, ST_V1, ST_V2)
        self.bits16(E3, 0, TONE_EN)
        self.bits16(E4, CAL_RX_ARM, CAL_ANT_ARM)
        self.cal(True)

    def mixer(self, n=8):
        """The mean of n readings of the transmit monitor's mixer, volts between its legs: the ADS1115 at +-0.256 V, 860 readings a second."""
        got = []
        for _ in range(n):
            if self.i2c(MONITOR, [1, 0x8B, 0xE3]) is None:                        # one conversion, AIN0 less AIN1
                raise Fault("the monitor's converter at 0x4b does not answer. Look at: U1721")
            for _ in range(20):
                self.wait(1.2)
                a = self.i2c(MONITOR, [1], 2)
                if a is None:
                    raise Fault("the monitor's converter at 0x4b stopped answering. Look at: U1721")
                if a[0] & 0x80:
                    break
            else:
                raise Fault("U1721 does not end a conversion")
            a = self.i2c(MONITOR, [0], 2)
            if a is None:
                raise Fault("the monitor's converter at 0x4b stopped answering. Look at: U1721")
            got.append(((a[0] << 8 | a[1]) ^ 0x8000) - 32768)
        return sum(got) / n * 0.256 / 32768

    def monitor(self, idle=0.0):
        """The transmitter's phase against the station's comb, in radians, and the mark's size in volts: pilots at +I, -I, +Q, -Q, each held while the slow converter reads.
        Wants the tone's supply, the transmitter on at +17 dBm or more (10 dB at its attenuator), and TX OUT on the T/R switch's TX jack.
        idle: how far the trims have moved the rest point along I, in units of a full I: 0 as bring-up leaves them, 0.5 with the idle's trim on.
        The mixer limits, so it follows a pilot's direction and not its size: each reading is A cos(the pilot's angle + phase) + the mixer's offset. With the trim on, the Q pilots point at +-63 deg and not +-90,
        and plain differences read up to 3.2 deg (1.7 ps) wrong (found 2026-12-28, sim/twtt/revc/monitor.py). So the three unknowns are fitted to the four readings at the angles the pilots really have."""
        keep, v = self.rd(0x70), []
        for p in (0x3F, 0x30, 0xF3, 0x03):                                        # the pairs at rest on the other axis; TXI is 3..0, TXQ 7..4
            self.wr(0x70, p)
            self.wait(1)                                                          # the filter: 1 kohm and 100 nF a leg
            v.append(self.mixer())
        self.wr(0x70, keep)
        return monitor_fit(v, idle)

    def select(self, name):
        if self.rd(0x0C) & 64:                                                    # the loop writes its DAC every 0.9 us: with another chip selected, that one would take the words
            raise Fault("%s: the carrier loop has the serial bus. Switch the loop off first (loop_off), or borrow the bus from it (quiet_bus)" % name)
        if self.port[0] & 7 != SEL[name]:
            self.port[0] = self.port[0] & ~7 | SEL[name]
            if self.i2c(E2, [2, self.port[0]]) is None:
                raise Fault("U1202 (0x22) does not take the select address")

    def spi(self, part, bits, value, falling=False, frame=True, read=0):
        """One frame, most significant bit first; returns what came back, `bits` long. read: so many last bits are the part's, on the data line."""
        self.select(part)
        if bits > 64:
            self.wr(0x28, value >> 64)
        if bits > 32:
            self.wr(0x24, value >> 32)
        self.wr(0x20, value)
        self.wr(0x2C, bits | falling << 8 | frame << 9 | read << 16 | 10 << 24)
        a = self.l.ask("p").split()
        if len(a) != 3:
            raise Fault("the serial engine does not finish a frame")
        return (int(a[0], 16) << 64 | int(a[1], 16) << 32 | int(a[2], 16)) & ((1 << bits) - 1)

    # ---- the parts
    def thresholds_raw(self, w):                                                  # three words: U930, U931, U932. The first one sent goes the farthest
        b = self.spi("thresholds", 72, w[2] << 48 | w[1] << 24 | w[0], falling=True)
        return [b & 0xFFFFFF, b >> 24 & 0xFFFFFF, b >> 48]

    def dac_reg(self, reg):
        self.thresholds_raw([(0x80 | reg) << 16] * 3)
        return [x & 0xFFFF for x in self.thresholds_raw([0, 0, 0])]

    def dac_volts(self, chip, out, v):
        w = [0, 0, 0]
        w[chip] = (8 + out) << 16 | min(4095, max(0, round(v / 5 * 4096))) << 4
        self.thresholds_raw(w)

    def trim(self, leg, v):
        self.dac_volts(2, TRIMS[leg], v)

    def threshold(self, line, v):
        """The threshold of one input, in volts where its comparator sits: an arm's leg, or a jack's tap. With the 50 ohm on, the tap has half the jack's volts.
        A jack's converter gives 0.6 x DAC - 1 V behind 200 ohm, and the comparator's own output pulls at that through 3k3 (its hysteresis): 5.7 % of the way to the output's 1.2 V, which is taken off here. What is left is the
        hysteresis itself, 10 mV up before a rise and 10 mV down before a fall."""
        if line[1] in "WG":
            return self.dac_volts(*DAC[line], v)
        u = v + (v - LVDS_MID) * HYST[0] / HYST[1]
        if not -1.0 <= u <= 2.0:
            raise ValueError("a threshold of %.2f V: -0.87 to +1.95 V can be set" % v)
        self.dac_volts(*DAC[line], (u + 1.0) / 0.6)

    def attenuator(self, which, db, load=False):
        code = round(db * 4)
        if not 0 <= code <= 127:
            raise ValueError("0 to 31.75 dB")
        if which == "tx" and db < TX_LEAST_DB and not load:                        # 7 dB make +20 dBm of one axis alone, 10 dB of a grid's corner; at 0 dB TX OUT gives some 26, more than the T/R switch takes while it is thrown (+24)
            raise Fault("the transmit attenuator stays: %g dB is for a load on TX OUT alone (load=True)" % db)
        if which == "rx" and db < self.att_rx:                                    # every step down: the comparators' inputs pass their 3.6 V before the demodulator is at risk (docs/BRINGUP.md section 3)
            v = self.telemetry([1])[1]
            if not DET_RANGE[0] < v < DET_RANGE[1]:
                raise Fault("the receive attenuator stays at %g dB: the receive detector says %.2f V, which no signal gives. Look at: U840, telemetry channel 1" % (self.att_rx, v))
            if db < RX_BLIND_DB and not self.det_ok:                              # an open tap (R835, C835) reads as silence does: only a signal that the converter sees as well tells them apart
                raise Fault("the receive attenuator stays at %g dB: nobody has yet seen the receive detector follow a signal. `selftest` proves it, with the transmitter" % self.att_rx)
            there = 15 - v / 0.022 + self.det_db + self.att_rx - db
            if there > CMP_SAFE_DBM:
                raise Fault("the receive attenuator stays at %g dB: with %g the demodulator would get about %+.0f dBm, and the window comparators' inputs more than their 3.6 V" % (self.att_rx, db, there))
        self.spi(which + "_att", 8, int("{:08b}".format(code)[::-1], 2), frame=False)
        if which == "rx":
            self.att_rx = db

    def mute(self, which):
        """Both outputs of a synthesizer off: before its reference changes under it."""
        self.spi(which + "_synth", 32, max2871.regs(5800.0)[0][1] & ~max2871.OUTPUTS)

    def sleep(self, which):
        """A synthesizer in power-down, before another frequency comes to its reference pin; synth() wakes it."""
        self.mute(which)
        self.spi(which + "_synth", 32, max2871.regs(5800.0)[0][3] | 1 << 5)

    def osc(self, frames):
        """Frames on the station oscillator's own bus: (what is sent, a None in it for a second start; how many bytes are read back). For each the bytes read, or None where one that was sent
        was refused. The gateware has only the bare lines yet: steering the oscillator at a rate worth the name is the timing gateware's work."""
        out = []

        def lines(c, d):
            out.extend(("w 18 %x" % ((not c) * 4 | (not d) * 8), "s 2"))

        def byte(v, ack=1):                                                       # v's bits, then the ninth; the lines are looked at while the clock is high
            for d in [v >> k & 1 for k in range(7, -1, -1)] + [ack]:
                lines(0, d), lines(1, d)
                out.append("r 1c 1")
                lines(0, d)
        for sent, n in frames:
            lines(1, 1), lines(1, 0)
            for v in sent:
                if v is None:
                    lines(0, 1), lines(1, 1), lines(1, 0)
                else:
                    byte(v)
            for k in range(n):
                byte(255, k == n - 1)
            lines(0, 0), lines(1, 0), lines(1, 1)
        s = [int(a, 16) >> 3 & 1 for q, a in zip(out, self.l.asks(out)) if q[0] == "r"]
        got = []
        for sent, n in frames:
            k = sum(v is not None for v in sent)
            b, s = [s[9 * i:9 * i + 9] for i in range(k + n)], s[9 * (k + n):]
            got.append(None if any(x[8] for x in b[:k]) else [int("".join(map(str, x[:8])), 2) for x in b[k:]])
        return got

    def oscillator(self, reg, n=1):
        """n registers of the station oscillator Y1510 (Si549). None: it does not answer."""
        a = self.osc_at or 0x55
        return self.osc([([a << 1, reg, None, a << 1 | 1], n)])[0]

    def station_clock(self):
        """The station's supply up and its oscillator at 250 MHz. The Si549 that distributors stock, 549BACB001937ACG, starts at 125 MHz, at an address that no public page gives; it is the only
        chip on this bus, so it is looked for. One that runs at 250 MHz already is left alone, for the setting stops its output for some 40 ms. What was set is gone when the supply goes."""
        if not self.pins16(E4) & PG_ST:
            self.room(0.17, "the station clock")
        self.bits16(E3, ST_EN)
        self.wait(600)
        if not self.pins16(E4) & PG_ST:
            raise Fault("3V3_ST does not come up. Look at: U1500")
        look = "Look at: Y1510, the shifter U1501, R1510 to R1514, the connector's G3 (ST_SCL) and G18 (ST_SDA)"
        if not self.osc_at:
            at = [0x55] + [a for a in range(0x08, 0x78) if a != 0x55]
            hit = [a for k in range(0, len(at), 16) for a, r in zip(at[k:k + 16], self.osc([([a << 1], 0) for a in at[k:k + 16]])) if r is not None]
            if len(hit) != 1:
                raise Fault("the station's oscillator %s. %s" % ("answers at no address" if not hit else "seems to answer at %d addresses: its data line is held low" % len(hit), look))
            self.osc_at = hit[0]
        now, runs = self.oscillator(23, 9), self.oscillator(17)
        if now is None or runs is None:
            raise Fault("the station's oscillator is silent. " + look)
        if now[:2] + now[3:] != [v for r, v in SI549_250 if 23 <= r <= 31] or not runs[0] & 1:
            for r, v in SI549_250:
                if self.osc([([self.osc_at << 1, r, v], 0)])[0] is None:
                    raise Fault("the station's oscillator refuses register %d. %s" % (r, look))
                if r == 7:
                    self.wait(40)                                                 # it calibrates: 30 ms by its sheet, 40 until all has settled
            self.wait(1)
        return self.osc_at

    def synth(self, which, mhz, ref=25.0):
        # The phase detector stays at 25 MHz from the station's 125 MHz too: the band select clock can be no higher, and at a whole multiple of 125 MHz the
        # start of a divider by five moves the carrier by whole periods
        words, got = max2871.regs(mhz, ref, max(1, round(ref / 25)))
        first, rest = max2871.start(words)
        for w in first:
            self.spi(which + "_synth", 32, w)
        self.wait(21)
        for w in rest:
            self.spi(which + "_synth", 32, w)
        self.wait(2)
        return got

    def vcxo(self, code):
        self.spi("vcxo", 24, int(min(65535, max(0, code))), falling=True)

    def adc_w(self, reg, v):
        self.spi("adc", 24, reg << 8 | v)

    def adc_r(self, reg):
        return self.spi("adc", 24, 0x8000 << 8 | reg << 8, read=8) & 255

    def telemetry(self, channels=range(16)):
        """Volts at the converter's pins. The answer to a frame's channel comes two frames later, with the channel's number before it. A word with another number in that place is no answer:
        asking for a channel that is not there is then a Fault, never a 0."""
        ch, got = list(channels), Volts()
        w = [self.spi("telemetry", 16, 0x1800 | k << 7 | self.fan) for k in ch + [ch[-1]] * 2]
        for k, x in zip(ch, w[2:]):
            if x >> 12 == k:
                got[k] = (x & 4095) / 4096 * VREF
        return got

    # ---- clocks
    def count(self, off):
        """MHz at a clock counter, from a gate that began after this call."""
        n = self.rd(0xC4)
        for _ in range(4000):
            if (self.rd(0xC4) - n) & 0xFFFFFFFF >= 3:
                return self.rd(off) * self.khz / self.gate / 1000
            self.wait(1)
        raise Fault("the gateware's clock gate stands still")

    # ---- captures
    def capture(self, log2=3, n=4096):
        """n means of 2^log2 samples, I + jQ, full scale 1."""
        self.wr(0x90, log2)
        self.wr(0x94, 1)
        return self.captured(n)

    def captured(self, n):
        """The first n words of the capture that was started, once all its 4096 are in."""
        import numpy as np
        for _ in range(400):
            if self.rd(0x0C) & 16:
                break
            self.wait(1)
        else:
            raise Fault("the capture does not end: no data clock from the converter (U910, its oscillator Y690, 1V8_ADC)")
        a = np.array([int(x, 16) for x in self.l.ask("R 98 %d" % n).split()], dtype=np.uint32)
        return (a >> 16).astype(np.uint16).astype(np.int16) / 32768 + 1j * (a & 0xFFFF).astype(np.uint16).astype(np.int16) / 32768

    def beat(self, log2=3):
        """(Hz, amplitude, mean) of the strongest line in I + jQ, less the arms' offsets."""
        import numpy as np
        z = self.capture(log2)
        m, n = z.mean(), len(z)
        s = np.fft.fft((z - self.offset) * np.hanning(n)) * 2 / n                 # two oscillators that agree put the beat at zero, where the arms' offsets are
        k = int(np.argmax(abs(s)))
        a, b, c = (abs(s[(k + j) % n]) for j in (-1, 0, 1))
        d = (c - a) / (2 * b - a - c) / 2 if 2 * b > a + c else 0.0
        return (((k + n // 2) % n - n // 2) + d) * 80e6 / 2 ** log2 / n, float(b), m

    def faint(self, hz):
        """The amplitude of a line of known frequency, down to -80 dB of full scale. The calibration tone moves the converter by a tenth of one of the eight-bit steps that reach the connector, and the
        receiver's own noise by as little, so one record shows it many times too small or too large by where the arms' offsets happen to stand. The converter adds a number to its fourteen bits
        before the lower six are dropped (its register 0x10): eight records an eighth of a step apart, and their mean is the line's true size."""
        import numpy as np
        got = []
        for k in range(8):
            self.adc_w(5, 3), self.adc_w(0x10, (8 * k - 32) & 255), self.adc_w(0xFF, 1)
            self.wait(1)
            z = self.capture(5)
            n = np.arange(len(z))
            got.append(abs(((z - z.mean()) * np.hanning(len(z)) * np.exp(-2j * np.pi * hz * 32 / 80e6 * n)).sum()) * 2 / len(z))
        self.adc_w(0x10, 0), self.adc_w(0xFF, 1)
        return float(np.mean(got))

    # ---- the steps
    def step(self, name, got, want, ok, look):
        self.say("  %-46s %-24s %s" % (name, got, "ok" if ok else "FAULT: should be %s" % want))
        if not ok:
            raise Fault("%s: %s, should be %s. Look at: %s" % (name, got, want, look))

    def start(self):
        self.say("the gateware")
        a = self.rd(0, 2)
        self.step("register 0", "%08x" % a[0], "434c464d", a[0] == 0x434C464D, "the bitstream")
        self.wr(8, 0xA5C35A3C)
        self.step("scratch register", "%08x" % self.rd(8), "a5c35a3c", self.rd(8) == 0xA5C35A3C, "the register bus")
        g = self.rd(0x48)
        self.gate, self.khz = 1 << (g & 255), g >> 8
        self.say("the I2C bus (it works from the carrier's 3.3 V and the module's 3V3_D)")
        self.wr(0x14, 0)                                                          # TX_ON low, and nothing driven on the pins that a rev B drives itself
        self.wr(0x18, 0)
        s = self.rd(0x1C)
        strap, s = s >> 2 & 1, s & 3
        if self.l.bus == "pins":
            self.step("the two lines at rest", "SCL %d, SDA %d" % (s & 1, s >> 1), "both 1", s == 3, "the carrier's pull-ups, 3P3VAUX, a line on ground")
        else:
            self.say("  the two lines at rest: not seen from here, this carrier's bus is the processor's. A line on ground shows as silence below")
        for a, what, look in ((EEPROM, "U101, the identity EEPROM", "is the card seated, and in the connector this bitstream is for? Then 3P3VAUX, U101, GA0 and GA1"), (E0, "U1200", "12V_BUS, 3V3_D, the buffer U1205 of the I2C bus (TCA4307 or TCA9511A)"),
                              (E1, "U1201", "U1201 and its ADDR pin"), (E2, "U1202", "U1202 and its address pins")):
            got = self.i2c(a, [0], 1)
            self.step("%s at 0x%x" % (what, a), "answers" if got is not None else "silent", "answers", got is not None, look)
        # Which card. A rev C has an expander at 0x23; TR_ARM on it is cleared before anything else, the value before the direction, because an expander keeps
        # its state when only the FPGA is loaded anew. Then the EEPROM and the strap (U1202's P17 is LOOP_HOLD here; a rev B holds it by a pull-up of 100 kohm alone).
        c = self.i2c(E3, [0], 1) is not None
        if c:
            self.direct(E3, [0, 0], [0, 0], "U1203")
        part = self.part_number()
        rev = part.rsplit("rev ", 1)[-1] if part and "rev " in part else None
        self.step("the card's revision", "%s; 0x23 %s; CLK1_M2C_N %d" % (part or "EEPROM blank", "answers" if c else "silent", strap), "rev C or blank; 0x23 answers; 1", c and strap and (part is None or rev == "C"),
                  "the label on the card. This program and its bitstreams are for rev C alone (rev B's are on the branch main). If it is a rev C: U1203, R101 (4.7 kohm to VADJ), and the EEPROM's image (docs/FRU_EEPROM.md)")
        self.wr(0x14, CARD_C)                                                     # now CAL_ON and the station oscillator's bus may be driven
        self.wait(3)
        self.step("the gateware's own look at the strap", "%d" % bool(self.rd(0x14) & CARD_C), "1", bool(self.rd(0x14) & CARD_C), "ST_SCL at G3: R101 (4.7 kohm to VADJ); an older bitstream, whose program this is not")
        self.step("U1204 at 0x24", "answers" if self.i2c(E4, [0], 1) else "silent", "answers", self.i2c(E4, [0], 1) is not None, "U1204 and its address pins")
        self.direct(E4, [LOOP0_EN_N | VCXO_B_EN_N, 0], [PG_ST | PG_TONE, 255], "U1204")
        self.wide = {E3: 0, E4: LOOP0_EN_N | VCXO_B_EN_N}
        w = self.pins16(E3), self.pins16(E4)
        self.step("U1203's and U1204's pins follow", "%04x %04x" % w, "0000 ff30", w[0] == 0 and w[1] & 0xFF3F == 0xFF30, "a pin of U1203 or U1204 held by something else")
        for n, a in TEMPS.items():
            c = self.degrees(a)
            self.step("the thermometer at the %s" % n, "%.1f C" % c, "5 to 80 C", 5 < c < 80, "the fan; U%d" % (1690 + list(TEMPS).index(n)))
        self.step("the transmit monitor's converter at 0x4b", "answers" if self.i2c(MONITOR, [0], 2) else "silent", "answers", self.i2c(MONITOR, [0], 2) is not None, "U1721, its ADDR pin on SCL")
        self.direct(E0, [LED_EN | LED_STAT], [0], "U1200")
        self.direct(E1, [0], [FLT_N | LD_RX | LD_TX], "U1201")
        self.direct(E2, AT_REST, [0, 0x40], "U1202")
        self.out = {E0: LED_EN | LED_STAT, E1: 0}
        self.port = list(AT_REST)
        # The trigger outputs' drivers stay off: pulses() opens the one it needs, for as long as it needs it. OUT4 and OUT5 also carry the station's 10 MHz and 1 pps to the clean jacks, and a
        # driver that followed a 125 MHz there would take some 0.8 W (docs/REVC_PLAN.md)
        if self.rd(0x8000) == 0x54494D45:                                         # the bitstream with the timing core: one program at a time has the jacks
            own = self.rd(0x8804) & 63
            self.step("the timing core leaves the outputs alone", "%02x" % own, "00", own == 0, "gateware/timing/sw/timing.py is still at work on this carrier, or ended without letting go: end it first")
        self.step("U1200's pins follow its register", "%02x" % self.pins(E0), "90", self.pins(E0) == 0x90, "a pin of U1200 held by something else")
        p = self.pins(E1)
        self.step("U1201: outputs low, FLT_N", "%02x" % p, "FLT_N high, bits 0, 1, 5 to 7 low", p & 0xE7 == FLT_N, "an eFuse's fault output (FLT_N low), or a pin of U1201 held")
        w = self.i2c(E2, [0], 2)
        self.step("U1202's pins follow its registers", "%02x %02x" % tuple(w), "7f c7 or 7f 87", w[0] == AT_REST[0] and w[1] & 0xBF == AT_REST[1], "a pin of U1202 held by something else")

    def supplies(self):
        self.say("the supplies, by telemetry (U1220 needs VADJ, for its reference, and \"rails good\", for the serial bus)")
        self.wait(500)                                                            # the regulators' last 13 % take their time (docs/BRINGUP.md section 2)
        for _ in range(2):
            self.spi("telemetry", 16, 0x400F)                                     # GPIO0 to 3 are outputs
        t = self.telemetry()
        if set(t) != set(range(16)):
            self.step("U1220 names its channels", "%d of 16" % len(t), "16", False, "RAILS_PG at R209 (about 3.3 V when every supply is good), the translators U400 and U405, U402's selects, U1220")
        for ch, (n, k, lo, hi) in RAILS.items():
            v = t[ch] * k
            self.step(n, "%.2f V" % v, "%.2f to %.2f V" % (lo, hi), lo <= v <= hi, "that supply and its divider at channel %d" % ch)
        self.step("8V0_PA (off)", "%.2f V" % (t[8] * 4), "under 1 V", t[8] * 4 < 1.0, "PA_EN, U210")
        i = max(t[9] / 0.48, t[10] / 0.24)
        self.step("current from 12 V", "%.2f A" % i, "0.3 to 1.0 A", 0.3 <= i <= 1.0, "a short, or a supply that did not start")
        if self.jack_wanted:
            self.from_jack()
        self.step("the mast feeds (off)", "%.2f, %.2f V" % (t[11], t[12]), "0", max(t[11], t[12]) < 0.05, "MAST_TX_EN and MAST_RX_EN, U1301, U1351")
        for ch, n in ((13, "the PA's"), (14, "the demodulator's"), (15, "the oscillators'")):
            c = self.celsius(t[ch])
            self.step("temperature, " + n, "%.0f C" % c, "5 to 80 C", 5 < c < 80, "the fan; the thermistor's divider")
        c = [self.celsius(t[ch]) for ch in (13, 14, 15)]
        self.step("the three thermistors together", "%.0f K apart" % (max(c) - min(c)), "under 14 K", max(c) - min(c) < 14, "R1246, R1248, R1250 (10 k each): twice the value reads 20 K wrong")
        return t

    @staticmethod
    def celsius(v, beta=3380.0):
        v = min(max(v, 1e-3), VREF - 1e-3)
        return 1 / (1 / 298.15 + math.log(v / (VREF - v)) / beta) - 273.15

    def converter(self):
        self.say("the converter U910")
        a = self.adc_r(1)
        self.step("its chip number", "%02x" % a, "23", a == 0x23, "U407 (its select), 1V8_ADC, SPI_SCLK and SPI_MOSI at the connector")
        mode = 0xA0 if self.vadj < 2.1 else 0x20                                  # both channels on A's pins, offset binary; the 1.8 V drivers, or the 3.3 V ones for a VADJ of 2.5 V
        for reg, v in ((0x05, 3), (0x14, mode), (0x09, 1), (0x0D, 0), (0xFF, 1)):
            self.adc_w(reg, v)
        self.step("interleaved output", "%02x" % self.adc_r(0x14), "%02x" % mode, self.adc_r(0x14) == mode, "U910's transfer register")
        f = self.count(0x44)
        self.step("its data clock", "%.2f MHz" % f, "80 MHz", abs(f - 80) < 0.2, "Y690, 1V8_ADC, ADC_DCO at G2")
        # which edge carries which channel, and every data line, from the converter's own patterns: A full, B empty
        self.adc_w(5, 1), self.adc_w(0x0D, 2), self.adc_w(5, 2), self.adc_w(0x0D, 3), self.adc_w(5, 3), self.adc_w(0xFF, 1)
        z = self.capture(0, 64)[8:]
        if (z.real < -0.9).all() and (z.imag < -0.9).all():
            self.wr(0x14, CARD_C | EDGES)
            z = self.capture(0, 64)[8:]
            self.say("  the edges are the other way round: exchanged in the gateware")
        # A = +Q at full scale gives Q = +1; B = -I at zero gives I = +1
        good = (z.real > 0.98).all() and (z.imag > 0.98).all()
        self.step("pattern: channel A full, channel B empty", "I %+.3f, Q %+.3f" % (z.real.mean(), z.imag.mean()), "+1.000, +0.992", good, "a data line of ADC_D4 to D11 that is stuck or exchanged")
        self.adc_w(5, 3), self.adc_w(0x0D, 4), self.adc_w(0xFF, 1)
        z = self.capture(0, 64)[8:]
        seen = sorted({round(x * 128) for x in z.imag})
        self.step("pattern: checkerboard", "%s" % seen, "[-43, 42]", seen == [-43, 42], "two data lines joined or exchanged")
        # One bit alone, all the way through the converter's word. Full, empty and the checkerboard are the same when two lines two places apart are exchanged; this is not
        self.adc_w(0x0D, 8), self.adc_w(5, 3)
        walk = []
        for k in range(16):
            self.adc_w(0x19, 1 << k & 255), self.adc_w(0x1A, 1 << k >> 8), self.adc_w(0xFF, 1)
            z = self.capture(0, 64)[8:]
            b = {(128 - round(x.real * 128), 128 + round(x.imag * 128)) for x in z}
            walk.append(b.pop() if len(b) == 1 else (-1, -1))
        seen = [x for x in walk if x != (0, 0)]
        self.step("pattern: one bit alone, D4 to D11", " ".join("%02x" % q if q == i else "%02x/%02x" % (q, i) for i, q in seen), "01 02 04 08 10 20 40 80", seen == [(1 << k, 1 << k) for k in range(8)],
                  "the line of ADC_D4 (01) to ADC_D11 (80) that shows in another's place")
        self.adc_w(0x0D, 0), self.adc_w(5, 3), self.adc_w(0xFF, 1)

    def dacs(self):
        self.say("the thresholds' converters U930, U931, U932")
        d = self.dac_reg(1)
        self.step("their numbers", " ".join("%04x" % x for x in d), "2816 three times", all(x & 0xFFFC == 0x2814 for x in d),
                  "the chain U930, U931, U932 in this order; CS_THR_N; MISO's way back (U405)")
        self.thresholds_raw([4 << 16 | 0xFF] * 3)                                 # a gain of two everywhere: 0 to 5 V
        for p in (0x5A3, 0xA5C):                                                  # a chain is tried with a pattern and its inverse, different in each chip; every output is set again below
            w = [p, p ^ 0xFFF, p]
            self.thresholds_raw([0xF << 16 | x << 4 for x in w])
            got = [x >> 4 for x in self.dac_reg(0xF)]
            self.step("a pattern through the chain", " ".join("%03x" % x for x in got), " ".join("%03x" % x for x in w), got == w, "U930, U931, U932 and the lines between them")
        for n in LINES + ["REFIN"]:
            self.threshold(n, VMID if n[1] in "WG" else 0.5)
        for n in TRIMS:
            self.trim(n, BIAS)
        a = self.dac_reg(7)
        self.step("reference alarms", " ".join("%d" % (x & 1) for x in a), "0 0 0", not any(x & 1 for x in a), "5V0_A under 5.0 V: they need it for their gain of two")
        self.say("every comparator and its threshold, one at a time")
        self.wr(0x50, 100)
        rest = {}
        for n in LINES:
            self.threshold(n, VMID + 0.15 if n[1] in "WG" else 0.4)
        self.wait(TH_MS)
        rest = self.rd(0x60)
        self.step("all fifteen lines with the thresholds above", "%04x" % rest, "0000", rest == 0, "a signal at a jack, or a comparator's line that is stuck: bit 0 is IW1, bit 9 IN0")
        for n, k in LINE.items():
            mid = VMID if n[1] in "WG" else 0.0
            self.threshold(n, mid - (0.15 if n[1] in "WG" else 0.4))
            self.wait(TH_MS)
            got = self.rd(0x60)
            self.threshold(n, mid + (0.15 if n[1] in "WG" else 0.4))
            self.step("%s alone rises under its input" % n, "%04x" % got, "%04x" % (1 << k), got == 1 << k, "the comparator of %s, its DAC output, its pair at the connector" % n)

    def clocks(self):
        self.say("the two oscillators and the reference's switches")
        shift = {}
        for sel, n, look in ((0, "the TCXO", "Y600, U1601, U1603, U665, U640"), (CLK_SEL, "the VCXO", "Y610, U640")):
            self.bits(E0, sel, CLK_SEL & ~sel)
            f = []
            for code in (6000, 59500):
                self.vcxo(code)
                self.wait(5)
                f.append(self.count(0x40))
            shift[n] = (f[1] - f[0]) / 25 * 1e6 * self.kv_sign
            self.step("REF_CLK from " + n, "%.2f MHz" % f[0], "25 MHz", abs(f[0] - 25) < 0.1, look)
        res = 1e6 / (25e3 * self.gate / self.khz)                                 # ppm a count
        self.step("the DAC moves the VCXO alone", "%.0f and %.0f ppm" % (shift["the TCXO"], shift["the VCXO"]), "0, and 130 to 300 ppm",
                  abs(shift["the TCXO"]) <= 1.01 * res and 130 - res < shift["the VCXO"] < 300 + res, "CLK_SEL and U640's select; U620, U630, the VCXO's control pin")
        self.bits(E0, 0, CLK_SEL)

    def receiver(self, mhz=5800.0):
        self.say("the receiver at %.1f MHz" % mhz)
        self.attenuator("rx", 31.75)
        self.vcxo(32768)
        self.synth("rx", mhz)
        ld = self.pins(E1) & LD_RX
        self.step("its synthesizer locks", "LD %d" % bool(ld), "1", bool(ld), "U500: 3V3_PLL_RX, the VCXO at its reference, its loop filter")
        self.vcxo(8192)
        self.wait(5)
        a = self.telemetry([0])[0] * 2.01
        self.bits(E0, LOOP_SEL)
        self.wait(5)
        b = self.telemetry([0])[0] * 2.01
        self.bits(E0, 0, LOOP_SEL)
        self.step("the VCXO's control: DAC, analog loop at rest", "%.2f, %.2f V" % (a, b), "0.41, 2.4 V", abs(a - 0.41) < 0.05 and abs(b - 2.4) < 0.15, "U630 and LOOP_SEL; U635; LOOP_HOLD and U638")
        self.vcxo(32768)
        self.wait(5)
        v = self.telemetry([0])[0] * 2.01
        self.step("the VCXO's control at half range", "%.2f V" % v, "1.55 to 1.75 V", 1.55 < v < 1.75, "U620, U630 (LOOP_SEL low), VREF_VC")
        z = self.capture(6, 4096).mean()
        self.offset = z
        self.step("the arms' offsets, no signal", "%+.3f, %+.3f" % (z.real, z.imag), "within 0.1 of full scale", abs(z) < 0.1, "the arms' amplifiers U860 and U870, VMID")

    def check(self):
        self.ok("a 500")
        self.start()
        self.supplies()
        self.converter()
        self.dacs()
        self.clocks()
        self.receiver()
        self.say("everything that needs no transmitter answers as it should")

    # ---- the transmitter, into a load
    def cool(self):
        """The PA's own thermistor, while the PA has its 8 V: over 80 C, or no reading that a thermistor gives, and the PA is off."""
        self.felt = time.monotonic()
        if not self.out[E0] & PA_EN:
            return
        v = self.telemetry([13]).get(13)
        c = None if v is None else self.celsius(v)
        if c is None or not -20 < c < PA_HOT:
            self.transmit(False)
            self.bits(E0, 0, PA_EN)
            raise Fault("the PA is off again: its thermistor reads %s, and it may be on from -20 to %d C. Look at: the fan and which way it blows; TH1233, telemetry channel 13" % ("nothing" if c is None else "%.0f C" % c, PA_HOT))

    def hands_off(self, plug, text):
        """Hands go to the jacks: no carrier and no 8 V on the PA while they do. Whoever wants them afterwards switches them on again: a wait at the keyboard ends the watchdog's leave in any case."""
        self.transmit(False)
        self.bits(E0, 0, PA_EN)
        plug(text)

    def transmit(self, on):
        if on:
            self.cool()
        if on and self.out[E0] & (ST_V1 | ST_V2) not in (ST_V1, ST_V2):           # one control of U780 high and one low, always: its sheet defines no other state. To the detector, then, away from the receiver
            self.bits(E0, ST_V1, ST_V2)
        self.bits16(E3, TR_ARM if on else 0, 0 if on else TR_ARM)                 # off: the switch goes to receive too. On: it goes to transmit, whether its jacks are used or not
        self.wr(0x14, self.rd(0x14) & (EDGES | CAL_ON | CARD_C) | (TX_ENABLE | TX_ON) * bool(on))
        if on and not self.rd(0x0C) & 2:
            raise Fault("the gateware does not raise TX_ENABLE: its watchdog is not fed")

    def selftest(self, mhz=5800.0):
        """The transmitter's tap goes to the receiver. Finds the beat, measures the VCXO's gain, closes the loop in the gateware and leaves it closed."""
        import numpy as np
        self.check()
        self.say("the transmitter, into the load at TX OUT")
        self.attenuator("tx", 31.75)
        self.wr(0x70, 0x3F)                                                       # +I and no Q
        self.synth("tx", mhz)
        ld = self.pins(E1) & LD_TX
        self.step("its synthesizer locks", "LD %d" % bool(ld), "1", bool(ld), "U520: 3V3_PLL_TX, REF_TX, its loop filter")
        self.room(0.15, "the PA")
        self.bits(E0, ST_V1 | PA_EN, ST_V2)                                       # the tap to the detector; the PA's 8 V while everything is still
        self.wait(100)
        t = self.telemetry([2, 8, 9, 10])
        self.step("8V0_PA", "%.2f V" % (t[8] * 4), "7.5 to 8.5 V", 7.5 < t[8] * 4 < 8.5, "U210, PA_EN")
        quiet = 15 - t[2] / 0.022
        self.alone(RX_BLIND_DB, 31.75)
        self.transmit(True)
        self.wait(2)
        lv = []
        for db in (30.0, 20.0, 10.0, TX_LEAST_DB):                                # one axis alone: +16 to +18 dBm at 10 dB, +19 to +21 at 7, by the bank's 1.8 or 2.5 V (sim/circuit/tx_levels.py)
            self.attenuator("tx", db)
            self.wait(2)
            lv.append(15 - self.telemetry([2])[2] / 0.022)
        d = np.diff(lv)
        self.step("the detector against the attenuator", " ".join("%.1f" % x for x in lv) + " dBm", "steps of 10, 10 and 3 dB, over %.0f" % quiet, abs(d - [10, 10, 10 - TX_LEAST_DB]).max() < 2.5 and lv[0] > quiet + 3,
                  "U750 (its latch LE_ATT_TX), the PA U770, the detector U790, the switch U780")
        self.transmit(False)
        self.wait(2)
        off = 15 - self.telemetry([2])[2] / 0.022
        self.step("TX_ENABLE low silences it", "%.1f dBm" % off, "under %.0f" % (lv[0] - 3), off < lv[0] - 3, "TX_MUTE, U1611, U1612: the modulator's disable")
        alone = []
        for arm, lines in ((TR_ARM, TX_ENABLE), (TR_ARM, TX_ON), (0, TX_ENABLE | TX_ON)):      # TX_ENABLE is the modulator's, TX_ON the T/R switch's, and neither counts before TR_ARM
            self.bits16(E3, arm, TR_ARM & ~arm)
            self.wr(0x14, self.rd(0x14) & (EDGES | CAL_ON | CARD_C) | lines)
            self.wait(2)
            alone.append(15 - self.telemetry([2])[2] / 0.022)
        self.transmit(False)
        self.step("TX_ENABLE alone, TX_ON alone, both without TR_ARM", "%.1f, %.1f, %.1f dBm" % tuple(alone), "%.0f, then both under %.0f" % (lv[-1], lv[0] - 3), abs(alone[0] - lv[-1]) < 2.5 and max(alone[1:]) < lv[0] - 3,
                  "TX_ENABLE and TX_ON at the connector's pins, U400, U1610, U1611, R1610")
        self.attenuator("tx", 10.0)
        self.bits(E0, ST_V2, ST_V1)                                               # now to the receiver
        self.transmit(True)
        self.say("the receiver hears it")
        look = "the self-test path (U780, R801 to R803), the receiver's amplifiers and their chokes, the attenuator U820, the demodulator U850, the synthesizers' output coils"
        # At 10 dB the last amplifier gives +17 dBm, far from its bend. The path loses 44 to 58 dB from jack to jack, by the frequency and the resistors' own capacitance (computed on the copper):
        # the receiver steps by 5 dB, so that a good board finds its beat before the guard has to speak
        for db, less in ((20.0, 10.0), (15.0, 10.0), (10.0, 10.0), (5.0, 10.0), (0.0, 10.0), (0.0, TX_LEAST_DB)):
            if db < RX_BLIND_DB and not self.det_ok:                              # the converter sees the beat at 10 dB already, so the detector can be proven here; only then is the receiver opened whole
                self.step("the beat, with 10 dB", "%.3f of full scale" % a0, "over 0.02", a0 > 0.02, look)
                self.open_alone(a0, RX_BLIND_DB)
            self.attenuator("tx", less)
            self.attenuator("rx", db)
            self.wait(1)
            f0, a0, _ = self.beat()
            if a0 > 0.2:
                break
        self.step("the beat", "%.1f kHz, %.2f of full scale" % (f0 / 1e3, a0), "under 700 kHz, over 0.1", abs(f0) < 700e3 and a0 > 0.1, look)
        if self.det_ok:
            tap = self.detector(a0)
        else:
            tap = self.open_alone(a0, db)
        if tap < 16:                                                              # 18 to 22 by the layout; a detector's own spread is some 3 dB, so this is no stop
            self.doubt = "the receive detector reads only %.1f dB under the demodulator, a good board 18 to 22: the demodulator gives too little, as with an open leg of the oscillator (L501, L502, U500's pins 12 and 13) or of its own outputs (U850's pins 3, 4, 15 and 16)" % tap
            self.say("  note: " + self.doubt)
        # Eight of the converter's fourteen bits reach the connector: a beat that stands still sits on one code. So the transmitter goes 100 kHz further away for this.
        self.synth("tx", mhz + math.copysign(0.1, f0) * self.side)
        self.wait(5)
        f1, a1, _ = self.beat()
        self.step("the transmitter 0.1 MHz further away", "%.1f kHz" % (f1 / 1e3), "%.1f kHz" % ((f0 + math.copysign(1e5, f0)) / 1e3), abs(abs(f1 - f0) - 1e5) < 3e3, "the synthesizers U500 and U520: their serial words")
        v0 = self.telemetry([1])[1]
        lv = []
        for more in (0.25, 1.0, 4.0, 10.0):
            self.attenuator("rx", db + more)
            self.wait(1)
            lv.append(20 * math.log10(a1 / max(self.beat()[1], 1e-6)))
        v1 = self.telemetry([1])[1]
        self.attenuator("rx", db)
        self.step("the receive attenuator: 0.25, 1, 4, 10 dB", " ".join("%.2f" % x for x in lv), "0.05 to 0.6, 0.4 to 1.6, 3.2 to 4.8, 8.8 to 11.2", all(lo < x < hi for x, (lo, hi) in zip(lv, ATT_STEPS)), "U820: LE_ATT_RX, SCLK, MOSI at its pins")
        self.step("the receive detector follows", "%.0f mV" % ((v1 - v0) * 1e3), "150 to 300 mV", 0.15 < v1 - v0 < 0.30, "RXDET_V, telemetry channel 1")
        self.own_leak(self.beat(5)[0], db)
        self.synth("tx", mhz)
        self.wait(5)
        r = self.lock(self.beat()[0])
        self.trims()
        self.null_leak()
        self.points()
        return r

    def alone(self, *settings):
        """Nothing is sent: only an oscillation of the receiver's own amplifiers puts power on its detector (sim/aslaid/rail_loop.py)."""
        got = []
        for db in settings:
            self.attenuator("rx", db)
            self.wait(2)
            got.append(15 - self.telemetry([1])[1] / 0.022)
        self.step("the receiver alone, %s dB" % " and ".join("%g" % x for x in settings), ", ".join("%.0f" % x for x in got) + " dBm at its detector", "under -30", max(got) < -30,
                  "the receiver's amplifiers oscillate, or a signal comes in at RX IN: 50 ohm there, and look again. C810 and C830 are 1 nF; R810 and R830 can be 4.7 ohm")

    def open_alone(self, a0, db):
        """The detector is proven with the beat at hand; then the transmitter goes off and the receiver, whole open, is listened to alone."""
        tap = self.detector(a0)
        self.transmit(False)
        self.alone(0.0)
        self.attenuator("rx", db)
        self.transmit(True)
        self.wait(1)
        return tap

    def detector(self, a0):
        """The receive detector against the converter, which sees a beat of a0 of full scale. From here the attenuator's guard knows it, and lets it open the receiver whole."""
        tap = FULL_DBM + 20 * math.log10(max(a0, 1e-5)) - 15 + self.telemetry([1])[1] / 0.022
        self.step("the receive detector under the demodulator", "%.1f dB" % tap, "12 to 30 dB", 12 < tap < 30, "RXDET_V, telemetry channel 1; its tap R835 (1 kohm) into R840 (51 ohm), C835, U840")
        self.det_db, self.det_ok = tap, True
        return tap

    def point(self, i, q, looks=1):
        """The mean of I + jQ with a pattern on the transmit pairs, the loop holding still meanwhile; and the comparators' lines.
        A held loop leaves the VCXO on one code, up to 23 Hz from the carrier, and the point turns by 8 deg in each ms (measured on a ZCU102 without the card, 2026-12-25).
        So everything from the hold to its end goes to the carrier in one piece, about 0.1 ms: no answer is waited for in between. looks: how often the lines are read; over one, a list."""
        a = self.l.asks(["w a0 3", "w 70 %x" % (q << 4 | i), "s 50", "w 90 0", "w 94 1", "s 20",      # 50 us to settle; the 1024 samples used take 13 us
                         *["r 60 1"] * looks, "w 70 3f", "w a0 1"])
        if a[:6] + a[6 + looks:] != ["ok"] * 8:
            raise Fault("a point's nine lines were answered with %r" % a)
        z = self.captured(1024)[256:].mean() - self.offset
        self.wait(25)
        ln = [int(x, 16) for x in a[6:6 + looks]]
        return z, ln if looks > 1 else ln[0]

    def quiet_bus(self, work, ms=100):
        """Something for the serial bus while the loop is closed: the loop lets go of it for that moment and goes on from the code it had. ms: what it gets to settle."""
        if self.out[E0] & PA_EN and time.monotonic() - self.felt > 1:             # the long runs all come through here: a look at the PA each second, in a gap of its own, after which the loop settles whole
            self.felt = time.monotonic()
            self.quiet_bus(self.cool)
        self.wr(0xA0, 3)
        code = self.rd(0xB4)
        self.wr(0xA0, 0)
        work()
        self.select("vcxo")
        self.wr(0xAC, code), self.wr(0xA0, 1)
        self.wait(ms)

    def leak(self, looks=1):
        """Where the carrier's zero lies, in units of a full I: half the sum of two opposite points over half their difference, which no rotation of the loop's changes."""
        d = [(a + b) / (a - b) for a, b in ((self.point(0xF, 3)[0], self.point(0x0, 3)[0]) for _ in range(looks))]
        return sum(d) / looks

    def trims(self):
        """Each trim converter moves the point along its own axis and in its own sense."""
        rest, self.trim_gain = self.leak(), {}
        for leg, want in (("IP", 1), ("IN", -1), ("QP", 1j), ("QN", -1j)):
            self.quiet_bus(lambda: self.trim(leg, BIAS + 1.5))
            d = (self.leak() - rest) / want
            self.quiet_bus(lambda: self.trim(leg, BIAS))
            self.trim_gain[leg] = d.real / 1.5                                    # of a full I, a volt
            self.step("trim %s, 1.5 V up" % leg, "%+.2f%+.2fj of a full I, its way" % (d.real, d.imag), "+0.35 to +0.62, and nothing across", 0.35 < d.real < 0.62 and abs(d.imag) < 0.06,
                      "U932's output %d, its 909 ohm, TRIM_%s" % (TRIMS[leg], leg))

    def null_leak(self):
        """The modulator lets some of its carrier through whatever the pattern: at 5.8 GHz about -21 dBm (ADL5375, figure 9), a quarter of a full I, half a step of the grid. The loop turns the
        whole picture until the idle and its leak together lie on +I, so every other point stands askew. The trims take it away, at one temperature: 10 C warmer about 3 % of a full I is back
        (figure 10; sim/concept/points.py). So trim warm, and again when the board's temperature has moved. Kept: self.nulled, the volts of the four trims, and the PA's and the oscillators' temperature."""
        volts, before = dict.fromkeys(TRIMS, BIAS), None
        for _ in range(3):
            d = self.leak(4)                                                      # one reading is good to about 1 %: the converter's 8 bits
            before = abs(d) if before is None else before
            if abs(d) < 0.005:
                break
            for up, down, x in (("IP", "IN", -d.real), ("QP", "QN", -d.imag)):
                v = volts[up] - volts[down] + x * 2 / (self.trim_gain[up] + self.trim_gain[down])      # one leg is raised, the other rests: under its rest there is only half a volt
                volts[up], volts[down] = BIAS + max(v, 0), BIAS + max(-v, 0)
            self.quiet_bus(lambda: [self.trim(leg, v) for leg, v in volts.items()])
        after = abs(self.leak(4))
        t = {}
        self.quiet_bus(lambda: t.update(self.telemetry([13, 15])))
        self.nulled = dict(volts=volts, celsius=[self.celsius(t[ch]) for ch in (13, 15)])
        self.step("the modulator's carrier leak, trimmed", "%.1f %% of a full I, %.1f before; trims %s V" % (after * 100, before * 100, " ".join("%s %.2f" % x for x in volts.items())), "under 2 %, under 45 before",
                  after < 0.02 and before < 0.45, "U932 and its four 909 ohm; the modulator U740; its synthesizer's level at LOIP and LOIN")

    def points(self):
        """Every transmit pair moves the point by its quarter; the comparators agree with the converter about both signs. IW1, IW2, QW1 and QW2 watch the negative legs.
        The pairs of one axis are compared with each other, so that a difference between I and Q does not count: one of their resistors of twice its value makes that pair 14 to 19 %
        too weak and a point of the 5 x 5 grid a fifth of a step wrong; a good board's stay within 4 % (simulated, 2026-12-28)."""
        self.quiet_bus(lambda: [self.threshold(n, VMID) for n in LINES[:9]])
        one, _ = self.point(0xF, 0x3)
        bad, off = [], 0.0
        for ax in "IQ":
            moved = []
            for k in range(4):
                i, q = (0xF ^ 1 << k, 3) if ax == "I" else (0xF, 3 ^ 1 << k)
                want = 0.5 if ax == "I" else 1 + (0.5j if k > 1 else -0.5j)
                got = self.point(i, q)[0] / one
                if abs(got - want) > 0.12:
                    bad.append("TX%s%d: %.2f%+.2fj, not %s" % (ax, k, got.real, got.imag, want))
                moved.append(1 - got.real if ax == "I" else abs(got.imag))
            share = [4 * m / sum(moved) - 1 for m in moved]
            off = max([off] + [abs(x) for x in share])
            bad += ["TX%s%d is %.0f %% off the others" % (ax, k, 100 * x) for k, x in enumerate(share) if abs(x) > 0.09 and x == max(share, key=abs)] if not bad else []
        self.step("each of the eight transmit pairs", "; ".join(bad) or "a quarter each, within %.0f %%" % (100 * off), "a quarter each, within 9 %", not bad,
                  "that pair at the connector, its two 68 ohm (I: RN701 for pairs 0 and 1, RN700 for 2 and 3; Q: RN721 and RN720)")
        for (i, q), want, bits in (((0xF, 0xF), 1 + 1j, 0x1CC), ((0x0, 0x0), -1 - 1j, 0x033), ((0xF, 0x0), 1 - 1j, 0x13C), ((0x0, 0xF), -1 + 1j, 0x0C3)):
            z, ln = self.point(i, q)
            z /= one
            self.step("corner %+d%+dj: converter, comparators" % (want.real, want.imag), "%.2f%+.2fj, %03x" % (z.real, z.imag, ln & 0x1FF), "%s, %03x" % (want, bits), abs(z - want) < 0.25 and ln & 0x1FF == bits,
                      "an exchanged pair between demodulator, amplifiers, comparators and converter")

    def codes(self, want):
        """The nine arms' thresholds at once, as codes of their converters: {line: code}"""
        for n, c in want.items():
            chip, out = DAC[n]
            w = [0, 0, 0]
            w[chip] = (8 + out) << 16 | min(4095, max(0, int(c))) << 4
            self.thresholds_raw(w)

    LOOKS = 16

    def sweep(self, look, say, zero=None):
        """Where each of the nine comparators turns, all of them in one pass. look(codes): sets the thresholds, waits for them, returns LOOKS readings of the lines and the converter's I + jQ.
        Near its turn a comparator is high for a part of the time, as the noise has it; the turn is where that part is a half, found from the area under it, so that no single reading counts.
        Halving first, then 17 looks 5 codes apart from above. Then again from below: as far apart where noise blurs the turn, a code apart where it is sharp, two with a signal:
        a held loop's phase moves the turn itself by up to 8 codes from look to look, and 8 codes to either side were too few on one simulated board of twelve.
        Without `zero` the answers are codes; with it (the codes found without a carrier), codes for full scale of the converter, each look against the converter's reading of that moment:
        a held loop's phase wanders by a degree, which is 2 % of a corner."""
        names = LINES[:9]
        part = lambda b, n: sum(x >> LINE[n] & 1 for x in b) / len(b)             # noqa: E731
        lo, hi = dict.fromkeys(names, 984), dict.fromkeys(names, 3032)            # 1.2 to 3.7 V, 1.22 mV a code. A line is high while its leg is above its threshold
        while max(hi[n] - lo[n] for n in names) > 4:
            mid = {n: (lo[n] + hi[n]) // 2 for n in names}
            b, _ = look(mid)
            for n in names:
                (lo if part(b, n) > 0.5 else hi)[n] = mid[n]
        mid, step, ans = {n: (lo[n] + hi[n]) // 2 for n in names}, dict.fromkeys(names, 5), {n: [] for n in names}
        for way in (1, -1):
            rows = {n: [] for n in names}
            for k in range(8, -9, -1):
                c = {n: mid[n] + k * way * step[n] + (way < 0 and step[n] == 5) * 2 for n in names}
                b, z = look(c)
                for n in names:
                    rows[n].append((c[n] if zero is None else (c[n] - zero[n]) / (z.imag if n[0] == "Q" else z.real), part(b, n)))
            for n in names:
                q = sorted(rows[n])
                if sum(x for _, x in q[:2]) < 1.8 or sum(x for _, x in q[-2:]) > 0.2:
                    raise Fault("%s, %s: its comparator does not turn once and for all within 50 mV. Look at: a signal that is not still, U%d and C%d at its threshold" % (say, n, 900 + LINE[n], 900 + 2 * LINE[n]))
                ans[n].append(q[0][0] + sum((a + b_) / 2 * (v - u) for (u, a), (v, b_) in zip(q, q[1:])))
                if way > 0 and sum(0.05 < x < 0.95 for _, x in q) < 2:             # sharp: the second pass is the finer one, and counts alone
                    mid[n], step[n] = round(ans[n].pop() if zero is None else zero[n] + ans[n].pop() * (z.imag if n[0] == "Q" else z.real)), 1 if zero is None else 2
        return {n: sum(a) / len(a) for n, a in ans.items()}

    def windows(self, r, file=None):
        """Each window comparator's own calibration (docs/BRINGUP.md section 3), after selftest() and with its loop still closed: the code at which it turns with no carrier, and how far
        that code moves for a known signal. Then a window's edge at e steps of any size is a straight line's arithmetic: at(). r: what selftest() gave."""
        self.say("the comparators' windows, each on its own converter output")
        names = LINES[:9]

        def held(codes):                                                          # a corner of the grid, held for 0.1 ms while the lines are read; between the points the loop holds the carrier
            self.quiet_bus(lambda: self.codes(codes), TH_MS)
            z, ln = self.point(0xF, 0xF, self.LOOKS)
            return ln, z

        def dark(codes):
            self.codes(codes)
            self.wait(TH_MS)
            return [int(x, 16) for x in self.l.asks(["r 60 1"] * self.LOOKS)], 1 + 1j
        self.loop_off()
        self.transmit(False)
        self.wait(5)
        t0 = self.sweep(dark, "without a carrier")
        self.vcxo(32768)
        self.transmit(True)
        self.wait(5)
        r = self.lock(self.beat()[0])
        k = self.sweep(held, "with a signal", t0)
        self.turns = {n: (t0[n], k[n]) for n in names}                            # codes; codes for full scale of the converter
        v = [t0[n] * 5 / 4096 for n in names]
        self.step("at rest they turn at", " ".join("%.3f" % x for x in v), "%.2f V, all within 0.12, those of one arm within 0.03" % VMID,
                  max(abs(x - VMID) for x in v) < 0.12 and max(max(q) - min(q) for q in (v[:4] + v[8:], v[4:8])) < 0.03, "the arms' common level: VMID, U860, U870; the filter at that comparator's threshold")
        g = {n: self.turns[n][1] * 5 / 4096 * (-1 if n in ("IW1", "IW2", "QW1", "QW2") else 1) for n in names}
        self.step("volts a leg moves for full scale of the converter", " ".join("%.3f" % x for x in g.values()), "1.31, all within 7 %", all(abs(x / 1.31 - 1) < 0.07 for x in g.values()),
                  "the converter's divider (200 and 124 ohm) or the arms' gain")
        # tried on the grid's 25 points, at half of the full signal a step
        # The idle's place, a step along +I, is taken out of the edges for this, or IW4 would have nothing beyond it and two columns of the grid would look alike
        self.quiet_bus(lambda: self.codes(self.at(r["level"] / 2, 1)))
        wrong, up, all25 = [], (0, 1, 3, 7, 0xF), set()
        for i in range(-2, 3):
            for q in range(-2, 3):
                b = self.point(up[i + 2], up[q + 2], self.LOOKS)[1]
                got, want = (sum(1 << k for k in range(9) if sum(x >> k & 1 for x in b) > self.LOOKS / 2 and (i or k < 8)) for b in (b, [self.inside(i, q, 1)] * self.LOOKS))      # the sign of I says nothing at 0
                all25.add(got & 0xFF)
                if got != want:
                    wrong.append("%+d%+dj: %03x, not %03x" % (i, q, got, want))
        self.step("the windows on 25 points, half of full a step", "; ".join(wrong[:3]) or "25 right, %d of them unlike" % len(all25), "25 right, all unlike", not wrong and len(all25) == 25, "a comparator whose turns are not a straight line; the carrier's leak")
        if file:
            import json
            with open(file, "w") as f:
                json.dump(dict(what="clfmc.py windows: code = zero + slope x e x step; e: the edge in steps, step: one step as the converter reads it, of full scale", taken=time.strftime("%Y-%m-%d %H:%M"),
                               board=self.part_number(), carrier_mhz=5800.0, celsius={n: self.degrees(a) for n, a in TEMPS.items()}, zero_slope=self.turns, edges=EDGE, trims_volts=self.nulled["volts"], trimmed_at_celsius=self.nulled["celsius"]), f, indent=1)      # the trims belong to it: without them the carrier leaks half a step
            self.say("  written: %s" % file)
        return r

    def at(self, step, idle=0):
        """The nine codes for windows whose step is `step` of the converter's full scale: what the idle reads on a link whose idle is one step. idle: I's edges so many steps lower, for points whose middle is at zero."""
        return {n: round(self.turns[n][0] + self.turns[n][1] * (e - idle * (n[:2] == "IW")) * step) for n, e in EDGE.items()}

    @staticmethod
    def inside(i, q, idle=0):
        """The nine lines for a point i + jq, in steps: IW1, IW2, QW1 and QW2 watch the negative legs and are high below their edges."""
        return sum(1 << LINE[n] for n, e in EDGE.items() if ((q if n[0] == "Q" else i) > e - idle * (n[:2] == "IW")) != (n in ("IW1", "IW2", "QW1", "QW2")))

    BELOW = ("IW1", "IW2", "QW1", "QW2")                                          # they watch the negative legs: high below their edges

    def ring(self, line, hi, lo, plain=True, gates=1):
        """The clockless table answers by one comparator alone: `hi` on the pairs while the arm is below its edge, `lo` while it is above. The card hears itself, so the loop
        rings. Returns half its period in ns: the way once round, the mean of a rising and a falling edge. The carrier loop holds still meanwhile, some 0.6 ms.
        With plain=False the settling chain is in the way (gateware/fastpath/settle.v), and hi is what goes out while nothing has arrived."""
        k = LINE[line]
        if plain:
            rows = ["w 104 %x" % ((hi if (w >> k & 1) == (line in self.BELOW) else lo) << 8 | w) for w in range(256)]
        else:
            rows = ["w 104 %x" % ((hi if w == 0 else lo) << 8 | w) for w in range(256)]
        if set(self.l.asks(rows)) != {"ok"}:
            raise Fault("the table does not take its entries")
        go = 1 << 32 - gates | 2 * bool(plain) | 1
        a = self.l.asks(["w 108 %x" % k, "w a0 3", "w 100 %x" % go, "s 600", "r 110 1", "r 10c 1", "w 100 0", "w 70 3f", "w a0 1"])
        self.wait(25)
        if [x for j, x in enumerate(a) if j not in (4, 5)] != ["ok"] * 7:
            raise Fault("the ring's nine lines were answered with %r" % a)
        n, turns = int(a[4], 16), int(a[5], 16)
        if n & 15 < 3 or turns < 20:
            raise Fault("no ring with %s: %d turns in %d gates. Look at: what the comparator watches, the level at it, TX_ENABLE (the watchdog)" % (line, turns, n & 15))
        return (1 << (n >> 8 & 15)) * 1e6 / self.khz / turns / 2

    def turnaround(self, r, ns=None, plug=None):
        """How long the card takes from a wave at RX IN to its answer at TX OUT, with no other instrument: the answer goes back into the receiver, the table says "low" to high and "high" to low,
        and half the ring's period is the turnaround plus the way from TX to RX (sim/concept/ring.py: true to 2 ps; one reading is good to 2). After windows(), its loop still closed. r: what it gave.
        ns: the delay of a cable with 40 dB of pads that then takes the load's place, for the way from jack to jack. Without it the way is the self-test's, on the card."""
        if self.rd(0x100) >> 16 == 0xDEAD:
            raise Fault("this bitstream has no clockless table (clfmc_core.v, FAST)")
        if ns is not None:
            self.loop_off()
            self.attenuator("rx", 31.75)
            self.hands_off(plug, "cable TXOUT RXIN 40")
            self.apart()                                                          # the self-test's own way closed: what comes now comes over the cable
            self.vcxo(32768)
            self.room(0.15, "the PA")
            self.bits(E0, PA_EN)
            self.wait(100)
            self.transmit(True)
            for db in (25.0, 20.0, 15.0, 10.0, 5.0, 0.0):
                self.attenuator("rx", db)
                self.wait(2)
                a = self.beat()[1]
                if a > 0.2:
                    break
            self.step("the transmitter over the cable", "%.2f of full scale" % a, "over 0.1", a > 0.1, "the cable from TX OUT to RX IN and its pads: 40 dB")
            r = self.lock(self.beat()[0])
        self.say("once round the card, by the clockless table")
        full = r["level"]

        def edges(at):                                                            # every window's edge of one axis at the same place, in parts of a full I
            self.quiet_bus(lambda: self.codes({n: self.turns[n][0] + self.turns[n][1] * at * full for n in LINES[:9]}), TH_MS)
        edges(0.0)
        by = {n: self.ring(n, *((0xFF, 0x0F) if n[0] == "Q" else (0x3F, 0x30))) for n in LINES[:8]}
        mean = sum(by.values()) / 8
        self.step("each comparator, all four pairs of its axis", " ".join("%s %.3f" % x for x in by.items()) + " ns", "each 9 to 20, all within 0.35 of %.2f" % mean,
                  9 < mean < 20 and max(abs(x - mean) for x in by.values()) < 0.35, "one that is late: its threshold's filter, its pair to the connector. All late: the arms' 0.5 pF across the feedback, the drive network")
        edges(0.25)                                                               # one pair alone moves a quarter each way; with two of the others up and one down that is 0 to a half
        pair = {}
        for ax, n in (("I", "IW3"), ("Q", "QW3")):
            for j in range(4):
                others = [k for k in range(4) if k != j]
                low = 1 << others[0] | 1 << others[1]
                a, b = low | 1 << j, low
                pair["TX%s%d" % (ax, j)] = self.ring(n, *((a << 4 | 15, b << 4 | 15) if ax == "Q" else (3 << 4 | a, 3 << 4 | b)))
        mean_p = sum(pair.values()) / 8
        self.step("each transmit pair alone", " ".join("%s %.3f" % x for x in pair.items()) + " ns", "all within 0.25 of %.2f" % mean_p, max(abs(x - mean_p) for x in pair.values()) < 0.25,
                  "the pair that is late: its resistors at the drive network, its two lines from the connector. Codes that move several pairs then pass through a wrong level")
        # the settling chain, by the same ring: the idle answers with a message, the message with the idle, on the 5 x 5 grid's windows with half of full a step
        self.quiet_bus(lambda: self.codes(self.at(full / 2)), TH_MS)
        t = {g: 2 * self.ring("QW3", 0x77, 0x37, plain=False, gates=g) for g in (1, 9, 17, 24)}
        gate = (t[24] - t[1]) / 23
        self.step("the settling chain: 8, 16 and 23 gates more", " ".join("%.2f" % (t[g] - t[1]) for g in (9, 17, 24)) + " ns, %.3f a gate" % gate, "0.10 to 0.40 a gate", 0.10 < gate < 0.40,
                  "settle.v: the idle's window (all eight lines low at I = 1, Q = 0)")
        self.took = dict(comparators=by, pairs=pair, gate=gate, settle={g: x - t[1] for g, x in t.items()})
        if ns is None:
            self.say("  once round %.2f ns, over the self-test's way. From jack to jack: the same with a cable, `turnaround NS`" % mean)
        else:
            self.took["turnaround"] = mean - ns
            self.step("RX jack to TX jack", "%.2f ns" % (mean - ns), "9.9 to 15.1 (computed: 11.9)", 9.0 < mean - ns < 15.6, "the cable's delay, %.2f ns, was given by hand" % ns)
        return self.took

    def analog_loop(self, r):
        """Rev A's way: U635 integrates Q and holds the VCXO. It starts from 2.4 V, so the transmitter is moved to where the VCXO then is."""
        self.loop_off()
        df = -(r["gain"] * (2.4 / 3.3 * 65536 - r["code"])) / 1e6                 # MHz by which the LO is higher there
        got = self.synth("tx", 5800.0 + df)
        self.bits(E0, LOOP_SEL)
        self.wait(20)
        f, _, _ = self.beat(5)
        self.step("the analog loop at rest: the beat", "%.1f kHz" % (f / 1e3), "under 12 kHz", abs(f) < 12e3, "VC_ANA, U630")
        self.hold(False)
        self.wait(1000)
        import numpy as np
        z = self.capture(5, 4096) - self.offset
        ph = np.angle(z)
        self.step("released, it holds Q at zero", "Q %.2f of the level, %.1f deg rms" % (abs(z.imag.mean()) / abs(z).mean(), math.degrees(np.unwrap(ph).std())), "under 0.15, under 5",
                  abs(z.imag.mean()) < 0.15 * abs(z).mean() and np.unwrap(ph).std() < 0.09, "U635 and its parts R632 to R636, C636, C637; the sign of Q at its inputs; U638")
        self.hold(True)
        self.bits(E0, 0, LOOP_SEL)
        self.say("  (the transmitter was at %.4f MHz for this)" % got)

    def own_leak(self, hz, db):
        """The transmitter in the card's own receiver. hz: where its beat stands. First each of the two switches in the self-test's way is closed alone, and the beat must fall: a switch that does not answer shows as no change. Then both are
        closed, as for a link, and what is left is measured. It comes through the air over the card: 69 dB down at the worst frequency and 71 at 5.8 GHz, from a 3D solve of the bare card with a load on both jacks (sim/field/air_leak.py), where the
        two switches alone would leave 89 to 106. So this number says nothing of the switches, and a filter outside the card does not help against it. Leaves the self-test's way open again, the receive attenuator at db."""
        def open_again():
            self.cal(False)
            self.bits16(E4, 0, CAL_RX_ARM)
            self.bits(E0, ST_V2, ST_V1)
            self.wait(5)
        a0, fell = self.faint(hz), []
        for only in ("U1680", "U780"):
            if only == "U1680":
                self.apart()
                self.bits(E0, ST_V2, ST_V1)
            else:
                self.bits(E0, ST_V1, ST_V2)
            self.wait(5)
            fell.append(20 * math.log10(a0 / (self.faint(hz) + 1e-9)))
            open_again()
        self.step("the self-test's way closed by U1680 alone, by U780 alone: the beat falls", "%.0f, %.0f dB" % tuple(fell), "both over 6", min(fell) > 6,
                  "the one that does not fall. U1680: U1681, U1682, CAL_RX_ARM on the expander U1204, CAL_ON; U780: ST_V1 and ST_V2 on the expander, R780, R781. Neither falls: the own transmitter comes in beside them, over a cable or a load that leaks")
        self.apart()
        self.attenuator("rx", 0)
        self.wait(5)
        sent = 15 - self.telemetry([2])[2] / 0.022 + TX_TAP_DB                    # dBm at TX OUT: the tap is at its detector now
        left = sent - (20 * math.log10(self.faint(hz) + 1e-9) + FULL_DBM - 32)
        self.attenuator("rx", db)
        open_again()
        self.isolation = fell + [left]
        self.step("the own transmitter at RX IN, both closed", "%.0f dB down" % left, "over 60 (computed: 69 to 72)", left > 60,
                  "what comes over the card and between the cables: a load or a cable that leaks at TX OUT or RX IN, a metal lid close above the card")

    def lock(self, f0, wc=2 * math.pi * 3000, wz=2 * math.pi * 750):
        import numpy as np
        c0, dc = 32768, 6000
        self.vcxo(c0 + dc)
        self.wait(5)
        f1, a1, _ = self.beat()
        k = (f1 - f0) / dc                                                        # Hz of beat a code
        self.step("the VCXO's gain", "%.1f Hz a code" % k, "-15 to -32", 15 < -k * self.kv_sign < 32, "U620, U630, the VCXO Y610; the MAX2871 U500; a plus: I or Q is upside down, or they are exchanged")
        c = c0 - f0 / k
        self.step("the code for no beat", "%.0f" % c, "6000 to 59500", 6000 < c < 59500, "an oscillator far off its frequency")
        self.vcxo(c)
        self.wait(5)
        f2, a2, _ = self.beat(5)
        c -= f2 / k
        self.vcxo(c)
        self.wait(5)
        f2, a2, _ = self.beat(6)
        self.step("the beat after the jump", "%.0f Hz" % f2, "under 3000 Hz", abs(f2) < 3000, "the VCXO's control")
        kp = -wc * 16 / k
        ki = wz * kp * 4096 * 0.8e-6
        self.select("vcxo")
        self.wr(0xA4, round(kp)), self.wr(0xA8, round(ki)), self.wr(0xB0, 59577 << 16 | 5958), self.wr(0xAC, round(c)), self.wr(0xA0, 1)
        self.wait(200)
        z = self.capture(6, 4096) - self.offset
        ph = np.angle(z[256:])
        self.step("the loop holds: phase", "%+.1f deg, %.2f rms" % (math.degrees(ph.mean()), math.degrees(ph.std())), "within 8 deg, under 3 rms", abs(ph.mean()) < 0.14 and ph.std() < 0.052,
                  "the loop's signs; the DAC U620; a serial frame that is cut short")
        n0, code = self.rd(0xC0), self.rd(0xB4)
        self.step("the DAC's code in the loop", "%d" % code, "within 1500 of %.0f" % c, abs(code - c) < 1500, "the loop runs to its limit")
        self.wait(20)
        self.step("writes go on", "%d" % (self.rd(0xC0) - n0), "over 20", self.rd(0xC0) - n0 > 20, "the converter's clock, the serial engine")
        lvl = float(abs(z[256:].mean()))
        self.say("  locked: %.2f of full scale on +I" % lvl)
        return dict(gain=k, code=code, level=lvl, rms_deg=math.degrees(ph.std()), first_beat=f0)

    def loop_off(self):
        self.wr(0xA0, 0)
        self.wait(1)

    # ---- connector tests
    def pulses(self, o, lines, volts, drive=True):
        """A hundred 2 us pulses out of `o`; how many each of `lines` counted, its threshold at so many volts at its tap. drive: the 5 V driver of that jack is on for them, and only for them."""
        en = DRIVER[int(o[3:])] * drive
        for i in lines:
            self.threshold(i, volts)
        self.wait(TH_MS)
        self.bits16(E3, en)
        self.transmit(True)
        self.wr(0x60, 1), self.wr(0x80, 200), self.wr(0x84, 1000), self.wr(0x88, 100), self.wr(0x8C, 1 << int(o[3:]))
        self.wait(100)
        got = []
        for i in lines:
            self.wr(0x54, LINE[i])
            got.append(self.rd(0x5C))
        self.transmit(False)
        self.bits16(E3, 0, en)
        for i in lines:
            self.threshold(i, 0.5)
        return got

    def cable(self, o, i):
        self.terminate(i, True)
        r = self.pulses(o, [i], 1.5)[0]
        self.step("%s to %s: a hundred pulses" % (o, i), "%d" % r, "100", r == 100, "the driver of %s, the cable, %s's comparator; TX_ENABLE also holds the outputs" % (o, i))

    def padded(self, o, i):
        """Are 20 dB in the cable? Asked while the 50 ohm are on, for without them an input takes 2.5 V at most: a pad left out gives it 5, and 10 dB in place of 20 still 3. At the tap 0.24 V with the pad, 0.38 with 75 ohm
        (the lower of the two 24.9 ohm of twice its value), 0.76 with 10 dB, 2.4 without any."""
        r = self.pulses(o, [i], 0.31) + self.pulses(o, [i], 0.14)
        self.step("%s behind 20 dB, with its 50 ohm" % i, "over 0.31 V: %d, over 0.14 V: %d" % tuple(r), "0, 100", r == [0, 100], "the 20 dB pad in the cable from %s to %s; then TERM_%s at U1202, its transistor and the two 24.9 ohm" % (o, i, i))

    def pad(self, o, i):
        """The termination shows with 20 dB in the cable: 0.24 V at the tap with it, 0.96 V without."""
        self.padded(o, i)
        with self.open_end(i):
            n = self.pulses(o, [i], 0.6)[0]
        self.step("%s without its 50 ohm" % i, "over 0.6 V: %d" % n, "100", n == 100, "TERM_%s at U1202, its transistor and the two 24.9 ohm" % i)

    def link(self, o, i, other):
        """The pair's 100 ohm: a pulse into one jack shows at its neighbour, and only while the link is on. The 50 ohm are off for this, so the cable has 20 dB in it: 0.96 V at both taps."""
        self.padded(o, i)
        k = LINKS["IN" + "".join(sorted(i[2:] + other[2:]))]
        r = []
        with self.open_end(i, other):
            for on in (0, 1, 0):
                self.port[1] = self.port[1] & ~(1 << k) | on << k
                if self.i2c(E2, [2] + self.port) is None:
                    raise Fault("U1202 does not answer")
                if len(r) < 2:
                    r.append(self.pulses(o, [other], 0.5)[0])
        self.step("%s and %s as a pair" % (i, other), "%d apart, %d joined" % tuple(r), "0, 100", r == [0, 100], "LINK_%s at U1202, its two transistors" % ("IN" + "".join(sorted(i[2:] + other[2:]))))

    def lamps(self, plug):
        """The LEDs, one group at a time: only an eye can judge these, so a fault here is the person's to see."""
        for text, e0, e1 in (("all LEDs dark", LED_STAT, 0), ("the status LED D1214 alone", 0, 0), ("D1211 (power), and D1212 and D1213 for each synthesizer that is locked", LED_EN | LED_STAT, 0),
                             ("those and level bar D1215", LED_EN | LED_STAT, 1 << 5), ("those and level bar D1216", LED_EN | LED_STAT, 1 << 6), ("those and level bar D1217", LED_EN | LED_STAT, 1 << 7)):
            self.bits(E0, e0, (LED_EN | LED_STAT) & ~e0)
            self.bits(E1, e1, 0xE0 & ~e1)
            plug("look: " + text)
        self.bits(E1, 0, 0xE0)

    def acceptance(self, plug):
        """Everything on a new board, from 12 V in the DC jack: the last part, the PA with the clock and the tone, takes 1.15 to 1.25 A, more than the carrier gives, and the mast feeds hang on the jack alone.
        plug(text) tells the person what to connect and waits; the simulator's test connects it by itself."""
        self.jack_wanted = True
        self.analog_loop(self.windows(self.selftest()))
        self.transmit(False)
        self.mute("tx")
        self.bits(E0, 0, PA_EN)                                                   # the jacks need no PA, and the prompts may stand for minutes
        for o, k in enumerate((0, 1, 2, 6, 4, 5)):                                # six outputs, six inputs; rev C has no IN3
            plug("cable OUT%d IN%d" % (o, k))
            self.cable("OUT%d" % o, "IN%d" % k)
            plug("cable OUT%d IN%d 20" % (o, k))                                  # from here on the 50 ohm also go off: 5 V straight into an open input are twice what it takes
            self.pad("OUT%d" % o, "IN%d" % k)
            if k in (0, 4):
                self.link("OUT%d" % o, "IN%d" % k, "IN%d" % (k + 1))
            if o in (0, 4, 5):                                                    # one of each enable
                n = self.pulses("OUT%d" % o, ["IN%d" % k], 0.14, drive=False)[0]
                self.step("OUT%d with its enable low" % o, "%d" % n, "0", n == 0, "OUT_EN, OUT4_EN and OUT5_EN at U1203; U1620, U1621 and their pull-ups")
            plug("cable none IN%d" % k)
        plug("set ref_in 10000000")
        self.refin(10.0)
        plug("set ref_in 0")
        for s in ("rx", "tx"):
            plug("set feed_%s 0.25" % s)
            self.feed(s, True, 0.25)
            self.feed(s, False)
            plug("set feed_%s 0" % s)
        self.station(plug)
        self.lamps(plug)
        plug("look at the fan")
        for on in (0, 1):
            self.fan = on
            self.telemetry([9])
            self.wait(100)
            i = self.telemetry([9, 10])
            r = max(i[9] / 0.48, i[10] / 0.24)
            if not on:
                low = r
        self.step("the fan's current", "%.0f mA" % ((r - low) * 1e3), "30 to 300 mA", 0.03 < r - low < 0.3, "FAN_EN (U1220's GPIO0), U1400, J1400")
        self.say("every connector answers")

    # ---- rev C's own: the station clock, its references, the T/R switch, the tone and the transmit monitor
    def station(self, plug):
        self.say("the station clock")
        self.sleep("tx")
        self.transmit(False)
        self.attenuator("tx", 31.75)
        self.bits(E0, ST_V1, ST_V2)                                               # one control high, one low, always
        self.wide = {E3: 0, E4: LOOP0_EN_N | VCXO_B_EN_N}
        self.bits16(E3), self.bits16(E4)
        self.wait(100)
        rest = self.pins16(E4) & (PG_ST | PG_TONE)
        self.room(0.17, "the station clock")
        self.bits16(E3, ST_EN)
        self.wait(600)
        on = self.pins16(E4) & (PG_ST | PG_TONE)
        self.step("its supplies, off and on", "good %d, %d" % (bool(rest & PG_ST), bool(on & PG_ST)), "0, 1; the tone's 0", rest == 0 and on == PG_ST, "ST_EN at U1203, U1500 (3V3_ST), U1590 (3V3_DRV), PG_ST; U1660")
        at = self.station_clock()
        a = self.oscillator(0)
        self.step("the oscillator on its own bus, set to 250 MHz", "at 0x%02x, %s" % (at, "silent" if a is None else "device type %d" % a[0]), "device type 49", a == [49], "Y1510, the shifter U1501, R1510 to R1514, the connector's G3 (ST_SCL) and G18 (ST_SDA)")

        # A pulse passes a flip-flop only while the 250 MHz, or the VCXO in its place, runs. IN4 sees the jacks over switches on the card; no cable is wanted. An open jack's 3.3 V are
        # 0.185 V at IN4's tap (computed): 0.12 V leaves a good card room for the comparator's 10 to 20 mV and still tells a 330 ohm of twice its value (0.108 V). With 50 ohm on the jack: 0.09 V.
        look = "nothing plugged into that jack; the buffer U1520, the flip-flop U%d, U%d in front of it and U%d behind, the switch U%d, R1632, R1633; ST_SEL"
        for o, jack, oe, watch, parts in (("OUT4", "CLK", CLK_OE, W_CLK_EN, (1540, 1541, 1545, 1630)), ("OUT5", "PPS", PPS_OE, W_PPS_EN, (1550, 1551, 1555, 1631))):
            got = []
            for e3, e4 in ((0, watch), (oe, 0), (oe, watch), (oe | ST_SEL, watch | VCXO_B_EN_N), (oe | ST_SEL, watch)):
                self.bits16(E3, e3, (CLK_OE | PPS_OE | ST_SEL) & ~e3)
                self.bits16(E4, e4 & ~LOOP0_EN_N | (0 if e3 & ST_SEL else VCXO_B_EN_N), (W_CLK_EN | W_PPS_EN | VCXO_B_EN_N) & ~e4 if e3 & ST_SEL else (W_CLK_EN | W_PPS_EN) & ~e4)
                self.wait(1)
                got.append(self.pulses(o, ["IN4"], 0.12, drive=False)[0])          # the 5 V driver of the same line stays off
            self.threshold("IN4", 0.12)                                           # and the way up: between the pulses the jack is low
            self.wait(TH_MS)
            got.append(self.rd(0x60) >> LINE["IN4"] & 1)
            self.threshold("IN4", 0.5)
            self.bits16(E3, 0, oe | ST_SEL), self.bits16(E4, VCXO_B_EN_N, watch)
            self.step("%s through the clean %s jack to IN4" % (o, jack), "%d %d %d %d %d, then %d" % tuple(got), "0 0 100 0 100, then 0", got == [0, 0, 100, 0, 100, 0], look % parts)
        got = []
        for on in (0, 1):
            self.bits16(E4, 0 if on else LOOP0_EN_N, LOOP0_EN_N if on else 0)
            got.append(self.pulses("OUT0", ["IN2"], 0.08)[0])
        self.bits16(E4, LOOP0_EN_N)
        self.step("OUT0 back to IN2 without a cable", "%d %d" % tuple(got), "0 100", got == [0, 100], "U1640, U1641, R1640, R1643")

        # REF_CLK counts what the transmit synthesizer gets. The VCXO and the 125 MHz have a gate each, so a source shut there and still counted is another one.
        def counts(rows, cable):
            got = []
            for tcxo_or_ref, e3, vcxo in rows:
                self.bits(E0, REF_SEL if tcxo_or_ref else 0, CLK_SEL | (0 if tcxo_or_ref else REF_SEL))
                self.bits16(E3, e3, (TX_ST | TX_GRP | RO_SEL | RO_ST | RO_GRP | DIV125_OE) & ~e3)
                self.bits16(E4, 0 if vcxo else VCXO_B_EN_N, VCXO_B_EN_N if vcxo else 0)
                self.wait(1)
                got.append(self.count(0x40))
            self.step("%s: TCXO, VCXO off, on, 125 MHz off, on" % cable, " ".join("%.0f" % f for f in got), "25 0 25 0 125", all(abs(f - w) < 0.15 for f, w in zip(got, (25, 0, 25, 0, 125))),
                      "DIV125_OE, VCXO_B_EN_N, U1530, U1535, U1600 and " + ("U1601 to U1603" if cable[0] == "t" else "U1604 to U1606, U670"))
        counts([(0, 0, 0), (0, TX_GRP, 0), (0, TX_GRP, 1), (0, TX_GRP | TX_ST, 1), (0, TX_GRP | TX_ST | DIV125_OE, 0)], "the transmitter's reference")
        plug("cable REFOUT REFIN 10")                                             # 10 dB: without its 50 ohm the input would see more than the 2.5 V that it takes
        self.threshold("REFIN", 0.25)                                             # REF OUT is a logic level: 0 and some 0.52 V after the pad, and here the tap is the jack (R650 is 0 ohm)
        counts([(1, 0, 0), (1, RO_GRP, 0), (1, RO_GRP, 1), (1, RO_GRP | RO_ST, 1), (1, RO_GRP | RO_ST | DIV125_OE, 0)], "REF OUT")
        # Its 50 ohm: 0 to 0.52 V with them, and to 0.69 V with twice the 49.9 ohm. Without, they still end on C655, 1 nF, for which 4 ns are short: the square keeps its height and moves up
        # to its mean, 0.26 to 0.78 V. The first is the threshold's own test; the second also shows that the 10 dB are there, before the 50 ohm go off
        def over(v):
            self.threshold("REFIN", v)
            self.wait(TH_MS)
            return self.count(0x40)

        got = [over(0.4), over(0.6)]
        self.step("REF IN behind 10 dB, with its 50 ohm", "over 0.4 V: %.0f MHz, over 0.6 V: %.0f" % tuple(got), "125, 0", abs(got[0] - 125) < 0.15 and got[1] < 1,
                  "the 10 dB pad in the cable from REF OUT to REF IN; then TERM_REFIN at U1202, Q650, R651; the threshold's divider R654, R655")
        with self.open_end("REFIN"):
            off = over(0.65)
        self.threshold("REFIN", 0.4)
        self.step("REF IN without its 50 ohm", "over 0.65 V: %.0f MHz" % off, "125", abs(off - 125) < 0.15, "TERM_REFIN at U1202, Q650, R651")
        plug("cable none REFIN")
        self.bits(E0, 0, REF_SEL), self.bits16(E3, 0, RO_GRP | RO_ST)

        # Both synthesizers from the 125 MHz: the beat is then exact, whatever the oscillators' errors.
        self.sleep("rx")
        if self.rd(0x8000) == 0x54494D45:
            raise Fault("the bitstream with the timing core makes its clocks from 25 MHz at REF_CLK, and the next step brings 125 MHz there. Load the bring-up bitstream for the acceptance run")
        self.bits16(E3, TX_ST | TX_GRP | RXREF_SEL | DIV125_OE)
        self.wr(0x70, 0x3F)
        want = (self.synth("tx", 5750.2, 125.0) - self.synth("rx", 5750.0, 125.0)) * 1e6
        ld = self.pins(E1) & (LD_RX | LD_TX)
        self.step("both synthesizers lock to the 125 MHz", "RX %d, TX %d" % (bool(ld & LD_RX), bool(ld & LD_TX)), "1, 1", ld == LD_RX | LD_TX, "RXREF_SEL and U1607; TX_ST, TX_GRP; R1580 to R1582")
        self.attenuator("tx", 10.0)
        self.room(0.15, "the PA")
        self.bits(E0, PA_EN | ST_V2, ST_V1)
        self.wait(100)
        self.transmit(True)
        for db in (20.0, 15.0, 10.0, 5.0, 0.0):
            self.attenuator("rx", db)
            self.wait(5)
            f, a, _ = self.beat(5)
            if a > 0.2:
                break
        self.step("one clock for both: the beat", "%.2f kHz, %.2f of full scale" % (abs(f) / 1e3, a), "%.2f kHz within 0.1, over 0.1" % (want / 1e3), abs(abs(f) - want) < 100 and a > 0.1, "U1607, U1603: a synthesizer still on its own oscillator is off by its error")
        self.transmit(False)
        self.bits(E0, ST_V1, ST_V2 | PA_EN)

        self.say("the tone and the transmit monitor")
        want = (5750.0 - self.synth("rx", 5749.8, 125.0)) * 1e6
        self.attenuator("rx", 0)
        got = []
        for what in ("off", "on", "gated", "antenna", "off"):
            if what in ("on", "antenna"):
                self.tone(True, "rx" if what == "on" else "ant")
            elif what == "gated":
                self.cal(False)
            else:
                self.tone(False)
            self.wait(5)
            got.append(self.faint(want))
            if what == "on":
                good = self.pins16(E4) & PG_TONE
        seen = [a > TONE_LEAST and a > 0.2 * max(got) for a in got]
        self.say("  (the tone's line: %s dB of full scale)" % " ".join("%.0f" % (20 * math.log10(a + 1e-9)) for a in got))
        self.step("the tone at the receiver: off, on, CAL_ON low, armed for ANT", " ".join("%d" % x for x in seen) + ", 3V3_TONE %s" % ("good" if good else "bad"), "0 1 0 0 0, good", seen == [0, 1, 0, 0, 0] and bool(good),
                  "U1660, the gate U1670, the switches U1683 and U1680, the gates U1681, U1682, U1684, CAL_ON at the connector's G19, CAL_RX_ARM")
        self.tone(True, "rx")                                                     # its two lines: with the clock's duty cycle near 47.6 % one of them is gone (docs/BRINGUP.md, 5)
        lines = [got[1], self.faint((5250.0 - self.synth("rx", 5249.8, 125.0)) * 1e6)]
        self.tone(False)
        self.synth("rx", 5749.8, 125.0)
        lines = [20 * math.log10(a + 1e-9) + FULL_DBM - 32 for a in lines]
        self.step("the tone's lines at 5750 and 5250 MHz", "%.0f, %.0f dBm at RX IN" % tuple(lines), "-95 to -75 both", all(-95 < x < -75 for x in lines),
                  "the duty cycle of the 250 MHz at U1670: with one line missing use the even ones for the pair of carriers, 5000 and 5500 MHz first: 6000 lies beyond the 5.85 GHz where the sheet of U1680 and U1683 ends")
        plug("set tr_cable 1")
        self.synth("tx", 5750.0, 125.0)
        self.attenuator("tx", 7.0)                                               # one axis alone, as the pilots are: about +20 dBm. The switch is thrown under power below, and takes +24 at most
        self.room(0.15, "the PA")
        self.bits(E0, PA_EN)
        self.wait(100)
        self.transmit(True)
        got = []
        for k in range(3):
            if k == 1:
                self.tone(True, "ant")
                self.wait(5)
            elif k == 2:                                                          # a receive slot: the modulator on, the switch at receive, so the mixer has no carrier
                self.wr(0x14, self.rd(0x14) & ~TX_ON)
                self.wait(5)
            got.append(self.monitor()[1])
        self.step("the monitor's mixer: without the comb, with it, with it and TX_ON low", "%.2f, %.2f, %.2f mV" % tuple(1e3 * x for x in got), "under 0.5, over 2, under 0.5",
                  got[0] < 0.5e-3 and got[1] > 2e-3 and got[2] < 0.5e-3, "U1720 and its supply, U1721, U1615 (TR_ARM, TX_ON), CAL_ANT_ARM, the short cable")
        self.tone(False)
        self.transmit(False)
        self.bits(E0, 0, PA_EN)
        # The way of one antenna, and of the tone that times it whole: in at the ANT jack, through the switch at receive, out at its RX jack, by a second short cable into RX IN
        plug("set tr_cable 2")
        got = []
        for on in (False, True, False):
            self.tone(on, "ant")
            self.wait(5)
            got.append(self.faint(want))
        seen = [a > TONE_LEAST and a > 0.2 * max(got) for a in got]
        self.step("the tone in at ANT, through the switch: off, on, off", " ".join("%d" % x for x in seen), "0 1 0", seen == [0, 1, 0],
                  "CAL_ANT_ARM at U1204, U1684, U1683, R1720, C1720; the switch U1615 at receive; the second cable")
        self.attenuator("tx", 31.75), self.attenuator("rx", 31.75)
        plug("set tr_cable 0")
        self.sleep("tx"), self.sleep("rx")
        self.wide = {E3: 0, E4: LOOP0_EN_N | VCXO_B_EN_N}
        self.bits16(E3), self.bits16(E4)
        self.wait(5)
        self.synth("rx", 5800.0), self.synth("tx", 5800.0)

    @contextlib.contextmanager
    def open_end(self, *inputs):
        """These inputs without their 50 ohm, for as long as it takes and not a moment longer, also if a test ends in a Fault: an input takes 5 V only with them."""
        try:
            for i in inputs:
                self.terminate(i, False)
            yield
        finally:
            for i in inputs:
                self.terminate(i, True)

    def terminate(self, i, on):
        k = 3 if i == "REFIN" else 4 + int(i[2:])
        if on:
            self.port[k // 8] |= 1 << (k % 8)
        else:
            self.port[k // 8] &= ~(1 << (k % 8))
        if self.i2c(E2, [2] + self.port) is None:
            raise Fault("U1202 does not answer")

    def refin(self, mhz=10.0):
        """REF IN to REF_CLK. The transmit synthesizer hangs on the same switch: it is muted, and needs synth("tx", ...) afterwards."""
        self.mute("tx")
        self.terminate("REFIN", True)
        self.threshold("REFIN", 0.0)
        self.bits(E0, REF_SEL, CLK_SEL)
        f = self.count(0x40)
        self.bits(E0, 0, REF_SEL)                                                 # its 50 ohm stay: the source is still there
        self.step("REF IN through to REF_CLK", "%.2f MHz" % f, "%.2f MHz" % mhz, abs(f - mhz) < 0.15, "the source, U650, U651, U1601, U1603, REF_SEL")

    def from_jack(self):
        """Nothing measures the jack's voltage. But its eFuse carries the module's current only while that voltage is in range, and then it holds the carrier's eFuse off."""
        fmc, jack = self.currents()
        self.step("the module runs from the DC jack", "%.2f A from it, %.2f A from the carrier" % (jack, fmc), "over 0.2 A, under 0.1 A", jack > 0.2 and fmc < 0.1,
                  "no supply in the jack, or one outside 11 to 15 V. If both give current, the jack's \"I am good\" (R358, R359) does not reach U200")

    def feed(self, side, on, load=None):
        """A mast feed (from the DC jack alone). load: the amperes that hang on it, if they are known."""
        b, ch = (MAST_RX, 12) if side == "rx" else (MAST_TX, 11)
        if on:
            self.from_jack()
        self.bits(E1, b if on else 0, 0 if on else b)
        self.wait(50)
        a = self.telemetry([ch])[ch] / 1.2
        p = self.pins(E1)
        if not on and p & b:
            raise Fault("the pin that switches the %s mast feed stays high: **12 V may be on that jack**. Take the plug out of the DC jack, and measure before you touch the cable. Look at: U1201" % side.upper())
        lo, hi = (load * 0.7, load * 1.3) if on and load else (0, 0.55 if on else 0.02)
        self.step("the %s mast feed %s" % (side, "on" if on else "off"), "%.2f A, FLT_N %d" % (a, bool(p & FLT_N)), "%.2f to %.2f A, no fault" % (lo, hi), lo <= a <= hi and bool(p & FLT_N),
                  "MAST_%s_EN, U1301 or U1351, the DC jack; a short on the mast's cable" % side.upper())

    def fuse(self, side):
        """A look at a feed that is on: has its eFuse tripped?"""
        if not self.pins(E1) & FLT_N:
            raise Fault("the %s mast feed's eFuse reports a fault: a short on that cable, or too much load" % side.upper())


def bad_words(what, arg):
    """What is wrong with the words after the command, or None. Looked at before the line to the carrier is opened: `feed RX on` once put 12 V on the other jack."""
    jack = ["IN%d" % k for k in range(7) if k != 3]
    want = dict(fan=(("on", "off"),), feed=(("rx", "tx"), ("on", "off")), cable=(["OUT%d" % k for k in range(6)], jack), refin=(None,)).get(what)
    if want is None:
        most = {"windows": 1, "turnaround": 1}.get(what, 0)
        if len(arg) > most:
            return "%s takes %s" % (what, "one word at most" if most else "no words")
        want = (None,) * len(arg) if what == "turnaround" else ()
    elif len(arg) != len(want):
        return "%s takes %d word%s: %s" % (what, len(want), "s" * (len(want) > 1), ", then ".join("MHz" if w is None else " or ".join(w) for w in want))
    for x, w in zip(arg, want):
        if w is not None and x not in w:
            return "%s: %r is none of %s" % (what, x, ", ".join(w))
        if w is None:
            try:
                ok = 0 < float(x) < 1000
            except ValueError:
                ok = False
            if not ok:
                return "%s: %r is no number over 0" % (what, x)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host"), ap.add_argument("--base", default="43C00000"), ap.add_argument("--bus", default="pins", help="pins, or mux:ADDR:CHANNEL")
    ap.add_argument("--vadj", type=float, default=2.5), ap.add_argument("--jack", action="store_true", help="12 V comes from the DC jack")
    ap.add_argument("--sim", metavar="FOLDER"), ap.add_argument("--load", action="store_true", help="TX OUT stands in a 50 ohm load")
    ap.add_argument("what", choices=("check", "selftest", "windows", "turnaround", "acceptance", "telemetry", "fan", "feed", "cable", "refin")), ap.add_argument("arg", nargs="*")
    a = ap.parse_args()
    if bad_words(a.what, a.arg):
        ap.error(bad_words(a.what, a.arg))
    if a.what in ("selftest", "windows", "turnaround", "acceptance", "cable") and not a.load:
        ap.error("%s raises TX_ENABLE. Put 50 ohm on TX OUT, no antenna, and say --load" % a.what)
    if a.what in ("acceptance", "feed") and not a.jack:
        ap.error("%s needs 12 V in the DC jack: put it there and say --jack" % a.what)
    t0 = time.time()
    try:
        link = Link([os.path.join(a.sim, "bsim"), a.sim]) if a.sim else carrier(a.host, a.base, a.bus)
    except Fault as e:
        print("STOPPED: %s" % e)
        return 1
    m = Module(link, vadj=a.vadj)
    m.jack_wanted = a.jack
    plug = (lambda s: link.ask("! " + s)) if a.sim else lambda s: link.person(in_words(s))
    off = True
    try:
        m.ok("l 15000")                                                           # from here the carrier's program switches everything off when it hears nothing for 15 s: a dead PC, a broken line
        if a.sim:
            for s in ("jack 12" if a.jack else "v12 12", "vaux 3.3", "v33 3.3", "vadj %g" % a.vadj):
                link.ask("! set " + s)
            link.ask("! run 100000")
        if a.what in ("check", "selftest"):
            getattr(m, a.what)()
        elif a.what == "windows":
            m.windows(m.selftest(), a.arg[0] if a.arg else None)
        elif a.what == "turnaround":
            m.turnaround(m.windows(m.selftest()), float(a.arg[0]) if a.arg else None, plug)
        elif a.what == "acceptance":
            m.acceptance(plug)
        else:
            m.check()
            if a.what == "telemetry":
                for k, v in sorted(m.telemetry().items()):
                    print("  channel %2d  %.3f V" % (k, v))
            elif a.what == "fan":
                m.fan = int(a.arg[0] == "on")
                m.telemetry([9])
            elif a.what == "feed":
                try:
                    m.feed(a.arg[0], a.arg[1] == "on")
                    if a.arg[1] == "on":
                        link.person("12 V IS ON THE %s JACK. To switch it off: nothing to plug" % a.arg[0].upper(), look=lambda: m.fuse(a.arg[0]))
                finally:                                                          # a fault, Ctrl-C: the 12 V go off all the same
                    m.feed(a.arg[0], False)
            elif a.what == "cable":
                m.cable(*a.arg)
            elif a.what == "refin":
                m.refin(float(a.arg[0]))
        if m.doubt:                                                               # nothing was out of its limits, and yet this is no clean pass: a weak stage can get through every other step
            print("ONE DOUBT LEFT, every step passed: %s. Look there before this card is trusted; if all of it is sound, the detector U840 is at the end of its own spread" % m.doubt)
            return 2
        print("done in %.1f s" % (time.time() - t0))
    except Fault as e:
        print("STOPPED: %s%s" % (e, ". Before that: " + m.doubt if m.doubt else ""))
        return 1
    finally:
        if a.sim:
            try:
                print("the simulated board's own complaints: " + link.ask("! log"))
            except Fault:
                pass
        off = link.close()
        if not off:
            print("THE CARRIER'S PROGRAM DID NOT CONFIRM THAT EVERYTHING IS OFF. A mast feed or the PA may be on: take the 12 V away at the DC jack, and measure before you touch an antenna's cable")
    return 0 if off else 3


if __name__ == "__main__":
    sys.exit(main())
