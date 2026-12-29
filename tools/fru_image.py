#!/usr/bin/env python3
"""The identity EEPROM's image (VITA 57.1): what the carrier reads before it turns VADJ on.

    python3 tools/fru_image.py [--serial S] [--date YYYY-MM-DD]     writes hardware/fru/CostasLink-FMC_fru.bin and .txt
    python3 tools/fru_image.py --check FILE                          reads an image back and checks every checksum

A ZCU102's system controller reads the module's EEPROM "to find a VADJ voltage supported by both" and, with a blank
EEPROM, sets VADJ to 0 V (UG1182; docs/research/FMC_FACTS.md section 3). The ZC706 and the ZedBoard do not read it.
So the first module on a ZCU102 either gets this image written first (docs/FRU_EEPROM.md) or has VADJ forced from the
ZCU102's system-controller program.

The image (IPMI Platform Management FRU Information Storage Definition v1.0, with the VITA 57.1 records):
  - the common header;
  - the board-information area: maker, product, serial, part number, FRU file ID, the date of manufacture;
  - the multi-record area: a DC Load record for each of the carrier's supplies the module takes, P1 VADJ (output 0),
    P1 3P3V (1), P1 12P0V (2), each with its nominal, minimum and maximum in 10 mV and the most current in mA; and the
    VITA 57.1 FMC main definition (OEM record 0xFA, VITA's IANA number 0x0012A2): single width, an LPC connector on
    P1, no P2, the clocks from the module to the carrier, 68 of bank A's signals used.
The byte layouts follow the IPMI FRU specification and the open-source frugy's implementation of VITA 57.1
(MicroTCA-Tech-Lab/frugy, multirecords_fmc.py and multirecords_ipmi.py, read 2026-12-01); frugy 0.5.4 itself reads
the image back as intended and writes the same 256 bytes from it (docs/FRU_EEPROM.md). The VADJ range is the
module's: 1.71 to 2.62 V (its parts are checked at 1.8 and 2.5 V, docs/MODEL_CHECKS.md), so a ZCU102 picks 1.8 V.
"""
import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "hardware", "fru")
SIZE = 256                                   # M24C02: 2 kbit

MAKER = "Jason Gallicchio and Claude"
PRODUCT = "CostasLink-FMC"
PART = "CostasLink-FMC rev C"
FILE_ID = "costaslink-fmc-revC-fru-1"
# (output number, nominal, min, max in mV, ripple mV, min and max current in mA)
LOADS = [(0, 1800, 1710, 2620, 0, 0, 100),           # P1 VADJ: the translators' A side, the ADC's output drivers
         (1, 3300, 3130, 3460, 0, 0, 0),             # P1 3P3V: not used (its pins are on the connector, unloaded)
         (2, 12000, 11400, 12600, 0, 0, 1000)]       # P1 12P0V: 1283 mA typical with everything on; the jack takes what is over 1000 (docs/MODEL_CHECKS.md)
LA_SIGNALS = 68


def zero_sum(b):
    return (-sum(b)) & 0xFF


def field(s):
    """A type/length byte (8-bit ASCII, 0b11 in bits 7:6) and the text."""
    data = s.encode("ascii")
    assert len(data) < 64
    return bytes([0xC0 | len(data)]) + data


def board_area(serial, when):
    minutes = int((when - datetime.datetime(1996, 1, 1)).total_seconds() // 60)
    body = bytes([0x01, 0, 0x00]) + minutes.to_bytes(3, "little")
    body += field(MAKER) + field(PRODUCT) + field(serial) + field(PART) + field(FILE_ID) + bytes([0xC1])
    n = (len(body) + 1 + 7) // 8 * 8                     # with its checksum byte, in whole 8-byte blocks
    body = body + bytes(n - len(body) - 1)
    body = body[:1] + bytes([n // 8]) + body[2:]
    return body + bytes([zero_sum(body)])


def record(type_id, payload, last):
    header = bytes([type_id, 0x02 | (0x80 if last else 0), len(payload), zero_sum(payload)])
    return header + bytes([zero_sum(header)]) + payload


def dc_load(out, nom, vmin, vmax, ripple, imin, imax):
    p = bytes([out & 0x0F])
    for v in (nom // 10, vmin // 10, vmax // 10, ripple, imin, imax):
        p += int(v).to_bytes(2, "little")
    return p


def fmc_main():
    # VITA 57.1: module size [7:6] single width 0, P1 [5:4] LPC 0, P2 [3:2] not fitted 3, clock direction [1]
    # module to carrier 0, reserved [0]
    conn = (0 << 6) | (0 << 4) | (3 << 2) | (0 << 1)
    return (0x12A2).to_bytes(3, "little") + bytes([0x00, conn, LA_SIGNALS, 0, 0, 0, 0x00, 0])


def image(serial, when):
    board = board_area(serial, when)
    recs = [(0x02, dc_load(*ld)) for ld in LOADS] + [(0xFA, fmc_main())]
    multi = b"".join(record(t, p, k == len(recs) - 1) for k, (t, p) in enumerate(recs))
    hdr = bytes([0x01, 0, 0, 1, 0, 1 + len(board) // 8, 0])
    hdr += bytes([zero_sum(hdr)])
    img = hdr + board + multi
    assert len(img) <= SIZE, len(img)
    return img + bytes([0xFF] * (SIZE - len(img)))


def check(img):
    """Parse an image back; returns lines describing it, raises AssertionError on a bad checksum or layout."""
    out = []
    assert sum(img[:8]) & 0xFF == 0, "common header checksum"
    assert img[0] == 0x01, "header version"
    b0, m0 = img[3] * 8, img[5] * 8
    blen = img[b0 + 1] * 8
    assert sum(img[b0:b0 + blen]) & 0xFF == 0, "board area checksum"
    k = b0 + 6
    texts = []
    while img[k] != 0xC1:
        n = img[k] & 0x3F
        texts.append(img[k + 1:k + 1 + n].decode("ascii"))
        k += 1 + n
    minutes = int.from_bytes(img[b0 + 3:b0 + 6], "little")
    out.append("board area: %s; made %s" % (" | ".join(texts), datetime.datetime(1996, 1, 1)
                                             + datetime.timedelta(minutes=minutes)))
    k = m0
    while True:
        h = img[k:k + 5]
        assert sum(h) & 0xFF == 0, "multirecord header checksum at %d" % k
        p = img[k + 5:k + 5 + h[2]]
        assert (sum(p) + h[3]) & 0xFF == 0, "multirecord payload checksum at %d" % k
        if h[0] == 0x02:
            v = [int.from_bytes(p[1 + 2 * i:3 + 2 * i], "little") for i in range(6)]
            out.append("DC load, output %d: %.2f V (%.2f to %.2f V), up to %d mA"
                       % (p[0] & 0x0F, v[0] / 100, v[1] / 100, v[2] / 100, v[5]))
        elif h[0] == 0xFA:
            assert p[:3] == (0x12A2).to_bytes(3, "little"), "VITA's IANA number"
            c = p[4]
            out.append("VITA 57.1 FMC main definition: module %s, P1 %s, P2 %s, clocks %s; bank A signals %d"
                       % (["single width", "double width", "?", "?"][c >> 6], ["LPC", "HPC", "?", "?"][(c >> 4) & 3],
                          ["LPC", "HPC", "?", "not fitted"][(c >> 2) & 3], ["module to carrier",
                                                                           "carrier to module"][(c >> 1) & 1], p[5]))
        k += 5 + h[2]
        if h[1] & 0x80:
            break
    out.append("%d bytes used of %d" % (k, len(img)))
    return out


def main():
    if "--check" in sys.argv:
        img = open(sys.argv[sys.argv.index("--check") + 1], "rb").read()
        for ln in check(img):
            print(ln)
        return 0
    serial = sys.argv[sys.argv.index("--serial") + 1] if "--serial" in sys.argv else "C-000"
    when = datetime.datetime.fromisoformat(sys.argv[sys.argv.index("--date") + 1]) if "--date" in sys.argv \
        else datetime.datetime(2026, 12, 1)
    img = image(serial, when)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "CostasLink-FMC_fru.bin" if serial == "C-000" else "CostasLink-FMC_fru_%s.bin" % serial)
    open(path, "wb").write(img)
    lines = check(img)
    dump = ["%04x  %s" % (i, " ".join("%02x" % b for b in img[i:i + 16])) for i in range(0, len(img), 16)]
    open(os.path.splitext(path)[0] + ".txt", "w").write(
        "# %s, written by tools/fru_image.py; read back:\n# %s\n\n%s\n"
        % (os.path.basename(path), "\n# ".join(lines), "\n".join(dump)))
    for ln in lines:
        print("   " + ln)
    print("fru_image: %s (%d bytes)" % (os.path.relpath(path, ROOT), len(img)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
