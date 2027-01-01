#!/usr/bin/env python3
"""test_faults.py - does the bring-up program notice when the board is wrong? One fault at a time goes into the netlist, and sw/clfmc.py's acceptance run
(the self-test and every connector, on 12 V from the DC jack) goes against it, and then its check on the carrier's 12 V.

    python3 gateware/bringup/tb/test_faults.py [-j 5] [--only TEXT]        writes build/bsim/faults.txt

The faults: every pin the board's model asks for, open; every two neighbouring ones of a chip exchanged; every line of the connector held low and held high; every
resistor that sets a voltage or a level, twice its value, and missing. Caught means that the program stopped with a named fault or that the simulated board saw a rule
broken. What is not caught is listed with the reason, if one is written in KNOWN; a fault without one fails this test.
"""
import argparse
import collections
import concurrent.futures
import datetime
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(UP))
OUT = os.path.join(ROOT, "build", "bsim")
sys.path.insert(0, os.path.join(UP, "sim"))
sys.path.insert(0, os.path.join(UP, "sw"))
os.environ["OMP_NUM_THREADS"] = "1"                                               # before numpy: every run solves small matrices, and each took all the cores for it
import prepare                                                                    # noqa: E402

# Not caught, and why no program can: "pattern  ->  reason". Anything else that is not caught is work to do.
KNOWN = [ln.split("  ->  ") for ln in r"""
^open U(1160|2[1-5]0)\.(IN|OUT)/  ->  the supply's neighbouring pin of the same name carries the current
^open U(9\d\d|10\d0|650)\.(VCC|DRVDD|AVDD)/  ->  another supply pin of the same name carries the current
^open U\d+\.PG/  ->  the "good" output of one supply: it shows only when that supply fails
^open U400\.A[345]/  ->  an unused input, grounded; open it floats, and nothing reads it
^exchanged .*\(unconnected.*, unconnected  ->  two pins that nothing uses
^exchanged U1220\.Ch1[45] and Ch1[34]  ->  three thermistors at one temperature; they part when the PA warms
^exchanged U1220\.Ch[76] and Ch[65]  ->  the same volts at both channels
^exchanged U1220\.Ch5 and Ch4  ->  1.67 and 1.65 V, nearer to each other than the meter is right (until 2026-12-31 limits that were too narrow for a good card told them apart)
^open U8[67]0\.Vs\+/  ->  one of the four pins of one supply, which the other three carry
^R1306 (missing|of twice)  ->  drains the charge of the transmit antenna's centre: no level shows it
^R801 of twice  ->  the resistor that feeds the self-test's signal in, and nothing else: with 2 kohm the receiver hears it some 5 dB weaker, and the program takes 5 dB of attenuation out
^open L13(00|50|51)\.  ->  the mast feeds' way past their eFuse: measured by hand at the antenna jack with a load (docs/BRINGUP.md, the row on the DC jack); the transmit side's L1301 is not fitted
^(R201|R351) (missing|of twice)  ->  the lowest voltage at which an eFuse switches on; without it the pin hangs on 402 k to the supply, and TI allows 350 k and more
^open U1220\.\+VA/  ->  the other +VA pin carries the current
^(R404|R630|R401|R400|R407|R211|R1006|R1026|R1046|R1301|R1351|R11[0-5][01]|R1400) (missing|of twice)  ->  a pull that counts only while nobody drives the net: from power-on to the program's first word. The two that hold the transmitter off meanwhile, R401 and R211, are measured by hand (docs/BRINGUP.md section 0)
^(R205|R355|R1208|R1402) (missing|of twice)  ->  a pull-up on a net that nothing reads
^R(224|234|244|254|1164) (missing|of twice)  ->  with it the supply says "good" too early; the program reads the supply's volts themselves
^R(221|231|241|1161|281) of twice  ->  a pull-up into an enable pin: twice the value enables as well
^R282 (missing|of twice)  ->  holds the comparators' supply off while VADJ is absent; every run has VADJ
^R(323|333) of twice  ->  the converter starts at a lower input than it should; at 12 V it runs as well
^R356 (missing|of twice)  ->  the lockout over 17 V: tried by hand once (docs/BRINGUP.md section 1)
^exchanged U5[02]0\.RFOUTA_P and  ->  the oscillator's two legs exchanged turn the constellation by half a turn, which every run measures and takes out
^(open U101\.(E[012]|WC)/|exchanged U101\.E|R10[234] )  ->  the EEPROM reads an open address or write-control pin as low, and all four are low on the five carrier slots
^R(9(0[02468]|1[0246])) of twice  ->  a filter in front of a comparator that draws 2 uA (10 at most): 2 mV more on the threshold
^R(10[0-6]2|652|865|866|875|876) of twice  ->  in front of a comparator's input, which draws microamperes: a little slower
^R(10[0-6]7|657) of twice  ->  a filter's resistor in the threshold's way to a comparator: slower to settle
^R(10[0-6]8|658) (missing|of twice)  ->  the hysteresis: a slow edge may chatter without it, and the run's edges are fast
^R11[0-5]2 of twice  ->  2 ohm more in front of a 50 ohm load: 4 % less at the jack, inside the limits
^R(867|868|877|878) of twice  ->  22 ohm more beside a gain resistor of 200: 0.8 dB on one leg, inside the limits
^(R620|R1260) of twice  ->  a filter in front of a reference input that draws under 0.5 mA: under 5 mV
^R(1222|1224|1238|1240|1242|1244) of twice  ->  in front of the converter's input with its 10 nF: slower to settle, the same volts
^R(1300|1350) (missing|of twice)  ->  empties the mast feed's capacitors after it is switched off; the program does not wait for that
^R631 of twice  ->  a filter's resistor, its corner (80 kHz then) far over the loop's band
(U1210\.|SIG_BAR|LED\d?_|R121[1-7] )  ->  LEDs: the acceptance run lights them in turn, and an eye has to see it
^exchanged U(1610|1611|1682|1684)\.A and B  ->  the two inputs of one AND gate
^R(1501|1529|1538|1568|1573|160[3-8]|1610|162[13]|163[01]|1661|1682|1684|106|408|409) (missing|of twice)  ->  a pull-down that counts only until the expander or the FPGA drives the net: from power-on to the program's first word
^R(1600|1642) (missing|of twice)  ->  a pull-up that counts only until the expander drives the net
^R(1505|1665) (missing|of twice)  ->  the expander's own 100 kohm holds the line as well
^open U1(500|590|660)\.(IN|OUT)/  ->  the supply's neighbouring pin of the same name carries the current
^open U(1670\.VCC|1545\.Vdd|1555\.Vdd)/  ->  another supply pin of the same name carries the current
^R1(504|594|664) (missing|of twice)  ->  with it the supply says "good" too early, and its current limit moves
^(R1662 (missing|of twice)|open U1660\.NR/SS)  ->  the tone's supply is not at 3.3 V: measured by hand (docs/BRINGUP.md section 3)
^R15(24|26|3[12]|4[012]|5[012]) (missing|of twice)  ->  the levels of a differential clock, which nothing on the card measures; the jacks' edges are looked at on a scope (docs/BRINGUP.md section 3)
^(open U1555\.CLKout|R157[678] )  ->  one of three outputs in parallel: 1.9 instead of 2.4 V into 50 ohm, seen on a scope
^R(1507|1510|1511|1512|101|105|1611|1620|1622|1641) of twice  ->  a pull-up or a series resistor of twice the value: slower, the same levels
^R(1543|1553|1640|1643|1727|1728|1730) of twice  ->  in series with an input that draws microamperes, or with a level that has room
^(open U1721\.AIN[23]/|exchanged U1721\.AIN2|R1729 )  ->  the monitor mixer's own thermometer, which the program does not read
^exchanged U17(20\.OUT-|21\.AIN0) and  ->  the monitor's phase turns by half a turn: a constant, and only changes count
^open U169\d\.A[012]/  ->  an address pin on ground: open it floats, and the model reads it low
^open U1203\.P10/  ->  RO_SEL, REF IN to REF OUT: by hand (docs/BRINGUP.md section 3)
^(R1208|R869|R879|R1200|R1204|R1205|R1206|R1209|R1210|R205|R355|R209|R501|R502|R521|R522|R795|R407|R403|R104|R1207|R660|R780|R781|R630|R404|R402|R401|R400|R1400) of twice  ->  a pull-up or pull-down of twice the value holds its line as well
^open L(761|811|831)\.  ->  the 18 nH match at an amplifier's input: the model knows no frequency; the chain's gain at 5.8 GHz shows it (docs/BRINGUP.md section 3)
^exchanged U(1160|1500|1590|220|230|240|250)\.(IN and EN_UV|EN_UV and PG|PG and FB_PG)  ->  two pins of one supply's chip: only a wrong symbol does that. tools/check_part.py holds the pin numbers to the data sheet, and each rail is measured by hand first
^(open U1160\.NR/SS|R1162 (missing|of twice))  ->  the output drivers' supply is not at 5.0 V: measured by hand (docs/BRINGUP.md section 3, 5V0_OUT)
^exchanged U1205\.(SCLOUT and SCLIN|SDAIN and SDAOUT)  ->  the two sides of a two-way bus buffer: it passes both ways round
^(open U210\.0P2V|exchanged U210\.)  ->  the PA's supply at 7.8 to 8.2 V instead of 8.0: inside the PA's and the check's limits
^exchanged U650\.IN- and IN\+  ->  the reference's square wave turned over: the same frequency
^R(795|1620|1622) missing  ->  the output driver's own 150 kohm pulls its inhibit up as well (LMG1025, 6.3.1)
^R669 (missing|of twice)  ->  2.7 to 3.3 V on the clock buffer's select, whose limit is 3.6 V
^R668 of twice  ->  1.70 V on the clock buffer's select, which asks for 1.75 (0.7 of 2.5 V): nearly every part takes it as high
^R(40[56]|41[0-9]) of twice  ->  a series resistor in a digital line, of twice the value: slower, the same levels
^R1207 missing  ->  a pull-down that counts only while the logic rail is off
^R420 (missing|of twice)  ->  a pull-down that counts only while the FPGA has no bitstream and pulls its pins up: docs/BRINGUP.md section 0 reads it with an ohmmeter
^R796 (missing|of twice)  ->  a pull-down that counts only until the expander drives the net: from power-on to the program's first word
^R1390 (missing|of twice)  ->  the mast feeds' lockout over 17 V: tried by hand once (docs/BRINGUP.md section 1)
^R358 (missing|of twice)  ->  with both 12 V plugged in, both inputs' eFuses are on: the higher supply feeds the card, and neither feeds the other (TPS25947 blocks reverse current). Measured by hand once (docs/BRINGUP.md section 1)
^R632 of twice  ->  the analog loop's zero at half its frequency: more damping, and it still locks
""".strip().splitlines()]


def ask(folder, lines):
    p = subprocess.run([os.path.join(OUT, "bsim"), folder], input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=60)
    return p.stdout.splitlines()[1:]


def faults(rows):
    used = [tuple(x.split(" ", 1)) for x in ask(OUT, ["! used"])[0].split(";")]
    by = collections.defaultdict(dict)
    for i, (r, v, p, f, n) in enumerate(rows):
        by[r].setdefault(f, []).append(i)
        by[r].setdefault(p, []).append(i)
    pins = collections.defaultdict(set)
    for r, p in used:
        for i in by[r].get(p, []):
            pins[r].add(i)
    out = []
    for r in sorted(pins):
        ix = sorted(pins[r], key=lambda i: (len(rows[i][2]), rows[i][2]))
        for i in ix:
            if not rows[i][4].startswith("unconnected"):
                out.append(("open %s.%s/%s (%s)" % (r, rows[i][3], rows[i][2], rows[i][4]), {i: "open_%s_%s" % (r, rows[i][2])}, {}, None))
        num = {int(rows[i][2]): i for i in ix if rows[i][2].isdigit()}
        for k in sorted(num):
            a, b = num[k], num.get(k + 1)
            if b is not None and rows[a][4] != rows[b][4] and r[0] == "U":
                out.append(("exchanged %s.%s and %s (%s, %s)" % (r, rows[a][3], rows[b][3], rows[a][4], rows[b][4]), {a: rows[b][4], b: rows[a][4]}, {}, None))
    for s, p, n in prepare.connector():
        for q in (p, n):
            if q != "-":
                net = next(x[4] for x in rows if x[0] == "J101" and x[2] == q)
                out += [("%s held at %s V" % (net, v), {}, {}, (v, net)) for v in ("0", "2.5")]
    # resistors on the nets the model works with
    nets = {rows[i][4] for r in pins for i in pins[r]}
    seen = set()
    for r, v, p, f, n in rows:
        if re.match(r"R\d+$", r) and n in nets and n not in ("GND",) and r not in seen:
            seen.add(r)
            if not rows[by[r]["1"][0]][4] == rows[by[r]["2"][0]][4]:
                if prepare.ohms(v):                                                # twice nothing is nothing
                    out.append(("%s of twice %s (%s, %s)" % (r, v, rows[by[r]["1"][0]][4], rows[by[r]["2"][0]][4]), {}, {r: "%g" % (2 * prepare.ohms(v))}, None))
                out.append(("%s missing (%s, %s)" % (r, rows[by[r]["1"][0]][4], rows[by[r]["2"][0]][4]), {}, {r: None}, None))
    return out


def run(job):
    k, (name, move, val, stuck), rows = job
    d = os.path.join(OUT, "f", str(k))
    new = [(r, val.get(r, v), p, f, move.get(i, n)) for i, (r, v, p, f, n) in enumerate(rows) if val.get(r, v) is not None]
    try:
        prepare.write(new, d)
        if stuck:
            open(os.path.join(d, "nets.txt"), "a").write("STUCK %s - - %s\n" % stuck)
        for b in ("bsim",):
            if not os.path.exists(os.path.join(d, b)):
                os.symlink(os.path.join(OUT, b), os.path.join(d, b))
        for how in (["--jack", "--load", "acceptance"], ["check"]):                  # once from the DC jack with everything, then the short run on the carrier's 12 V
            p = subprocess.run([sys.executable, os.path.join(UP, "sw", "clfmc.py"), "--sim", d] + how, capture_output=True, text=True, timeout=600)     # 25 s on an idle core; a computer with other work takes minutes
            t = p.stdout
            if p.returncode or "own complaints: none" not in t:
                break
    except subprocess.TimeoutExpired:
        return name, "TIME", ""
    except Exception as e:                                                        # a netlist that cannot be solved is not a result
        return name, "BROKE", repr(e)[:150]
    s = re.search(r"(?:STOPPED|ONE DOUBT LEFT, every step passed): (.*)", t)          # the second: a run that passed every step and yet does not end as a clean one
    c = re.search(r"own complaints: (.*)", t)
    if s:
        return name, "stopped", s.group(1)
    if p.returncode:
        return name, "CRASH", (p.stderr.strip().splitlines() or ["?"])[-1][:150]
    if c and c.group(1) != "none":
        return name, "seen by the model only", c.group(1)[:150]
    return name, "NOT CAUGHT", ""


def earlier(path, names):
    """an earlier faults.txt: {fault: its line}. A name may be longer than its column, so each line is held against the names themselves"""
    old = {}
    for ln in open(path):
        name = max((n for n in names if ln[25:].startswith(n)), key=len, default=None)
        if name:
            old[name] = ln.rstrip("\n")
    return old


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-j", type=int, default=5), ap.add_argument("--only", default="")
    ap.add_argument("--again", metavar="FILE", help="only the faults that this earlier faults.txt has as not caught and KNOWN has no reason for, and new ones; the others keep their line")
    a = ap.parse_args()
    rows = prepare.pins(os.path.join(ROOT, "hardware", "checks", "netlist.net"))
    fs = [f for f in faults(rows) if a.only in f[0] or a.only and re.search(a.only, f[0])]
    kept = []
    if a.again:
        old = earlier(a.again, [f[0] for f in fs])
        reason = lambda x: next((w for t, w in KNOWN if re.search(t, x)), None)                            # noqa: E731
        kept = [old[f[0]] if not old[f[0]].lower().startswith("not caught") else "%-24s %-70s %s" % ("not caught, known", f[0], reason(f[0]))
                for f in fs if f[0] in old and (not old[f[0]].lower().startswith("not caught") or reason(f[0]))]
        fs = [f for f in fs if f[0] not in old or (old[f[0]].lower().startswith("not caught") and not reason(f[0]))]
        print("%d faults again, %d kept from %s" % (len(fs), len(kept), a.again))
    base = run((0, ("no fault", {}, {}, None), rows))
    print("without a fault: %s" % (base[1] if base[1] != "NOT CAUGHT" else "passes"))
    if base[1] != "NOT CAUGHT":
        print(base)
        return 1
    with concurrent.futures.ThreadPoolExecutor(a.j) as ex:
        res = []
        with open(os.path.join(OUT, "faults_so_far.txt"), "w") as part:            # hours for all of them: what is done can be read, and is kept if the run is stopped
            for r in ex.map(run, [(k + 1, f, rows) for k, f in enumerate(fs)]):
                res.append(r)
                part.write("%-24s %-70s %s\n" % (r[1], r[0], r[2]))
                part.flush()
    n = collections.Counter(ln[:24].strip() for ln in kept)
    bad, lines = [], list(kept)
    for name, how, what in res:
        why = next((w for t, w in KNOWN if re.search(t, name)), None) if how in ("NOT CAUGHT", "seen by the model only") else None
        if how == "NOT CAUGHT" and why:
            how = "not caught, known"
            what = why
        n[how] += 1
        lines.append("%-24s %-70s %s" % (how, name, what))
        if how.isupper():
            bad.append(lines[-1])
    with open(os.path.join(OUT, "faults.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    if not a.only:                                                                 # a reason that no fault needs would excuse the next fault of that name (2026-12-29: three, for two parts that were never planted)
        told = [ln[25:] for ln in lines if ln.startswith("not caught, known")]
        bad += ["no fault needs this reason: " + t for t, w in KNOWN if not any(re.search(t, x) for x in told)]
    if not a.only:                                                                 # the counts that the slide, the film and the texts quote (docs/tutorials/check_numbers.py)
        with open(os.path.join(HERE, "faults_revC.json"), "w") as f:
            json.dump({"date": datetime.date.today().isoformat(), "stopped": n["stopped"], "model_only": n["seen by the model only"], "known": n["not caught, known"],
                       "unknown": sum(1 for b in bad if not b.startswith("no fault needs")), "faults": len(res) + len(kept)}, f, indent=1)
    print("\n".join(bad))
    print("test_faults: %d faults: %s" % (len(res) + len(kept), ", ".join("%d %s" % (v, k) for k, v in n.most_common())))
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
