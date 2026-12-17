"""Read order from the FMC table, signals from the pads, balls from carrier data; compare each XDC."""
from collections import Counter
from pathlib import Path
import re
import sys

from nets import pins, parts

sys.path[:0] = ["tools","gen"]
import fmc_carriers as fc
import fmc_pins as fp
import fastpath_timing as ft

def rows(name):
    for ln in Path(f"docs/research/{name}.md").read_text().splitlines():
        if ln.startswith("|"):
            yield [c.strip() for c in ln.split("|")[1:-1]]


j = pins["J101"]
pinmap = {}
for row in rows("FMC_FACTS"):
    if len(row)==5 and row[0].isdigit():
        for letter,fn in zip("CDGH",row[1:]):
            pinmap[letter+row[0].zfill(2)]=fn.removesuffix("_CC")
assert pinmap.keys()==parts["J101"]["pins"].keys() and len(pinmap)==160
special = {"PRSNT_M2C_L":"GND","TDI":"JTAG_LOOP","TDO":"JTAG_LOOP","CLK1_M2C_N":"ADC_DCO_N"}
special.update({n:"FMC_"+n for n in ["SDA","SCL","GA0","GA1"]})
special.update({n:n for n in ["GND","VADJ","3P3V","12P0V","3P3VAUX"]})
for sig,bus,kind,*_ in fp.T:
    for suffix in (("_P","_N") if kind=="lvds" else ("",)):
        special[bus+suffix] = sig+suffix
for pad,fn in pinmap.items():
    assert j.get(pad)==special.get(fn),(pad,fn,j.get(pad))
print("160 J101 positions match. Opens:",[(k,n) for k,n in pinmap.items() if k not in j])
print("Supply pads:",{k:v for k,v in Counter(j.values()).items() if k in ("GND","3P3V","3P3VAUX","12P0V","VADJ")})
raw = [r for r in rows("CARRIER_PIN_MAPS") if len(r)==7 and re.fullmatch(r"LA\d\d|CLK\d_M2C",r[0])]
assert len(raw)==36
src=Path("gateware/fastpath/fastpath.v").read_text()
ports=set(re.findall(r"\b((?:iw|qw)\d_[pn]|sgn_i_[pn]|det_[ab]_[pn]|tx[iq]\d_[pn]|trig\d)\b",src))
expect={n for n in ports if not n.endswith("_n")}
for idx,(site,_,viv,fam) in enumerate(fc.SITES):
    records = {}
    for row in raw:
        if row[2+idx]=="none":
            assert idx==1 and row[0] in ("LA30","LA31","LA32","LA33")
            continue
        bp,bn,bank = re.fullmatch(r"(\w+) / (\w+) \((\d+)\).*",row[2+idx]).groups()
        for side,pad,ball in zip("PN",row[1].split(" / "),[bp,bn]):
            pad=pad[0]+pad[1:].zfill(2)
            assert pinmap[pad]==row[0]+"_"+side
            records[pinmap[pad]]=(ball,j[pad].lower(),bank)
    assert len(set(x[0] for x in records.values()))==len(records)
    hp = fam.startswith("HP")
    orig = fc.read_vivado(str(Path(fc.DEF_VIV)/viv[0]),viv[1]) if viv else {}
    guide = fc.read_ug1182(fc.DEF_UG1182,fc.UG1182_PREFIX[site]) if hp else {}
    different = {k:(b,orig[k]) for k,(b,_,_) in records.items() if k in orig and orig[k]!=b}
    assert all(guide[k]==records[k][0] for k in records.keys() & guide.keys())
    print(site,"pin entries",len(records),"Vivado overlaps",len(orig.keys() & records.keys()),
          "differences",different,"guide agreements",len(records.keys() & guide.keys()))
    path = Path("gateware/constraints")/(fp.FILE[site]+".xdc")
    xdc = path.read_text().splitlines(True)
    needed = {n:b for b,n,k in records.values() if not n.endswith("_n")}
    seen = set()
    for line in xdc:
        if not line.startswith("set_property"):
            continue
        ball,ios,extra,n = re.search(r"PACKAGE_PIN (\w+)\s+IOSTANDARD (\w+)([^}]*)\} \[get_ports (\w+)\]",line).groups()
        assert n not in seen and needed[n]==ball,(n,ball)
        seen.add(n)
        pair=n.endswith("_p")
        assert ios==(("LVDS" if hp else "LVDS_25") if pair else ("LVCMOS18" if hp else "LVCMOS25"))
        assert extra.strip()==(("DIFF_TERM_ADV TERM_100" if hp else "DIFF_TERM TRUE") if pair and not n.startswith("tx") else "")
        if pair:
            assert next(b for b,k,_ in records.values() if k==n[:-1]+"n")==re.search(r"N on (\w+)",line).group(1)
    assert seen==set(needed)
    print(" XDC directives",len(seen),"physical signals",len(records)-1,
          "DCO/data banks",set(bank for b,n,bank in records.values() if n=="adc_dco"),
          set(bank for b,n,bank in records.values() if re.fullmatch(r"adc_d\d+",n)))
    print(" HEAD timing filter keeps",len(expect & seen),"of",len(expect),"missing",sorted(expect-seen))
    if hasattr(ft,"timing_xdc"):
        fixed = ft.timing_xdc(xdc,ports)
        got = {re.search(r"get_ports (\w+)",line).group(1):line.split("PACKAGE_PIN ")[1].split()[0] for line in fixed}
        assert set(got)==expect
        assert [got[n] for n in ["det_a_p","det_b_p","trig0","trig1","trig2","trig3"]]==[
            needed[n] for n in ["in0_p","in1_p","out0","out1","out2","out3"]]
        try:
            ft.timing_xdc([line for line in xdc if "in0_p]" not in line],ports)
        except ValueError as exc:
            assert "det_a_p" in str(exc)
        else:
            raise AssertionError("dropped port not detected")
        print(" corrected:", len(fixed), "of",len(expect),"and removing in0_p fails closed")
