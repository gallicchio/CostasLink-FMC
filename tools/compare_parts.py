#!/usr/bin/env python3
"""A second witness for every part definition's pins and limits (docs/METHOD.md 2.3, docs/DESIGN_NOTES.md 11).

    python3 tools/compare_parts.py [key ...]     writes docs/research/PART_WITNESSES.md
                                                 exits 1 if a part the board uses has an unsettled difference,
                                                 or no witness at all

The first transcription is gen/parts/a/<key>.json. Its pin numbers and names, supply ranges and absolute maxima
are compared with whatever else was made from the same data sheet by someone else:

  * gen/parts/b/<key>.json, a second reading by a reader who did not see the first;
  * a symbol of the same part and pin count in KiCad's own library;
  * a symbol in an earlier board's library (rev A's were built into boards that work).

A pin is "same" when its number carries the same name in both, "alike" when the names differ only in spelling
(IN+ against INP, VSS against GND), and "different" otherwise. Every "different" must be looked at on the data
sheet and entered in SETTLED with what was found, or the build fails. A definition is promoted to
gen/parts/<key>.json (no longer provisional in the model) only by this script, when it has a witness and nothing
unsettled.
"""
import difflib
import glob
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import sexp                                                             # noqa: E402

KICAD = os.path.expanduser("~/.local/kicad10/AppDir/share/kicad/symbols")
BOARDS = [("rev A's library", os.path.expanduser("~/pcbs/CostasLink-PYNQ-Z2/hardware/lib/CostasLink.kicad_sym")),
          ("an earlier board's library (2)", os.path.expanduser("~/pcbs/DroneChirp-TXR/hardware/lib/DroneChirp.kicad_sym")),
          ("an earlier board's library (3)", os.path.expanduser("~/pcbs/AMOD-and-RFMOD/hardware/lib/amod.kicad_sym")),
          ("an earlier board's library (4), from JLCPCB's symbols", os.path.expanduser("~/pcbs/ECP5-2ADC-2DAC/library/easyeda/easyeda.kicad_sym")),
          ("a sister board's library (5)", os.path.expanduser("~/pcbs/ECP5-white-rabbit/hardware/lib/ECP5-white-rabbit.kicad_sym"))]

# The parts the board uses (docs/DESIGN_NOTES.md sections 5 to 10). The others in gen/parts/a are candidates that
# were read and not chosen; they are compared when a witness exists and never block the build.
USED = ["sky13370", "tca4307", "adl5375", "adl5380", "max2871", "pe43711", "pma3_83ln", "pma3_83mp", "sky13317", "ad8317", "ths4541",
        "tlv3801", "ad9251", "dac60508", "dac8551", "ads7953", "ina3221", "tmp1075", "tca6408a", "pca9306",
        "sn74axc8t245", "sn74axc1t45", "sn74lvc138a", "sn74lvc1g17", "sn74lvc1g3157", "ts5a3159", "cdclvd1204",
        "opa2388", "m24c02", "tps62933f", "tps7a94", "tps7a20", "tps7a47", "lm27761", "tps259470", "lmg1025",
        "sn74lvc1g06", "sn74lvc2g04",
        "tcxo25", "vcxo25",
        "tca9555", "sn65lvdt2",
        "si549", "lmk1d1204", "lmk00105", "mc100ep52", "nb7l1008", "hmc8038", "sn74lvc2g157", "sn74lvc1g34",
        "sn74lvc1g08", "sn74lvc1g125", "sn74lvc1g66"]       # the last two lines: rev C, docs/REVC_PLAN.md; rev B's I/O, D+2 (Prompt 83): the third expander, REF IN's LVDS receiver

# A library symbol to use for a part when the names do not match by themselves: key -> list of symbol names
ALSO = {"tcxo25": ["TCXO_3225"], "vcxo25": ["VCXO_3225"], "tps7a20": ["TPS7A20xxxDBV", "TPS7A20XXXDBV"],
        "sn74lvc1g17": ["74LVC1G17"], "sn74lvc1g3157": ["SN74LVC1G3157"], "ts5a3159": ["TS5A3159DBV", "TS5A3159ADBVR"],
        "tps62933f": ["TPS62933F", "TPS62933"], "lm27761": ["LM27761DSGR"], "tps7a94": ["TPS7A94"],
        "m24c02": ["M24C02-WMN"], "dac8551": ["DAC8551IXDGK"], "sn74lvc138a": ["74LVC138", "74HC138"],
        "tca9555": ["TCA9555RTWR"], "sn65lvdt2": ["SN65LVDT2DBV"],
        "sn74lvc1g08": ["74LVC1G08"], "sn74lvc1g34": ["74LVC1G34"], "sn74lvc1g125": ["74LVC1G125"],
        "sn74lvc1g66": ["74LVC1G66"], "sn74lvc2g157": ["74LVC2G157"]}

# Differences looked at on the data sheet: (key, witness, pin number) -> what was found
SETTLED = {}
for _n, _w in (("1", "0.25 dB"), ("24", "0.5 dB"), ("23", "1 dB"), ("22", "2 dB"), ("21", "4 dB"), ("20", "8 dB"), ("19", "16 dB")):
    SETTLED[("pe43711", "rev A's library", _n)] = ("the same pin: rev A's symbol numbers the parallel control bits D0 to "
                                                   "D6, the data sheet names them by weight (this one is %s)" % _w)
for _n, _a, _b in (("2", "B", "A1"), ("3", "C", "A2"), ("4", "G2A", "E0, active low"), ("5", "G2B", "E1, active low"), ("6", "G1", "E2")):
    SETTLED[("sn74lvc138a", "KiCad's library", _n)] = ("the same pin of the standard '138: TI names it %s, KiCad's generic "
                                                       "symbol %s" % (_a, _b))
SETTLED[("tcxo25", "rev A's library", "1")] = ("the same pin: enable or no connection on this oscillator; rev A's symbol "
                                               "serves the VCXO too, where it is the control voltage")

SETTLED[("si549", "a sister board's library (5)", "1")] = ("the same pad: the Si549 connects nothing there; the sister board's "
                                                          "symbol also serves a crystal VCXO on the same pads")

SYN = {"VSS": "GND", "AGND": "GND", "DGND": "GND", "PGND": "GND", "GNDPAD": "EP", "PAD": "EP", "EPAD": "EP",
       "THERMALPAD": "EP", "EXPOSEDPAD": "EP", "TAB": "EP", "PAD1": "EP", "DAP": "EP", "PP": "EP", "PADDLE": "EP",
       "EXPOSEDPADDLE": "EP", "NC": "NC", "DNC": "NC", "NIC": "NC"}


def canon(name):
    n = (name or "").upper()
    for dash in "\u2212\u2013\u2014\u2010\u2011":            # the minus sign and the dashes a PDF's text uses for it
        n = n.replace(dash, "-")
    n = re.sub(r"[~{}\s_/().,]", "", n)
    signs = ("P" * n.count("+")) + ("N" * n.count("-"))
    n = n.replace("+", "").replace("-", "")
    return SYN.get(n, n), signs


def grade(a, b, pad=False):
    (la, sa), (lb, sb) = canon(a), canon(b)
    if la == lb and sa == sb:
        return "same"
    if pad and {la, lb} <= {"EP", "GND", "COM", "VEE", ""}:    # the pad: what it is tied to is the model's business
        return "alike"
    if {la, lb} <= {"VCC", "VDD", "VS", "V"} and sa == sb:      # one supply by two makers' habits
        return "alike"
    if not la or not lb:                            # a symbol that leaves the pin unnamed, or gives only its sign
        return "unnamed" if (not sa or not sb or sa == sb) else "different"
    if la.rstrip("0123456789") == lb.rstrip("0123456789") and (la == la.rstrip("0123456789") or lb == lb.rstrip("0123456789")):
        return "alike"                              # VCC against VCC1
    fa, fb = la + sa, lb + sb                       # IN+ against INP
    if fa == fb or sorted(fa) == sorted(fb):
        return "alike"
    if la and lb and (la in lb or lb in la) and sa == sb:
        return "alike"
    if difflib.SequenceMatcher(None, fa, fb).ratio() >= 0.6:
        return "alike"
    return "different"


def padnum(num, npins):
    n = str(num).upper()
    return "EP" if n in ("EP", "PAD", "EPAD", str(npins + 1)) or not re.match(r"^[A-Z]?\d+$", n) else n


# ---- library symbols ----
_index = None


def index():
    """symbol name -> [(where, file)] over KiCad's libraries and the earlier boards'."""
    global _index
    if _index is None:
        _index = {}
        files = [("KiCad's library", f) for f in glob.glob(os.path.join(KICAD, "*.kicad_sym")) +
                 glob.glob(os.path.join(KICAD, "*", "*.kicad_sym"))] + [b for b in BOARDS if os.path.exists(b[1])]
        for where, f in files:
            for m in re.finditer(r'^\s*\(symbol "([^"]+)"', open(f, errors="replace").read(), re.M):
                if not re.search(r"_\d+_\d+$", m.group(1)):
                    _index.setdefault(m.group(1), []).append((where, f))
    return _index


def symbol_text(text, name):
    i = text.find('(symbol "%s"' % name)
    if i < 0:
        return None
    depth, j, instr = 0, i, False
    while j < len(text):
        c = text[j]
        if c == '"' and text[j - 1] != "\\":
            instr = not instr
        elif not instr:
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return text[i:j + 1]
        j += 1
    return None


def symbol_pins(path, name, seen=()):
    text = open(path, errors="replace").read()
    chunk = symbol_text(text, name)
    if chunk is None or name in seen:
        return {}
    node = sexp.parse(chunk)[0]
    ext = sexp.kid(node, "extends")
    if ext is not None:
        parent = sexp.val(ext)
        ppath = path if symbol_text(text, parent) else os.path.join(os.path.dirname(path), parent + ".kicad_sym")
        return symbol_pins(ppath, parent, seen + (name,)) if os.path.exists(ppath) else {}
    pins = {}

    def walk(n):
        if isinstance(n, list):
            if n and sexp.head(n) == "pin" and sexp.kid(n, "number") is not None:
                pins.setdefault(str(sexp.val(sexp.kid(n, "number"))), str(sexp.val(sexp.kid(n, "name"))))
            else:
                for k in n:
                    walk(k)
    walk(node)
    return pins


def library_witnesses(d):
    base = re.sub(r"[^A-Z0-9]", "", d["value"].upper())
    mpn = re.sub(r"[^A-Z0-9]", "", d["mpn"].upper())
    mine = {padnum(p["num"], d["package"]["pins"]) for p in d["pins"]}
    out = []
    for name, places in sorted(index().items()):
        nn = re.sub(r"[^A-Z0-9]", "", name.upper())
        for where, f in places:
            ours = where != "KiCad's library"       # KiCad names a symbol by part and package: it must fit the part number
            if not (name in ALSO.get(d["key"], []) or (len(nn) >= 6 and mpn.startswith(nn)) or
                    (ours and len(base) >= 5 and nn.startswith(base))):
                continue
            pins = symbol_pins(f, name)
            theirs = {padnum(k, d["package"]["pins"]): v for k, v in pins.items()}
            if theirs and set(theirs) - {"EP"} == mine - {"EP"}:
                out.append(("%s, symbol %s" % (where, name), theirs))
    return out


def compare(d, label, theirs):
    """-> (counts, [(num, mine, theirs)] different, [(num, mine, theirs)] alike)"""
    n = d["package"]["pins"]
    counts, diff, alike = {"same": 0, "alike": 0, "different": 0, "unnamed": 0}, [], []
    for p in d["pins"]:
        num = padnum(p["num"], n)
        if num not in theirs:
            if num != "EP":
                counts["different"] += 1
                diff.append((num, p["name"], "(no such pin)"))
            continue
        g = grade(p["name"], theirs[num], pad=(num == "EP"))
        if g == "different" and (d["key"], label.split(",")[0], num) in SETTLED:
            g = "alike"
        counts[g] += 1
        if g == "different":
            diff.append((num, p["name"], theirs[num]))
        elif g == "alike":
            alike.append((num, p["name"], theirs[num]))
    return counts, diff, alike


def main():
    keys = sys.argv[1:] or sorted(set(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(HERE, "gen", "parts", "a", "*.json"))) | set(USED))
    L = ["# Second witnesses for the part definitions", "",
         "Generated by `tools/compare_parts.py`; do not edit. What is compared and why: `docs/DESIGN_NOTES.md` section 11.",
         "", "| part | used on the board | witness | pins the same | spelled differently | different | supplies |",
         "|---|---|---|---|---|---|---|"]
    notes, bad, promoted = [], [], []
    for key in keys:
        pa = os.path.join(HERE, "gen", "parts", "a", key + ".json")
        if not os.path.exists(pa):
            if key in USED:
                L.append("| %s | yes | **not transcribed yet** | | | | |" % key)
                bad.append("%s: used on the board and not transcribed" % key)
            continue
        d = json.load(open(pa))
        used = key in USED
        wit = library_witnesses(d)
        pb = os.path.join(HERE, "gen", "parts", "b", key + ".json")
        sup = ""
        if os.path.exists(pb):
            b = json.load(open(pb))
            wit.insert(0, (b.get("source", "a second reading of the data sheet"), {padnum(p["num"], d["package"]["pins"]): p["name"] for p in b["pins"]}))
            ds = []
            for name, v in d["supplies"].items():
                w = next((x for n2, x in b.get("supplies", {}).items() if canon(name) == canon(n2)), None) or \
                    next((x for n2, x in b.get("supplies", {}).items() if grade(name, n2) == "alike" and
                          not any(canon(n2) == canon(n3) for n3 in d["supplies"])), None)
                if w is None:
                    continue
                for f in ("vmin", "vmax", "absmax"):
                    x, y = v.get(f), w.get(f)
                    if x is not None and y is not None and abs(x - y) > 0.011 * max(abs(x), abs(y), 1):
                        ds.append("%s %s: %s against %s" % (name, f, x, y))
            sup = "agree" if not ds else "**" + "; ".join(ds) + "**"
            if ds and used:
                bad.append("%s: supply figures differ between the two readings: %s" % (key, "; ".join(ds)))
        if not wit:
            L.append("| %s | %s | **none** | | | | |" % (key, "yes" if used else "no"))
            if used:
                bad.append("%s: used on the board and has no second witness" % key)
            continue
        clean = True
        named = 0
        for label, theirs in wit:
            counts, diff, alike = compare(d, label, theirs)
            if counts["same"] + counts["alike"] < 0.6 * len(d["pins"]) and not diff:
                continue                            # a symbol with unnamed pins witnesses nothing
            named += 1
            L.append("| %s | %s | %s | %d | %d | %s | %s |" % (key, "yes" if used else "no", label, counts["same"], counts["alike"],
                                                             "**%d**" % counts["different"] if counts["different"] else "0",
                                                             sup if label.startswith("a second") else ""))
            for num, mine, other in diff:
                notes.append("* **%s pin %s**: `%s` here, `%s` in %s." % (key, num, mine, other, label))
                clean = False
                if used:
                    bad.append("%s pin %s: %s here, %s in %s" % (key, num, mine, other, label))
        if not named:
            L.append("| %s | %s | **none** | | | | |" % (key, "yes" if used else "no"))
            if used:
                bad.append("%s: used on the board and has no second witness" % key)
            continue
        if clean and used and "**" not in sup:
            copy = os.path.join(HERE, "gen", "parts", key + ".json")
            if os.path.exists(copy) and os.path.getmtime(copy) > os.path.getmtime(pa) and open(copy).read() != open(pa).read():
                # on 2026-12-31 two corrected currents were put back to the old ones here without a word, and the release was checked with those
                bad.append("%s: gen/parts/%s.json was edited by hand, and it is a copy that this step writes. Make the change in gen/parts/a/%s.json" % (key, key, key))
                continue
            shutil.copyfile(pa, copy)
            promoted.append(key)
    L += ["", "## Differences to settle from the data sheet", ""] + (notes or ["None."])
    if SETTLED:
        L += ["", "## Settled", ""] + ["* **%s pin %s** (%s): %s" % (k[0], k[2], k[1], v) for k, v in sorted(SETTLED.items())]
    L += ["", "## Result", "", "%d definitions have a witness and nothing unsettled, and are no longer provisional in the "
          "model: %s." % (len(promoted), ", ".join(promoted) or "none"), "",
          ("**Nothing blocks the build.**" if not bad else "**%d things block the build:**\n\n" % len(bad) + "\n".join("* " + b for b in bad)), ""]
    open(os.path.join(HERE, "docs", "research", "PART_WITNESSES.md"), "w").write("\n".join(L))
    for l in L:
        if l.startswith("| ") and not l.startswith("| part"):
            c = [x.strip() for x in l.strip("|").split("|")]
            print("%-14s %-3s %-58s same %-3s alike %-3s diff %-6s %s" % (c[0], c[1], c[2][:58], c[3], c[4], c[5], c[6][:40]))
    print("\n".join(notes[:60]))
    print("promoted: %d; blocking: %d" % (len(promoted), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
