#!/usr/bin/env python3
"""Generate the standalone power-audit fragment from the curated, datasheet-checked pin matrix."""
import collections
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
inv = json.loads((HERE / "inventory.json").read_text())["records"]
states = json.loads((HERE / "states.json").read_text())
state_names = list(states["states"])
codes = {name: f"S{i+1}" for i, name in enumerate(state_names)}
groups = collections.OrderedDict()
for rec in inv:
    groups.setdefault(rec["key"], []).append(rec)

STATE_TEXT = {
    "S1": "ZCU102, VADJ 1.8 V",
    "S2": "ZC706/ZedBoard, VADJ 2.5 V",
    "S3": "blank EEPROM, VADJ off",
    "S4": "3.3 V auxiliary alone",
    "S5": "jack only, no carrier",
    "S6": "ZCU102 plus jack",
    "S7": "20 V laptop supply in jack",
    "S8": "power-up, modeled 5 V rails rising",
}

# Direct maker-PDF citations. Page numbers are PDF/printed page numbers unless a section is named.
C = {
"m24c02": "ST M24C02 PDF p.2 Table 1; p.17 Table 4; p.18 Table 5 (W); p.34 ordering",
"tps259470": "TI SLVSFC9C PDF pp.5–6 pin functions; p.7 §6.1; p.8 §6.3",
"tps62933f": "TI SLUSEA4D PDF pp.3–4 pin functions; p.5 §§8.1, 8.3",
"tps7a47": "TI TPS7A47 PDF p.3 pin functions; p.4 §5.1; p.5 §5.3; p.6 Table 5.5",
"tps7a94": "TI SBVS336C PDF p.3 Table 4-1; p.4 §6.1; p.5 §6.3",
"tps7a20": "TI SBVS338H PDF p.4 pin functions; p.5 §§5.1, 5.3",
"lm27761": "TI LM27761 PDF p.3 pin functions; p.4 §§5.1, 5.3; p.5 Table 5.5",
"sn74axc8t245": "TI SN74AXC8T245 PDF pp.2–3 pin functions; p.4 §5.1; p.5 §5.3",
"sn74lvc1g06": "TI SCES295AB PDF p.3 pin functions; p.4 §5.1; p.5 §5.3",
"sn74lvc138a": "TI SN74LVC138A PDF p.4 pin functions; p.5 §5.1; p.6 §5.3",
"sn74lvc2g04": "TI SN74LVC2G04 PDF p.3 pin functions; p.4 §§5.1, 5.3",
"sn74axc1t45": "TI SN74AXC1T45 PDF p.3 pin functions; p.4 §5.1; p.5 §5.3",
"max2871": "ADI MAX2871 Rev.4 PDF p.2 Absolute Maximum/DC Electrical; pp.11–12 pin descriptions",
"tcxo25": "TXC TC32H4 PDF p.1 PRODUCT SPECIFICATIONS",
"vcxo25": "SCTF SX3V PDF p.3 item 3; p.4 pad functions",
"tlv3801": "TI TLV3801 PDF p.3 pin functions; p.5 §§6.1, 6.4",
"opa2388": "TI OPA2388 PDF p.5 pin functions; p.6 §§6.1, 6.3",
"sn65lvdt2": "TI SN65LVDS1/2/LVDT2 PDF p.4 Table 5-2; p.4 §§6.1, 6.3",
"sn74lvc1g3157": "TI SN74LVC1G3157 PDF p.3 pin functions; p.5 §5.1; p.6 §5.4",
"sn74lvc1g17": "TI SN74LVC1G17-Q1 PDF p.3 pin functions; p.4 §5.1; p.5 §5.3",
"cdclvd1204": "TI SCAS898C PDF p.3 pin functions; p.4 §§5.1, 5.3",
"dac8551": "TI DAC8551 PDF p.3 pin functions; p.4 §§6.1, 6.3",
"ts5a3159": "TI SCDS200F PDF p.3 pin functions; p.4 §§6.1, 6.3",
"Y690": "TXC 7X Rev.A PDF p.1 Table 1; p.3 PAD FUNCTION",
"adl5375": "ADI ADL5375 Rev.D PDF p.6 Table 1; p.7 Table 2; p.8 Table 3",
"pe43711": "pSemi PE43711 PDF p.2 Table 1; p.3 Table 2; p.24 pinout",
"pma3_83ln": "Mini-Circuits PMA3-83LN+ PDF p.2 Electrical Specifications/Absolute Maximum; p.3 pad description",
"pma3_83mp": "Mini-Circuits PMA3-83MP+ PDF p.2 Electrical Specifications/Absolute Maximum; p.3 pad description",
"sky13370": "Skyworks SKY13370-374LF PDF p.2 Tables 1–2; p.3 Table 3; p.5 Table 4",
"ad8317": "ADI AD8317 Rev.D PDF p.4 Table 1; p.5 Table 2; p.6 Table 3",
"adl5380": "ADI ADL5380 Rev.C PDF p.3 Table 1; p.5 Table 2; p.6 Table 3",
"ths4541": "TI SLOS375B PDF p.3 pin functions; p.4 §§6.1, 6.3",
"ad9251": "ADI AD9251 Rev.C PDF p.4 Table 1; p.10 Table 6; pp.11–12 Table 8",
"dac60508": "TI SLASEL1D PDF pp.5–6 pin functions; p.6 §§7.1, 7.3",
"lmg1025": "TI SNOSD74C PDF p.3 pin functions; p.4 §§5.1, 5.3; p.5 Table 5.5",
"tca4307": "TI TCA4307 PDF p.3 pin functions; p.4 §§5.1, 5.3",
"tca6408a": "TI SCPS192E PDF p.4 pin functions; p.5 §§6.1, 6.3; p.31 §10.1",
"tca9555": "TI TCA9555 PDF p.4 pin functions; p.5 §§7.1, 7.3",
"ads7953": "TI SLAS605C PDF pp.7–9 pin functions; p.10 §§7.1, 7.3; p.13 external reference",
}

# Per-supply overrides where a voltage is relative, an output, or not a continuous guaranteed range.
R = {
("opa2388", "V+"): "(V+)−(V−): 2.5–5.5 V single, ±1.25–±2.75 V dual; abs 6 V (±3 V)",
("opa2388", "V-"): "negative terminal of the same VS specification; abs ±3 V dual",
("ths4541", "Vs+"): "(Vs+)−(Vs−): 2.7–5.4 V; abs 5.5 V",
("ths4541", "Vs-"): "negative terminal of the same total-supply specification; abs total 5.5 V",
("tlv3801", "VCC"): "VCC−VEE 2.7–5.25 V; split VCC−GND 2.4–5.25 V; abs both 5.5 V",
("tlv3801", "VEE"): "VEE≤GND; same pair specifications; abs pair voltages 5.5 V",
("tps7a20", "OUT"): "family 0.8–5.5 V; fixed 3.3 V or 1.8 V; abs min(6.5 V,VIN+0.3 V)",
("tps7a94", "OUT"): "0.4 V to VIN−VDO (0–5.5 V electrical); abs VIN+0.3 V",
("tps7a47", "OUT"): "1.4–20.5 V programmable; abs 36 V",
("tps259470", "OUT"): "≤min(23 V,VIN+20 V); abs −0.3 V to min(28 V,VIN+21 V)",
("lm27761", "VOUT"): "regulated −5 to −1.5 V; abs \\|GND−VOUT\\| 5.8 V; 250 mA recommended",
("pma3_83ln", "RF-OUT & DC-IN"): "+5 V and +6 V operating points (not a guaranteed continuous range); abs +7 V",
("tcxo25", "VCC"): "3.3 V nominal option; no tolerance or absolute maximum stated",
("vcxo25", "VDD"): "3.3 V ±10%; no absolute maximum stated",
("ads7953", "+VBD"): "1.7 V to +VA (the analog supply must always be ≥ digital); abs max 7 V",
}

V = {
("pma3_83ln", "RF-OUT & DC-IN"): "CONDITIONAL (P4): safe below abs max; intermediate-voltage performance not guaranteed",
("tcxo25", "VCC"): "NOMINAL PASS ONLY (P7): tolerance/abs max unavailable",
("Y690", "VDD"): "PASS operating; ABS MAX UNKNOWN (P5)",
("cdclvd1204", "VCC"): "PASS rail; OFF-STATE INPUT FAILURE (P2)",
("lmg1025", "VDD"): "PASS rail; IN− SEQUENCING FAILURE (P1)",
}

# Extra reference/bias/internal regulator/switch pins: names, requirement, abs limit, citation, connection/verdict.
X = {
"tps62933f": [
 (["SW"], "switch output to 4.7 µH; DC −0.1…30 V, transient −3…32 V", "abs DC −0.3…32 V; <10 ns −3…33 V", "TI SLUSEA4D p.3 pin functions; p.5 §§8.1, 8.3", None, "PASS; FCCM 2.1 MHz"),
 (["BST"], "bootstrap from 100 nF to SW; BST−SW ≤5.5 V", "abs BST−SW 6 V", "TI SLUSEA4D pp.3,5", None, "PASS"),
],
"tps7a47": [
 (["NR"], "internal reference/noise-reduction pin; 1 µF fitted", "VNR follows the internal reference; no separate abs row", "TI TPS7A47 p.3 pin functions; p.6 Table 5.5", "PA_NR: local 1 µF to GND", "PASS"),
 (["SENSE"], "output sense, tied to OUT", "same 8 V output", "TI TPS7A47 p.3 pin functions", "8V0_PA", "PASS"),
],
"tps7a94": [
 (["NR/SS"], "4.7 µF plus RNR/SS; sets output and soft start", "no separate rail; abs table governs pin", "TI SBVS336C p.3 Table 4-1; p.5 §6.3; p.6 Table 6.5", None, "PASS"),
 (["SNS"], "sense input tied to OUT", "same output voltage", "TI SBVS336C p.3 Table 4-1", None, "PASS"),
],
"lm27761": [
 (["CPOUT"], "unregulated inverted pump output; 4.7 µF to GND", "continuous output current abs 300 mA", "TI LM27761 pp.3–5", "CP_NEG: about −VIN less pump loss; local 4.7 µF", "PASS at 84 mA"),
 (["C1+"], "flying-capacitor terminal; 1 µF to C1−", "switching node, not a DC rail", "TI LM27761 p.3 pin functions; p.1 typical application", "CP_C1P: 1 µF to CP_C1N", "PASS"),
 (["C1-"], "flying-capacitor terminal; 1 µF to C1+", "switching node, not a DC rail", "TI LM27761 p.3 pin functions; p.1 typical application", "CP_C1N: 1 µF to CP_C1P", "PASS"),
],
"max2871": [
 (["NOISE_FILT"], "VCO noise decoupling, 1 µF required", "all other pins: −0.3 V to VCC+0.3 V", "ADI MAX2871 p.2 Absolute Maximum; p.12 pin description", None, "PASS; local 1 µF"),
 (["BIAS_FILT"], "VCO bias decoupling, 1 µF required", "all other pins: −0.3 V to VCC+0.3 V", "ADI MAX2871 pp.2,12", None, "PASS; local 1 µF"),
 (["REG"], "reference-voltage compensation/internal bias node, 1 µF required; no output range or downstream pin published", "all other pins: −0.3 V to VCC+0.3 V", "ADI MAX2871 pp.2,12", None, "PASS; local 1 µF; not model-checked"),
 (["RSET"], "external resistor sets charge-pump current; 5.1 kΩ fitted", "all other pins: −0.3 V to VCC+0.3 V", "ADI MAX2871 pp.2,12 pin description", None, "PASS; R503/R523 to GND"),
],
"cdclvd1204": [
 (["VAC_REF"], "internal bias output 1.10–1.35 V at 100 µA; 0.1 µF recommended", "output abs −0.2 V to VCC+0.2 V", "TI SCAS898C p.3 pin functions; p.4 §5.1; p.6 Table 5.5", "VAC_REF: feeds INN0/INN1, C642 and two 68.1 Ω terminations", "PASS when powered; P2 when off"),
],
"dac8551": [
 (["VREF"], "external reference 0…VDD", "input abs −0.3…6 V", "TI DAC8551 pp.3–4 §§6.1, 6.3", "VREF_VC: 100 Ω to 3V3_A and 1 µF to GND", "PASS"),
],
"pma3_83mp": [
 (["Iadj"], "characterized at 1.7 V; 115 µA typical", "abs 2.0 V", "Mini-Circuits PMA3-83MP+ p.2 Electrical Specifications/Absolute Maximum", "PA_IADJ: 3.48 kΩ to 8V0_PA, 1 kΩ to GND; ≈1.656–1.732 V loaded", "PASS"),
],
"adl5380": [
 (["ADJ"], "open selects default bias/common mode; optional resistor to VS or GND", "no separate ADJ abs entry", "ADI ADL5380 p.6 Table 3; p.21 Table 4", "open (unconnected U850 pin 19)", "PASS: documented open condition"),
],
"ad8317": [
 (["TADJ"], "ground-referenced resistor; 500 Ω recommended at 5.8 GHz", "disable threshold is VPOS−0.4 V when open; no separate abs row", "ADI AD8317 p.4 Table 1; p.6 Table 3; p.12 Table 4", None, "PASS: 499 Ω to GND"),
],
"ths4541": [
 (["Vocm"], "Vocm from Vs−+0.91 V to Vs+−1.1 V; 0.1 µF decoupling", "pin abs Vs−−0.5 V to Vs++0.5 V", "TI SLOS375B p.4 §6.1; p.33 §8.1; p.37 §8.4.1.1", None, "PASS: VMID ≈2.4 V through 1 kΩ"),
],
"ad9251": [
 (["VREF"], "internal reference output 0.981–1.005 V in 1 V mode", "abs −0.3 V to AVDD+0.2 V", "ADI AD9251 p.4 Table 1; p.10 Table 6; p.23 §Voltage Reference", "ADC_VREF: 1 µF + 100 nF to GND", "PASS"),
 (["SENSE"], "GND selects fixed internal 1.0 V reference", "abs −0.3 V to AVDD+0.2 V", "ADI AD9251 p.10 Table 6; p.23 Table 10", "GND", "PASS"),
 (["VCM"], "internal common-mode output, nominal 0.9 V; 0.1 µF decoupling", "abs −0.3 V to AVDD+0.2 V", "ADI AD9251 p.4 Table 1; p.10 Table 6; p.12 Table 8; p.35 layout", "ADC_VCM: 100 nF to GND", "PASS"),
 (["RBIAS"], "10 kΩ 1% to GND sets master bias current", "abs −0.3 V to AVDD+0.2 V", "ADI AD9251 p.10 Table 6; p.12 Table 8; p.35 RBIAS guidance", "ADC_RBIAS: R950 10 kΩ to GND", "PASS"),
],
"dac60508": [
 (["REF"], "internal 2.5 V reference output; ≥150 nF; gain=2 requires VDD≥5.0 V", "abs −0.3 V to VDD+0.3 V", "TI SLASEL1D p.6 §§7.1, 7.3; p.23 §8.3.2", None, "PASS: local 1 µF; VDD≥5.023 V before small copper drop"),
],
"ads7953": [
 (["REFP"], "external reference 2.0–3.0 V", "supply/reference circuitry abs limits in §7.1; input current ±10 mA", "TI SLAS605C p.10 §§7.1, 7.3; p.13 external reference", "TEL_REF: 10 Ω to 2V5 and 10 µF to GND", "PASS when 2V5 on; conversion invalid with reference off"),
 (["REFM"], "reference ground input", "GND potential", "TI SLAS605C pp.7–9 pin functions", "GND", "PASS"),
],
"sky13370": [
 (["V1", "V2"], "control-only GaAs switch: high 1.8–5.0 V, low 0–0.2 V; no VDD pin", "control abs 6 V", "Skyworks SKY13370-374LF p.2 Tables 1–2; p.3 Table 3; p.5 Table 4", None, "PASS: 3V3_D controls; no supply pin omitted"),
],
}


def fmt_range(net):
    if net is None or str(net).startswith("unconnected-"):
        return "open"
    if net == "GND":
        return "0 V [S1–S8]"
    by_range = collections.OrderedDict()
    for s in state_names:
        rr = states["states"][s].get(net)
        if rr is None:
            return f"{net}: local signal/bias net (not a power rail)"
        key = "off" if rr == [0.0, 0.0] or rr == (0.0, 0.0) else f"{rr[0]:.3f}…{rr[1]:.3f} V"
        by_range.setdefault(key, []).append(codes[s])
    return "; ".join(f"{k} [{','.join(v)}]" for k, v in by_range.items())


def join_ranges(parts):
    # Collapse adjacent S indices for readability, retaining every state explicitly by groups.
    nums = sorted(int(s[1:]) for s in parts)
    runs = []
    for n in nums:
        if runs and n == runs[-1][1] + 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return ",".join(f"S{a}" if a == b else f"S{a}–S{b}" for a, b in runs)


def state_range(net):
    if net is None or str(net).startswith("unconnected-"):
        return "open"
    if net == "GND":
        return "0 V [S1–S8]"
    by_range = collections.OrderedDict()
    for s in state_names:
        rr = states["states"][s].get(net)
        if rr is None:
            return f"{net}: local signal/bias net"
        key = "off" if list(rr) == [0.0, 0.0] else f"{rr[0]:.3f}…{rr[1]:.3f} V"
        by_range.setdefault(key, []).append(codes[s])
    return "; ".join(f"{k} [{join_ranges(v)}]" for k, v in by_range.items())


def pin_map(recs, name):
    out = []
    for r in recs:
        nums = [str(p["num"]) for p in (r["declared"] or []) if p["name"] == name]
        if r["key"] == "Y690" and name == "VDD":
            nums = ["4"]
        for num in nums:
            out.append((r["ref"], num, r["connections"].get(num)))
    return out


def req_abs(key, name, spec):
    if (key, name) in R:
        return R[(key, name)]
    if not spec:
        return "not stated; no supply entry"
    vmin, vmax = spec.get("vmin"), spec.get("vmax")
    nom = spec.get("nom")
    if vmin is None and vmax is None:
        op = "not stated"
    elif vmin == vmax and vmin is not None:
        op = f"{vmin:g} V"
    else:
        op = f"{vmin if vmin is not None else '—'}…{vmax if vmax is not None else '—'} V"
    if nom is not None and vmin is not None and vmax is not None and vmin != vmax:
        op += f" (nom {nom:g} V)"
    amin, amax = spec.get("absmin"), spec.get("absmax")
    if amax is None:
        ab = "abs not stated"
    elif amin is None:
        ab = f"abs max {amax:g} V"
    else:
        ab = f"abs {amin:g}…{amax:g} V"
    return op + "; " + ab


def verdict(key, name, recs):
    if (key, name) in V:
        return V[(key, name)]
    if key == "tps259470" and name == "IN":
        return "U350 UVLO FAIL AT DECLARED 10 V MINIMUM (P9); other inputs PASS"
    if key == "tps259470" and name == "OUT" and any(r["ref"] in ("U1301", "U1351") for r in recs):
        return "U1400/U200/U350 PASS; U1301/U1351 FAIL IF ENABLED IN S7 (P3)"
    if key == "ads7953" and name == "+VBD":
        return "FAIL (P10): independent rails allow +VBD 3.366 V > +VA 3.234 V"
    return "PASS (all powered states; off-state interfaces reviewed)"


def connection_cell(recs, name):
    rows = pin_map(recs, name)
    chunks = []
    for ref, num, net in rows:
        if key_global == "tps259470" and name == "OUT" and ref in ("U1301", "U1351"):
            chunks.append(f"{ref}.{num} {net}: reset-off; enabled S5–S6 9.35…15 V, S7≈JACK_IN 19.45…20 V (P3; model's 15 V cap is wrong)")
        else:
            chunks.append(f"{ref}.{num} {net}: {state_range(net)}")
    return "<br>".join(chunks)


lines = []
a = lines.append
a("# CostasLink-FMC rev B — independent power and interface audit fragment")
a("")
a("**Reviewed commit:** `f66d640b4baf992861307cdad44cf1e63ec03880` (`f66d640`).  ")
a("**Scope:** mandatory audit 1, plus C4 and the power/interface portions of C5.  ")
a("**Primary connectivity:** the parent-generated `project/hardware/checks/netlist.net`, checked against `project/build/model.json`; maker PDFs and their direct `pdftotext` extractions under `project/datasheets/` were the authority, not either part-file transcription.")
a("")
a("## 1. Verdict and findings")
a("")
a("**Do not order unchanged.** Two independent off-state/sequencing paths can violate device pin ratings (P1, P2). Once those are isolated and the mast-feed OVLO bypass (P3), jack UVLO setting (P9), and ADS7953 relative-supply connection (P10) are fixed, every steady-state supply voltage in the generated netlist is within its documented operating range, subject to the explicitly conditional PMA3 and oscillator documentation items below. No other missing IC power pin was found in the 99 JSON-backed devices.")
a("")
a("| id | severity | confidence | place | finding | smallest fix |")
a("|---|---|---|---|---|---|")
a("| P1 | blocker | verified circuit/rating; timing dependent | `gen/blocks2.py:252,584`, `TX_INH`, R795, U1101/U1111/U1121/U1131/U1141/U1151 pin 6, U740 pin 1 | Shared inhibit links independently ramped `5V0_TX` and `5V0_OUT`; can exceed LMG1025 IN− absolute maximum and back-drive the modulator domain | Split `TX_INH` into two open-drain outputs with separate pull-ups: `5V0_TX` for U740, `5V0_OUT` for the six LMG1025s |")
a("| P2 | blocker | verified | `gen/blocks2.py:135-145`, U640 pins 2,3,4,6,7,8; U615/U665; R668/R669; R6400/R6402/R6410/R6412 | With `2V5` off, live 3.3 V 25 MHz sources and a configured-high `CLK_SEL` still drive CDCLVD1204 inputs limited to VCC+0.2 V | Power U615/U665 from `2V5` (their inputs are 5.5 V tolerant) and make `IN_SEL` open-drain with a `2V5` pull-up; recheck clock swing |")
a("| P10 | major | verified | `gen/blocks2.py:668`, U1220 pins 21,28,32; `3V3_A`, `3V3_D` | ADS7953 requires +VBD≤+VA, but independent rails allow 3.366 V digital > 3.234 V analog | Power +VBD pin 28 from `3V3_A` and move its local bypass accordingly |")
a("| P9 | major | verified | `gen/blocks.py:82,86-87`, U350 pin 1, R350/R351, 10 V jack state | At the declared 10 V jack minimum, UV_35≈1.136 V is below the 1.183 V minimum rising threshold; U350 can stay off | Change R350 from 402 kΩ to 360 kΩ (still above the 350 kΩ recommendation), or declare a ≥10.8 V input minimum and fix the model |")
a("| P3 | major | verified | `gen/blocks2.py:738`, U1301/U1351 pins 2,5,6; `JACK_IN`, `MTX_FEED`, `MRX_FEED` | Mast feeds bypass the main OVLO and can apply a 20 V laptop supply to external mastheads when enabled | Connect both mast-feed OVLO pins to the existing `OV_JACK` divider instead of GND |")
a("| P4 | minor | verified | `gen/blocks2.py:215,296,303`, U760/U810/U830 pin 8, `5V5_GB_TX/RX` | PMA3-83LN+ has 5 V and 6 V characterization points, not a guaranteed continuous 5–6 V range; rail is 5.292–5.658 V | Obtain maker confirmation over the rail range or characterize/guarantee gain at min/max rail; no immediate overvoltage fix needed |")
a("| P5 | minor | verified | `gen/lib.py:296,309`, Y690 pin 4 | Y690 is the only IC/oscillator with no `gen/parts/*.json`; the inline model uses an unsupported 4.0 V abs-max placeholder absent from the maker sheet | Add a root JSON definition; use 1.62–1.98 V operating and `absmax: null` unless maker data arrive |")
a("| P6 | minor | verified | `gen/build_model.py:35-36`, `gen/blocks.py:145-174`, five TPS7A94 PG dividers, `RAILS_PG` | PG can assert at 90.0–99.5% of nominal, below some load minima; startup state also forgets to turn `5V0_OUT` off | Document PG as indicative only, or raise thresholds; add `5V0_OUT` to the startup-off set and add independent-ramp tests |")
a("| P11 | note | verified | `sim/supply_spurs.py:94`, ADC/RF clocks | Spur model stops at ten harmonics, missing 79.8 MHz near the 80 MS/s clock and all GHz RF harmonics; 2.1 MHz also has exact 5.0001/5.8002/5.9997 GHz harmonics | Extend harmonic/edge-ring analysis through at least 80 MHz and assess RF-band energy; measure at bring-up |")
a("| P12 | minor | verified | `gen/build_model.py:44-50`, `gen/blocks2.py:550-590`, U1160 and six LMG1025s | Model puts four drivers on `5V0_A`; netlist has six on `5V0_OUT`, whose typical modeled load is zero | Move the load to the real rail and add repetition/duty/cable waveform before a maximum-power claim |")
a("| P7 | note | verified | `gen/parts/tcxo25.json:65-68`, Y600 pin 4 | Maker sheet gives a 3.3 V nominal option but no tolerance or absolute maximum, so a full range verdict is impossible | Obtain the manufacturer's complete specification or use a fully specified oscillator |")
a("| P8 | note | verified | `gen/model.py:323,495-552`, model coverage, several analog pins | REG/reference/bias pins are present in JSON but classed `ana`, hence excluded from automatic supply checks; model also omits capacitor-coupled back-power paths | Add explicit audit rules for internal reference/bias nodes and first-edge AC-coupled source paths |")
a("")
a("### P1 — shared inhibit crosses independently timed 5 V domains")
a("")
a("R795 pulls `TX_INH` up to `5V0_TX`; the net drives U740 DSOP and all six LMG1025 IN− pins on `5V0_OUT`. LMG1025 datasheet PDF p.4 §5.1 limits IN− to VDD+0.3 V, and p.5 Table 5.5 gives an internal 100–250 kΩ pull-up from IN− to its own VDD. Thus:")
a("")
a("- `5V0_TX=5.055 V`, `5V0_OUT=0`: including all six internal pull-ups together, the pre-clamp Thevenin drive on `TX_INH` is **3.159–4.076 V**, not ≤0.3 V. R795 can source 0.476 mA into a 0.3 V clamp; no LMG1025 clamp-current exemption is specified.")
a("- `5V0_OUT=5.055 V`, `5V0_TX=0`: the six internal pull-ups raise `TX_INH`; with R795 to the off TX rail, the pre-clamp Thevenin range is **0.978–1.896 V**, back-driving U740 DSOP while its supply is off. The ADL5375 sheet does not provide a power-off DSOP tolerance.")
a("- The five TPS7A94s have independent soft starts/loads; matching regulator types do not guarantee tracking. Existing S8 turns off `5V0_TX`, RX and A but leaves `5V0_OUT` on, while the model does not represent IN−'s internal pull-up. Normal FPGA configuration delay does not remove the analog path.")
a("")
a("**Smallest robust fix:** a second SN74LVC1G06 (or dual open-drain device) driven by `TX_EN`; keep U740's inhibit/pull-up on `5V0_TX`, and put the LMG inhibit/pull-up on `5V0_OUT`. Do not merely move the shared pull-up to the other rail.")
a("")
a("### P2 — CDCLVD1204 is off while clock and select sources stay live")
a("")
a("In S3/S5 (`VADJ` off), U250 and therefore U640/`2V5` are off, but U260/U270, Y600/Y610 and U615/U665 remain on. CDCLVD1204 PDF p.4 §5.1 limits inputs to −0.2…VCC+0.2 V and provides no Ioff or clamp-current rating. Each clock crosses a series capacitor, so the resistor-walking model sees no source; at 25 MHz the 124+68.1 Ω and 10 nF path has τ≈1.92 µs versus a 20 ns half-period, hence essentially the whole edge reaches the pin. The ideal-source upper-bound clamp-current estimate is **15.8–16.5 mA per edge** at 3.234–3.366 V; driver resistance reduces but does not eliminate it. `IN_SEL` can independently be held high by U1200/`3V3_D`; its divider gives ≈2.29 V open circuit and ≈0.674 mA into a 0.2 V clamp through 4.7 kΩ.")
a("")
a("**Smallest robust fix:** move U615/U665 VCC and their bypass capacitors to `2V5`; SN74LVC1G17-Q1 accepts 5.5 V inputs and has Ioff, so they isolate when `2V5` is absent. Recheck amplitude/edge rate at 2.5 V (the existing 0.3–1.6 Vpp differential input allowance provides room). Replace the push-pull `IN_SEL` divider with an open-drain, `2V5`-referenced driver and pull-up. Treating only the clocks leaves pin 2 exposed.")
a("")
a("### P3 — mast feeds bypass the 15 V lockout")
a("")
a("U350 has R356/R357 for a nominal 15.1 V lockout, but U1301/U1351 take `JACK_IN` directly and ground OVLO. Their enables rest low, but once firmware enables either feed, S7 applies `JACK_IN≈19.45–20 V` to the enabled output. The model incorrectly reports MTX/MRX_FEED≤15 V because `Circuit.rail_range()` does not propagate the state's parent-rail override through these switch rails. TPS25947 PDF p.8 §6.3 permits the IC itself to 23 V, so this is an external-equipment overvoltage, not an eFuse overvoltage. Tie U1301/U1351 pin 2 to `OV_JACK` to share the existing threshold.")
a("")
a("### P9 — the declared 10 V jack minimum does not guarantee turn-on")
a("")
a("At 10 V input, the modeled SS34 drop leaves `JACK_IN=9.45 V`. R350/R351 produce `UV_35=1.1355 V`, below TPS25947 PDF p.9 Table 6.5's 1.183 V minimum rising threshold (1.223 V maximum). The threshold corresponds to `JACK_IN=9.845–10.178 V`, or approximately **10.40–10.73 V at the jack before diode variation**. The state instead forces `12V_BUS` on at 9.4 V, hiding the failure. R350=360 kΩ gives `UV_35=1.250 V` at 9.45 V and a nominal source start window of 9.49–9.79 V, guaranteeing the declared 10 V minimum while retaining the required ≥350 kΩ pull-up. Alternatively raise the documented minimum to at least 10.8 V and correct the state.")
a("")
a("### P10 — ADS7953 digital supply can exceed its analog supply")
a("")
a("ADS7953 PDF p.10 §7.3 limits +VBD to +VA, and its supply guidance requires analog ≥ digital at all times. U1220 uses independent TPS7A20s: `3V3_A=3.234…3.366 V`, `3V3_D=3.234…3.366 V`. Thus +VBD can be **132 mV above +VA** in steady state, and either regulator can lead during startup. Absolute maximum is not exceeded, but recommended operation is. Tie +VBD pin 28 to `3V3_A`; the existing 3.3 V logic thresholds remain compatible and both pins then ramp together.")
a("")
a("### Other findings and coverage qualifications")
a("")
a("P4 is a performance-guarantee gap, not an absolute-maximum violation (7 V abs). P5's actual TXC 7X PDF p.1 Table 1 gives 1.8/2.5/3.3 V ±10%, so Y690's 1.764–1.836 V rail is valid; it supplies no absolute maximum. P6 uses TPS7A94 PDF p.7 Table 6.5: FB_PG=0.19–0.21 V. The 280/287/133 kΩ upper and 12.4 kΩ lower resistors produce trips at 90.0–99.5% of nominal; typical is about 94.8%, not a guaranteed 95%. P7 is confined to missing vendor data. P8 records why this audit went beyond the model's `kind:pwr` set; all extra pins are tabulated below. P11 is a verification gap, not a claim of measured RF interference.")
a("")
a("## 2. State definitions and rail-range convention")
a("")
a("The brief says seven states, but this commit's `gen/build_model.py::STATES` contains **eight**. All eight were evaluated. A range before brackets is the generated model's rail envelope; brackets list every state having that range. `off` means 0/0 V in the model, not a measured discharge waveform. Datasheet operating limits apply when on. For U310, the table uses the model's 1.764–1.836 V envelope; the actual fixed-1.8 V DBV tolerance is ±40 mV (1.760–1.840 V), which changes no verdict. Regulator dropouts are assessed separately in C4.")
a("")
a("| code | state | code | state |")
a("|---|---|---|---|")
for x in ("S1","S2","S3","S4"):
    y = f"S{int(x[1:])+4}"
    a(f"| {x} | {STATE_TEXT[x]} | {y} | {STATE_TEXT[y]} |")
a("")
a("The netlist/model comparison found 93 differences, all KiCad-generated names for intentionally unconnected pins; there were **zero connected-node disagreements**. The 20 V mast-feed model error is separately identified in P3 rather than hidden by that comparison.")
a("")
a("## 3. Complete per-IC power-pin tables")
a("")
a("**Coverage:** 100/100 active devices (97 U-reference ICs + 3 oscillators), 40 distinct values/variants, 39 circuit definitions (38 root JSON definitions + inline Y690), and **212/212 supply-pin instances**. Tables are grouped by part definition but every instance and its actual pin/net is listed. Additional reference/bias/internal-regulator/switch pins follow the supply rows in the relevant tables. Ground and thermal pads are not counted as supply pins; SKY13370 has no VDD, so its two control pins prove that no supply was omitted. Passive transistors, diodes, connectors and the balun are not ICs.")
a("")
a("Citation abbreviations are expanded in each row; no maker text or images are reproduced. `PASS` covers voltage only unless a finding is named. Off-state interface review includes P1/P2 and the C4/C5 discussion.")
a("")

for key, recs in groups.items():
    title = recs[0]["type"] if key != "tps7a20" else "TPS7A2033 / TPS7A2018"
    refs = ", ".join(r["ref"] for r in recs)
    ds = recs[0]["datasheet"] if recs[0]["datasheet"] else {"file": "datasheets/rf/osc80/txc_7x_series_cmos_xo_revA_2023-11-27_C5203597.pdf"}
    a(f"### {title} — {refs}")
    a("")
    a(f"Maker source: `project/{ds['file']}`; direct citations: {C[key]}.")
    a("")
    a("| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |")
    a("|---|---|---|---|")
    supplies = recs[0]["supplies"] or {}
    if key == "Y690":
        supplies = {"VDD": {"vmin": 1.62, "vmax": 1.98, "absmax": None}}
    if not supplies and key != "sky13370":
        a("| — | no declared supplies | — | **finding: missing part definition** |")
    for name, spec in supplies.items():
        nums = pin_map(recs, name)
        pin_label = ", ".join(sorted({num for ref, num, net in nums}, key=lambda x: (len(x), x))) or "—"
        key_global = key
        conn = connection_cell(recs, name)
        a(f"| {pin_label}: **{name}** | {req_abs(key, name, spec)} | {conn} | {verdict(key, name, recs)} |")
    for names, req, ab, cite, net_override, verd in X.get(key, []):
        for name in names:
            nums = pin_map(recs, name)
            pin_label = ", ".join(sorted({num for ref, num, net in nums}, key=lambda x: (len(x), x))) or "—"
            if net_override is not None:
                if net_override in states["states"][state_names[0]]:
                    conn = "; ".join(f"{ref}.{num} {net}: {state_range(net)}" for ref, num, net in pin_map(recs, name))
                else:
                    conn = net_override
            else:
                conn = "; ".join(f"{ref}.{num} {net}: local bias/reference net" for ref, num, net in pin_map(recs, name))
            a(f"| {pin_label}: **{name}** | {req}; {ab} | {conn}<br>citation: {cite} | {verd} |")
    a("")

# Full narrative is appended by make_narrative.py to keep this generator maintainable.
(HERE / "tables.md").write_text("\n".join(lines) + "\n")
print(f"Wrote tables.md: {len(groups)} device-definition tables, {len(inv)} devices")
