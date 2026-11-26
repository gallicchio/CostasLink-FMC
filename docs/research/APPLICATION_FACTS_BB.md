# Application facts, batch BB: answers from the data sheets and the KiCad 10 library (2026-11-25)

Reading and transcription only; nothing here is a design choice. Every answer carries its source:

- `part.txt:N` is line N of `datasheets/txt/part.txt` (the text extraction of the data sheet).
- "read from the figure on page N" means the PDF page N of `datasheets/{rf,ti}/part.pdf`, looked at as an image
  because the text extraction lost the drawing.
- KiCad pad data are read from `~/.local/kicad10/AppDir/share/kicad/footprints/<Library>.pretty/<Name>.kicad_mod`.
  KiCad coordinates are in mm with +y downward (pin 1 at negative y is the top of the top view).
- "Not stated" means the document was searched and does not say. Where I did arithmetic on stated numbers, it is
  marked "(arithmetic)"; it is not a data sheet statement.

Documents: AD9251 Rev. C; TLV3801/2/11 SNOSDD7C (Dec 2023); DAC80508/70508/60508 SLASEL1D (Aug 2018); ADS795x
SLAS605C (Jul 2018); TCA6408A SCPS192E (Jan 2023); DAC8551 SLAS429E (Jun 2017); OPA388/2388/4388 SBOS777D (Jul 2020);
THS4541 SLOS375B (Feb 2024); AD8317 Rev. D; ADL5380 Rev. C; ADL5375 Rev. D; LMG1025-Q1 SNOSD74C (Dec 2024);
TPS25947 SLVSFC9C (May 2026); TPS7A94 SBVS336C; SKY13351-378LF 201132I; SKY13370-374LF 201408G; SKY13317-373LF 200914L;
HCI TC32H4 (tcxo25.pdf); SCTF SX3V25.000B20100F30TNN spec SCTF2022LC926 (vcxo25.pdf); Mini-Circuits DQ1225 Rev. P;
Maxim/ADI 21-0140 Rev. AM; pSemi PE43711 DOC-84940-8.01.

---

## AD9251 (the -80 grade; `ad9251.txt`, Rev. C)

**(1) Absolute maximum of SCLK/DFS, SDIO/DCS, CSB, OEB, PDWN, SYNC; can 3.3 V logic drive them at DRVDD = 1.8 V?**
- Every one of these pins is rated "to AGND" from "−0.3 V to DRVDD + 0.3 V": SYNC `ad9251.txt:461`, CSB `:469`,
  SCLK/DFS `:470`, SDIO/DCS `:472`, OEB `:474`, PDWN `:476` (also D0–D13 and DCO, `:478`, `:480`). DRVDD itself is
  "−0.3 V to +3.9 V" to AGND `:458`.
- With DRVDD = 1.8 V the limit is 2.1 V (arithmetic), so a 3.3 V logic high exceeds the absolute maximum.
- The text says it twice more: "PDWN is referenced to the digital output driver supply (DRVDD) and should not exceed
  that supply voltage" `:1791`–`:1795`; "OEB is referenced to the digital output driver supply (DRVDD) and should not
  exceed that supply voltage" `:1816`–`:1818`.
- Figure 33 (SCLK/DFS, SYNC, OEB, PDWN) shows clamp diodes from the pin to DRVDD and to ground, a 350 Ω series
  resistor and a 30 kΩ pull-down; Figure 35 (CSB) shows clamp diodes to DRVDD and ground and a 30 kΩ pull-up to
  **AVDD**; Figure 31 (SDIO/DCS) shows switched 30 kΩ resistors to AVDD and to ground (read from the figures on
  pages 18 and 19).
- DRVDD may be 1.7 V to 3.6 V `:191` (AVDD 1.7 V to 1.9 V, `:190`).

**(2) Logic input thresholds (Table 3, stated at "DRVDD = 1.8 V" `:272`)**
- SCLK/DFS, SYNC, PDWN: VIH 1.2 V min to DRVDD + 0.3 V max; VIL 0 to 0.8 V; "Internal 30 kΩ pull-down"
  `:287`–`:293`, `:319`–`:320`.
- CSB: VIH 1.2 V to DRVDD + 0.3 V; VIL 0 to 0.8 V; low-level input current 40 to 135 µA; "Internal 30 kΩ pull-up"
  `:294`–`:300`, `:321`–`:322`.
- SDIO/DCS: VIH 1.2 V to DRVDD + 0.3 V; VIL 0 to 0.8 V; low-level input current 40 to 130 µA; 5 pF `:301`–`:307`.
  The pin table says "30 kΩ internal pull-down in SPI mode" and "30 kΩ internal pull-up in non-SPI (DCS) mode"
  `:582`–`:585`, while the Table 3 footnote calls it a pull-up `:321`–`:322`.
- OEB has no row in Table 3: its thresholds are not stated. Pin table: "30 kΩ internal pull-down" `:592`–`:593`.
- Thresholds at other DRVDD values: not stated.

**(3) Clock input from a single-ended CMOS oscillator**
- Text: "In some applications, it may be acceptable to drive the sample clock inputs with a single-ended 1.8 V CMOS
  signal. In such applications, drive the CLK+ pin directly from a CMOS gate, and bypass the CLK− pin to ground with
  a 0.1 μF capacitor (see Figure 54)." `:1669`–`:1673`.
- Figure 54, "Single-Ended 1.8 V CMOS Input Clock (Up to 200 MHz)": the CMOS driver output goes through an
  "OPTIONAL 100Ω" series resistor and a **0.1 µF series capacitor** to CLK+; CLK− has 0.1 µF to ground; the driver's
  input has a 0.1 µF coupling cap, a 1 kΩ/1 kΩ divider to VCC and a 50 Ω termination marked "50Ω RESISTOR IS
  OPTIONAL" (read from the figure on page 25; the text extraction garbles that footnote as "150Ω", `:1689`).
- "These pins are biased internally (see Figure 49) and require no external bias" `:1584`–`:1588`; internal
  common-mode bias 0.9 V `:280`; input resistance 8/10/12 kΩ, capacitance 4 pF `:285`–`:286`; Figure 30 shows
  15 kΩ from each pin to a 0.9 V node `:1148`–`:1172`.
- Allowed levels: differential input voltage 0.2 V p-p min to 3.6 V p-p max `:281`; input voltage range
  "GND − 0.3" to "AVDD + 0.2" V `:282`; absolute maximum CLK+, CLK− to AGND "−0.3 V to AVDD + 0.2 V" `:460`.
  Pin table: "PECL, LVDS, or 1.8 V CMOS inputs" `:572`.
- Other limits: input clock rate 625 MHz max `:335`; conversion rate 3 to 80 MSPS for the -80 `:336`; the duty
  cycle stabilizer "does not function for clock rates less than 20 MHz, nominally" `:1672`–`:1675`.
- Whether a 3.3 V CMOS swing may be ac-coupled into CLK+: not stated. (Arithmetic only: a 3.3 V p-p swing
  ac-coupled about the 0.9 V bias would reach about −0.75 V and +2.55 V, outside the stated −0.3 V / AVDD + 0.2 V.)

**(4) SENSE, VREF, VCM, RBIAS for the internal 1.0 V reference and 2 V p-p span**
- SENSE: "If SENSE is grounded, the reference amplifier switch is connected to the internal resistor divider ...
  setting VREF to 1.0 V" `:1480`–`:1483`; Table 10: SENSE at "AGND to 0.2" V gives "1.0 internal" and a 2.0 V p-p
  span; SENSE at AVDD selects the external reference `:1519`–`:1522`, `:1560`–`:1561`.
- VREF: "decoupled to ground with a low ESR, 1.0 μF capacitor in parallel with a low ESR, 0.1 μF ceramic
  capacitor" `:2305`–`:2308` (Figure 46 shows the same 1.0 µF and 0.1 µF, `:1501`–`:1503`). Internal reference
  0.981/0.993/1.005 V `:178`; an external reference "must be limited to a maximum of 1.0 V" `:1571`–`:1573`.
- VCM: "must be decoupled to ground by a 0.1 µF capacitor" `:1321`–`:1324`; also `:2297`–`:2299`.
- RBIAS: "Connect to 10 kΩ (1% tolerance) resistor to ground" `:609`; "should have at least a 1% tolerance"
  `:2301`–`:2304`.

**(5) Analog input common mode and structure**
- Structure: "a differential switched-capacitor circuit" `:1243`–`:1245`, Figure 38; input capacitance 6 pF
  `:184`; span 2 V p-p at VREF = 1.0 V `:183`; absolute maximum VIN± to AGND "−0.3 V to AVDD + 0.2 V" `:459`.
- "The analog inputs of the AD9251 are not internally dc-biased. Therefore, in ac-coupled applications, the user
  must provide a dc bias externally. Setting the device so that VCM = AVDD/2 is recommended for optimum
  performance, but the device can function over a wider range with reasonable performance, as shown in Figure 39
  and Figure 40." `:1306`–`:1315`.
- Input common-mode voltage 0.9 V typ; input common-mode range 0.5 V min to 1.3 V max `:185`–`:186`; Figures 39 and
  40 plot SNR/SFDR from 0.5 V to 1.3 V `:1351`–`:1382`.
- DC coupling from a driver: "The output common-mode voltage of the ADA4938-2 is easily set with the VCM pin of the
  AD9251 (see Figure 41)" `:1305`–`:1308`. Suggested RC (Table 9): 0–70 MHz, 33 Ω series each, 22 pF differential;
  70–200 MHz, 125 Ω, open `:1383`–`:1388`.

**(6) Channel-multiplexed (interleaved) output**
- Register 0x14 "Output mode", bit 5 "Output mux enable (interleaved)"; default 0x00 `:2176`–`:2181` (column
  placement confirmed from the table on page 33). No pin selects it.
- Pins: Figure 3 is titled "CMOS Interleaved Output Timing, Output as Appears on Channel A Output Pins" and shows
  "CH A N−9, CH B N−9, CH A N−8 ..." on those pins `:422`–`:428`. The text does not otherwise say which pins carry
  the data or what channel B's pins do. Related: 0x14 bit 4 "Output disable (local)" `:2176`–`:2177`; 0x2E "Output
  assign, 0 = ADC A, 1 = ADC B (local)", defaults Ch A = 0x00, Ch B = 0x01 `:2232`–`:2235`.
- Registers 0x08 to 0x18 are shadowed: writes take effect only after writing 0x01 to 0xFF `:2050`–`:2056`.

**(7) SPI**
- Three pins, SCLK, SDIO, CSB; "SDIO ... is a dual-purpose pin that allows data to be sent and read" `:1924`–`:1931`,
  Table 13 `:1933`–`:1948`. (The overview calls it "a 3-bit SPI-compatible serial interface" `:1263`.)
- SDIO direction: "The SDIO pin is bidirectional, functioning as an input during write phases and as an output
  during readback." `:1990`–`:1994`; "If the instruction is a readback operation, performing a readback causes the
  serial data input/output (SDIO) pin to change direction from an input to an output at the appropriate point in
  the serial frame." `:1938`–`:1943`. tEN_SDIO 10 ns after SCLK falling edge, tDIS_SDIO 10 ns after SCLK rising
  edge `:373`–`:376`.
- Write-only use: not stated as such (the only output phase described is readback).
- Framing: 16-bit instruction (R/W, W1, W0, A12–A0) then data in 8-bit words `:1922`–`:1931`, `:1967`; data
  setup/hold to the rising edge of SCLK, 2 ns each; SCLK period 40 ns min `:366`–`:368`; MSB first by default
  `:1945`–`:1947`. SDIO has a 30 kΩ pull-down in SPI mode that register 0x101 bit 0 can disable `:2267`–`:2270`.
- "When CSB is tied high, SPI functions are placed in high impedance mode. This mode turns on any SPI pin secondary
  functions." `:1919`–`:1921`. "The SPI port should not be active during periods when the full dynamic performance
  of the converter is required" `:2000`–`:2009`.

**(8) Power-up output format; do DCS/DFS straps apply with SPI?**
- Register 0x14 default 0x00 `:2176`–`:2181`: bits 1:0 = 00 = offset binary; bits 7:6 = 00 = "3.3 V CMOS"
  (10 = 1.8 V CMOS). 0x15 OUTPUT_ADJUST default 0x22 `:2182`–`:2188`; 0x09 (duty cycle stabilize) default 0x00
  `:2136`–`:2138`; 0x08 default 0x80 (bit 7 "External power-down enable") `:2129`–`:2135`; 0x101 default 0x88
  (bit 7 "Enable OEB Pin 47", "Normally set high") `:2242`–`:2254`.
- Straps: "SDIO/DCS and SCLK/DFS serve a dual function when the SPI is not being used. When the pins are strapped to
  AVDD or ground during device power-on, they are associated with a specific function." `:2011`–`:2014`. "In this
  mode, connect the CSB chip select to AVDD, which disables the serial port interface." `:2025`–`:2026`. Data
  format by pin "when operating in the external pin mode"; by SPI "offset binary, twos complement, or gray code"
  `:1828`–`:1834`.
- Inconsistency in the sheet: Table 11 gives the strap levels as AGND/DRVDD (`:1836`–`:1842`), Table 14 as
  AGND/AVDD (`:1983`–`:1998`). Pin-mode defaults: DFS offset binary, DCS enabled `:1840`–`:1842`.

**(9) Package and KiCad footprint**
- 64-lead LFCSP, "9 mm × 9 mm Body and 0.75 mm Package Height (CP-64-17)", MO-220-WMMD `:2367`–`:2371`. From the
  drawing (confirmed on page 36): body 8.90/9.00/9.10 SQ, pitch 0.50 BSC, terminal width 0.18/0.25/0.30, terminal
  length 0.35/0.40/0.45, **exposed pad 6.10/6.20/6.30 SQ**, 7.50 REF, 0.20 MIN terminal-to-pad `:2329`–`:2363`.
  No land pattern is given. "The exposed paddle is the only ground connection for the chip" `:456`–`:457`, `:571`.
- KiCad: no 9×9 mm, 64-pin footprint has a 6.2 mm pad. Package_DFN_QFN and Package_CSP offer EPs of 3.4, 3.8, 4.1,
  4.25, 4.35, 4.7, 5.2, 5.21, 5.4, 5.45, 5.7, 6.0, 7.15, 7.25, 7.3, 7.35, 7.5, 7.65 mm.
  - Nearest: `Package_DFN_QFN:QFN-64-1EP_9x9mm_P0.5mm_EP6x6mm` (from TI TUSB8041): 64 pads 0.875 × 0.25 mm,
    centres at ±4.4375 (outer edge 4.875, inner edge 4.0 from centre), EP 6.0 × 6.0, pitch 0.5, pin 1 at
    (−4.4375, −3.75). Difference: EP 6.0 vs package 6.2 nom (6.1–6.3).
  - ADI's own family: `Package_CSP:LFCSP-64-1EP_9x9mm_P0.5mm_EP5.21x5.21mm` (cites ADI CP-64-7): pads
    0.825 × 0.25 at ±4.4375, EP 5.21. Does not match CP-64-17's 6.2 mm pad.
  - (Arithmetic) package: pad edge at 3.10 from centre, terminal inner end at 4.10 nom; the 6x6 footprint's EP
    edge is at 3.00 and pad inner edge at 4.00.

---

## TLV3801 (`tlv3801.txt`, SNOSDD7C)

**(1) Thermal pad connection**
- TLV3801 (DSG, WSON-8): Table 5-1 has no thermal-pad row `tlv3801.txt:162`–`:175` (confirmed on page 3). **For
  the TLV3801 the pad's connection is not stated.**
- The only connection given is for the TLV3802 (DSS, WSON-12): "Thermal Pad – – Connect directly to VEE" `:217`.
- Package notes: "The package thermal pad must be soldered to the printed circuit board for thermal and mechanical
  performance." `:1747`; "This package is designed to be soldered to a thermal pad on the board." `:1811`.
- The TLV3801's package is **DSG0008B** `:1668` (not DSG0008A).

**(2) What the GND pin is for**
- Pin 2, "Ground" `:175`; VEE pin 3, "Negative power supply (If using single supply, connect to GND)" `:171`–`:173`.
- "The TLV380x has two separate power rails for the input and the output; this allows the input to be referenced
  from either single or split supply (VCC and VEE) while the output is referenced from ground (VCC and GND)."
  `:872`–`:874`; "VCC - VEE for the input stage and VCC - GND for the output stage ... a seperate ground reference
  for the LVDS output stage" `:1194`–`:1196`. Absolute-maximum note: "VEE less than or equal to GND" `:246`.

**(3) Output common mode, relation to GND/VEE**
- VOCM 1.125/1.25/1.375 V for "VCC - GND ≥ 2.6 V"; 0.92/1.2/1.29 V for "VCC - GND < 2.6 V" `:358`–`:364`;
  ΔVOCM ±30 mV; VOCM_PP 50 mV p-p `:365`–`:370`; VOD 250/350/450 mV (WSON) `:371`–`:373`.
- "a ±350 mV differential swing at an output common-mode voltage of 1.25 V above GND" `:922`–`:924`; "The output
  logic level is independent of the VCC and VEE levels." `:1200`–`:1201`. Output pins absolute maximum: GND to VCC;
  10 mA `:237`–`:238`.

**(4) Input absolute maximum**
- "Input pins (IN+, IN–) from VEE (WSON)": VEE − 0.3 to VCC + 0.3 V; "Input terminals are diode-clamped to VEE and
  VCC"; current into inputs −10 to 10 mA `:234`, `:236`, `:247`. Supply (VCC − VEE) and (VCC − GND): −0.3 to 5.5 V
  `:233`.
- Recommended: input voltage range (WSON) VEE + 1.5 to VCC + 0.1 V; differential input −1.5 to +1.5 V `:282`–`:284`;
  the input has back-to-back diodes and two 50 Ω resistors limiting the differential voltage to 2 × VF `:883`–`:887`,
  `:915`–`:920`.

**(5) Output termination**
- "When the input of the downstream device is terminated with a 100 Ω resistor, the comparators provide a ±350 mV
  differential swing" `:922`–`:923`; layout guideline 6: "Use a 100 Ω termination resistor across the device's LVDS
  output." `:1230`. Exact placement (receiver end vs. at the part) beyond these two sentences: not stated.

---

## DAC60508 (`dac60508.txt`, SLASEL1D)

**(1) Power-on output state**
- Set by the part number, not by a pin: DAC60508Z resets to zero, DAC60508M to midscale; ZC/MC variants have CLR in
  place of SDO `dac60508.txt:224`–`:245`.
- "The POR causes all registers to initialize to their default values and communication with the device is valid
  only after a 250 µs power-on-reset delay. The default value for all DACs in the DACx0508Z devices is zero-code and
  midscale-code for the DACx0508M ones. Each DAC channel remains at the power-up voltage until a valid command is
  written to it." `:1728`–`:1731`; tRSTDLYPOR 170/250 µs `:1975`; power-up glitch 25 mV `:510`.
- The default buffer gain also differs by variant: "GAIN = 1 ... Set to 1 by default in DACx0508Z and to 2 in
  DACx0508M" `:1591`–`:1592`; BUFFx-GAIN reset "0/1" `:2280`–`:2289`.

**(2) Internal reference, REF capacitor, gain 2**
- "a 2.5 V precision bandgap reference enabled by default ... A minimum 150 nF capacitor is recommended between the
  reference output and GND for noise filtering." `:1667`–`:1670`. VREFOUT 2.495/2.5/2.505 V; load current ±5 mA
  `:575`–`:582`.
- Gain 2 = BUFF-GAIN = 1 with REF-DIV = 0, range 0 to 2 × VREF `:483`; Table 1: "÷1, ×2 → 0 V to 2 × VREF";
  "÷1, ×1 → Not recommended" `:1614`–`:1619`.
- Headroom: the divider "must be configured so that there is sufficient headroom from VDD to the DAC operating
  reference voltage (VREF/DIV). See the Recommended Operating Conditions table" `:1675`–`:1677`; ROC VREFIN, VDD 3.3 V
  to 5.5 V: divider disabled 1.2 to VDD/2, divider enabled 2.4 to VDD `:398`–`:400`. "Improper configuration of the
  reference divider issues a reference alarm condition. In this case, the reference buffer is shut down, and all
  the DAC outputs go to 0 V." `:1678`–`:1680`. (Arithmetic: 2.5 V/1 ≤ VDD/2 requires VDD ≥ 5.0 V.)
- Output headroom: 0.004 V unloaded; 0.15 V at ±5 mA; 0.3 V at ±10 mA; 0.5 V at ±20 mA `:486`–`:490`.
- Inconsistent defaults in the sheet: Equation 1 says DIV "Set to 1 by default" `:1590`; Table 8 gives the GAIN
  register reset as 0000 `:2082`; the GAIN section header says "[reset = 0x---]" `:2254`, and REFDIV-EN's reset is
  "0/1" with no explanation `:2277` (confirmed on page 34). The bit is called both REF-DIV and REFDIV-EN.

**(3) Daisy chain and SDO**
- SDO is on by default: CONFIG bit 9 DSDO, reset 0: "When 1, SDO is always tri-stated. When 0, SDO is driven while
  CS is low, and tri-stated while CS is high" `:2231`–`:2232`; bit 12 ALM-EN reset 0 = "push-pull, SDO pin"
  `:2222`–`:2226`; bit 10 FSDO reset 0: "When 0, SDO updates on an SCLK rising edge. When 1 ... during an SCLK
  falling edge." `:2228`–`:2230`.
- Pin table: "The SDO pin is in high impedance when CS pin is high." `:320`–`:321`; "When CS is high, the SCLK and SDI
  signals are blocked and the SDO pin is in a Hi-Z state." `:1790`–`:1791`.
- Daisy chain: "the total number of clock cycles must be equal to 24 × N" `:1822`–`:1830`.
- SCLK limits: write 50 MHz; read and daisy chain with FSDO = 0, 12 MHz (VIO 1.7–2.7 V) / 18 MHz (VIO 2.7–5.5 V);
  with FSDO = 1, 20 / 25 MHz `:1941`, `:1950`–`:1973`.

**(4) Output load**
- "Each buffer amplifier is capable of driving a load of 2 kΩ in parallel with 10 nF to GND." `:1606`–`:1607`.
- Maximum capacitive load 0 to 2 nF with RLOAD = ∞; 0 to 10 nF with RLOAD = 2 kΩ (by design) `:495`–`:497`, `:557`.
- Short-circuit 30 mA (full scale to GND), 35 mA (zero scale to VDD) `:491`–`:493`; "20 mA with 0.5 V from Supply
  Rails" `:21`–`:22`. Power-down output: "connected internally to GND through a 1 kΩ resistor" `:1919`–`:1920`.

**(5) Frame and clock edges**
- 24 bits (32 with CRC): "SDI data are clocked on SCLK falling edges. A regular serial interface access cycle is 24
  bits long with error checking disabled and 32 bits long with error checking enabled" `:1786`–`:1788`; bit 23 R/W,
  22:20 zeros, 19:16 address, 15:0 data `:1796`–`:1805`; DAC60508 data are "{ DATA[11:0], x, x, x, x }" `:2373`;
  MSB first `:2410`–`:2411`.
- CPOL/CPHA: not stated by name. Figure 65 shows SCLK high at the CS falling edge and Bit 23 sampled on the first
  SCLK falling edge (read from the figure on page 29); tCSS is "CS to SCLK falling edge setup" `:1946`.

---

## ADS7953 (`ads7953.txt`, SLAS605C; VQFN = RHB, 32 pins)

**(1) MXO, AINP, AINM in the typical application**
- "Typically it is convenient to short MXO to the AINP pin ... In this condition, TI recommends limiting source
  impedance to 50 Ω or less." `ads7953.txt:3427`–`:3430`; Figure 60 "MXO Shorted to AINP" `:3433`–`:3461`.
- Unbuffered (Figure 63): 150 pF at each channel input; "RSOURCE ≤ 100 Ω for the 1xVREF 12-bit settling at 1 MSPS or
  RSOURCE ≤ 250 Ω for the 2xVREF" `:3568`–`:3590`; the 150 pF reason `:3417`–`:3419`.
- Buffered (Figure 66): OPA192 between MXO and AINP with 100 Ω series and 150 pF at AINP (from the figure's text,
  `:3675`–`:3679`); "R(SOURCE) ≤ 500 Ω for a 12-bit settling at 1 MSPS" `:3702`–`:3703`.
- AINM: pin "ADC input ground" (VQFN pin 4) `:577`; "A copper fill area underneath the device ties the AGND, BDGND,
  AINM, and REFM pins together." `:3790`. VQFN pins: MXO 2, AINP 3, AINM 4, REFM 30, REFP 31 `:567`–`:581`.

**(2) REFP/REFM decoupling and reference range**
- "A 10-μF ceramic decoupling capacitor is required between the REFP and REFM pins" `:2275`–`:2277`; "The REFP pin
  requires a 10-μF ceramic capacitor ... This capacitor ground pin must be routed to the REFM pin by a very short
  trace" `:3795`–`:3797`.
- Range: ROC V(REF) 2 / 2.5 / 3 V `:722`; EC "VREF reference voltage at REFP" 2 / 2.5 / 3 V; reference input
  resistance 100 kΩ at 1 MHz `:854`–`:855`; footnote: lower noise performance below 2.4 V `:883`–`:884`. Section
  8.3.1 instead says "an external 2.5-V ± 10-mV reference" `:2273`.

**(3) Input range selection**
- Mode-control bit DI06: 0 = "0 to VREF input range (Range 1)", 1 = "0 to 2xVREF input range (Range 2)", reset 0
  `:2576`–`:2577`. (TSSOP only: GPIO2 can be the range pin `:528`–`:530`; the QFN has GPIO0 only `:2268`.)
- Limit: "Range 2 while 2xVREF ≤ +VA"; absolute input range −0.2 to VREF + 0.2 (Range 1), −0.2 to 2·VREF + 0.2
  (Range 2) `:783`–`:788`; absolute maximum AINP or CHn to AGND −0.3 to VA + 0.3 `:693`.

**(4) SDO tri-state**
- "On the 16th falling edge of SCLK, SDO goes to the 3-state condition." `:2212`–`:2213`; td3 "16th SCLK falling
  edge to SDO 3-state" and td4 "Delay time CS high to SDO 3-state" (max 22 / 21 ns at 3 V) `:1117`–`:1131`.

**(5) SPI**
- 16-bit frame: "The device reads a sixteen bit word on the SDI pin while it outputs the data on the SDO pin. SDI
  data is latched on every rising edge of SCLK" `:2215`–`:2216`; "The falling edge of CS clocks out DO15 ... remaining
  address bits are clocked out on every falling edge of SCLK" `:2210`–`:2212`; output word = 4-bit channel address +
  12-bit result `:2198`–`:2199`; "CS can be asserted (pulled high) only after 16 clocks have elapsed" `:2214`.
- fSCLK 20 MHz max `:723`; first frame after power-up invalid `:878`–`:879`, `:2375`–`:2376`. CPOL/CPHA: not stated
  by name (Figure 2 on page 18 draws SCLK as don't-care outside the frame).

---

## TCA6408A (`tca6408a.txt`, SCPS192E)

**(1) SCL/SDA and P-ports with VCCI = 0 or VCCP = 0**
- Power-off high impedance, Ioff, or back-powering: **not stated** (no Ioff parameter; searched for Ioff, power-off,
  back-drive).
- Related facts: "5-V Tolerant I/O ports" `tca6408a.txt:15`; as input "FETs Q1 and Q2 are off, which creates a
  high-impedance input. The input voltage may be raised above VCC to a maximum of 5.5 V." `:1216`–`:1217`; absolute
  maximum VI, VO −0.5 to 6.5 V `:263`–`:264`; clamp current "P-port VO < 0 or VO > VCCP ±20 mA", "SDA VO < 0 or
  VO > VCCI ±20 mA" `:267`–`:269`; Figure 8-2 draws only an ESD diode from the P pin to GND, none to VCCP (read
  from the figure on page 19).
- Sequencing: "Ramping up the device VCCP before VCCI is recommended to prevent SDA from potentially being stuck
  LOW." `:1797`.

**(2) RESET**
- "Active-low reset input. Connect to VCCI through a pull-up resistor, if no active connection is used." `:237`–`:239`;
  "This input requires a pull-up resistor to VCCI, if no active connection is used." `:1244`–`:1245`.
- VIH 0.7 × VCCI to 5.5 V; VIL −0.5 to 0.3 × VCCI `:300`–`:302`; tW 4 ns, tREC 0 ns, tRESET 600 ns `:451`–`:453`.

**(3) Power-up port state**
- "At power on, P0 is configured as an input." (same for P1–P7) `:202`–`:236`; "Power up with all channels
  configured as inputs", "No glitch on power up" `:25`–`:26`; "At power on, the I/Os are configured as inputs."
  `:1064`. POR is driven by VCCP: "When power (from 0 V) is applied to VCCP, an internal power-on reset holds the
  TCA6408A in a reset condition until VCCP has reached VPOR" `:1248`–`:1251`; VPORR 1.4 V max, VPORF 0.7 V
  `:1845`–`:1846`.

**(4) ADDR and addresses**
- "Address input. Connect directly to VCCP or ground." `:198`; VIH 0.7 × VCCP `:301`.
- Address 0100 00(ADDR): ADDR L = 0x20, ADDR H = 0x21 `:1470`–`:1490`, `:1322`.

**(5) P-port drive**
- ROC: IOL 25 mA max, IOH 10 mA max per P pin `:305`–`:306`. Absolute maximum: 50 mA per P pin; 200 mA through GND;
  160 mA through VCCP `:270`–`:276`.
- At VCCP = 3 V: VOL ≤ 0.25 V at 8 mA and at 10 mA; VOH ≥ 2.6 V at −8 mA, ≥ 2.5 V at −10 mA `:347`–`:370`.

---

## DAC8551 (`dac8551.txt`, SLAS429E)

- Power-on: "On power up, the DAC registers are filled with zeros and the output voltages are 0 V; they remain that
  way until a valid write sequence is made to the DAC." `dac8551.txt:1183`–`:1186`; "Power-On Reset to Zero" `:16`.
- VREF: ROC 0 to VDD `:220`; "Reference input range 0 to VDD"; "Reference input impedance 125 kΩ"; reference current
  40/75 µA at VREF = VDD = 5 V, 30/45 µA at 3.6 V `:306`–`:311`. Output range 0 to VREF `:274`.
- Frame: 24 bits, "The first six bits are unused bits. The next two bits (PD1 and PD0) ... The next 16 bits are the
  data bits" `:1264`–`:1272`; data clocked in on each falling edge of SCLK after SYNC goes low; update on the 24th
  falling edge `:1241`–`:1250`; SYNC high ≥ 33 ns between writes `:1249`–`:1251`; SYNC taken high before the 24th
  edge aborts the write `:1275`–`:1279`. Timing: t4 "SYNC to SCLK rising edge setup time" 0 ns; SCLK 30 MHz max at
  VDD 3.6–5.5 V, 20 MHz at 2.7–3.6 V `:378`–`:397`.
- Capacitive load stability: 470 pF (RL = ∞), 1000 pF (RL = 2 kΩ) `:280`–`:283`.

---

## OPA2388 (`opa2388.txt`, SBOS777D)

- Input common-mode range: (V–) – 0.1 V to (V+) + 0.1 V `opa2388.txt:427`–`:428`; "extends 0.1 V beyond the supply
  rails", no crossover region `:1281`–`:1290`.
- Output swing from rail (table at VS 2.5–5.5 V, load to VS/2, `:359`–`:360`): positive rail 1/15 mV no load,
  5/20 mV at 10 kΩ, 20/50 mV at 2 kΩ; negative rail 5/15, 10/20, 40/60 mV; over −40 to 125 °C 10/25 mV at 10 kΩ
  `:497`–`:509`. Short-circuit ±60 mA (5.5 V), ±30 mA (2.5 V) `:510`–`:511`. Application example: "100 mV < VOUT <
  3.2 V" on a 3.3 V supply `:1509`–`:1515`.
- At "a few mA": no tabulated value. Figure 6-12, "Output Voltage Swing vs Output Current (Maximum Supply)", spans
  0–100 mA on a ±3 V axis; at a few mA the curves are still at their 0 mA value at the plot's 0.5 V/div resolution
  (read from the figure on page 12; a reading, not a number).
- Capacitive load: "CLOAD Capacitive load drive See Figure 6-26" `:512`. Figure 6-26 (10 mV step) covers 10 pF to
  1000 pF only; at 1000 pF overshoot is about 60 % (G = +1) and about 80 % (G = −1) (read from the figure on page 15).
  **100 nF: not stated. 1 nF: only that overshoot.** No isolation-resistor guidance appears (searched "capacitive",
  "Riso", "series resistor").

---

## THS4541 (`ths4541.txt`, SLOS375B)

**(1) Input common-mode range (5 V supply table, "< 3-dB degradation in CMRR from midsupply")**
- Low: (Vs–) – 0.2 typ, (Vs–) – 0.1 max at 25 °C; (Vs–) – 0.1 typ, Vs– max over −40 to 125 °C. High: (Vs+) – 1.3
  min, (Vs+) – 1.2 typ at 25 °C; (Vs+) – 1.3 min over temperature `ths4541.txt:332`–`:346` (columns confirmed on
  page 6). "the device inputs are negative rail inputs with approximately 1.2 V of headroom required to the positive
  supply" `:2521`–`:2523`. Absolute maximum input/output (Vs–) – 0.5 to (Vs+) + 0.5; differential input ±1 V
  `:187`–`:188`.

**(2) Output swing**
- Output low (Vs–) + 0.2 typ, + 0.25 max; output high (Vs+) – 0.25 min, – 0.2 typ (25 °C and full range); output
  current ±75 mA min, ±100 mA typ `:351`–`:368`; "near rail-to-rail output swing (0.2-V headroom to either supply)"
  `:2521`.

**(3) Vocm range and default**
- Range: "from a very low 0.91 V above the negative supply to 1.1 V below the positive supply" `:2526`–`:2527`;
  table "Common-mode loop supply headroom" to negative 0.88 V (25 °C) to 0.94 V (−40 to 125 °C), to positive 1.1 V
  (25 °C) to 1.2 V `:423`–`:434`. With an ac-coupled input "the 1.2-V minimum headroom for the input pins to the
  positive supply overrides the 1.1-V headroom limit for the output Vocm" `:2754`–`:2756`.
- Default open: "If left open, Vocm defaults to an internal midsupply value." `:2711`; "If floated, this reference is
  at half the total supply voltage across the device using two 100-kΩ resistors" `:2656`–`:2657`; default offset from
  midsupply ±8 typ, ±40 mV max `:411`–`:413`; Vocm input impedance 47 kΩ ∥ 1.2 pF `:410`; "place a 0.1-µF
  decoupling capacitor on the Vocm pin to ground" `:2745`.

**(4) PD polarity**
- "PD = logic low = power off mode; PD = logic high = normal operation." `:165`; enable threshold (Vs–) + 1.7 V,
  disable threshold (Vs–) + 0.7 V `:393`–`:398`; "Do not float the PD pin because there is no internal pullup or
  pulldown resistor" `:2679`–`:2680`; "tie the PD pin to the positive supply voltage" `:2686`; power-down current
  2 µA typ `:402`.
- RUN package pinout (Figure 5-2): OUT– 1, NC 2, PD 3, IN+ 4, Vs– 5, IN– 6, Vocm 7, NC 8, OUT+ 9, Vs+ 10
  `:138`–`:149`; the pin table lists only RGT numbers `:154`–`:168`.

---

## Footprints, part 1: find the matching KiCad 10 footprint

### AD8317 (LFCSP-8, CP-8-23, `ad8317.txt`)
- Package (Figure 40, confirmed at high resolution on page 19): body 3.00 × 2.00 mm (2.75–3.25 × 1.75–2.25), height
  0.75; 8 terminals at 0.50 BSC on the two 3 mm sides; terminal length 0.40 (0.30–0.55), width 0.23 (0.18–0.30);
  **exposed pad 1.74 (1.59–1.89) × 0.45 (0.30–0.60)**, 0.20 MIN terminal to pad `ad8317.txt:1259`–`:1299`. No land
  pattern in the sheet. EPAD "must be connected to ground via a low impedance path" `:279`.
- KiCad: **no footprint matches** (none has a ~1.74 × 0.45 pad). Closest arrangement:
  `Package_DFN_QFN:DFN-8-1EP_2x3mm_P0.5mm_EP0.61x2.2mm` (LTC DDB8): pads 0.87 × 0.25 at x = ±0.94, pitch 0.5,
  EP 0.61 × 2.2, pin 1 top-left, counter-clockwise like the AD8317. Differences: EP land 0.61 × 2.2 vs package pad
  0.45 × 1.74. `LFCSP-8-1EP_3x2mm_P0.5mm_EP1.6x1.65mm` (ADI CP-8-4) has its pins on the 2 mm sides and a
  1.6 × 1.65 pad: does not fit.

### ADL5380 (LFCSP-24 4×4, CP-24-8, `adl5380.txt`)
- Rev. C has **no outline drawing**: "For the latest package outline information and land patterns (footprints),
  go to Package Index." `adl5380.txt:1049`–`:1053`; "24-Lead LFCSP (4mm x 4mm w/ EP)" `:1059`. Package EP size: not
  stated.
- Figure 104, "Dimensions for Evaluation Board Layout" (read from the figure on page 34, in mils): pads 12 mil
  (0.305 mm) wide × 23 mil (0.584 mm) long; pitch 19.7 mil (0.500 mm); first-to-last pad centre 98.4 mil (2.499 mm);
  opposite pad-row centres 133.8 mil (3.399 mm) apart; EP land 82 mil (2.083 mm) square with nine 12 mil (0.305 mm)
  vias at 25 mil (0.635 mm) pitch. (Arithmetic: pads run 1.407 to 1.991 mm from centre.)
- KiCad: no exact match. Nearest EP: 2.1 mm footprints. Closest in pad geometry:
  `Package_DFN_QFN:TQFN-24-1EP_4x4mm_P0.5mm_EP2.1x2.1mm` (Maxim 21-0139): pads 0.675 × 0.35 at ±1.7125 (1.375–2.05),
  chamfered custom corner pads, EP 2.1. Others with EP 2.1 (`HVQFN-24-1EP_4x4mm_P0.5mm_EP2.1x2.1mm`,
  `Texas_RGE0024C_VQFN-24-1EP_4x4mm_P0.5mm_EP2.1x2.1mm`) use 0.875 × 0.25 pads at ±1.9375 (1.5–2.375).

### AD9251 (LFCSP-64, CP-64-17)
- See AD9251 (9) above: no 6.2 mm-pad footprint; nearest `Package_DFN_QFN:QFN-64-1EP_9x9mm_P0.5mm_EP6x6mm`.

### LMG1025-Q1, DEE package (WSON-6, DEE0006A, `lmg1025.txt`)
- Package (confirmed on page 27): body 1.9–2.1 square, 0.8 max; pitch 0.65; terminals 0.35–0.45 long, 0.25–0.35
  wide; EP 0.9 ± 0.1 × 1.6 ± 0.1 `lmg1025.txt:1263`–`:1330`.
- TI land pattern (page 28) `:1342`–`:1372`: six pads (0.5) × (0.4), rows with centres (1.9) apart, pitch (0.65);
  EP (0.9) × (1.6); two Ø0.2 vias (1.1) apart. Pinout: IN+ 1, GND 2, VDD 3, OUTH 4, OUTL 5, IN– 6; thermal pad
  "Internally connected to GND through substrate" `:100`–`:126` (confirmed on page 3).
- KiCad: no exact match (no 0.9 × 1.6 EP at 0.65 pitch). Closest:
  `Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm` (TI DRV, TPS61040): pads 0.375 × 0.4 at x = ±0.8875 (0.7–1.075),
  EP 1.0 × 1.6. Differences: pad length 0.375 vs 0.5 (KiCad outer edge 1.075 vs TI 1.2); EP width 1.0 vs 0.9.
  `LFCSP-6-1EP_2x2mm_P0.65mm_EP1x1.6mm` (0.675 × 0.3 at ±1.0375) and `DFN-6-1EP_2x2mm_P0.65mm_EP1x1.6mm` (Microchip,
  0.65 × 0.35 at ±1.05) also have 1.0 × 1.6 pads.

### TPS259470A, RPW0010A (VQFN-HR-10, `tps25947.txt`)
- **No KiCad footprint exists for RPW0010A.** (`Texas_RPU0010A_VQFN-HR-10_2x2mm_P0.5mm` is a different package.)
- Package (page 72): body 1.9–2.1 square, 1 mm max; pins 2, 3, 8, 9 0.25–0.35 wide; pins 5, 6 (IN, OUT) are
  full-length strips 0.25–0.35 wide, centres 2X 0.25 from centre `tps25947.txt:4248`–`:4310`.
- TI land pattern, transcribed from the drawing on page 73 (top view; x right, y up, mm; reference dimensions;
  corner radius R0.05; I derived the coordinates from the dimension chain):
  - Pin 1 (L-shape): rectangle x −1.20 to −0.60, y +0.55 to +0.85 (0.6 × 0.3) joined to a leg x −0.85 to −0.60,
    y +0.55 to +1.20 (0.25 wide).
  - Pin 2: x −1.20 to −0.60, centre y +0.225, height 0.25. Pin 3: same, centre y −0.225.
  - Pin 4 (L-shape): rectangle x −1.20 to −0.60, y −0.85 to −0.55 joined to a leg x −0.85 to −0.60, y −1.20 to −0.55.
  - Pin 5 (IN): x −0.40 to −0.10, y −1.20 to +1.20. Pin 6 (OUT): x +0.10 to +0.40, y −1.20 to +1.20.
  - Pins 7, 8, 9, 10 mirror 4, 3, 2, 1 about x = 0 (7 bottom right, 10 top right).
  - Dimensions printed: (1.8), (1.45), 4X (0.475), 2X (0.25), 2X (0.3), 4X (0.25), 4X (0.225), 4X (0.3), 4X (0.65),
    8X (0.6), 2X (2.4), 2X (1.75) `:4314`–`:4380`. The 2X (1.75) line I could not tie to a feature.
  - Stencil (page 74): pads 1, 4, 7, 10 at 93 % coverage, pads 5, 6 at 82 % `:4383`–`:4428`.
- Pinout: EN/UVLO 1, OVLO 2, AUXOFF (TPS259470) 3, FLT 4, IN 5, OUT 6, DVDT 7, GND 8, ILM 9, ITIMER 10
  `:165`–`:258`.

### SKY13351-378LF (MLPD-6 1 × 1 mm, `sky13351.txt`)
- Package (Figure 14, page 8): 1 × 1 mm, 0.41–0.50 mm high; pitch 0.35; terminals 0.15 ± 0.05 wide, 0.175 ± 0.075
  long; exposed pad is a vertical strip 0.15 ± 0.05 wide with a widened centre joined to pin 2 (dimensions 0.13 ± 0.1,
  0.21 ± 0.1, 0.1 ± 0.1, 0.33 ± 0.1, 0.2 ± 0.1) `sky13351.txt:440`–`:488`.
- Skyworks PCB footprint (Figure 12, page 7, top view, transcribed at high resolution): six pads 0.33 × 0.15, pitch
  0.35, outer edges 0.65 from centre (so x 0.32 to 0.65); "Exposed Soldering Area": a strip 0.15 wide from y −0.65 to
  +0.65, widened in the middle from x −0.10 to +0.13 (asymmetric), with a finger joining it to pin 2 (fillet starts at
  x −0.21), R0.075 corners. "8X 0.65" covers the six pad outer edges and the two strip ends.
- Pinout: OUTPUT1 1, GND 2, OUTPUT2 3, VCTL2 4, INPUT 5, VCTL1 6 `:40`–`:69`.
- KiCad: no exact match. Closest: `Package_DFN_QFN:Nisshinbo_DFN-6_1EP_1x1mm_P0.35mm` (NJG1806K75): pads
  0.33 × 0.15 at x = ±0.49 (0.325–0.655), pitch 0.35; pad "2" is the left middle pad plus a 0.3 × 0.35 centre pad and
  two 0.15 × 0.33 strip ends at y = ±0.49 (to ±0.655). Differences: KiCad's centre pad is not joined to the pin 2 pad
  (a 0.175 mm copper gap, same net), it is symmetric (±0.15) where Skyworks' is −0.10/+0.13, and pin 1–6 copper is
  F.Cu only with separate 0.43 × 0.25 mask openings.

### SKY13370-374LF (DFN-6 1.5 × 1.5 mm, `sky13370.txt`)
- Package (Figure 11, page 7): 1.5 × 1.5, 0.45 ± 0.05 high; pitch 0.5; terminals 0.25 ± 0.05 × 0.175 ± 0.075; EP
  0.70 ± 0.05 × 1.20 ± 0.05 with 2X 0.20 REF tabs, pin-1 chamfer 0.15 × 45° `sky13370.txt:398`–`:402`.
- Skyworks footprint (Figure 9, page 6, transcribed): six pads 0.35 long × 0.25 wide, inner edge 0.55 from centre
  (x 0.55 to 0.90), pitch 0.50; EP 0.70 × 1.20, 0.15 × 45° chamfer at the pin-1 corner, plus 0.20-wide tabs
  extending 0.05 beyond each end; "7X Exposed Solder Area". Pinout V1 1, RFC 2, V2 3, RF2 4, GND 5, RF1 6
  `:31`–`:62`; "Exposed ground paddle should be grounded" `:302`.
- KiCad: **no match** (no 1.5 × 1.5 mm, 0.5 mm-pitch DFN-6 with an EP; `Package_SON:WSON-6_1.5x1.5mm_P0.5mm` has no
  EP).

### SKY13317-373LF (MLP-8 1.5 × 1.5 mm, `sky13317.txt`)
- Package (Figure 12, page 7): 1.5 × 1.5, 0.40/0.50 high; pitch 0.4; EP 0.70 ± 0.05 × 1.20 ± 0.05, 2X 0.20, 2X 0.05,
  0.15 × 45° pin-1 chamfer.
- Skyworks footprint (Figure 10, page 6, transcribed): eight pads 0.35 × 0.20, inner edge 0.55 from centre (x 0.55
  to 0.90), pitch 0.40 (centres y ±0.20, ±0.60); EP 0.70 × 1.20 with 0.15 × 45° chamfer at the pin-1 corner and
  0.20-wide tabs 0.05 beyond each end; "9X Exposed Solder Area". Pinout RFC 1, N/C 2, V1 3, RF1 4, RF2 5, V2 6, V3 7,
  RF3 8 `sky13317.txt:50`–`:56`; no GND pin, so the EP is the only ground.
- KiCad: `Package_DFN_QFN:DFN-8-1EP_1.5x1.5mm_P0.4mm_EP0.7x1.2mm` **exists and matches in pitch, pad width, inner
  edge and EP**: pads 0.55 × 0.2 at x = ±0.825 (0.55 to 1.10), centres y ±0.2, ±0.6, EP 0.7 × 1.2, pin 1 top-left.
  Differences: pads 0.55 long vs 0.35 (KiCad reaches 1.10 from centre vs 0.90); EP is a plain rectangle (no chamfer,
  no tabs).

### 3.2 × 2.5 mm 4-pad oscillators (`tcxo25.pdf` HCI TC32H4; `vcxo25.pdf` SCTF SX3V25)
- TCXO (page 1, transcribed at high resolution): body 3.2 ± 0.15 × 2.5 ± 0.15, 0.95 ± 0.15 high (the feature list says
  3.2x2.5x1.1, `tcxo25.txt:7`). Package pads "4x 0.9" × "4x 0.65", horizontal gap 1.2, vertical gap 1.0 (arithmetic:
  pad centres ±1.05, ±0.825). "LAND PATTERN SUGGESTION": pads 1.3 wide × 1.1 high, 0.7 vertical gap (row centres
  ±0.9); the horizontal gap is not dimensioned; the sheet is marked "No scale". Pads: 1 E/D or N.C., 2 GND, 3 Output,
  4 Vcc; "The metal lid is connected to ground pin 2."
- VCXO (page 4): body 3.2 ± 0.1 × 2.5 ± 0.1, 1.0 ± 0.1 high; bottom-view pads 0.9 × 0.65, 0.1 from the body edge,
  horizontal gap 1.2, vertical gap 1. Land drawing: pads 1.20 × 0.95, column centres 2.20 apart, row centres 1.75
  apart (drawing not to scale). Pads: 1 Voltage control, 2 GND, 3 Output, 4 VDD `vcxo25.txt:155`–`:162`.
- Pin 1 position (both): in the top view pin 1 is bottom left, 2 bottom right, 3 top right, 4 top left (pad 1 ID dot
  at bottom left); the bottom views show 1 top left (read from the figures).
- KiCad match: `Oscillator:Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm`: pads 1.3 × 1.1 at (±1.05, ±0.825); pad 1 at
  (−1.05, +0.825) = bottom left of the top view, 2 bottom right, 3 top right, 4 top left. Its pad centres coincide
  with both packages' terminal centres and its pad size equals the TCXO suggestion; its row centres are ±0.825 vs the
  TCXO land's ±0.9 and the VCXO land's ±0.875, and its columns ±1.05 vs the VCXO land's ±1.10. Other candidates:
  `..._SiT_PQFN-4Pin_3.2x2.5mm` (1.4 × 1.2 at ±1.1, ±0.95), `..._SeikoEpson_SG8002CE-4Pin_3.2x2.5mm` (1.4 × 1.2 at
  ±1.2, ±0.95), `..._EuroQuartz_XO32-4Pin_3.2x2.5mm_RotB` (1.0 × 0.9 at ±1.075, ±0.775).

---

## Footprints, part 2: named footprints (all exist)

"Numbers" = distinct pad numbers (including the EP); "entries" = pad records in the file (paste/mask-only included).
TI land patterns quoted are the "EXAMPLE BOARD LAYOUT" reference dimensions.

| footprint | exists | numbers / entries | KiCad pads | data sheet | result |
|---|---|---|---|---|---|
| Package_DFN_QFN:QFN-12-1EP_3x3mm_P0.51mm_EP1.45x1.45mm | yes | 13 / 17 | 0.875 × 0.30 at ±1.4375, EP 1.45 (cites DQ1225) | DQ1225: body 3.00, pitch 0.51, paddle 1.45, lead 0.23 × 0.41; suggested land: pads 0.51 × 0.25, pitch 0.51, outer extent 3.23 MAX, EP 1.52 (`pma3_83ln_case_DQ1225.pdf`, read at high resolution); PMA3-83LN and -83MP are both DQ1225 (`pma3_83ln.txt:248`, `pma3_83mp.txt:266`) | body/pitch/EP match; KiCad pads longer (outer span 3.75 vs 3.23) and wider (0.30 vs 0.25); EP land 1.45 vs suggested 1.52 |
| Package_DFN_QFN:TQFN-32-1EP_5x5mm_P0.5mm_EP3.1x3.1mm | yes | 33 / 37 | 0.825 × 0.25 at ±2.4375, 8 chamfered custom corner pads, EP 3.1 | MAX2871 is "32 TQFN-EP, T3255+5, outline 21-0140, land 90-0013" (`max2871.txt:1747`–`:1750`); 21-0140 page 3: T3255+5 D2/E2 3.00/3.10/3.20; page 2: 32L b 0.25, L 0.40, e 0.50; corner chamfer 0.120 × 45° REF | match; land drawing 90-0013 not in the folder |
| Package_CSP:LFCSP-24-1EP_4x4mm_P0.5mm_EP2.5x2.5mm | yes | 25 / 29 | 0.875 × 0.25 at ±1.9375, EP 2.5 (cites CP-24-7) | ADL5375 CP-24-7: body 4.00, pitch 0.50, EP 2.45/2.50/2.65, lead 0.40 × 0.25 (`adl5375.txt:2861`–`:2890`) | match |
| Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm | yes | 25 / 29 | 0.825 × 0.25 at ±1.9625, EP 2.7 | PE43711 (page 25): EP 2.70 ± 0.05, lead 0.40 ± 0.05 × 0.25 ± 0.05; recommended land pads 0.60 × 0.30, outer 4.40, EP 2.75 | body/pitch/EP match; KiCad pads 0.825 × 0.25 vs 0.60 × 0.30 (outer 4.75 vs 4.40); EP 2.7 vs land 2.75 |
| Package_SON:Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm | yes | 9 / 11 | 0.6 × 0.25 at ±0.95, EP 0.9 × 1.6 | LM27761 DSG0008A (`lm27761.txt:1123`–`:1290`) and TLV3801 **DSG0008B** (`tlv3801.txt:1668`–`:1807`): both EP 0.9 ± 0.1 × 1.6 ± 0.1; both land patterns pads (0.5) × (0.25), rows (1.9) apart, EP (0.9) × (1.6) | match except pad length 0.6 vs 0.5; TLV3801 is DSG0008B, not A, with the same land |
| Package_DFN_QFN:Texas_RTE0016D_WQFN-16-1EP_3x3mm_P0.5mm_EP0.8x0.8mm | yes | 17 / 21 | 0.875 × 0.25 at ±1.4375, EP 0.8 | DAC60508 RTE0016D: EP 0.8 ± 0.1; land (0.6) × (0.24), (2.8), EP (0.8) (`dac60508.txt:3162`–`:3330`) | match; pads longer than TI's |
| Package_DFN_QFN:Texas_RUN0010A_WQFN-10_2x2mm_P0.5mm | yes | 10 / 10 | 1–4, 6–9: 0.975 × 0.25 at ±0.8875; 5, 10: 0.25 × 0.975 at y ±0.8875; no EP | THS4541 RUN0010A (pages 63–64): terminals 0.4–0.6 × 0.2–0.3; land 10X (0.7) × (0.25), centres (1.7) apart both ways (`ths4541.txt:4103`–`:4260`) | match in count, arrangement and numbering; KiCad pads 0.975 long vs 0.7 |
| Package_SON:Texas_DSC0010J | yes | 11 / 33 | oval 0.85 × 0.28 at ±1.475 plus 0.28 squares at ±1.76 (pad span 1.05–1.9); EP "11" 1.65 × 2.4 plus four 0.28 × 0.7 tabs at (±0.25, ±1.55) reaching y ±1.9 (cites TPS61201) | TPS7A94 DSC0010J (pages 55–56): body 2.85–3.15; EP 1.65 ± 0.1 × 2.4 ± 0.1; land pads (0.6) × (0.24), (2.8) apart, EP plain (1.65) × (2.4) (`tps7a94.txt:2665`–`:2840`); "The thermal pad is electrically connected to the GND pin" `:168` | EP and pitch match; KiCad's EP tabs run past the 3 mm body edge (to ±1.9) and its pads are longer and wider than TI's |
| Package_DFN_QFN:Texas_RGW0020A_VQFN-20-1EP_5x5mm_P0.65mm_EP3.15x3.15mm | yes | 21 / 25 | 1.025 × 0.35 at ±2.3625, EP 3.15 (cites tps7a47) | TPS7A47 RGW0020A: EP 3.15 ± 0.1, pitch 0.65; land 20X (0.75) × (0.31), (4.65), EP (3.15) (`tps7a47.txt:1580`–`:1740`) | match; pads longer/wider than TI's |
| Package_TO_SOT_SMD:SOT-583-8 | yes | 8 / 8 | 0.67 × 0.3 at ±0.74, pitch 0.5 | TPS62933F DRL0008A: land 8X (0.67) × (0.3), (1.48), pitch 0.5 (`tps62933.txt:2695`–`:2850`) | exact match |
| Package_DFN_QFN:VQFN-32-1EP_5x5mm_P0.5mm_EP3.15x3.15mm | yes | 33 / 37 | 0.875 × 0.25 at ±2.4375, EP 3.15 | ADS7953 RHB0032D: EP 3.05/3.15/3.25; land 32X (0.6) × (0.25), (4.8), EP (3.15) (`ads7953.txt:5021`–`:5200`) | match; pads longer than TI's |
| Package_DFN_QFN:VQFN-16-1EP_3x3mm_P0.5mm_EP1.68x1.68mm | yes | 17 / 21 | 0.825 × 0.25 at ±1.4625, EP 1.68 | CDCLVD1204 RGT0016C: EP 1.68 ± 0.07; land (0.6) × (0.24), (2.8), EP (1.68) (`cdclvd1204.txt:1173`–`:1340`) | match; pads longer than TI's |
| Package_DFN_QFN:VQFN-16-1EP_3x3mm_P0.5mm_EP1.45x1.45mm | yes | 17 / 21 | 0.875 × 0.25 at ±1.4375, EP 1.45 | TCA6408A RGT0016A: EP 1.45 ± 0.1; land 16X (0.6) × (0.24), (2.8), EP (1.45) (`tca6408a.txt:2178`–`:2290`) | match; pads longer than TI's |
| Connector_Samtec:Samtec_FMC_ASP-134604-01_4x40_Vertical | yes | 160 / 162 | rows C, D, G, H × 40, SMD round 0.64 at 1.27 pitch; rows at x −3.175, −1.905, +1.905, +3.175; two NPTH 1.27 at (0, −27.19) and (3.05, +27.19) | no Samtec drawing in `datasheets/` | not checked against a drawing |

---

## Mismatches and surprises

1. **AD9251 control pins are limited to DRVDD + 0.3 V** (`ad9251.txt:461`–`:476`): with DRVDD = 1.8 V, 3.3 V logic on
   CSB/SCLK/SDIO/OEB/PDWN/SYNC exceeds absolute maximum. The single-ended clock example is for **1.8 V** CMOS and
   ac-couples CLK+ (Figure 54, page 25); the CLK pins are limited to AVDD + 0.2 V.
2. AD9251 register 0x14 powers up with output-mode bits "00 = 3.3 V CMOS" `ad9251.txt:2176`; strap levels are given
   as DRVDD in Table 11 but AVDD in Table 14.
3. **No KiCad footprint** for AD9251's 6.2 mm EP (nearest EP 6.0), AD8317's 1.74 × 0.45 EP, LMG1025 DEE's 0.9 × 1.6
   EP (nearest 1.0 × 1.6), TPS259470 RPW0010A (none at all), SKY13351 (nearest Nisshinbo DFN-6 1×1, centre pad not
   joined to pin 2), SKY13370 (none); ADL5380's sheet has no package drawing, only an eval-board layout.
4. **TLV3801 is DSG0008B**, and its data sheet does not say what the thermal pad connects to (only the TLV3802's
   "Connect directly to VEE"). Its land pattern equals DSG0008A's apart from pad length (KiCad 0.6 vs TI 0.5).
5. DAC60508: SDO is enabled by default (DSDO = 0) and tri-states with CS high. Gain 2 with the internal 2.5 V
   reference needs VDD ≥ 5.0 V by the ROC (arithmetic), or the part raises a reference alarm and drives all outputs to
   0 V. The GAIN register's REFDIV-EN reset value is printed as "0/1" and the register's reset as both 0000 and 0x---.
6. OPA2388: capacitive-load data stop at 1000 pF (~60 % overshoot at G = +1); 100 nF is not covered.
7. TCA6408A: no Ioff/power-off behaviour stated; TI asks for VCCP before VCCI.
8. KiCad `Texas_DSC0010J` (TPS7A94) has EP tabs extending to y = ±1.9 mm, beyond the 3 mm body, which TI's TPS7A94
   land pattern does not show.
9. KiCad `SOT-583-8` matches TPS62933F DRL0008A exactly; the TI QFN footprints all match in pitch and EP but use
   longer pads than TI's example land patterns.
