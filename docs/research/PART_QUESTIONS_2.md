# Part questions, second set: answers from the data sheets (2026-11-25)

Every statement below is followed by where it is printed and the words themselves. "Not stated" means the document
was searched and does not say; the search is given. Nothing here is from memory, and nothing here is a design
choice. Page numbers are the printed page numbers (they equal the PDF page in every document used).

**Documents used**

| document | version | file |
|---|---|---|
| DS925, Zynq UltraScale+ MPSoC DC and AC switching | v1.30, 9 July 2026 | `datasheets/xilinx/ds925_zynq_ultrascale_plus_dc_ac_v1.30_2026-07.pdf` |
| DS191, Zynq-7000 Z-7030/35/45/100 DC and AC switching | v1.18.1, 2 July 2018 | `datasheets/xilinx/ds191_zynq7000_z7030_z7035_z7045_z7100_dc_ac_v1.18.1_2018-07.pdf` |
| DS187, Zynq-7000 Z-7007S to Z-7020 DC and AC switching | v1.21, 1 December 2020 | `datasheets/xilinx/ds187_zynq7000_z7010_z7015_z7020_dc_ac_v1.21_2020-12.pdf` |
| UG571, UltraScale Architecture SelectIO Resources | v1.16, 14 January 2025 | `datasheets/xilinx/ug571_ultrascale_selectio_v1.16_2025-01.pdf` |
| UG471, 7 Series FPGAs SelectIO Resources | v1.10, 8 May 2018 | `datasheets/xilinx/ug471_7series_selectio_v1.10_2018-05.pdf` |
| ADL5375 | Rev. D | `datasheets/rf/adl5375.pdf`, `datasheets/txt/adl5375.txt` |
| TLV3801, TLV3802, TLV3811 | SNOSDD7C, December 2023 | `datasheets/txt/tlv3801.txt` |
| AD9251 | Rev. C | `datasheets/txt/ad9251.txt` |
| DAC80508, DAC70508, DAC60508 | SLASEL1D, August 2018 (still TI's current revision on 2026-11-25) | `datasheets/txt/dac60508.txt` |

All five AMD documents were fetched on 2026-11-25 from docs.amd.com, each marked "isLatest" there. The old links
(`https://www.xilinx.com/support/documentation/data_sheets/ds925-zynq-ultrascale-plus.pdf` and the like) answer with
a redirect to an HTML viewer page, not a PDF. The PDF itself is at
`https://docs.amd.com/api/khub/documents/<id>/content`, where `<id>` is the last part of the address the old link
redirects to (for example `https://docs.amd.com/v/u/0QG6MaFUXxeum~9JNcCOPw` for DS191). DS925 is published as a
web book, and its PDF is the attachment listed at `https://docs.amd.com/api/khub/maps/sTfrXTPA6iXT4rkhrRi7qg/attachments`.

## 1. Xilinx LVDS output drivers

### 1.1 Output levels and the load they are specified into

Every figure is specified into one load: a 100 ohm resistor across the pair ("RT = 100Ω across Q and Q signals").
No other load, and no common-mode load, appears in any of the tables.

| device family, standard, bank | VCCO min / typ / max (V) | VODIFF min / typ / max (mV) | VOCM min / typ / max (V) | VOH max, VOL min (V) | where |
|---|---|---|---|---|---|
| Zynq UltraScale+, LVDS, HP | 1.710 / 1.800 / 1.890 | 247 / 350 / 454 | 1.000 / 1.250 / 1.425 | not given | DS925 Table 24, p. 23 |
| Zynq UltraScale+, LVDS_25, HD | 2.375 / 2.500 / 2.625 | no output rows | no output rows | no output rows | DS925 Table 23, p. 23 |
| Zynq-7000 Z-7030 to Z-7100, LVDS, HP | 1.710 / 1.800 / 1.890 | 247 / 350 / 600 | 1.000 / 1.250 / 1.425 | 1.675, 0.825 | DS191 Table 15, p. 14 |
| Zynq-7000 Z-7030 to Z-7100, LVDS_25, HR | 2.375 / 2.500 / 2.625 | 247 / 350 / 600 | 1.000 / 1.250 / 1.425 | 1.675, 0.700 | DS191 Table 14, p. 14 |
| Zynq-7000 Z-7010/15/20, LVDS_25, HR | 2.375 / 2.5 / 2.625 | 247 / 350 / 600 | 1.00 / 1.25 / 1.425 | 1.675, 0.700 | DS187 Table 13, p. 12 |

The UltraScale+ output rows carry a condition: "VOCM and VODIFF values are for LVDS_PRE_EMPHASIS = FALSE" (DS925
Table 24, note 2). **On Zynq UltraScale+ the 2.5 V standard cannot drive at all**: "LVDS_25 in HD I/O banks supports
inputs only" (DS925 Table 23, note 1), Table 23 has input rows only, and DS925 knows no other bank for it ("The
LVDS_25 standard is available in the HD I/O banks", p. 23; the letters "HR" do not occur in DS925). UG571 says the
same of HD banks: "True
differential standards, like LVDS_25, can only function as an input buffer" (p. 340), and its feature table lists
"Internal differential termination (DIFF_TERM) Not supported" with the note "Does not support differential
termination or LVDS/SUB_LVDS outputs. These features are supported in high-performance I/O (HP I/O) banks available
in the same device" (Table 3-1, pp. 339 to 340). DS187 has no LVDS (1.8 V) table: it names only HR banks ("3.3V and
2.5V standards are only supported in HR I/O banks", Table 10 note 2, p. 11; the words "HP I/O" do not occur in it).

### 1.2 What the guides say about the driver

**Current mode.** "With the use of an LVDS current-mode driver in the IOBs and the optional internal differential
termination feature, the need for external source termination in point-to-point applications is eliminated" (UG471
p. 91 and UG571 p. 121, "LVDS and LVDS_25"); "The LVDS transmitter does not require any external termination" and
"LVDS current-mode drivers are a true current source and produce the proper (EIA/TIA compliant) LVDS signal"
(UG571 p. 121, "Transmitter Termination"; UG471 p. 91 has the same two sentences with "7 series FPGA" before
"LVDS").

**Output impedance.** Not stated as a number in any of the five documents (searched the guides for "impedance",
"source termination", "current-mode"). What UG571 does say, and UG471 does not, is that an UltraScale LVDS driver
carries the 100 ohm on-chip termination across its own pins: "The internal differential termination (100Ω) is
turned on in the driver and bidirectional modes of operation (default) for these I/O standards: LVDS, LVDS_25, ..."
with Table 1-76 giving, for OBUFDS when driving, "Internal differential termination is ON" (UG571 p. 132). For the
bidirectional buffer it adds "a fixed impedance structure optimized to 100Ω differential" (UG571 Table 1-78 note 5,
p. 141). For 7 series the only like statement is about bidirectional use in HR banks: "For HR I/O banks in
bidirectional configuration, internal differential termination is always used" (UG471 p. 93; Table 1-56 note 3,
p. 103).

**A common-mode load.** Not stated. Every occurrence of "common mode" or "common-mode" in UG471 and UG571 concerns
inputs (VICM, AC coupling, bias networks). The data sheets give VOCM only into the 100 ohm differential load of 1.1.

**Tying several outputs together.** Not stated for LVDS or LVDS_25 (searched both guides for "parallel", "tied
together", "multiple drivers", "multipoint", "multi-drop", "bus"). The nearest statements: LVDS "is intended for
point-to-point applications"; for buses the guides point to BLVDS_25, whose buffer "does not use the LVDS
current-mode driver, instead, it uses complementary single-ended differential drivers. Therefore, source termination
is required" (UG471 p. 96; UG571 p. 128); and the bidirectional LVDS configurations "are intended to only be used in
point-to-point transmissions that do not have turn around timing requirements. Use BLVDS_25 for bus structures"
(UG571 Table 1-78 note 5, p. 141).

**3-stating an LVDS output.** A 3-state differential output buffer exists and is allowed for these standards:
"OBUFTDS (differential 3-state output buffer)" (UG471 pp. 34 and 46; UG571 pp. 40 and 56), and UG471's LVDS
attribute table is headed "OBUFDS or OBUFTDS" (Table 1-44, p. 92); for the bidirectional buffer, "A logic High on
the T pin disables the output buffer" (UG471 p. 41). On UltraScale a 3-stated LVDS output keeps its on-chip
termination: Table 1-76 gives, for OBUFTDS in the column "3-state/Receiving", "Internal differential termination is
ON", and for
IOBUFDS "Internal differential termination is ON, irrespective of the DIFF_TERM or DIFF_TERM_ADV attributes"
(UG571 p. 132). UG471 has no such table: what a 3-stated 7 series LVDS output presents is not stated, apart from the
HR bidirectional sentence quoted above. One more way an LVDS_25 output goes off: "If the voltage exceeds 2.85V, the
outputs will be in a high-Z state" (UG471 Table 1-55 note 2, p. 100; UG571 Table 1-77 note 5, p. 136: "the outputs
are 3-stated").

### 1.3 The VCCO an LVDS output needs

Yes, a particular one on each bank type. "The LVDS I/O standard is only available in the HP I/O banks. It requires
a VCCO to be powered at 1.8V for outputs and for inputs when the optional internal differential termination is
implemented" and "The LVDS_25 I/O standard is only available in the HR I/O banks. It requires a VCCO to be powered
at 2.5V for outputs and for inputs when the optional internal differential termination is implemented" (UG471
p. 91; UG571 p. 121 in nearly the same words). The tables of requirements agree: LVDS, HP, output 1.8, input
"1.8(1)", input with DIFF_TERM 1.8; LVDS_25, HR, output "2.5(2)", input "2.5(1)", input with DIFF_TERM 2.5 (UG471
Table 1-55, p. 99; UG571 Table 1-77, pp. 135 to 136). The limits are the VCCO rows of 1.1.

Inputs alone are freer: "It is acceptable to have differential inputs such as LVDS and LVDS_25 in I/O banks that are
powered at voltage levels other than the nominal voltages required for the outputs of those standards (1.8V for LVDS
outputs, and 2.5V for LVDS_25 outputs)", provided "The optional internal differential termination is not used" and
the pins stay within the VIN and VIDIFF limits (UG471 pp. 92 to 93; UG571 p. 124). So the on-chip termination, like
the output, works only at the standard's own VCCO: "The VCCO of the I/O bank must be connected to 1.8V for LVDS, and
2.5V for the other differential I/O standards to provide 100Ω of effective differential termination" (UG471 p. 49).

### 1.4 LVDS outputs and terminated LVDS inputs in one bank

Allowed by the stated rule; no sentence names this pair. The rule: "Combining input standards and output standards.
Input standards and output standards with the same VCCO requirement can be combined in the same bank. Compatible
example: LVDS_25 output and LVCMOS25 input" (UG471 p. 97, rule 3; UG571 p. 133, rule 3). An LVDS output and an LVDS
input with DIFF_TERM have the same requirement, 1.8 V in an HP bank and 2.5 V in an HR bank (1.3), and "The
implementation tools enforce these design rules" (UG471 p. 97; UG571 p. 134).

UltraScale adds a limit on the outputs themselves: "Only one true differential output I/O standard can be used in
HP I/O banks. LVDS with LVDS_PRE_EMPHASIS = FALSE (default) and LVDS with LVDS_PRE_EMPHASIS = TRUE are considered as
two different true-differential output standards and cannot be combined within the same HP I/O bank", and "Only two
true differential output I/O standards can be combined in HR I/O banks" (UG571 p. 133). Pre-emphasis is also "only
supported in AC coupled applications" (UG571 Table 1-55 note 4, p. 123). On Zynq UltraScale+ the HD banks offer
neither LVDS outputs nor on-chip differential termination (1.1).

## 2. ADL5375-05: a baseband bias other than 500 mV

**Range.** The 500 mV is a recommended level, and the specification table allows it to move within a window: "The
input bias level can vary as long as the voltages on the individual IBBP, IBBN, QBBP, and QBBN pins remain within
the specified absolute voltage level" (Table 1, endnote 1, p. 6). That window, "Absolute Voltage Level, On Pin IBBP,
Pin IBBN, Pin QBBP, Pin QBBN", is 0 V minimum and 1 V maximum for the ADL5375-05 (1 V to 2 V for the -15) (Table 1,
p. 6); the absolute maximum rating of the same pins is "0 V to 2 V" (Table 2, p. 7). The window is on each pin, so
it bounds bias plus signal swing together. The inputs "are not self-biased and have to be externally biased"
(Table 3, p. 8).

**Graphs and effects.** There is no graph of anything against bias level: every -05 curve is taken at "500 mV dc
bias" (heading of the typical performance pages, p. 9), and no figure caption has the bias level as its axis (the
-05 curves, Figures 3 to 27, are against LO frequency, temperature, baseband differential input level, LO amplitude
and baseband frequency, plus noise-floor distributions and the DSOP isolation plot). The text gives one general
sentence and one specific one. General: "The dc common-mode voltage at the baseband
inputs sets the currents in the two mixer cores. Varying the baseband common-mode voltage influences the current in
the mixer and affects overall modulator performance. The recommended dc voltage for the baseband common-mode voltage
is 500 mV dc for the ADL5375-05" (Theory of Operation, V-to-I Converter, p. 19). Specific: "the carrier feedthrough
is not affected by the dc bias levels (also called the common-mode level) on the I and Q inputs. A differential
offset voltage must be applied" (Carrier Feedthrough Nulling, p. 22). On sideband suppression against bias, and on
linearity (OIP3, OIP2, P1dB) against bias: not stated beyond "affects overall modulator performance".

**Input capacitance.** Not stated (searched for "capacitance" and "pF": only external capacitors). What Table 1
gives for the baseband pins (p. 6): "Differential Input Impedance" 60 kΩ (-05; 100 kΩ for the -15); "Input Bias
Current, Current sourcing from each baseband input" 41 µA (-05); "Input Offset Current" 0.1 µA; "Bandwidth (0.1 dB),
LO = 1900 MHz, baseband input = 500 mV p-p sine wave" 95 MHz (-05). Page 1 gives "IQ 3dB bandwidth: ≥ 750 MHz".

## 3. TLV3801 on split supplies

**Pins and what the output is referred to.** DSG WSON-8 (Figure 5-1 and Table 5-1, p. 3): OUT- 1, GND 2, VEE 3,
IN- 4, IN+ 5, VCC 6 and 7, OUT+ 8; VEE is the "Negative power supply (If using single supply, connect to GND)".
Table 5-1 has no row for the TLV3801's thermal pad (the TLV3802's table says "Thermal Pad: Connect directly to VEE",
Table 5-2, p. 4). The input stage runs from VCC to VEE and the output stage from VCC to GND: "this allows the input
to be referenced from either single or split supply (VCC and VEE) while the output is referenced from ground (VCC
and GND)" (7.3, p. 14); "an output common-mode voltage of 1.25 V above GND" (7.4.2, p. 15); "The output logic level
is independent of the VCC and VEE levels" (8.3, p. 21). VOCM is 1.125 / 1.25 / 1.375 V for "VCC - GND ≥ 2.6 V" and
0.92 / 1.2 / 1.29 V for "VCC - GND < 2.6 V" (6.5, p. 7). Ranges: "Split supply operation: VCC – VEE with VEE < GND
(WSON)" 2.7 V to 5.25 V, and "Split supply operation: VCC – GND with VEE < GND (WSON)" 2.4 V to 5.25 V (6.4, p. 5);
absolute maximum "Supply voltage: (VCC – VEE) and (VCC – GND)" 5.5 V, with the note "VEE less than or equal to GND"
(6.1, p. 5).

**Sequencing.** Not stated (searched for "sequenc", "power-up", "power up", "ramp"). The only condition given is
that the part "is operational on the condition that both the input supply voltage (VCC - VEE) is greater than or
equal to 2.7 V and the output supply voltage (VCC - GND) is greater than or equal to 2.4 V" (7.4, p. 14).

**Inputs.** Absolute maximum: "Input pins (IN+, IN–) from VEE (WSON)" from "VEE – 0.3" to "VCC + 0.3" V, with the
note "Input terminals are diode-clamped to VEE and VCC"; "Current into input pins (IN+, IN–)" –10 mA to 10 mA (6.1,
p. 5). Working range: "Input voltage range (WSON)" from "VEE + 1.5" to "VCC + 0.1" V, and "Differential Input
voltage range" –1.5 V to +1.5 V (6.4, p. 5).

**Outside the common-mode range but inside the absolute maximum: not stated.** The words "phase reversal" or
"inversion" do not
occur, and every curve against common mode (Figures 6-5 to 6-8, 6-11 to 6-14, 6-21, 6-22, pp. 10 to 13) starts at
1.5 V. The sheet says only that the input stage is "capable of operating between 1.5 V above VEE ... and 0.1 V above
VCC" (7.4.1, p. 14), that above a differential of two diode drops "the input bias current increases" through the two
50 ohm resistors, "Input Current = [(VIN+ - VIN-) - 2 × VF] / (2 × 50)", and that "To avoid damaging the inputs when
exceeding the recommended input voltage range, an external resistor should be used to limit the current ... to less
than 10 mA" (7.4.1, p. 15).

**Bias current and capacitance.** "IB Input bias current", TA = –40 °C to +125 °C: –10 µA minimum, 2 µA typical,
10 µA maximum; "IOS Input offset current": –4, ±0.1, 4 µA; "CIC Input capacitance, common mode": 1 pF typical (6.5,
p. 7; the table's conditions are "VCC = 3.3 V, VEE = GND = 0, VCM = 2.5 V at TA = 25°C"). A differential input
capacitance is not given.

## 4. AD9251: outputs when off, and running without SPI

**PDWN high.** "During power-down, the output drivers are placed in a high impedance state" and the ADC "typically
dissipates 2.2 mW" (Power Dissipation and Standby Mode, p. 26); "During power-down, the output buffers go into a high
impedance state" (Theory of Operation, p. 20). The DCO pins are not named separately in either sentence. **OEB
high.** "If the OEB pin is high, the output data drivers and DCOs are placed in a high impedance state. This OEB
function is not intended for rapid access to the data bus" (Digital Output Enable Function, p. 27); pin 47: "Enable
Channel A and Channel B digital outputs if low, tristate outputs if high. 30 kΩ internal pull-down" (Table 8, p. 11).
**DRVDD at 0 V with AVDD on: not stated** (searched for "sequenc" and every "DRVDD" sentence). What bears on it: the
control pins are tied to DRVDD's level, "PDWN is referenced to the digital output driver supply (DRVDD) and should
not exceed that supply voltage" (p. 26; the same for OEB, p. 27), and the absolute maximum of CSB, SCLK/DFS,
SDIO/DCS, OEB, PDWN, the data outputs and the DCOs is "−0.3 V to DRVDD + 0.3 V" (Table 6, p. 10).

**Without SPI.** "In this mode, connect the CSB chip select to AVDD, which disables the serial port interface", and
"the SDIO/DCS pin, the SCLK/DFS pin, the OEB pin, and the PDWN pin serve as standalone CMOS-compatible control pins"
(Configuration Without the SPI, p. 30). Table 14 (p. 30): SDIO/DCS at "AVDD (default)" gives "Duty cycle stabilizer
enabled", at AGND disabled; SCLK/DFS at AVDD gives "Twos complement enabled", at "AGND (default)" "Offset binary
enabled"; OEB at AVDD "Outputs in high impedance", "AGND (default)" enabled; PDWN at AVDD "Chip in power-down or
standby", "AGND (default)" normal. The defaults are the internal 30 kΩ resistors: pull-up on SDIO/DCS "in non-SPI
(DCS) mode", pull-down on SCLK/DFS, OEB and PDWN, pull-up on CSB (Table 8, pp. 11 to 12). **The sheet contradicts
itself on the strap level:** Table 11 (p. 27) heads the same choices "AGND" and "DRVDD", Table 14 says "AVDD", and
the rating of these pins is DRVDD + 0.3 V (Table 6); the two agree only when DRVDD equals AVDD. The straps are
read at power-on: "When the pins are strapped to AVDD or ground during device power-on, they are associated with a
specific function" (p. 30).

**Interleaved mode.** It is an SPI setting only: register 0x14 bit 5, "Output mux enable (interleaved)" (Table 16,
p. 33); no pin selects it. Figure 3 shows the result on the channel A pins alone: "CMOS Interleaved Output Timing,
Output as Appears on Channel A Output Pins", with "CH A, CH B, CH A, CH B ..." samples N–9, N–9, N–8, N–8 (p. 8).
**What then appears on the channel B pins: not stated**; the text says only that "Output data can also be
multiplexed onto a single output bus to reduce the total number of traces required" (p. 27). Related registers:
0x14 bit 4 "Output disable (local)", per channel, and 0x2E "Output assign", "0 = ADC A, 1 = ADC B (local)" (Table
16, pp. 33 to 34).

## 5. DAC60508

**Daisy chain and SDO.** Yes: "By connecting the SDO output of the first device to the SDI input of the next device
in the chain, a multiple-device interface is constructed. Each device in the system requires 24 clock pulses. As a
result the total number of clock cycles must be equal to 24 × N ... When the serial transfer to all devices is
complete the CS signal is taken high. This action transfers the data from the ... shift registers to the internal
registers of each device" (8.4.2, p. 25); Figure 64 (p. 26) draws three devices, each with SDI, SDO, SCLK and CS.
Reading and daisy-chaining are slower than writing: the maximum SCLK frequency is 50 MHz for a write, but 12 MHz
(VIO 1.7 V to 2.7 V) or 18 MHz (VIO 2.7 V to 5.5 V) under "READ AND DAISY CHAIN OPERATION, FSDO = 0", and 20 MHz or
25 MHz with FSDO = 1 (Table 7, p. 28). With CS high, "the SCLK and SDI signals are blocked and the SDO pin is in a
Hi-Z state" (8.4.1, p. 25); the DSDO bit is the "Disable SDO bit. When 1, SDO is always tri-stated. When 0, SDO is
driven while CS is low, and tri-stated while CS is high" (Table 12, p. 33). SDO is
push-pull unless ALM-EN makes the pin an "active-low, open-drain, alarm pin" needing "An external 10 kΩ pullup
resistor to VIO" (Table 12). On the C versions pin 15 is CLR and there is no SDO (Device Comparison Table, p. 4).

**Power-up of the Z version.** "The default value for all DACs in the DACx0508Z devices is zero-code ... Each DAC
channel remains at the power-up voltage until a valid command is written to it", and communication "is valid only
after a 250 µs power-on-reset delay" (8.3.3.1, p. 24). All channels and the internal reference are on: "At power-up
all output channels and the device internal referece are active by defaul" (8.4.4, p. 27). The buffer gain defaults
to 1 on the Z: BUFFx-GAIN cleared is the "Default value for the DACx0508Z devices" (Table 13, p. 34). The default of
the reference divider is not clear from the sheet: the transfer-function text says "DIV = 1 or 2 as set by the
REF-DIV bit in the GAIN register. Set to 1 by default" (8.3.1.1, p. 21), the register table gives REFDIV-EN a reset
value of "0/1" without saying which device has which (Table 13), and the combination ÷1 with ×1 is the one Table 1
calls "Not recommended" (p. 22). Zero code is 0 V whatever the divider ("Zero-code error" 0.5 mV typical, 1.5 mV
maximum, p. 7); "Power-up glitch magnitude" 25 mV typical (p. 8).

**Span on the internal 2.5 V reference.** The span is CODE / 2^n × VREF / DIV × GAIN (Equation 1, p. 21), with these
rows (Electrical Characteristics, "Voltage range", p. 8; Table 1, p. 22, agrees): "Gain = 2 (BUFF-GAIN = 1,
REF-DIV = 0)" 0 to "2 × VREF"; "Gain = 1 (BUFF-GAIN = 1, REF-DIV = 1)" 0 to "VREF"; "Gain = ½ (BUFF-GAIN = 0,
REF-DIV = 1)" 0 to "½ × VREF". The divider setting is not free: the reference must fit under VDD. The VREFIN rows
of the Recommended Operating Conditions (7.3, p. 6) are, for "VDD = 2.7 V to 3.3 V": "Reference divider disabled"
1.2 V to "(VDD – 0.2)/2", "Reference divider enabled" 2.4 V to "VDD – 0.2"; and for "VDD = 3.3 V to 5.5 V":
disabled 1.2 V to "VDD/2", enabled 2.4 V to "VDD".

Applied to the 2.5 V reference (arithmetic on those rows, not a statement of the sheet): **at VDD = 3.3 V the
divider must be enabled**, because 2.5 V is above the divider-disabled limit (1.55 V or 1.65 V, by whichever of the
two rows is read at exactly 3.3 V) and within the enabled one (3.1 V or 3.3 V); so REF-DIV = 1, and the span is 0 to
2.5 V with BUFF-GAIN = 1 or 0 to 1.25 V with BUFF-GAIN = 0. **At VDD = 5 V** the divider may be off (2.5 V equals
VDD/2 exactly, the limit of the row), giving 0 to 5 V with BUFF-GAIN = 1, less the output headroom; or on, giving 0
to 2.5 V or 0 to 1.25 V. "Output voltage headroom ... to GND or VDD": 0.15 V at ±5 mA, 0.3 V at ±10 mA, 0.5 V at
±20 mA (minimum column, p. 8). A wrong divider setting does not just clip: "Improper configuration of the reference
divider issues a reference alarm condition. In this case, the reference buffer is shut down, and all the DAC outputs
go to 0 V" (8.3.2.1, p. 23).

**The REF pin.** "When using internal reference, this is the reference output voltage pin (default)" (Pin
Functions, p. 5); "The internal reference is externally available at the REF pin. A minimum 150 nF capacitor is
recommended between the reference output and GND for noise filtering" (8.3.2, p. 23). It may be loaded, within the
Internal Reference rows of p. 9: "Reference load current" ±5 mA (printed in the typical column); "Reference load
regulation", "Source and sink", 100 µV/mA; "Reference output impedance" 0.1 Ω; "Reference output voltage, VREFOUT"
2.495 / 2.5 / 2.505 V at "TA = 25°C"; "Reference output drift" for the "DAC70508 and DAC60508" 5 typical, 8 maximum
ppm/°C. No maximum capacitive load on REF is given; the noise-density row is taken with "REFLOAD = 10 nF".
