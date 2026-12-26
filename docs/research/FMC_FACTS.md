# FMC facts for this module (2026-11-25)

What a single-width, low-pin-count FMC module has to obey, and what each carrier in the lab does with it. Gathered by
a research agent on 2026-11-25 from the documents themselves; this is its report condensed, with its source tags
kept (the list is at the end). Where the agent inferred something it says "inferred".

**The standard is paywalled.** [V57] is a publicly hosted "for information only" copy of ANSI/VITA 57.1-2008. Rule
numbers are from that 2008 text; the 2010 and 2019 revisions were not seen (`../TO_FETCH.md` item 4).

## 1. The LPC pinout

From [FMCHUB-PIN], compared by program, all 40 positions, against UG1182 figure A-1 and UG954 figures B-1 and B-2:
no mismatch.

| # | C | D | G | H |
|---|---|---|---|---|
| 1 | GND | PG_C2M | GND | VREF_A_M2C |
| 2 | DP0_C2M_P | GND | CLK1_M2C_P | PRSNT_M2C_L |
| 3 | DP0_C2M_N | GND | CLK1_M2C_N | GND |
| 4 | GND | GBTCLK0_M2C_P | GND | CLK0_M2C_P |
| 5 | GND | GBTCLK0_M2C_N | GND | CLK0_M2C_N |
| 6 | DP0_M2C_P | GND | LA00_P_CC | GND |
| 7 | DP0_M2C_N | GND | LA00_N_CC | LA02_P |
| 8 | GND | LA01_P_CC | GND | LA02_N |
| 9 | GND | LA01_N_CC | LA03_P | GND |
| 10 | LA06_P | GND | LA03_N | LA04_P |
| 11 | LA06_N | LA05_P | GND | LA04_N |
| 12 | GND | LA05_N | LA08_P | GND |
| 13 | GND | GND | LA08_N | LA07_P |
| 14 | LA10_P | LA09_P | GND | LA07_N |
| 15 | LA10_N | LA09_N | LA12_P | GND |
| 16 | GND | GND | LA12_N | LA11_P |
| 17 | GND | LA13_P | GND | LA11_N |
| 18 | LA14_P | LA13_N | LA16_P | GND |
| 19 | LA14_N | GND | LA16_N | LA15_P |
| 20 | GND | LA17_P_CC | GND | LA15_N |
| 21 | GND | LA17_N_CC | LA20_P | GND |
| 22 | LA18_P_CC | GND | LA20_N | LA19_P |
| 23 | LA18_N_CC | LA23_P | GND | LA19_N |
| 24 | GND | LA23_N | LA22_P | GND |
| 25 | GND | GND | LA22_N | LA21_P |
| 26 | LA27_P | LA26_P | GND | LA21_N |
| 27 | LA27_N | LA26_N | LA25_P | GND |
| 28 | GND | GND | LA25_N | LA24_P |
| 29 | GND | TCK | GND | LA24_N |
| 30 | SCL | TDI | LA29_P | GND |
| 31 | SDA | TDO | LA29_N | LA28_P |
| 32 | GND | 3P3VAUX | GND | LA28_N |
| 33 | GND | TMS | LA31_P | GND |
| 34 | GA0 | TRST_L | LA31_N | LA30_P |
| 35 | 12P0V | GA1 | GND | LA30_N |
| 36 | GND | 3P3V | LA33_P | GND |
| 37 | 12P0V | GND | LA33_N | LA32_P |
| 38 | GND | 3P3V | GND | LA32_N |
| 39 | 3P3V | GND | VADJ | GND |
| 40 | GND | 3P3V | GND | VADJ |

* **G2/G3 changed direction between revisions.** The 2008 text calls them CLK0_C2M (the carrier drives them) and its
  cover note proposes CLK1_M2C. All three AMD figures show CLK1_M2C, an input to the FPGA [V57][UG1182][UG954].
  This module drives them, as the carriers expect.
* **Clock-capable pairs by the standard:** LA00, LA01, LA17, LA18 (recommendation 5.1 [V57]). **On the carriers it
  is fewer**: only CLK0_M2C, CLK1_M2C and LA00 are clock-capable on all five sites (section 6).
* **Banks:** the 2008 text has no rule about FPGA banks. Putting LA00-16 in one bank and LA17-33 in another is
  carrier practice [ZED-UG].
* **An LPC module in an HPC site:** the LPC connector is the 10-row body with rows C, D, G and H filled; it mates
  with an HPC socket on those rows [V57][SAM-604].
* Unused clock pairs are tied to logic 0, P low and N high (rule 5.21). Signals stay within -0.3 V and VADJ + 0.3 V
  (rules 5.9, 5.10) [V57].

## 2. Power

| rail | pins | maximum | tolerance |
|---|---|---|---|
| VADJ | 2 (G39, H40) | 2 A | 5 % |
| 3P3V | 4 | 3 A | 5 % |
| 12P0V | 2 | 1 A | 5 % |
| 3P3VAUX | 1 | 20 mA | 5 % |

(Table 12 [V57]; the same in UG526 table 1-29.)

* **A module dissipates 10 W at most** (rule 5.93 [V57]).
* Carriers may bring the rails up in any order and at any rate (observation 5.24); 3P3VAUX may be present alone
  (5.25); 3P3VAUX and 3P3V "should not share common paths on the mezzanine" (5.26) [V57].
* **PG_C2M** is high when the carrier's rails are in specification, and low if the carrier cannot supply the VADJ the
  module asked for (rules 5.77 to 5.79, 5.111). No rule was found that makes a module wait for it; recommendation 5.9
  asks the module to hold itself in reset for 200 to 500 ms [V57].

## 3. VADJ and the identity EEPROM

* **Required:** an I2C EEPROM on the module (rule 5.60), **powered from 3P3VAUX** (rule 5.61) [V57].
* **Address** 0x50 to 0x53 from GA0 and GA1: GA1 goes to the EEPROM's A0 and GA0 to its A1 [V57][CERN-CHK]. All
  five sites here tie both to ground: 0x50.
* **Size:** a 24C02 (2 kbit). CERN quotes the 2019 text: carriers "must first look for the 2Kb EEPROM"
  [CERN-24C02][CERN-CHK].
* **Content:** an IPMI FRU image with a board-information area, the VITA record (module size, connector, signal
  counts), and a power record for each rail. **VADJ is a DC-load record with its nominal, minimum and maximum in
  millivolts** [V57][FRUGY][ADI-FRU].
* **Tools:** frugy (YAML to binary, pads to the EEPROM's size) [FRUGY]; Analog Devices' fru_tools [ADI-FRU].
* **Writing it:** Analog Devices writes through the carrier under Linux, on a ZCU102:
  `cat FRU.bin > /sys/bus/i2c/devices/14-0050/eeprom` [ADI-EEP].

| carrier | how VADJ is chosen | with a blank EEPROM |
|---|---|---|
| ZCU102 | its system controller reads the EEPROM "to find a VADJ voltage supported by both"; 1.2, 1.5 or 1.8 V, or none. **With no card in either connector it sets 1.8 V.** With two cards, the lowest value that suits both. This happens "at power on". Its SCUI program can force a value | **a card with nothing valid in its EEPROM: "the VADJ_FMC rail is set to 0.0V"** [UG1182 p. 106] |
| ZC706 | fixed at 2.5 V; 1.8 or 3.3 V only by reprogramming its power controller. Jumper J18 enables the rail | stays 2.5 V; the EEPROM is not read [UG954] |
| ZedBoard | jumper J18: 1.8 or 2.5 V | not read [OPS-DB]. Its guide gives both 1.8 and 2.5 V as the default [ZED-UG] |

## 4. Mechanics

From figure 5 of [V57], and agreeing exactly with four parsed board files (the FMCHUB template, CERN's FMC TDC and
connector tester, and a KiCad template). u is the distance from the module's rear (connector-end) edge, v from its
pin-1-side edge, in mm.

| feature | position |
|---|---|
| standard outline | 76.5 long, 69.0 wide; the front section narrows to 61.0 |
| connector centre | u = 8.9, v = 34.5 |
| rows | A at u = 3.185, C 5.725, D 6.995, G 10.805, H 12.075, K 14.615 |
| pin 1, pin 40 | v = 9.735, v = 59.265 |
| connector locating holes, unplated | (8.9, 7.31) and (11.95, 61.69), 1.27 mm |
| rear mounting holes, 2.7 mm | (10.9, 3.0) and (10.9, 66.0) |
| front mounting holes, 2.7 mm | (65.5, 5.5) and (65.5, 62.05) |

* **Heights at the 10 mm stack** (figure 9, rule 4.1 [V57]): on the module's face toward the carrier, 4.7 mm; the
  carrier may have 4.7 mm of parts under the module. On the module's outer face the drawing gives "2.9 MAX", which
  seems to include the board, leaving about 1.3 mm of parts (inferred; [DEVLIN] says the same). That outer limit is
  for cards in a rack; a bench carrier has nothing above the module.
* **Standoffs are grounded** (rule 3.23 [V57]).
* **Longer modules exist.** Trenz's TEF0008 is 69 x 84 mm and says it exceeds the standard in places [TRENZ]. The
  FMCOMMS5 spans both ZCU102 sites and hangs past the board's edge [ADI-F5-PHOTO].
* **The ZCU102:** J4 and J5 are in line along one edge with the modules pointing outward [UG1182]. **Their pitch is
  not published; 70.0 mm, the standard's adjacent-site pitch, is inferred**: two 69 mm modules would have 1 mm
  between them. Analog Devices says only that "the ZCU102 requires two FMC spacers" for the FMCOMMS5 [ADI-F5]; a
  forum thread, seen only as a search summary, blames "a large inductor". In the photo the tall parts are tact
  switches by each connector's pin-1 end and, beyond J5's pin-40 end, a large inductor, the power switch and the
  12 V jack (inferred). AMD publishes no 3D model [UG1182].

## 5. The connector

| role | Samtec | at JLCPCB (2026-11-25) | at DigiKey |
|---|---|---|---|
| **module, LPC, 10 mm stack** | **ASP-134604-01** | C2830435, 139 in stock, $22.55, extended | 6,594 in stock, $14.70 |
| carrier, LPC | ASP-134603-01 | C2836665, 99, $19.87 | 306, $13.73 |
| carrier, HPC | ASP-134486-01 | C22377506, 529, $21.06 | |

* **Land pattern** [SAM-604]: 0.64 mm pads on 1.27 mm pitch; rows at 1.905 and 3.175 mm either side of centre; pins
  1 to 40 span 49.53 mm; two 1.27 mm unplated holes 54.38 mm apart.
* **Stencil:** 0.152 mm thick with **0.89 mm apertures, deliberately larger than the pads**, so the solder charge
  touches paste. The connector "must be fully seated". Samtec "strongly recommends" nitrogen reflow
  [SAM-604][SAM-PROC]. CERN: "assembly of FMC connectors has proven to be critical" [CERN-COMP].
* **KiCad's own library** has the footprint, `Connector_Samtec:Samtec_FMC_ASP-134604-01_4x40_Vertical`. The agent
  checked its pads and holes against Samtec's drawing: they match. **It has no paste override**, so its paste
  apertures are pad-sized, not Samtec's 0.89 mm. There is no LPC symbol with the FMC's pin names [KICAD-FP].
* **A KiCad template** "ordered by JLCPCB and confirmed to fit": michael-betz/fmc_lpc_template [BETZ].
* No report was found of JLCPCB placing this connector, good or bad.

## 6. The carriers

Banks and clock capability from the user guides' pin tables mapped through AMD's package files; every wired LA pair
is a true P and N pair on all five sites. (`CARRIER_PIN_MAPS.md` is this repository's own table from two other
sources; they agree on the banks.)

| | ZCU102 J5 (HPC0) | ZCU102 J4 (HPC1) | ZC706 J37 (HPC) | ZC706 J5 (LPC) | ZedBoard |
|---|---|---|---|---|---|
| bank family | HP | HP | HR | HR | HR |
| LA00-16 and CLK0 | bank 66 | bank 65 | bank 11 | bank 10 | bank 34 |
| LA17-33 and CLK1 | bank 67 | LA17-21 in 66; LA22-25 in 65; LA26-29 and CLK1 in 67; **LA30-33 not connected** | bank 13 | bank 12 | bank 35 |
| clock-capable | LA00, LA17, CLK0, CLK1 | LA00, LA17, LA18, CLK0, CLK1 | LA00, LA01, CLK0, CLK1 (**not LA17, LA18**) | all four, CLK0, CLK1 | all four, CLK0, CLK1 |
| VADJ | 1.2, 1.5, 1.8 V | the same rail | 2.5 V | the same rail | 1.8 or 2.5 V |
| what the regulators can give | VADJ 10 A, 3.3 V 20 A, shared with the board | the same | VADJ 6 A, 3.3 V 10 A | the same | **VADJ 2 A; 3.3 V 3 A for the whole board** |
| 3P3VAUX | the main 3.3 V | | the main 3.3 V | | the main 3.3 V |
| PG_C2M | the VADJ regulator's power-good | | the power controller's | | the processor's reset line |
| PRSNT | an I2C expander and the JTAG bypass switch | | the same | | a PL pin |
| the FMC's I2C | the processor's I2C1 through a multiplexer | | a multiplexer | | PL pins |

**The ZCU102's revision matters** (AMD's answer record 68050, and the rev 1.0 schematic; `../DATASHEETS.md`). Between
revision D and revision 1.0, LA01 and LA09 changed places on both sites, LA18 and LA26 changed places on J5, and
LA18 on J4 moved from AB9 / AC9 to the clock pins Y8 / Y7. Vivado's board file (zcu102, 3.4) still has AB9 / AC9.
The tables here are for revision 1.0 and later. And the user guide's own text layer clips two cells of J4's table:
"AG1" for both LA16_P and LA22_N, where the schematic has AG10 and AG11.

**LVDS inputs.**

* 7-series HR banks: the on-chip termination works only with the bank at 2.5 V. At another voltage the inputs still
  work with outside termination, if the levels are in range [UG471]. Common mode 0.3 to 1.5 V, swing 100 to 600 mV
  [DS191][DS187].
* The ZCU102's HP banks at 1.8 V: 100 ohm on the chip with DIFF_TERM_ADV = TERM_100 [UG571]; common mode 0.3 to
  1.425 V, swing 100 to 600 mV [DS925].
* **So the comparators' 1.2 V common mode is in range on all three**, with on-chip termination on the ZCU102 at
  1.8 V and on the ZC706 and ZedBoard at 2.5 V. A ZedBoard at 1.8 V has none (inferred).

**JTAG and presence.** A module with no JTAG device joins TDI to TDO (rule 5.53) and grounds PRSNT_M2C_L (rule 5.74).
The ZCU102 and ZC706 put a present card into the JTAG chain, so a card with TDI and TDO open breaks the chain to the
FPGA [UG1182][UG954].

## 7. Open designs to read before drawing

| design | worth copying |
|---|---|
| **CERN FMC DIO 10i8o** [CERN-10I8O] | sub-nanosecond quad comparators with DAC thresholds, LVDS to the FPGA, VADJ at 1.8 and 2.5 V: the closest thing to this module's detector inputs |
| CERN FMC DIO 5ch TTL a [CERN-DIO5] | programmable thresholds, switched 50 ohm. Not its EEPROM |
| CERN FMC TDC, FMC DEL [CERN-TDC][CERN-DEL] | protected inputs; a verified outline |
| CERN fmc-conn-tester [CERN-CT] | a card that tests a carrier's connector soldering |
| Analog Devices FMCOMMS2/3/5 [ADI-F5-HW][ADI-FRU] | the EEPROM circuit and a FRU image to start from |
| michael-betz/fmc_lpc_template [BETZ] | a KiCad outline and footprint that JLCPCB has built |

## 8. Traps for a first FMC module

1. **A mirrored footprint.** The carrier's and the module's pin grids are mirror images. C1 belongs at (u 5.725,
   v 9.735) and H40 at (u 12.075, v 59.265).
2. **The wrong connector.** CERN shipped a bill of materials naming a different Samtec part [CERN-ISSUE34].
3. **A blank EEPROM gives 0 V on the ZCU102.** The EEPROM is on 3P3VAUX so that it can be written anyway.
4. **The VADJ record** must include 1.8 V, and the module must tolerate 2.5 V.
5. **EEPROM type and address:** a 24C02; GA1 to A0, GA0 to A1; nothing on 3P3V loading the GA pins.
6. **3P3VAUX is 20 mA**, for the EEPROM alone.
7. **TDI and TDO left open** with PRSNT grounded.
8. **A clock on a pair that is not clock-capable on some carrier.**
9. **ZCU102 J4:** LA30-33 missing, LA17-29 over three banks.
10. **G2/G3 used as a clock into the module**, the 2008 text's reading.
11. **Height:** 4.7 mm on the face toward the carrier, where the carrier may also have 4.7 mm.
12. **Paste apertures left at pad size.**
13. **No on-chip termination on a ZedBoard at 1.8 V.**
14. **VREF_A_M2C is not connected** on the ZCU102 and ZC706.
15. **Floating mounting holes.**

## Not confirmed

* The 2010 and 2019 texts of the standard.
* The ZCU102's pitch between J4 and J5, its distance from connector to board edge, and why the FMCOMMS5 collides.
* The factory setting of the ZCU102's boot-up VADJ (UG1182's table of the banks: "shipped with VADJ_FMC set to 1.8V"; its page on the SCUI: on first use, set the
  boot-up to "USE FMC EEPROM Voltage"), so whether a board reads the EEPROM at all before somebody has chosen that; and whether its controller reads EEPROMs with two-byte
  addresses.
* That the outer-face height includes the board's thickness.
* Whether JLCPCB reflows under nitrogen, and what stencil thickness it offers for this board.

## Sources

[V57] ANSI/VITA 57.1-2008, an information copy hosted by INFN (KM3NeT's repository).
[FMCHUB-PIN] https://fmchub.github.io/appendix/VITA57_FMC_HPC_LPC_SIGNALS_AND_PINOUT.html ·
[FMCHUB-T] https://github.com/FMCHUB/FMC_SINGLE_LPC_COMMERCIAL ·
[UG1182] https://docs.amd.com/v/u/en-US/ug1182-zcu102-eval-bd ·
[UG954] https://docs.amd.com/v/u/en-US/ug954-zc706-eval-board-xc7z045-ap-soc ·
[ZED-UG] https://files.digilent.com/resources/programmable-logic/zedboard/ZedBoard_HW_UG_v2_2.pdf ·
[UG471] 7-series SelectIO guide · [UG571] UltraScale SelectIO guide ·
[DS925] https://docs.amd.com/r/en-US/ds925-zynq-ultrascale-plus/LVDS-DC-Specifications-LVDS · [DS191], [DS187]
Zynq-7000 data sheets ·
[SAM-604] https://suddendocs.samtec.com/prints/asp-134604-01-mkt.pdf ·
[SAM-PROC] https://suddendocs.samtec.com/literature/searay_soldering_ch.pdf ·
[KICAD-FP] https://gitlab.com/kicad/libraries/kicad-footprints/-/tree/master/Connector_Samtec.pretty ·
[BETZ] https://github.com/michael-betz/fmc_lpc_template ·
[CERN-CHK] https://gitlab.com/ohwr/project/ed/-/wikis/schematics-checklist ·
[CERN-24C02] https://gitlab.com/ohwr/project/fmc-projects/-/wikis/eeprom_24c02 ·
[CERN-COMP] https://gitlab.com/ohwr/project/fmc-projects/-/wikis/FMC-components ·
[CERN-10I8O] https://gitlab.com/ohwr/project/fmc-dio-10i-8o/-/wikis/home ·
[CERN-DIO5] https://gitlab.com/ohwr/project/fmc-dio-5chttla/-/wikis/home ·
[CERN-TDC] https://gitlab.com/ohwr/project/fmc-tdc/-/wikis/home ·
[CERN-DEL] https://gitlab.com/ohwr/project/fmc-delay-1ns-8cha/-/wikis/home ·
[CERN-CT] https://gitlab.com/ohwr/project/fmc-conn-tester ·
[CERN-ISSUE34] https://gitlab.com/ohwr/project/fmc-delay-1ns-8cha/-/work_items/34 ·
[ADI-F5] https://analogdevicesinc.github.io/system-level/solutions/reference-designs/fmcomms5/quickstart/zcu102/ ·
[ADI-F5-HW] https://analogdevicesinc.github.io/system-level/solutions/reference-designs/fmcomms5/hardware/ ·
[ADI-FRU] https://github.com/analogdevicesinc/fru_tools ·
[ADI-EEP] https://analogdevicesinc.github.io/system-level/software/fru_dump/ ·
[FRUGY] https://github.com/MicroTCA-Tech-Lab/frugy ·
[OPS-DB] https://boards.fpgadeveloper.com/board.html?mpn=ZCU102 ·
[DEVLIN] https://militaryembedded.com/articles/adopting-fpga-io-headaches/ ·
[TRENZ] the TEF0008 data sheet at DigiKey.
