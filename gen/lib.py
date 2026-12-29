#!/usr/bin/env python3
"""Part types for the model (gen/model.py).

Three kinds live here: the two-pin parts; the FMC connector, whose pins get their kinds and levels from the
standard and from gen/fmc_pins.py; and every IC. An IC's definition is transcribed from its data sheet into
gen/parts/<name>.py, twice and independently (docs/METHOD.md 2.3), and loaded by `ic()`. Until that exists the type
here is marked provisional and the build says so.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fmc_lpc                                                          # noqa: E402
import fmc_pins                                                         # noqa: E402
from model import (PartType, Pin, Level, two_pin, PWR, GND, IN, OUT, IO, OD, PAS, ANA, NC, LVDS_IN, LVDS_OUT,  # noqa
                   CMOS_IN, CMOS_OUT)

# ---- two-pin parts: JLCPCB's Basic 0402 parts where one exists ----
def R(value, package="0402"):
    return two_pin("R", value, package)


def C(value, package="0402"):
    return two_pin("C", value, package)


def FB(value, package="0603"):
    return two_pin("FB", value, package)


def L(value, package="4020"):
    return two_pin("L", value, package)


def D(value, package="SMA", lcsc=""):
    """A diode: pin 1 the cathode, pin 2 the anode, as KiCad's Device:D numbers them."""
    return two_pin("D", value, package, lcsc=lcsc)


def dc_jack():
    """The auxiliary supply's jack: XKB DC-005-5A-2.0 (5.5 x 2.1 mm, 5 A, JLCPCB C381116), on OWLternating Current's
    footprint drawn from its drawing: pin 1 the centre (+), 2 the sleeve, 3 the switch contact."""
    return PartType("DC-005-5A-2.0", [Pin(1, "TIP", PWR), Pin(2, "SLEEVE", GND), Pin(3, "SWITCH", NC)],
                    mpn="DC-005-5A-2.0", lcsc="C381116",
                    footprint="CostasLink-FMC:BarrelJack_XKB_DC-005-5A-2.0_Horizontal", prefix="J",
                    supplies={"TIP": dict(vmin=None, vmax=None, absmax=1e9, cite="a connector")}, provisional=False,
                    cite="OWLternatingCurrent gen/footprints.py (from the maker's drawing)", desc="auxiliary 12 V input")


def dc_jack_vertical():
    """Rev C's DC jack: XKB DC-012-5A-2.0, the vertical one of the same maker, 5.5 x 2.1 mm, 5 A, 24 V, 13.1 mm high (JLCPCB
    C381117): the clocks' tongue stands where the horizontal jack's plug went in. Pin 1 the centre (+). The drawing
    (datasheets/revC) does not say beyond doubt which of 2 and 3 is the sleeve's spring and which its rest contact:
    both go to ground, which is right either way."""
    return PartType("DC-012-5A-2.0", [Pin(1, "TIP", PWR), Pin(2, "SLEEVE", GND), Pin(3, "SLEEVE", GND)],
                    mpn="DC-012-5A-2.0", lcsc="C381117",
                    footprint="CostasLink-FMC:BarrelJack_XKB_DC-012-5A-2.0_Vertical", prefix="J",
                    supplies={"TIP": dict(vmin=None, vmax=None, absmax=1e9, cite="a connector")}, provisional=False,
                    cite="the maker's drawing DC-012-5A-2.0 A0; JLCPCB's land pattern of C381117", desc="auxiliary 12 V input")


def electrolytic(value="47u"):
    """An aluminium electrolytic, 35 V, 6.3 x 7.7 mm: pin 1 the plus (KiCad's CP_Elec). RVT35V47M6X8, JLCPCB C47023116."""
    return two_pin("C", value + " 35V", "Capacitor_SMD:CP_Elec_6.3x7.7", lcsc="C47023116")


def fan_header():
    """A 60 to 80 mm 12 V fan's plug (Jason, Prompt 63): a plain 1 x 4 pin header, 2.54 mm, vertical, on the top
    (hanxia HX PZ2.54-1x4P ZZ, JLCPCB C32713270). A PC fan's 3-pin plug goes on pins 1 to 3 and a 4-pin plug on all
    four: 1 ground, 2 +12 V, 3 the fan's tachometer (open collector), 4 PWM, left open, so that a 4-pin fan runs at
    its own full speed. Unkeyed, where a PC board's fan header has a wall: a plug put on the wrong way round finds no
    supply between its own ground and +12 V pins (only the tachometer's 10 k pull-up or nothing), so the fan does not
    run; the silkscreen marks pin 1, ground."""
    return PartType("FAN 12V", [Pin(1, "GND", GND), Pin(2, "12V", PWR), Pin(3, "TACH", ANA), Pin(4, "PWM", NC)],
                    mpn="HX PZ2.54-1x4P ZZ", lcsc="C32713270",
                    footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical", prefix="J",
                    supplies={"12V": dict(vmin=None, vmax=None, absmax=1e9, cite="a connector")}, provisional=False,
                    cite="JLCPCB C32713270; the PC fan's pin order (Intel's 4-wire fan specification)",
                    desc="fan header, 12 V")


# ---- the FMC connector ----
# What the carrier's FPGA does on a user pin, for both I/O families in the lab (docs/research/FMC_FACTS.md
# section 6): LVCMOS18 on a ZCU102, LVCMOS25 on a ZC706 or ZedBoard. 0.68 and 0.28 of VADJ cover both families'
# input thresholds; an output is within 0.45 V of its rail. The standard keeps every user pin within -0.3 V and
# VADJ + 0.3 V (rules 5.9, 5.10). An FPGA's pins float until it is configured.
FPGA_IN = dict(vih=Level(frac=0.68), vil=Level(frac=0.28), above_rail=0.3)
# Into an input alone an FPGA's output is within 0.1 V of its rail (est: 0.45 V at 12 mA is under 40 ohm, so
# under 0.04 V at 1 mA; the makers give no light-load row).
FPGA_OUT = dict(voh=Level(below=0.45), vol=Level(v=0.45), voh_light=Level(below=0.1), vol_light=Level(v=0.1), hiz=True)


def fmc_connector():
    role = {}                                   # FMC name -> (kind, spec)
    for sig, fmc, kind, direction, group, what in fmc_pins.T:
        if kind == "lvds":                      # the connector pin is the FPGA's: it receives what the module sends
            role[fmc + "_P"] = (LVDS_IN if direction == fmc_pins.M2C else LVDS_OUT, {})
            role[fmc + "_N"] = (LVDS_IN if direction == fmc_pins.M2C else LVDS_OUT, {})
        elif direction == fmc_pins.BOTH:        # a two-wire bus: the FPGA pulls low or lets go, and reads
            role[fmc] = (OD, {})
        elif direction == fmc_pins.C2M:
            role[fmc] = (OUT, FPGA_OUT)
        elif direction == fmc_pins.M2C:
            role[fmc] = (IN, FPGA_IN)
        else:
            role[fmc] = (NC, {})                # the option lines: open until something uses them
    fixed = {
        "GND": (GND, None, {}), "12P0V": (PWR, None, {}), "3P3V": (PWR, None, {}), "3P3VAUX": (PWR, None, {}),
        "VADJ": (PWR, None, {}),
        # the carrier's 3.3 V logic (rules 5.57, 5.77): JTAG, power good, the address pins, I2C
        "PG_C2M": (OUT, "3P3V", dict(voh=Level(below=0.5), vol=Level(v=0.4))),
        "GA0": (OUT, "3P3VAUX", dict(voh=Level(below=0.1), vol=Level(v=0.1))),
        "GA1": (OUT, "3P3VAUX", dict(voh=Level(below=0.1), vol=Level(v=0.1))),
        "SCL": (OD, "3P3VAUX", {}), "SDA": (OD, "3P3VAUX", {}),
        "TDI": (OUT, "3P3V", dict(voh=Level(below=0.5), vol=Level(v=0.4))),
        "TDO": (IN, "3P3V", dict(vih=Level(v=2.0), vil=Level(v=0.8))),
        "PRSNT_M2C_L": (IN, "3P3V", dict(vih=Level(v=2.0), vil=Level(v=0.8))),
        # the second clock, into a transceiver's clock pins (rev C)
        "GBTCLK0_M2C_P": (LVDS_IN, None, {}), "GBTCLK0_M2C_N": (LVDS_IN, None, {}),
    }
    left_open = ("TCK", "TMS", "TRST_L", "VREF_A_M2C", "DP0_C2M_P", "DP0_C2M_N", "DP0_M2C_P", "DP0_M2C_N",
                 )
    pins = []
    for pos, name in fmc_lpc.LPC.items():
        pos = "%s%02d" % (pos[0], int(pos[1:]))          # the footprint's pad names: C01 ... C40
        if name in role:
            kind, spec = role[name]
            pins.append(Pin(pos, name, kind, "VADJ" if kind in (IN, OUT, OD, LVDS_IN, LVDS_OUT) else None, **spec))
        elif name in fixed:
            kind, dom, spec = fixed[name]
            pins.append(Pin(pos, name, kind, dom, **spec))
        elif name in left_open:
            pins.append(Pin(pos, name, NC))
        else:
            raise ValueError("FMC position %s (%s) has no role" % (pos, name))
    return PartType("ASP-134604-01", pins, mpn="ASP-134604-01", lcsc="C2830435", prefix="J",
                    footprint="Connector_Samtec:Samtec_FMC_ASP-134604-01_4x40_Vertical", provisional=False,
                    cite="docs/research/FMC_FACTS.md sections 1, 2, 6; gen/fmc_pins.py",
                    desc="FMC low-pin-count connector, module side")


# ---- ICs ----
def _level(d):
    if d is None:
        return None
    return Level(frac=d.get("frac"), below=d.get("below"), v=d.get("v"), steps=[(top, _level(x)) for top, x in d["steps"]] if "steps" in d else None)


def footprint_file(fp):
    """The .kicad_mod of a footprint name "Lib:Name": this board's library or KiCad's own."""
    if not fp or ":" not in fp:
        return None
    lib_, name = fp.split(":", 1)
    if lib_ == "CostasLink-FMC":
        return os.path.join(os.path.dirname(HERE), "hardware", "lib", "CostasLink-FMC.pretty", name + ".kicad_mod")
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
    import kienv
    return os.path.join(kienv.share(), "footprints", lib_ + ".pretty", name + ".kicad_mod")


def ep_number(fp, pin_nums):
    """The exposed pad's number in the footprint: the one pad number the data sheet's pin list does not have
    (KiCad numbers it after the last pin; a symbol pin called "EP" would match no pad)."""
    import re
    f = footprint_file(fp)
    if not f or not os.path.exists(f):
        return "EP"
    nums = {n for n in re.findall(r'\(pad "([^"]+)" ', open(f).read())}
    extra = sorted(nums - set(pin_nums))
    if len(extra) != 1:
        raise ValueError("%s: cannot tell its exposed pad (%s)" % (fp, extra))
    return extra[0]


def from_json(path, verified):
    """A PartType from a transcribed definition (gen/parts/SCHEMA.md)."""
    import json
    d = json.load(open(path))
    spec = {}                                   # pin name -> the logic group it is in
    for g in d.get("logic", []):
        for n in g.get("pins", []):
            spec[n] = g
    # the data sheet's light-load output rows, where the transcription has them among its figures
    light = {}
    for name, f in d.get("figures", {}).items():
        if isinstance(f, dict) and isinstance(f.get("value"), (int, float)):
            if name.startswith("VOH min, IOH = -100 uA"):
                light["voh_light"] = Level(below=f["value"])
            elif name.startswith("VOL max, IOL = 100 uA"):
                light["vol_light"] = Level(v=f["value"])
    pins = []
    for p in d["pins"]:
        g, kw = spec.get(p["name"]), {}
        if g and (g.get("voh") is not None or g.get("vol") is not None):
            kw.update(light)
        if g:
            for k in ("vih", "vil", "voh", "vol"):
                if g.get(k) is not None:
                    kw[k] = _level(g[k])
            for k in ("abs_v", "above_rail", "clamp_ma"):
                if g.get(k) is not None:
                    kw[k] = g[k]
            if g.get("abs_v") is not None and g.get("above_rail") is None:
                kw["above_rail"] = 1e9          # the limit is absolute: it does not follow the supply
        num = p["num"]
        if num == "EP":
            num = ep_number(d["package"].get("kicad_footprint"), [str(q["num"]) for q in d["pins"] if q["num"] != "EP"])
        pins.append(Pin(num, p["name"], p["kind"], p.get("domain") or (g or {}).get("domain"), **kw))
    return PartType(d["value"], pins, mpn=d["mpn"], lcsc=d.get("lcsc", ""),
                    footprint=d["package"].get("kicad_footprint") or "",
                    supplies={k: dict(vmin=v["vmin"], vmax=v["vmax"], absmax=v.get("absmax") or 1e9,
                                      cite=v.get("cite"), ref=v.get("relative_to")) for k, v in d["supplies"].items()},
                    current={k: v.get("typ_ma") or 0 for k, v in d.get("current", {}).items()},
                    cite=d["datasheet"].get("text", ""), provisional=not verified, desc=d.get("notes", "")[:80])


def ic(name):
    """The part's definition: gen/parts/<name>.json once both transcriptions agree (then it is no longer
    provisional); else the first transcription, gen/parts/a/<name>.json, still marked provisional; else the
    from-memory type below."""
    key = name.lower()
    for sub, verified in (("", True), ("a", False)):
        path = os.path.join(HERE, "parts", sub, key + ".json")
        if os.path.isfile(path):
            return from_json(path, verified)
    return PROVISIONAL[name]


def variant(pt, value, mpn, lcsc):
    """The same part in another ordering option (a fixed-voltage LDO's other voltage): same pins, same limits."""
    import copy
    v = copy.copy(pt)
    v.value, v.mpn, v.lcsc = value, mpn, lcsc
    return v


# Written from memory to get the model running; each is replaced by its transcription and never ordered from.
PROVISIONAL = {
    "M24C02": PartType("M24C02-W", [
        Pin(1, "E0", IN, "VCC", **CMOS_IN), Pin(2, "E1", IN, "VCC", **CMOS_IN), Pin(3, "E2", IN, "VCC", **CMOS_IN),
        Pin(4, "VSS", GND), Pin(5, "SDA", OD, "VCC"), Pin(6, "SCL", IN, "VCC", **CMOS_IN),
        Pin(7, "WC", IN, "VCC", **CMOS_IN), Pin(8, "VCC", PWR)],
        mpn="M24C02-WMN6TP", lcsc="C7562", footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
        supplies={"VCC": dict(vmin=2.5, vmax=5.5, absmax=6.5, cite="from memory")}, current={"VCC": 1.0},
        desc="2 kbit I2C EEPROM"),
}


# ---- connectors, LEDs, thermistors, and the small parts that have no data-sheet transcription of their own ----
def sma_edge():
    """Rev A's right-angle SMA at the board's edge (its launch was field-solved for rev A, and its footprint is
    rev A's, built and measured): pin 1 the centre, pin 2 the four ground legs."""
    return PartType("SMA edge", [Pin(1, "SIG", ANA), Pin(2, "GND", GND)], mpn="BWSMA-KWE-Z001", lcsc="C496551",
                    footprint="CostasLink-FMC:SMA_BWSMA-KWE-Z001", prefix="J", provisional=False,
                    cite="CostasLink-PYNQ-Z2 gen/parts.py 'SMA' and its footprint", desc="SMA jack, right angle")


def sma_end_launch():
    """An end-launch SMA at the board's edge, for the 5.8 GHz antenna jacks: Amphenol RF 132322 (LCSC C42394535), 50 ohm,
    DC-18 GHz, VSWR 1.3 max, for a 1.57 mm board; its pin lies on a top pad, no hole (the right-angle through-hole
    jack's pin and barrel hang off a top-layer line as a 0.8-1.0 pF stub: S11 -3 to -4 dB at 5.8 GHz,
    sim/launch/antipad_*.log). Pin 1 the centre, pin 2 the four ground pads (two on each face)."""
    return PartType("SMA end launch", [Pin(1, "SIG", ANA), Pin(2, "GND", GND)], mpn="132322", lcsc="C42394535",
                    footprint="CostasLink-FMC:SMA_EndLaunch_Amphenol_132322", prefix="J", provisional=False,
                    cite="datasheets/rf/end_launch/amphenol_132322_C42394535.pdf (Amphenol Connex drawing 132322 rev D)",
                    desc="SMA jack, end launch")


def sma_vertical(slim=False):
    """A vertical through-hole SMA on the top face (BWSMA-KE-Z001), on GPSDO-PYNQ-Z2's footprint (built twice).
    Its legs against the footprint's holes are checked on the 1:1 print (docs/TO_FETCH.md).
    slim: the same holes in 2.2 mm pads, where rev B's copper passes between the legs."""
    return PartType("SMA vertical", [Pin(1, "SIG", ANA), Pin(2, "GND", GND)], mpn="BWSMA-KE-Z001", lcsc="C496549",
                    footprint="CostasLink-FMC:SMA_Vertical_THT_" + ("Slim" if slim else "Universal"), prefix="J", provisional=False,
                    cite="GPSDO-PYNQ-Z2 library SMA_Vertical_THT_Universal; JLCPCB C496549", desc="SMA jack, vertical")


def led(value="yellow-green"):
    """An 0603 LED: pin 1 the cathode, pin 2 the anode (KiCad's LED_0603 footprint). Yellow-green AlGaInP, 2.0 V
    (rev A's REVB row 7: its red ones read as 'error', and an InGaN green's 2.6-3.6 V leaves 3.3 V through 1 k
    with little or no current at the top of its range)."""
    return two_pin("LED", value, "LED_SMD:LED_0603_1608Metric", prefix="D")


def ntc(value="10k NTC"):
    return two_pin("TH", value, "0402", lcsc="C77131")


def bav99():
    """Two diodes in series in SOT-23: pin 1 the anode of the lower, pin 2 the cathode of the upper, pin 3 their
    junction (KiCad's Diode:BAV99 is the witness)."""
    return PartType("BAV99", [Pin(1, "A", ANA), Pin(2, "K", ANA), Pin(3, "K/A", ANA)], mpn="BAV99,215", lcsc="C2500",
                    footprint="Package_TO_SOT_SMD:SOT-23", prefix="D", provisional=False,
                    cite="KiCad Diode:BAV99; JLCPCB C2500", desc="clamp diodes to both rails")


def nmos():
    """The inputs' termination and link switches (D+2): AO3400A, an N-channel MOSFET in SOT-23 (JLCPCB C20917, Basic):
    pin 1 the gate, 2 the source, 3 the drain (KiCad's Transistor_FET:AO3400A, Q_NMOS_GSD, is the witness). 30 V,
    5.7 A; VGS(th) 0.65 to 1.45 V at 250 uA; under 48 mohm at VGS = 2.5 V; gate +-12 V (datasheets/txt/ao3400a.txt
    L73, L80, L37)."""
    return PartType("AO3400A", [Pin(1, "G", ANA), Pin(2, "S", ANA), Pin(3, "D", ANA)], mpn="AO3400A", lcsc="C20917",
                    footprint="Package_TO_SOT_SMD:SOT-23", prefix="Q", provisional=False,
                    cite="datasheets/aos/ao3400a.pdf; KiCad Transistor_FET:AO3400A; JLCPCB C20917",
                    desc="N-channel MOSFET, a termination switch")


def balun():
    """Rev A's 1:1 balun at the demodulator's input (TDK HHM1907B1, 4.9 to 5.95 GHz): 1 unbalanced, 2 and 3
    balanced, 4 ground. Its balanced pins have a DC path to ground, so each takes a block (rev A, Prompt 31)."""
    return PartType("HHM1907B1", [Pin(1, "UNBAL", ANA), Pin(2, "BAL1", ANA), Pin(3, "BAL2", ANA), Pin(4, "GND", GND)],
                    mpn="HHM1907B1", lcsc="C531388", footprint="CostasLink-FMC:Balun_TDK_HHM1907B1", prefix="T",
                    provisional=False, cite="CostasLink-PYNQ-Z2 gen/parts.py 'BALUN', gen/symbols.py balun_hhm1907",
                    desc="1:1 balun, 4.9-5.95 GHz")


def osc80():
    """The fast ADC's own clock: an 80 MHz 1.8 V CMOS oscillator in 3.2 x 2.5 mm (TXC 7X80000600, JLCPCB C5203597).
    TXC's 7X series sheet (datasheets/rf/osc80/txc_7x_series_cmos_xo_revA_2023-11-27_C5203597.pdf, the file LCSC and
    JLCPCB serve for C5203597): pad 1 enable (high or open: running; low: stopped, high impedance), 2 GND, 3 OUT, 4 VDD,
    counter-clockwise from bottom-left seen from the top (p.3); VIH 70 % and VIL 30 % of VDD; VOH >= VDD - 0.4 V and
    VOL <= 0.4 V at 1.8 V; 25 mA max; 1.8 V +-10 % (p.1). The sheet has no ordering table: 1.8 V, +-50 ppm and
    -40 to 105 C are the distributors' listing for this code, within what the sheet allows. KiCad's Abracon ASE pads sit
    on the package's pad centres (+-1.05, +-0.825 mm); TXC's suggested land (1.40 x 1.20 at +-1.10, +-0.85) is a
    little larger."""
    return PartType("80 MHz 1.8 V", [Pin(1, "OE", IN, "VDD", vih=Level(frac=0.7), vil=Level(frac=0.3)),
                                     Pin(2, "GND", GND), Pin(3, "OUT", OUT, "VDD", voh=Level(below=0.4),
                                                                 vol=Level(v=0.4)), Pin(4, "VDD", PWR)],
                    mpn="7X80000600", lcsc="C5203597", footprint="Oscillator:Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm",
                    supplies={"VDD": dict(vmin=1.62, vmax=1.98, absmax=4.0,
                                          cite="TXC 7X sheet p.1: 1.8 V +-10 %; the absolute maximum is not given, 4.0 V kept")},
                    current={"VDD": 25.0}, prefix="Y", provisional=False, desc="80 MHz 1.8 V CMOS oscillator")
