#!/usr/bin/env python3
"""The parts survey: what JLCPCB has, today, for each function PLAN.md leaves as a candidate.

    python3 tools/parts_survey.py [--refresh]

For every candidate part number it asks JLCPCB's parts search (tools/jlc_api.py, cached for a day) and keeps the
hits whose model starts with the part number. Writes build/parts_survey.json and docs/research/PARTS_SURVEY_JLC.md
(the raw table: code, stock, price at 10, Basic or Extended, package). The choices made from it are written by hand
in docs/research/PARTS_SURVEY.md, which quotes these rows.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import jlc_api  # noqa: E402

# function, [part numbers to ask for]
CANDIDATES = [
    ("FMC connector, module side, LPC, 10 mm", ["ASP-134604-01"]),
    ("identity EEPROM, 2 kbit I2C", ["AT24C02", "M24C02", "24LC02B", "CAT24C02"]),
    ("modulator", ["ADL5375"]),
    ("demodulator", ["ADL5380"]),
    ("synthesizer", ["MAX2871"]),
    ("step attenuator", ["PE43711", "PE43713", "F1958"]),
    ("LNA, 5 to 6 GHz", ["SKY65404-31", "QPL9547", "QPL9503", "PMA3-83LN", "SKY65981", "BGB741L7", "MAAL-011078",
                         "GRF2070", "GRF2013", "TQL9092", "PMA2-63LN"]),
    ("gain block to 6 GHz", ["ADL5611", "SBB5089Z", "GRF2012", "GRF2013", "PHA-1+", "TQP369185", "GALI-39+",
                             "ADL5602", "BGA2869", "MAAM-011206", "PMA3-83LN", "TRF37B73", "SKY65017-70LF",
                             "QPA4563", "HMC788"]),
    ("PA, 5 to 6 GHz, about +25 dBm", ["QPF4519", "SKY85402-11", "SE5004L", "PMA3-83MP", "RFPA5522", "SKY85735-11",
                                       "SKY85402", "QPA5525", "RFFM4555", "SKY66298", "TQP9111", "SZA-5044Z"]),
    ("band filter, 5 GHz", ["BFCN-5750", "5550BP14E0800", "5235CR45A0180", "BFCN-5200", "DEA165550BT", "BFCG-5500",
                            "5800BP18A0100", "DEA205787BT", "LFB185G37SG8D123", "BFCN-5540"]),
    ("RF switch, SP3T or SP4T to 6 GHz", ["SKY13317-373LF", "PE42430", "PE42440", "HMC241", "BGS13S4N9", "SKY13384",
                                          "PE42442", "F2923", "HMC245A"]),
    ("RF switch, SPDT to 6 GHz", ["HMC536", "PE42520", "SKY13286", "PE42422", "SKY13351", "BGS12PL6", "PE4259",
                                  "MASWSS0115", "SKY13370"]),
    ("limiter", ["RLM-63-2W", "CLA4603", "SMP1330", "TGL2208", "RLM-751-2WL"]),
    ("log detector to 6 GHz", ["AD8318", "AD8317", "ADL5513", "LT5538", "LTC5582", "ADL5906", "LMH2110", "AD8362"]),
    ("fully differential amplifier, arms", ["THS4541", "THS4509", "LTC6409", "ADA4927", "LMH5401", "ADA4932",
                                            "THS4520", "ADA4930", "THS4511", "LMH6554"]),
    ("comparator, LVDS, fast", ["TLV3604", "TLV3605", "TLV3801", "TLV3802", "TLV3811", "ADCMP604", "ADCMP605",
                                "LMH7322", "LMH7324", "MAX40026", "LTC6752", "LTC6754", "ADCMP572", "ADCMP573"]),
    ("DAC, 8 channels, SPI", ["DAC80508", "DAC60508", "AD5676", "AD5668", "AD5628", "LTC2656", "DAC8568", "AD5672",
                              "MCP48FVB", "DAC7568", "DAC108S085", "AD5328"]),
    ("DAC, 16 bit, one channel, for the VCXO", ["AD5683R", "DAC8551", "DAC8830", "AD5662", "DAC8560", "AD5061",
                                                "DAC8411"]),
    ("ADC, dual, 12 bit, 65 to 80 MS/s, 1.8 V", ["AD9231", "AD9251", "AD9204", "AD9238", "ADC3222", "AD9628",
                                                 "AD9248", "MAX19506", "ADC3221", "AD9288", "LTC2292", "AD9218"]),
    ("ADC, telemetry, 8 or more channels", ["ADS7828", "MCP3208", "ADC128S022", "ADS7953", "MAX11617", "ADS8688",
                                            "ADS1115", "AD7998", "ADS7830", "TLA2528"]),
    ("crystal oscillator for the ADC, 65 to 80 MHz", ["SG-8018", "ECS-2520MV-800", "ASEMB-80.000MHZ", "SiT8008",
                                                       "OT322580MJBA4SL", "X322580MSB4SI"]),
    ("TCXO and VCXO, 25 MHz", ["TG2520SMN", "TG-5006", "ASVTX-12", "X1G004481", "ECS-TXO-2520", "TV3225"]),
    ("clock multiplexer and LVDS driver", ["SN65LVDS1", "DS90LV011A", "Si53301", "CDCLVD1204", "LMK1D1204",
                                            "SN74LVC1G3157", "NB3L553", "ADCLK846", "LMK00804B"]),
    ("trigger driver", ["LMG1020", "LMG1025", "UCC27611", "74LVC1G04", "NC7SZ04", "SN74AC04", "ISL55110",
                        "SN74ACT04", "SN74LVC1T45", "SN74AXC1T45", "EL7158", "LTC7000"]),
    ("I/O expander, I2C, 1.8 V capable", ["TCA9534", "PCA9534", "TCA6408", "TCA9554", "PCA9555", "TCA9535", "XL9535"]),
    ("temperature sensor, I2C", ["TMP117", "TMP1075", "TMP102", "LM75B"]),
    ("current monitor, I2C", ["INA226", "INA219", "INA3221", "INA236"]),
    ("buck converter, 12 V to about 5.6 V, 2 to 3 A", ["TPS62933", "LMR33630", "AP63203", "AP63205", "TPS54202",
                                                       "MP2315", "TPS54302", "LM61460", "TPS563201", "LMR51430",
                                                       "TPS62932", "MP1584"]),
    ("LDO, low noise, 1 A class, 5 V", ["TPS7A8300", "TPS7A52", "LT3045", "TPS7A47", "ADM7150", "TPS7A20", "LP5907",
                                        "TLV757", "TPS7A26", "LT3042", "NCP163", "TPS7A90", "ADP7118", "TPS7A8101"]),
    ("power switch with current limit, 12 V, for the mast feed", ["TPS25940", "TPS2595", "TPS26600", "TPS1H100",
                                                                  "TPS259470", "TPS25947", "MIC2545", "TPS2596"]),
    ("analog switch", ["TS5A3159", "TS5A23157", "TMUX1119", "ADG719", "TMUX1219"]),
    ("precision op-amp", ["OPA2388", "OPA388", "OPA2192", "ADA4522"]),
    ("shield clip and can", ["S0911-46R", "S03-20200300R", "BMI-S-202", "S02-20150300"]),
]


def main():
    refresh = "--refresh" in sys.argv
    out, stamp = [], None
    for func, mpns in CANDIDATES:
        rows = []
        for mpn in mpns:
            try:
                hits, ts = jlc_api.search(mpn, page_size=20, refresh=refresh)
            except Exception as e:                      # a failed query is recorded, not hidden
                rows.append(dict(asked=mpn, error=str(e)[:80]))
                continue
            stamp = ts
            key = re.sub(r"[^A-Z0-9]", "", mpn.upper())
            good = [h for h in hits
                    if re.sub(r"[^A-Z0-9]", "", (h.get("componentModelEn") or "").upper()).startswith(key)]
            if not good:
                rows.append(dict(asked=mpn, none=True))
                continue
            good.sort(key=lambda h: -(h.get("stockCount") or 0))
            for h in good[:3]:
                rows.append(dict(asked=mpn, code=h.get("componentCode"), model=h.get("componentModelEn"),
                                 brand=h.get("componentBrandEn"), stock=h.get("stockCount") or 0,
                                 price10=round(jlc_api.unit_price(h, 10), 3), lib=jlc_api.library_type(h),
                                 package=h.get("componentSpecificationEn"),
                                 desc=(h.get("describe") or "")[:110]))
        out.append(dict(function=func, rows=rows))
    os.makedirs(os.path.join(HERE, "build"), exist_ok=True)
    json.dump(dict(fetched=stamp, parts=out), open(os.path.join(HERE, "build", "parts_survey.json"), "w"), indent=1)

    L = ["# What JLCPCB has for each candidate part", "",
         "Generated by `tools/parts_survey.py` from JLCPCB's parts search; do not edit. Queried %s." % stamp,
         "Price is per piece at 10, in US dollars. A part number with no row was asked for and not found.", ""]
    for f in out:
        L += ["## " + f["function"], "", "| asked | JLCPCB code | model | maker | stock | $ at 10 | library | package |",
              "|---|---|---|---|---|---|---|---|"]
        missing = []
        for r in f["rows"]:
            if r.get("none") or r.get("error"):
                missing.append(r["asked"] + (" (query failed)" if r.get("error") else ""))
                continue
            L.append("| %s | %s | %s | %s | %d | %.2f | %s | %s |" % (
                r["asked"], r["code"], r["model"], r["brand"], r["stock"], r["price10"], r["lib"], r["package"]))
        L += ["", "Not found: " + (", ".join(missing) if missing else "none") + ".", ""]
    open(os.path.join(HERE, "docs", "research", "PARTS_SURVEY_JLC.md"), "w").write("\n".join(L))
    n = sum(1 for f in out for r in f["rows"] if r.get("code"))
    print("%d functions, %d rows found; queried %s" % (len(out), n, stamp))


if __name__ == "__main__":
    main()
