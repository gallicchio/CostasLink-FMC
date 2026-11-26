# The parts survey: first choices against JLCPCB's shelf (2026-11-25)

`tools/parts_survey.py` asked JLCPCB's parts search for 280 candidate part numbers in 33 functions on 2026-11-25 at
15:52 PST. Its raw table is [`PARTS_SURVEY_JLC.md`](PARTS_SURVEY_JLC.md); the stock and prices below are quoted from
it (price per piece at 10). This file is the judgment: which part for which job, and what still has to be read in a
data sheet before it is drawn.

**None of these is final.** A choice becomes final when its data sheet is in `datasheets/`, its pins are in the
power-pin audit, and its price is re-read on the day of the order (CLAUDE_PCB.md sections 3 and 39). "To read" marks
a figure I have from memory and have not yet checked against the data sheet.

## 1. Three things the survey found that change the plan

1. **The demodulator is nearly out at JLCPCB: 10 ADL5380 in stock.** Three boards need three, and the next order
   needs ten. It is the one part the whole receiver is built round, so it is bought now or sourced through JLCPCB's
   global sourcing, and its stock is the first thing re-read before an order. (DigiKey listed it at $17.96 the same
   day.)
2. **No 5 GHz PA that the plan named is in stock.** The QPF4519 front-end module (Jason's choice of 2026-11-02) and
   the SKY85402 are at zero. What is on the shelf is the Mini-Circuits PMA3-83MP+ (54 pieces), a 0.4 to 8 GHz
   amplifier that is not tied to the WiFi bands, and a part sold as "SE5004L" under another maker's name, which is
   not used. The PMA3-83MP+ becomes the first choice, which also frees the module from the 5.15 to 5.85 GHz limit a
   WiFi front end would have set.
3. **The 5 GHz ceramic filters are nearly out** (one BFCN-5750+, six BFCN-5540+). The filters are chosen when the
   frequencies are known (PLAN.md 3.3), and are bought from a distributor then.

## 2. First choices

| function | choice | JLCPCB | stock | $ | why, and what is to read |
|---|---|---|---|---|---|
| FMC connector | Samtec ASP-134604-01 | C2830435 | 139 | 21.70 | the standard's part |
| identity EEPROM | M24C02-WMN6TP | C7562 | 218,647 | 0.12 | a 24C02, on the auxiliary 3.3 V; a preferred part (no set-up fee) |
| modulator | ADL5375-05 | C579150 | 652 | 13.92 | rev A's |
| demodulator | ADL5380 | C579152 | **10** | 21.62 | rev A's; see 1 |
| synthesizers (2) | MAX2871 | C7458627 | 2,930 | 8.18 | rev A's |
| step attenuator | PE43711 | C470929 | 914 | 3.22 | rev A's |
| LNA | **PMA3-83LN+** (0.5 to 8 GHz) | C879858 | 1,975 | 6.40 | matched to 50 ohm inside, so no input network to lay out wrong (rev A's fault, REVB row 8). Alternatives: QPL9547 (C5367093, 4,271, $5.29); rev A's SKY65404-31 (C210262, 1,389, $0.73). To read: noise figure and gain at 5 to 6 GHz, supply |
| gain blocks | **PMA3-83LN+** again, or SKY65017-70LF (C2649469, 1,548, $2.00) | | | | rev A's ADL5611 (C208262, 1,456) is poorly matched at 5.8 GHz (rows 11, 53). To read: each part's S-parameters at 5 to 6 GHz, and the cascade's stability |
| PA | **PMA3-83MP+** (0.4 to 8 GHz) | C5445183 | **54** | 8.63 | see 1. To read: its output power at 5.8 GHz for a signal whose peak is 11 dB over its idle, supply and current |
| band filters | chosen with the frequencies | | | | see 1 |
| filter bank switch | SKY13317-373LF, one pole three throws, to 6 GHz | C129190 | 2,395 | 1.92 | two per bank. To read: isolation at 5.8 GHz |
| self-test and termination switches | SKY13370-374LF or SKY13351-378LF | C105628, C129189 | 4,504; 11,655 | 1.22; 0.59 | rev A's HMC536 is out of stock and is not needed. To read: which reaches 6 GHz with 30 dB of isolation |
| limiter | a footprint only | | | | the one packaged limiter in stock is $35 and there are 8. Decide after the LNA's own input rating is read |
| log detectors (2) | AD8317 (to 10 GHz) | C578693 | 2,599 | 11.62 | or LMH2110 (C129356, 2,974, $1.24) in a 6-ball package. To read: range and slope at 5.8 GHz |
| arms' amplifiers (2) | **after test 1**: THS4541 (C2057378, 119, $10.27) or ADA4927-1 (C208641, 1,814, $9.89) | | | | PLAN.md 3.4. LMH6554 (235) and LMH5401 (112) are the faster alternatives |
| window and sign comparators (9) | **TLV3604** | C2916042 | 668 | 3.34 | 0.8 ns, LVDS, rev A's family. Nine of 668 |
| detector comparators (4) | **TLV3801** | C3658765 | 404 | 5.38 | 225 ps. To read: input range (its inputs must sit 1.5 V above its negative rail, so a negative detector pulse needs a negative rail or a level shift). CERN's FMC DIO uses the LMH7322 (C701930, 59, $13.79), which takes split supplies |
| threshold and trim DACs (3) | **DAC60508**, 8 channels, 12 bit, SPI | C2679476 | 450 | 9.56 | 0.6 mV steps over 2.5 V, enough for the windows. The 16-bit DAC80508 (C2679499, 361, $20.56) drops into the same footprint if a threshold needs it |
| VCXO's DAC | DAC8551, 16 bit | C477934 | 5,948 | 2.42 | 16 bits over the VCXO's range is 20 Hz a step at 5.8 GHz before filtering. To read: its noise |
| fast ADC | **AD9251-80**, dual, 14 bit, 80 MS/s, 1.8 V | C653380 | 393 | 30.05 | the AD9231 the plan named is the same family at 12 bits and has 1 in stock at $74. The top 12 bits are wired. To read: input bandwidth, the multiplexed-bus timing at 1.8 and 2.5 V, power |
| telemetry ADC | ADS7953, 16 channels, 12 bit, SPI | C2670383 | 2,351 | 6.90 | sixteen channels cover the rails, the DACs' outputs, both detectors and the loop |
| clock multiplexer and LVDS driver | CDCLVD1204: two inputs, a select pin, four LVDS outputs | C485561 | 1,299 | 3.32 | one output to the carrier's clock pair, one to REF OUT's buffer. An SN74LVC1G3157 ahead of it chooses TCXO or VCXO. To read: additive jitter, input levels |
| trigger drivers (4) | **LMG1025-Q1** | C1858371 | 1,202 | 2.60 | the LMG1020's circuit in a leadless package JLCPCB places without question (the LMG1020 itself, C6423790, is a 0.4 mm ball package). To read: delay, input threshold against a 1.8 V pin, drive into 50 ohm for 50 ns |
| I/O expander | TCA6408A | C181499 | 15,351 | 0.74 | separate supplies for its bus and its port, so it bridges VADJ and 3.3 V |
| temperature | TMP1075 | C2864807 | 20,820 | 0.31 | |
| current monitors | INA3221 (three rails each) | C181255 | 5,084 | 1.81 | |
| buck converter, 12 V to 5.6 V | TPS62933 (3 A) or LMR33630 | C3200405, C841384 | 36,719; 22,092 | 0.36; 0.51 | To read: switching frequency and its harmonics against the baseband |
| LDOs for the 5 V RF rails | TPS7A52 (2 A) or TPS7A47 (1 A) | C523802, C114839 | 2,677; 11,114 | 2.25; 7.11 | low noise ahead of the mixers. LT3045 (C666577, 4,474, $6.91) for the synthesizers if their rails need it |
| small LDOs | TPS7A20 family, as rev A | | | | |
| mast feed switch | TPS2595 or TPS25947 family, 12 V, adjustable limit | C882749, C3662789 | 5,657; 6,815 | 0.54; 0.87 | To read: its current reading output |
| analog switches, op-amps | TS5A3159, OPA2388 | C128405, C1517414 | 23,239; 12,640 | 0.53; 1.81 | rev A's |
| shield clips | Harwin S0911-46R | C3308714 | 328 | 0.44 | DroneChirp-TXR's method: clips JLCPCB places, cans clipped on |

Still to survey: the two 25 MHz oscillators by rev A's own codes, an 80 MHz oscillator for the ADC, the SMA and MMCX
jacks (rev A's launch-checked parts), passives.

## 3. What it costs, roughly

The integrated circuits above come to about $310 a board at these prices (summed from the table, with three gain
blocks and two of each paired part), against rev A's $345 for the whole assembled board. The FMC connector, the ADC and three DACs are $80 of the new cost; the thirteen comparators $52.
A real estimate waits for the bill of materials.
