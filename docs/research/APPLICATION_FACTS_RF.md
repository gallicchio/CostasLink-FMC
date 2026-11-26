# Application facts for the RF parts, read from their data sheets (2026-11-25)

Each bullet is what the document prints, followed by where: `<part>.txt Lnnn` is a line of the text extraction in
`datasheets/txt/`; `<part>.pdf p.N` is a page of the PDF in `datasheets/rf/` (or `datasheets/ti/`), used where the
answer is only in a drawing ("read from the figure"). "Not stated" means the document was read and does not say it.
Nothing here is from memory and nothing here is a design choice. Where I decoded a hex register default or did
arithmetic on printed numbers, the bullet says so.

| part | document version |
|---|---|
| AD8317 | Rev. D (2019) |
| ADL5380 | Rev. C (11/2026) |
| ADL5375 (-05) | Rev. D (6/14) |
| MAX2871 | Rev. 4 (6/20) |
| PE43711 | DOC-84940-8.01 (10/2026) |
| PMA3-83LN+ | REV. E; layout 98-PL-456 rev OR; case DQ1225 rev P |
| PMA3-83MP+ | REV. C; layout 98-PL-706 rev A |
| SKY13317-373LF | 200914L, December 5, 2022 |
| SKY13370-374LF | 201408G, January 15, 2018 |
| CDCLVD1204 | SCAS898C, revised May 2026 |

---

## AD8317 (1 MHz to 10 GHz log detector)

**(1) Input network for a single-ended 50 Ω source**
- INHI "is single-ended and must be ac-coupled"; "The INLO (input common) must be ac-coupled to ground." — ad8317.txt L702, L705
- Coupling capacitors: "Suggested coupling capacitors are 47 nF ceramic 0402-style capacitors for input frequencies of 1 MHz to 10 GHz", "mounted close to the INHI and INLO pins". — ad8317.txt L705–L710
- Shunt resistor: "An external 52.3 Ω shunt resistor (connected on the signal side of the input coupling capacitors, as shown in Figure 22) combines with the relatively high input impedance to give an adequate broadband 50 Ω match." — ad8317.txt L739–L741, L657–L658
- Figure 22: signal → C1 47 nF → INHI (pin 1); R1 52.3 Ω from the signal node (source side of C1) to ground; INLO (pin 8) → C2 47 nF → ground. — ad8317.pdf p.11 Figure 22 (read from the figure); same on the evaluation board, R1 = 52.3 Ω (0402), C1 = C2 = 47 nF (0402) — ad8317.txt L1093–L1095, ad8317.pdf p.16 Figure 36
- "While the input can be reactively matched, in general, this is not necessary." Eval board: "A reactive impedance match can be implemented by replacing R1 with an inductor and C1 and C2 with appropriately valued capacitors." — ad8317.txt L737–L739, L1096–L1098
- Input impedance at 5.8 GHz: "110||0.05" Ω||pF (at 900 MHz it is 1500||0.33). Low-frequency input impedance "nominally 500 Ω in parallel with 0.7 pF". — ad8317.txt L163, L116, L640–L641
- High-pass corner with 47 nF: "~68 kHz"; DC on INHI and INLO "approximately one diode voltage drop below VPOS". — ad8317.txt L659–L662, L715–L716

**(2) VSET and VOUT in measurement mode**
- "To operate in measurement mode, VOUT must be connected to VSET. Connecting VOUT directly to VSET yields the nominal logarithmic slope of approximately −22 mV/dB." — ad8317.txt L848–L850
- Figure 22 shows VOUT to VSET through R4 = 0 Ω. — ad8317.pdf p.11 Figure 22 (read from the figure)
- Larger slope: a divider (one resistor VOUT→VSET, one VSET→ground); "keep slope-setting resistors below 20 kΩ"; 10 kΩ/10 kΩ gives "approximately −44 mV/dB". VSET input impedance "approximately 40 kΩ". — ad8317.txt L855–L868

**(3) CLPF**
- "For applications in which maximum video bandwidth and, consequently, fast rise time are desired, it is essential that the CLPF pin be left unconnected and free of any stray capacitance." — ad8317.txt L1063–L1066
- "The nominal output video bandwidth of 50 MHz can be reduced by connecting a ground-referenced capacitor (CFLT) to the CLPF pin", to reduce ripple at twice the input frequency. — ad8317.txt L1068–L1077
- Equation 12: CFLT = 1/(2π × 1.5 kΩ × Video Bandwidth) − 3.5 pF; video bandwidth "typically ... about one-tenth the minimum input frequency". — ad8317.txt L1011–L1018
- Effect on speed: fall/rise 18 ns/20 ns with CLPF = 8 pF; 6 ns/10 ns with CLPF open and ROUT = 150 Ω. — ad8317.txt L189–L196
- The specifications are written at "CLPF = 1000 pF"; the evaluation board default is C3 = 8.2 pF. — ad8317.txt L106, L1125
- In controller mode a ground-referenced CLPF capacitor "must be connected" for loop stability. — ad8317.txt L840–L843

**(4) TADJ at 5.8 GHz**
- Table 4: "5.8 GHz 500 Ω" (also 5.3 GHz 500 Ω; 8 GHz Open; 1.8–3.6 GHz 8 kΩ; ≤900 MHz 18 kΩ). Table 1 at f = 5.8 GHz: "RTADJ = 500 Ω". — ad8317.txt L801–L818, L162
- Connection: "RTADJ is connected between TADJ and ground." Pin table: "connecting a ground-referenced resistor to this pin." — ad8317.txt L787, L275–L276
- TADJ = VPOS disables the part (disable current 200 μA); disable threshold "VPOS − 0.4" V with TADJ open. — ad8317.txt L210, L205
- Evaluation board: R5 = 200 Ω in series from a TADJ connector to pin 6, and R7 (pin 6 to ground, the RTADJ position) = open by default. — ad8317.txt L1099–L1103; ad8317.pdf p.16 Figure 36 (read from the figure)

**(5) VOUT range, slope and intercept at 5.8 GHz**
- Output capability "0 V to (VPOS − 0.1 V)"; in measurement mode with VOUT = VSET the swing is "approximately 0.35 V to 1.7 V"; minimum VOUT = X × 0.35 V. — ad8317.txt L31–L32, L853–L855, L792–L796
- At 5.8 GHz: slope −22 mV/dB; intercept 16 dBm; VOUT 0.59 V at −10 dBm, 1.27 V at −40 dBm (slope and intercept fitted between −40 and −10 dBm). — ad8317.txt L168–L171, L211–L212
- VOUT has an internal 1.6 kΩ pull-down and an internal 10 Ω series resistor; output current drive 10 mA. — ad8317.txt L677–L679, L689, L185

**(6) Dynamic range at 5.8 GHz**
- ±1 dB dynamic range 50 dB at 25 °C, 48 dB over −40 °C to +85 °C; maximum input −4 dBm, minimum input −54 dBm (±1 dB error). — ad8317.txt L164–L167

**(7) Package**
- "8-Lead Lead Frame Chip Scale Package [LFCSP] 2 mm × 3 mm Body and 0.75 mm Package Height (CP-8-23)". — ad8317.txt L1297–L1299
- Exposed pad 1.74 × 0.45 mm nominal (1.59–1.89 by 0.30–0.60); pitch 0.50 BSC; lead width 0.23 (0.18–0.30); lead length 0.40 (0.30–0.55); 0.20 MIN lead-to-pad. — ad8317.pdf p.19 Figure 40 (read from the figure)
- Exposed pad "must be connected to ground via a low impedance path"; paddle internally connected to COMM. — ad8317.txt L279, L693–L697
- Land pattern: not stated.

---

## ADL5380 (400 MHz to 6 GHz quadrature demodulator)

**(1) RF input**
- Single-ended drive is allowed: "To configure the ADL5380 for single-ended drive, terminate the unused input with a 100 pF capacitor to GND while driving the alternative input. The single-ended input impedance is 25 Ω or half the differential impedance." — adl5380.txt L734–L737
- Figure 84 (example from a 50 Ω source): 25 Ω in series into RFIP, RFIN to GND through 100 pF (no series capacitor is drawn on the driven pin); same arrangement on the LO port. — adl5380.pdf p.24 Figure 84 (read from the figure)
- Cost: "degradations in IIP2 ... more prevalent at high frequencies, specifically frequencies greater than 1600 MHz"; "minimal performance degradation is observed in IIP3". — adl5380.txt L685–L694
- Balun is the recommended drive: "best driven from a 1:1 balun for optimum performance". Recommended baluns: up to 3 GHz Mini-Circuits TC1-1-13; 3–4 GHz Johanson 3600BL14M050; 4.9–6 GHz Johanson 5400BL15B050; wideband 400 MHz–6 GHz Mini-Circuits TCM1-63AX+. — adl5380.txt L35–L36, L245–L248, L659–L667
- Characterization used 3600BL14M050T (3–4 GHz) and 5400BL15B050E (5–6 GHz); the evaluation board uses TCM1-63AX+ on RF and LO. — adl5380.txt L939–L944, L974–L977, L1007–L1008
- Differential drive: 100 pF in series on RFIN and RFIP from the balun. — adl5380.pdf p.23 Figure 81, p.22 Figure 77 (read from the figures)

**(2) LO input**
- "Pins must be ac-coupled. A differential drive through a balun is necessary to achieve optimal performance." LO input impedance "nominally 50 Ω". — adl5380.txt L236–L240, L608–L611
- Coupling: 100 pF on LOIP and on LOIN. — adl5380.pdf p.23 Figure 80 (read from the figure)
- Level: "The recommended drive level for the LO port is between −6 dBm and +6 dBm"; specifications at PLO = 0 dBm. — adl5380.txt L668–L669, L96, L87
- Single-ended LO: as for RF, unused pin to GND through 100 pF; Figure 84 shows 25 Ω series into LOIP, LOIN 100 pF to GND. — adl5380.txt L734–L741; adl5380.pdf p.24 Figure 84

**(3) ENBL**
- Active low: "When pulled low, the part is fully enabled; when pulled high, the part is partially powered down and the output is disabled." "If ENBL is grounded or left open, the part is fully enabled." — adl5380.txt L234–L235, L617–L620
- Always-on: Figure 77 ties ENBL (pin 7) to ground. — adl5380.pdf p.22 Figure 77 (read from the figure)
- Thresholds: high ≥ 2.5 V, low ≤ 1.7 V; supply current 245 mA with ENBL low, 145 mA with ENBL high (1.5 kΩ ADJ). — adl5380.txt L119–L120, L113–L114
- Contradiction: evaluation-board Table 5 says "Device Enable. When connected to VS, the device is active." — adl5380.txt L990

**(4) ADJ above 5 GHz**
- "For operation >5 GHz, RADJ = open." (<3 GHz: 1.5 kΩ to VS; 3–4 GHz: 200 Ω to VS.) The 5800 MHz specifications are at "VADJ ~ 2.4 V (ADJ pin left open)". — adl5380.txt L242–L243, L175
- 4 GHz to 5 GHz: not stated.

**(5) Baseband outputs**
- Output impedance: "50 Ω differential output impedance (25 Ω per pin)", from on-chip 25 Ω series resistors. — adl5380.txt L229–L230, L606–L608
- Load: "2 V p-p (differential) into a load of 200 Ω"; "differential loads as low as 200 Ω (with some degradation in gain) or high impedance differential loads (500 Ω or greater impedance yields the same excellent linearity)"; peak output current 12 mA each pin; "designed to drive a high impedance ADC input". — adl5380.txt L230, L702–L705, L110, L819–L820
- DC coupling: not stated in words. Figure 85 draws the outputs connected straight out with no capacitors; the EVM section describes optional ac coupling with 10 µF to remove DC offsets. — adl5380.pdf p.24 Figure 85 (read from the figure); adl5380.txt L768–L780
- Output common mode set by ADJ. Table 1: "VS − 2.5" V with 1.5 kΩ to VS; "VS − 2.8" V with 200 Ω to VS; "VS − 1.2" V with ADJ open. — adl5380.txt L104–L107
- Table 4 gives approximate common mode: 200 Ω to VS → 2.2 V; 1.54 kΩ → 2.5 V; Open → 3.2 V; 1.5 kΩ to GND → 3.8 V. — adl5380.txt L581–L592
- Contradiction: with ADJ open, Table 1 gives VS − 1.2 V (3.8 V at VS = 5 V, my arithmetic) but Table 4 gives 3.2 V.

**(6) Package**
- "24-Lead LFCSP (4mm x 4mm w/ EP)", package option CP-24-8. — adl5380.txt L1059, L1051
- Exposed pad size: not stated in Rev. C ("For the latest package outline information and land patterns (footprints), go to Package Index."). — adl5380.txt L1053
- Evaluation-board footprint (Figure 104, in mils): pin pads 12 mil × 23 mil on 19.7 mil pitch (98.4 mil across six pad centres), paddle land 82 mil square, 133.8 mil overall, nine vias on a 25 mil pitch, via 12 mil. "Notice the use of nine via holes on the exposed paddle." Measured θ about 30 °C/W in still air on that board. — adl5380.pdf p.34 Figure 104 (read from the figure; which feature each dimension belongs to is my reading of the extension lines); adl5380.txt L1027–L1042
- "stitched together with nine vias under the exposed paddle"; decouple each supply pin with 100 pF and 0.1 µF. — adl5380.txt L630–L635

---

## ADL5375-05 (400 MHz to 6 GHz quadrature modulator)

**(1) LO input**
- "Single-ended operation: The LOIP pin is driven from the LO source through an ac-coupling capacitor while the LOIN pin is ac-coupled to ground through a capacitor." — adl5375.txt L377–L378, L1790–L1795
- Values in Figure 54: C6 = 100 pF in series to LOIP; C7 = 100 pF from LOIN to ground. Evaluation board C6, C7 = 100 pF (0402). — adl5375.pdf p.20 Figure 54 (read from the figure); adl5375.txt L2618
- Level: −6 / 0 / +6 dBm (min/typ/max), "Characterization performed at typical level"; "The typical LO drive level ... is 0 dBm." The PLL section says "−6 dBm to +7 dBm LO drive level for ADL5375 is recommended". — adl5375.txt L274, L1797–L1799, L1972
- "For applications above 3 GHz, improved OIP2 and LO leakage may result from driving the LO input differentially." LO input return loss ≤ −10 dB only specified for 500 MHz < fLO < 3.3 GHz. — adl5375.txt L1716–L1718, L275

**(2) RFOUT**
- DC block required: "Single-ended, 50 Ω internally biased RF output. RFOUT must be ac-coupled to the load." "The internal balun provides a low dc path to ground." Figure 54 and the evaluation board use C1 = 100 pF (0402). — adl5375.txt L389, L1805–L1808, L2641; adl5375.pdf p.20 Figure 54
- Matching: "The balun presents 50 Ω impedance to the output (VOUT). Therefore, no matching network is needed at the RF output for optimal power transfer in a 50 Ω environment." — adl5375.txt L1700–L1705
- At LO = 5800 MHz (-05): output return loss −7.4 dB, POUT −1.36 dBm, OP1dB 4.9 dBm, carrier feedthrough −19.5 dBm, sideband suppression −38.2 dBc. Features: "Output return loss ≤ 12 dB from 450 MHz to 4.5 GHz". A matching network for 5.8 GHz: not stated. — adl5375.txt L247–L253, L8

**(3) DSOP**
- "A logic high on this pin disables the RF output. Connect this pin to ground or leave it floating to enable the output." Disabled "when the voltage on the DSOP exceeds 2 V". High ≥ 2.0 V, low ≤ 0.8 V. — adl5375.txt L372–L373, L1819–L1821, L292–L293
- Internal pull-down: not stated (only that floating enables).
- Evaluation board: R6 = 10 kΩ from VPOS to DSOP (a pull-up), and switch S1 in position A pulls DSOP to ground through R15 = 49.9 Ω ("Position A = output enabled, Position B = output disabled"). — adl5375.txt L2609–L2612; adl5375.pdf p.30 Figure 75 (read from the figure)
- DSOP high reduces supply current to 126 mA (from 194 mA), off isolation 84 dB. — adl5375.txt L296–L297, L288

**(4) Baseband inputs (-05)**
- Bias level 500 mV; absolute voltage on each pin 0 V to 1 V; input bias current 41 µA "Current sourcing from each baseband input"; input offset current 0.1 µA; differential input impedance 60 kΩ; 0.1 dB bandwidth 95 MHz. — adl5375.txt L279–L285
- "These inputs are not self-biased and have to be externally biased"; "should be driven from a low impedance source". Absolute maximum 0 V to 2 V. — adl5375.txt L386–L388, L314

**(5) Package**
- "24-Lead Lead Frame Chip Scale Package [LFCSP_WQ] 4 mm × 4 mm Body, Very Very Thin Quad (CP-24-7)"; exposed pad 2.50 mm square (2.45–2.65); pitch 0.50 BSC; lead width 0.25 (0.18–0.30); lead length 0.40 (0.30–0.50); height 0.75 (0.70–0.80). — adl5375.txt L2861–L2897; adl5375.pdf p.35 Figure 81 (read from the figure)
- Evaluation-board footprint Figure 78 has the same dimensions as the ADL5380 one (12, 23, 25, 82, 12, 19.7, 98.4, 133.8 mil) with nine paddle vias. — adl5375.txt L2665–L2706
- Front page says "24-lead LFCSP_VQ package"; the outline says LFCSP_WQ. — adl5375.txt L20, L2894

---

## MAX2871 (synthesizer/VCO)

**(1) RF output network**
- "dual differential open-collector RF outputs that require an external RF choke or a 50Ω resistor to supply for each output." — max2871.txt L1045–L1047
- "differential output power settings are from -4dBm to +5dBm, in 3dB steps with 50Ω pullup to supply. The available single-ended output power ranges from -4dBm to +5dBm in 3dB steps with a RF choke to supply. Across the entire frequency range different pullup elements (L or R) are required for optimal output power." — max2871.txt L1054–L1060
- Measurement condition (Note 4): "Measured single ended with 27nH to VCC_RF into 50Ω load ... Unused output has 27nH to VCC_RF with 50Ω termination." — max2871.txt L250–L251
- Typical Application Circuit: a resistor from each of RFOUTA_P, RFOUTA_N, RFOUTB_P, RFOUTB_N to VCC_RF and a series capacitor on each of the four outputs; no values given. — max2871.pdf p.26 (read from the figure)
- Coupling capacitor value: not stated.
- Front page says "-1dBm to +8dBm differential output power", which differs from the −4 to +5 dBm above. — max2871.txt L23–L25

**(2) Unused output**
- "If single-ended output is used, the unused output should be supplied and terminated in the same manner as the corresponding load. If a differential output is unused then those RFOUT pins should be directly connected to VCC_RF (pin 16)." — max2871.txt L1060–L1064
- Software: RFB_EN (register 4, bit 8) 0 = disabled. — max2871.txt L1423–L1427

**(3) REF_IN**
- "This is a high-impedance input with a nominal bias voltage of VCC_DIG/2. AC-couple to reference signal." "configured as a CMOS inverter with shunt resistance from input to output"; high impedance in shutdown. — max2871.txt L798–L800, L921–L924
- Frequency 10 MHz to 210 MHz (105 MHz maximum with the doubler); sensitivity 0.7 V p-p minimum to VCC_ V p-p maximum; input capacitance 2 pF; input current −60 µA to +60 µA. — max2871.txt L123–L126, L926–L930
- Input resistance value: not stated. Whether a CMOS square wave may be applied: not stated (the typical application circuit draws a sine source through a series capacitor, p.26).

**(4) MUX**
- MUX[3:0] (register 5 bit 18 + register 2 bits 28:26): "0000 = Three-state output", also D_VDD, D_GND, R/N divider, analog/digital lock detect, sync input, register readback. — max2871.txt L1223–L1235, L1484
- Printed register defaults (register 2 = 00004042 hex, register 5 = 00400005 hex) decode to MUX = 0000, three-state (my decode). But "Defaults are not guaranteed upon power-up and are provided for reference only" and "The user must program all register values after power-up." — max2871.txt L1209, L1461, L1133–L1134, L832
- Push-pull: not stated in words; the MUX/LD output spec is VOL ≤ 0.4 V at 0.3 mA sink and VOH ≥ VCC − 0.4 V at 0.3 mA source. — max2871.txt L218–L223

**(5) LD**
- "Logic-high when locked, and logic-low when unlocked." LD[1:0] (register 5 bits 23:22): 00 = Low, 01 = Digital lock detect, 10 = Analog lock detect, 11 = High. — max2871.txt L792–L794, L1476–L1482
- "Analog lock detect can be set with LD = 10. In this mode, LD is an open-drain output and requires an external pullup resistor of 10kΩ typical value." Output type in the other modes: not stated beyond the VOH/VOL spec above. — max2871.txt L976–L978
- Printed register 5 default 00400005 decodes to LD = 01, digital lock detect (my decode; defaults not guaranteed). — max2871.txt L1461

**(6) CE and RFOUT_EN**
- CE: "A logic-low powers the part down and the charge pump becomes high impedance." Low-power mode: "all blocks except SPI are off"; register values retained. — max2871.txt L745, L852–L853, L1129–L1130
- RFOUT_EN: "A logic-low disables the RF outputs." Both outputs controlled "by applying a logic-high (enabled) or logic-low (disabled) to pin RFOUT_EN". — max2871.txt L795, L1050–L1051
- Internal pulls: not stated. Input current −1 µA to +1 µA; VIL 0.4 V, VIH 1.5 V (CLK, DATA, LE, CE, RFOUT_EN). — max2871.txt L213–L217

**(7) RFA_EN / RFB_EN at power-on**
- Register 4 printed default 6180B23C hex decodes to RFA_EN (bit 5) = 1 and RFB_EN (bit 8) = 0 (and APWR = 11, +5 dBm) (my decode) — but defaults "are not guaranteed upon power-up and are provided for reference only". — max2871.txt L1366, L1133–L1134
- Recommended start-up: program twice with ≥20 ms between; "Recommended to turn-off the outputs during this sequence and then turn-on the outputs using RFA_EN, RFB_EN"; register 4 written with bits 5 and 8 = 0. — max2871.txt L834–L849
- The register 6 POR bit text is garbled: both "0" and "1" read "Power has not been cycled since last read". — max2871.txt L1517–L1521

---

## PE43711 (digital step attenuator)

**(1) Power-up state and parallel pins in serial mode**
- "The PE43711 always initializes to the maximum attenuation setting (31.75 dB) on power-up for both serial and latched parallel modes of operation and remains in this setting until you latch in the next programming word." — pe43711.txt L381–L382
- Only direct parallel mode presets from the pins (400 µs delay, at 31.75 dB meanwhile); "If the control pins are left floating in this mode during power-up, the device defaults to the minimum attenuation setting". There is no PUP pin in the pin table. — pe43711.txt L382–L386, L776–L809
- Parallel pins in serial mode: "When using the DSA in serial mode, ground all parallel control inputs." "If the DSA powers up in serial mode (P/S = high) all the parallel control inputs DI[6:0] must be set to logic low." Pin note: "Ground C0.25, C0.5, C1, C2, C4, C8, and C16 if not in use." — pe43711.txt L369, L388–L389, L812

**(2) Latch**
- Serial: "an 8-bit serial-in, parallel-out shift register buffered by a transparent latch"; "load the shift register while holding LE low. To latch the new data into the DSA, toggle the LE input high and then low again." — pe43711.txt L360, L364–L365
- Table 6: LE = 0 with CLK ↑ → "Shift register clocked"; LE ↑ → "Shift register contents transferred to the attenuator core". Serial data is taken on the CLK rising edge. — pe43711.txt L413–L420
- Parallel: latched mode, "hold Latch Enable (LE) low while changing ... then pulse LE high-to-low"; direct mode, "pull the LE line high. Changing the attenuation state control values changes the device state". — pe43711.txt L354–L357
- Whether the core takes the data on LE rising or falling edge is not stated as one rule: Table 6 says LE ↑; the text says toggle high then low / pulse high-to-low; direct mode shows the latch passes data while LE is high.

**(3) DC blocking**
- "no external blocking capacitors are required if 0 VDC is present on the RF ports." "RF pins 5 and 14 must be at 0 VDC." — pe43711.txt L36–L37, L813–L815

**(4) Serial word**
- 8 bits, "Serial data is clocked in LSB first." D7 (MSB, last in) "must be set to logic low"; word = 4 × attenuation in dB (12.5 dB → 00110010). — pe43711.txt L360–L363, L324–L330; pe43711.pdf p.7 Figure 2 (read from the figure)
- P/S: low = parallel, high = serial (the pin-3 name is a glyph in the text file). — pe43711.pdf p.8

---

## PMA3-83LN+ (LNA, 0.5–8 GHz)

**(1) Application circuit (Figure 1, TB-830A+)**
- C1 0.01 µF Murata GRM155R71E103KA01D 0402; C2 10 pF Murata GJM1555C1H100JB01D 0402 (VDD bypass); C3 100 pF Murata GRM1555C1H101JA01D 0402 (RF-OUT DC block); L1 18 nH Murata LQG15HS18NJ02D 0402; L2 39 nH Coilcraft 0402CS-39NXGLW 0402. — pma3_83ln.txt L208–L213
- L2 is the bias choke from VDD to pin 8 ("Connects to RF out via C3 and VDD via L2"). L1 goes from RF-IN (pin 2) to ground: "Connects to RF input and to ground via L1 (optional blocking capacitor of 100pF may be used)". The simplified schematic draws a capacitor inside the part at RF-IN; Figure 1 has no external input capacitor. — pma3_83ln.txt L165–L171; pma3_83ln.pdf p.3 (read from the figure)
- Series resistor: none in the circuit. VDD +5 V or +6 V. — pma3_83ln.pdf p.3; pma3_83ln.txt L122
- NC pads 1, 3–7, 9–12 "Not used internally. Connected to ground on test board (except 11 and 12)". — pma3_83ln.txt L179–L181

**(3) Layout PL-456 and land pattern**
- 98-PL-456 rev OR, "Suggested mounting configuration for DQ1225 case style, '12AM02' pin code", TB-830A+: Rogers RO4350B, dielectric .010" ±.001", ½ oz copper each side; coplanar waveguide .021 ±.002 trace width and .015 ±.002 gap; bottom side continuous ground plane. — pma3_83ln_layout_PL-456.pdf p.1 (read from the figure)
- Paddle: "ø.012 PTH, 6 PL. Plugged with epoxy from top side", drawn as a 2 × 3 array in the paddle land; other grounds "ø.012 PTH" and "ø.010 PTH, 13 PL". Other dimensions: .068 (between the inner edges of the RF-in and RF-out pad cutouts), .070 (between the via rows either side of the line), .010 (via row back from the ground edge), .0094 TYP (pin-pad end to the copper cutout). Paddle land size: not dimensioned. — same page (read from the figure; the feature each dimension belongs to is my reading)
- The DQ1225 case drawing gives a PCB land pattern: paddle .060 [1.52] square, pads .010 [0.25] TYP wide × .020 [0.51] TYP long on .020 [.51] pitch, .127 [3.23] MAX overall, "tolerance to be within ±.002". Body .118 [3.00] square, .035 [0.89] high, package paddle .057 [1.45]. — pma3_83ln_case_DQ1225.pdf p.1 (read from the figure)

---

## PMA3-83MP+ (0.5 W amplifier, 0.4–8 GHz)

**(1) Application circuit (Figure 1, TB-PMA3-83MP+)**
- C1 100 pF GRM1555C1H101JA01D 0402 (RF-IN DC block); C2 100 pF GRM1555C1H101JA01D 0402 (RF-OUT DC block); C3 0.3 pF GQM1555C2DR30WB01D 0402 (shunt at RF-IN); C4 0.3 pF GQM1555C2DR30WB01D 0402 (shunt at RF-OUT); C5 10 pF GRM1555C1H100JA01D 0402, C6 1 µF GRM155C71A105KE11D 0402, C7 10 µF GRM188D71A106MA73J 0603 (VDD bypass); L1 33 nH Coilcraft 0603CS-33NXJEU 0603 (bias choke, VDD to pin 8). All Murata except L1. — pma3_83mp.pdf p.3 Figure 1 table (read from the figure; the text file lost this table)
- Series resistor: none in the visible figure; Vladj goes straight to pin 12. The text layer still holds a hidden "R1" label (pma3_83mp.txt L201) that is not drawn on the page, and the PL-706 revision history says "REMOVED R1" (rev A, ECO-010324, 10/27/21). — pma3_83mp.pdf p.3; pma3_83mp_layout_PL-706.pdf p.1
- VDD 7.6 / 8.0 / 8.4 V; IDD 144 typ, 175 max mA. — pma3_83mp.txt L124–L126

**(2) Iadj**
- "Current Adjustment Pad. Connects to Vladj" (pad 12). Specifications at "VDD = +8V & VIadj = +1.7 V"; current into the pin 115 µA; absolute maximum "DC voltage at VIadj +2.0 V". — pma3_83mp.pdf p.3; pma3_83mp.txt L87, L128, L155
- Data tables: Vadj = 1.7 V gives Id = 139 mA at +25 °C; "Iadj connection = Ground" gives Id = 63 mA; 0.2 V → 77 mA, 1.0 V → 116 mA, 1.6 V → 142 mA, 2.0 V → 158 mA. — pma3_83mp_data_VIEW.txt L10, L604, L670, L934, L1132, L1264

**(3) Layout PL-706 and land pattern**
- 98-PL-706 rev A, TB-PMA3-83MP+: RO4350B, dielectric .020 ±.0015", ½ oz; coplanar waveguide .040 trace width and .0217 gap; "ø.008 plugged via for ground" and "ø.012 plugged via for ground"; bottom copper continuous ground; "Unit land pattern was optimized for better performance"; component values per TB-PMA3-83MP+. — pma3_83mp_layout_PL-706.pdf p.1 (read from the figure)
- Paddle: nine vias drawn in a 3 × 3 array; which of the two via sizes they are, and the paddle land size, are not dimensioned. — same page (read from the figure)
- Package is the same DQ1225 case (see the land pattern above). — pma3_83mp.txt L266

---

## SKY13317-373LF (SP3T) and SKY13370-374LF (SPDT, terminated)

**(1) DC blocking capacitors**
- SKY13317: "CBL = 47 pF for >500 MHz operation; 220 pF for 50 to 500 MHz operation. Higher values recommended for lower frequency operation. Exposed paddle must be grounded. Use 10 nF blocking capacitors (CBL) for <50 MHz operation." Each RF pin: "DC blocking capacitor required." — sky13317.pdf p.5 Figure 8 (read from the figure); sky13317.txt L52–L55
- SKY13370: "CBL = 47 pF for >1 GHz operation. Increase value for lower frequency operation." "DC blocking capacitors are required on all RF ports"; specifications at CBLK = 47 pF. — sky13370.txt L299–L300, L75–L76, L108

**(2) Control pins and supply**
- SKY13317: V1, V2, V3 only; no supply pin (pins: RFC, N/C, V1, RF1, RF2, V2, V3, RF3). Control current: VLOW 0–0.25 V "@ 5 μA typical"; VHIGH 1.8–5.0 V "@ 10 μA typical". Truth table: one high selects RF1/RF2/RF3; "Any state other than described ... places the switch into an undefined state. An undefined state will not damage the device." Absolute maximum lists "Operating voltage VDD 8 V" although there is no VDD pin. — sky13317.txt L52–L55, L129–L132, L137–L142, L63
- SKY13370: V1, V2 only; no supply pin (pins V1, RFC, V2, RF2, GND, RF1). Control current 45 µA typ, 85 µA max; VCTL 1.8 / 3.0 / 5.0 V; "1" = +1.8 to +5.0 V, "0" = 0 to +0.2 V; absolute maximum control voltage 6 V. — sky13370.txt L31–L38, L54–L62, L159–L160, L262, L82

**(3) Unused or off ports**
- SKY13370: "The isolated RF output is internally terminated to 50 Ω." — sky13370.txt L77, L56–L61
- SKY13317: whether off ports are terminated or must be terminated: not stated.

**(4) Land patterns (mm)**
- SKY13317 PCB footprint: 8 pads 0.35 × 0.20 on 0.40 pitch, inner pad edge 0.55 from the centre line; centre pad 0.70 × 1.20 with 0.15 × 45° pin-1 chamfer and 0.20 × 0.05 tabs at each end; "9X Exposed Solder Area". — sky13317.pdf p.6 Figure 10 (read from the figure)
- SKY13317 package: 1.5 × 1.5 mm, 0.40/0.50 high; exposed pad 0.70 ± 0.05 × 1.20 ± 0.05; 0.4 pitch. — sky13317.pdf p.7 Figure 12 (read from the figure)
- SKY13370 PCB footprint: 6 pads 0.35 × 0.25 on 0.50 pitch, inner pad edge 0.55 from the centre line; centre pad 0.70 × 1.20 with 0.15 × 45° chamfer and 0.20 × 0.05 tabs; "7X Exposed Solder Area". — sky13370.pdf p.6 Figure 9 (read from the figure)
- SKY13370 package: 1.5 × 1.5 mm, 0.45 ± 0.05 high; exposed pad 0.70 ± 0.05 × 1.20 ± 0.05; terminals 0.25 ± 0.05 wide, 0.175 ± 0.075 long, 0.5 pitch. Paddle: "should be grounded for best performance". — sky13370.pdf p.7 Figure 11 (read from the figure); sky13370.txt L302–L303

---

## CDCLVD1204 (2:4 LVDS buffer)

**(1) LVCMOS clock into an input pair**
- Figure 7-6 (2.5-V LVCMOS): driver → series RS ("must be placed close to the LVCMOS driver if required") → 50 Ω line → INP; INN held at Vth = (VIH + VIL)/2. No component values; VAC_REF is not used in this figure. — cdclvd1204.txt L678–L698; cdclvd1204.pdf p.12 Figure 7-6 (read from the figure)
- 3.3 V LVCMOS: "3.3-V LVCMOS clock input swing must be limited to VIH ≤ VCC." No 3.3 V circuit is given. — cdclvd1204.txt L679–L680
- Typical application (Figure 8-1): 2.5 V LVCMOS oscillator straight into SECREF_P; SECREF_N from a 1 kΩ (to 2.5 V) / 1 kΩ (to ground) divider with a capacitor to ground ("0.1-µF capacitors are used to reduce noise on both VAC_REF and SECREF_N"). VAC_REF biases the ac-coupled LVDS input there, through 50 Ω + 50 Ω. — cdclvd1204.pdf p.13 Figure 8-1 (read from the figure); cdclvd1204.txt L773–L776
- Description, by contrast: "In case of driving the inputs in single ended mode, the appropriate bias voltage, VAC_REF, must be applied to the unused negative input pin." — cdclvd1204.txt L18–L22
- Limits: VAC_REF 1.1 / 1.25 / 1.35 V (VCC = 2.5 V, 100 µA); pin 8 "If used, TI recommends using a 0.1-µF to GND". LVCMOS input: fIN ≤ 200 MHz; Vth 1.1–1.5 V "External threshold voltage applied to complementary input"; VIH Vth + 0.1 to VCC; VIL 0 to Vth − 0.1; edge rate ≥ 1.5 V/ns. — cdclvd1204.txt L303, L154–L156, L239–L249

**(2) Unused outputs**
- "Unused outputs can be left open without connecting any trace to the output pins." — cdclvd1204.txt L587, also L566, L789

**(3) Unused input pair**
- "For unused input, TI recommends grounding both input pins (INP, INN) using 1-kΩ resistors." — cdclvd1204.txt L700
- Contradiction: "Unused inputs and outputs can be left floating to reduce overall component cost." — cdclvd1204.txt L566

**(4) IN_SEL**
- 0 → INP0/INN0; 1 → INP1/INN1; Open → none, "The input buffers are disabled and the outputs are static." — cdclvd1204.txt L578–L584
- VIH ≥ 0.7 × VCC; VIL ≤ 0.2 × VCC; open sits at 0.5 × VCC; ±30 µA; internal 200 kΩ pull-up and 200 kΩ pull-down. — cdclvd1204.txt L232–L238, L148
- Absolute maximum: there is no IN_SEL-specific line; the one input row is "Input voltage, VI –0.2 to VCC + 0.2 V". With VCC = 2.5 V that is 2.7 V, so 3.3 V on IN_SEL or on an input is above it (my arithmetic on the printed limit). — cdclvd1204.txt L177

**(5) Inputs' absolute maximum**
- Input voltage −0.2 V to VCC + 0.2 V; output voltage −0.2 V to VCC + 0.2 V; supply −0.3 V to 2.8 V; VCC operating 2.375–2.625 V. — cdclvd1204.txt L176–L178, L200

---

## Surprises and contradictions

- AD8317 input impedance at 5.8 GHz is 110 Ω || 0.05 pF, not the ~500 Ω low-frequency value the 52.3 Ω shunt is explained with. Its Figure 22 and evaluation table also swap the C4/C5 labels (100 pF vs 0.1 µF), and the evaluation table says the internal compensation is optimized up to 3.6 GHz "when R7 is 10 kΩ" while Table 4 gives 8 kΩ.
- ADL5380 ENBL is active low (ground or open = on), but its own evaluation-board table says the device is active "when connected to VS".
- ADL5380 common mode with ADJ open: Table 1 gives VS − 1.2 V (3.8 V), Table 4 gives 3.2 V. ADJ for 4–5 GHz is not given. Rev. C dropped the outline drawing, so the exposed-pad size is not in the data sheet.
- ADL5380 single-ended example (Figure 84) uses a 25 Ω series resistor and no series capacitor on the driven pin, although the pin table says the LO pins "must be ac-coupled".
- ADL5375 at 5.8 GHz: output return loss only −7.4 dB and OP1dB 4.9 dBm, against a front-page "≤ 12 dB to 4.5 GHz"; no 5.8 GHz match is offered. LO level is given as −6 to +6 dBm in Table 1 and −6 to +7 dBm in the PLL section.
- ADL5375 evaluation board pulls DSOP up with 10 kΩ, so its output is off unless S1 grounds DSOP.
- MAX2871 register defaults are "not guaranteed upon power-up"; if they did apply, RFOUTA would come up enabled at +5 dBm (RFA_EN = 1) and MUX three-state. An unused differential output is to be tied directly to VCC_RF, not left open. Front page says −1 to +8 dBm differential power; the detailed section says −4 to +5 dBm.
- PE43711 powers up at maximum attenuation (31.75 dB) in serial mode regardless of the parallel pins; with floating pins in direct-parallel mode it comes up at minimum attenuation. The LE edge is described inconsistently (Table 6 rising edge; text high-then-low).
- PMA3-83LN+ input has an 18 nH inductor from RF-IN to ground, so the input pin is DC-grounded through it; the external input DC block is optional.
- PMA3-83MP+ is called single-supply (+8 V) but is characterized with a second voltage, Vladj = +1.7 V (115 µA); Iadj to ground gives 63 mA instead of 139 mA. Its R1 was removed from the layout (PL-706 rev A) but a hidden "R1" label remains in the data-sheet page. The feature list says "VDD operates over +5V to +8V" while the specified VDD is 7.6–8.4 V.
- SKY13317 says nothing about terminating off ports (the SKY13370 terminates its isolated port internally) and lists an 8 V "VDD" maximum with no VDD pin.
- CDCLVD1204: unused inputs are "left floating" in one paragraph and "ground both pins through 1 kΩ" in another. The description says to put VAC_REF on the unused negative input for single-ended drive, while the LVCMOS example uses a 1 k/1 k divider instead. There is no IN_SEL-specific absolute maximum, so the general VCC + 0.2 V input limit applies, and 3.3 V logic is above it.
