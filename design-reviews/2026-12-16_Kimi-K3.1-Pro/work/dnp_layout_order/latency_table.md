| group | net | path mm / vias / ps | all track copper, layer:mm(width mm) | pads, including branches | driver / termination class |
|---|---|---:|---|---|---|
| demodulator's pins to their 22 ohm | `DEM_QLO_S` | 1.3 / 0 / 8 | F:1.3(0.15) | R878.1,U850.15 | D0: ADL5380 25 Ω/leg to its R22; no branch |
| demodulator's pins to their 22 ohm | `DEM_QHI_S` | 1.3 / 0 / 8 | F:1.3(0.15) | R877.1,U850.16 | D0: ADL5380 25 Ω/leg to its R22; no branch |
| demodulator's pins to their 22 ohm | `DEM_ILO_S` | 1.3 / 0 / 8 | F:1.3(0.15) | R868.1,U850.4 | D0: ADL5380 25 Ω/leg to its R22; no branch |
| demodulator's pins to their 22 ohm | `DEM_IHI_S` | 1.3 / 0 / 8 | F:1.3(0.15) | R867.1,U850.3 | D0: ADL5380 25 Ω/leg to its R22; no branch |
| demodulator to baseband amplifiers | `DEM_IHI` | 97.8 / 2 / 712 | F:2.2(0.15); In2:96.2(0.12) | C862.1,R861.1,R867.2 | D1: 47 Ω/leg back-match to R200; DNP differential C; far load 400 Ω diff |
| demodulator to baseband amplifiers | `DEM_ILO` | 97.8 / 2 / 712 | F:2.2(0.15); In2:96.2(0.12) | C862.2,R860.1,R868.2 | D1: 47 Ω/leg back-match to R200; DNP differential C; far load 400 Ω diff |
| demodulator to baseband amplifiers | `DEM_QHI` | 94.9 / 2 / 692 | F:2.2(0.15); In2:93.4(0.12) | C872.1,R871.1,R877.2 | D1: 47 Ω/leg back-match to R200; DNP differential C; far load 400 Ω diff |
| demodulator to baseband amplifiers | `DEM_QLO` | 94.9 / 2 / 692 | F:2.2(0.15); In2:93.4(0.12) | C872.2,R870.1,R878.2 | D1: 47 Ω/leg back-match to R200; DNP differential C; far load 400 Ω diff |
| demodulator to baseband amplifiers | `Q_INN` | 5.2 / 2 / 52 | F:4.3(0.1/0.15); In5:1.3(0.1) | C870.1,R870.2,R872.1,U870.6 | D2: after R200 into THS summing node/R402; DNP Cf; high-Z, no line termination |
| demodulator to baseband amplifiers | `I_INN` | 5.2 / 2 / 52 | F:4.3(0.1/0.15); In5:1.3(0.1) | C860.1,R860.2,R862.1,U860.6 | D2: after R200 into THS summing node/R402; DNP Cf; high-Z, no line termination |
| demodulator to baseband amplifiers | `Q_INP` | 4.2 / 0 / 26 | F:4.5(0.1/0.15) | C871.1,R871.2,R873.1,U870.4 | D2: after R200 into THS summing node/R402; DNP Cf; high-Z, no line termination |
| demodulator to baseband amplifiers | `I_INP` | 4.2 / 0 / 26 | F:4.5(0.1/0.15) | C861.1,R861.2,R863.1,U860.4 | D2: after R200 into THS summing node/R402; DNP Cf; high-Z, no line termination |
| baseband amplifiers to their output resistors | `Q_AMPP` | 1.6 / 0 / 10 | F:6.8(0.1/0.15) | C870.2,R635.1,R872.2,R875.1,R955.1,U870.9 | A0: THS low-Z; R22, R402, ADC divider and DNP Cf branches (Q also 10 kΩ loop tap) |
| baseband amplifiers to their output resistors | `Q_AMPN` | 1.6 / 0 / 10 | F:6.4(0.1/0.15); In2:0.6(0.1) | C871.2,R636.1,R873.2,R876.1,R957.1,U870.1 | A0: THS low-Z; R22, R402, ADC divider and DNP Cf branches (Q also 10 kΩ loop tap) |
| baseband amplifiers to their output resistors | `I_AMPP` | 1.6 / 0 / 10 | F:5.5(0.1/0.15) | C860.2,R862.2,R865.1,R951.1,U860.9 | A0: THS low-Z; R22, R402, ADC divider and DNP Cf branches (Q also 10 kΩ loop tap) |
| baseband amplifiers to their output resistors | `I_AMPN` | 1.6 / 0 / 10 | F:5.2(0.1/0.15) | C861.2,R863.2,R866.1,R953.1,U860.1 | A0: THS low-Z; R22, R402, ADC divider and DNP Cf branches (Q also 10 kΩ loop tap) |
| output resistors to the comparators | `I_OUTP` | 8.1 / 0 / 49 | F:12.8(0.15) | R865.2,U902.4,U903.4,U908.4 | A1: THS +22 Ω isolation into high-Z comparator fan-out; no far termination |
| output resistors to the comparators | `Q_OUTP` | 5.0 / 0 / 30 | F:8.7(0.15) | R875.2,U906.4,U907.4 | A1: THS +22 Ω isolation into high-Z comparator fan-out; no far termination |
| output resistors to the comparators | `Q_OUTN` | 5.0 / 0 / 30 | F:8.7(0.15) | R876.2,U904.4,U905.4 | A1: THS +22 Ω isolation into high-Z comparator fan-out; no far termination |
| output resistors to the comparators | `I_OUTN` | 5.0 / 0 / 30 | F:8.7(0.15) | R866.2,U900.4,U901.4 | A1: THS +22 Ω isolation into high-Z comparator fan-out; no far termination |
| window comparators to the FMC (LVDS) | `QW3_P` | 18.3 / 1 / 122 | B:4.7(0.1); F:13.7(0.15) | J101.H13,U906.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW3_N` | 18.3 / 1 / 122 | B:4.7(0.1); F:13.7(0.15) | J101.H14,U906.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW2_P` | 18.3 / 1 / 122 | B:4.6(0.1); F:13.7(0.15) | J101.H07,U901.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW2_N` | 18.3 / 1 / 122 | B:4.6(0.1); F:13.7(0.15) | J101.H08,U901.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW1_P` | 17.2 / 1 / 115 | B:3.3(0.15); F:14.4(0.15) | J101.G06,U900.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW1_N` | 17.2 / 1 / 115 | B:3.3(0.15); F:14.4(0.15) | J101.G07,U900.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW2_N` | 16.0 / 1 / 108 | B:3.3(0.15); F:12.9(0.15) | J101.G13,U905.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW2_P` | 15.7 / 1 / 106 | B:3.3(0.15); F:12.9(0.15) | J101.G12,U905.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW4_P` | 15.2 / 1 / 103 | B:3.3(0.15); F:12.2(0.15) | J101.G09,U903.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW4_P` | 15.2 / 1 / 103 | B:1.9(0.15); F:13.6(0.15) | J101.D14,U907.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW4_N` | 15.2 / 1 / 103 | B:1.9(0.15); F:13.6(0.15) | J101.D15,U907.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW4_N` | 14.9 / 1 / 101 | B:3.3(0.15); F:12.2(0.15) | J101.G10,U903.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW3_P` | 13.4 / 1 / 92 | B:2.7(0.15); F:11.3(0.15) | J101.D08,U902.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW3_N` | 13.4 / 1 / 92 | B:2.7(0.15); F:11.3(0.15) | J101.D09,U902.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW1_P` | 12.6 / 1 / 87 | B:2.7(0.15); F:10.5(0.15) | J101.D11,U904.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW1_N` | 12.6 / 1 / 87 | B:2.7(0.15); F:10.5(0.15) | J101.D12,U904.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `SGN_I_P` | 11.4 / 1 / 79 | B:2.3(0.1); F:9.1(0.15) | J101.H10,U908.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `SGN_I_N` | 11.4 / 1 / 79 | B:2.3(0.1); F:9.1(0.15) | J101.H11,U908.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input jacks to their comparators | `IN1_JACK` | 23.2 / 1 / 151 | B:2.7(0.3); F:20.5(0.3) | J1010.1,R1010.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN2_TAP` | 12.7 / 0 / 78 | F:12.7(0.3) | R1020.2,R1021.1,R1022.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input jacks to their comparators | `IN6_TAP` | 12.1 / 0 / 74 | F:12.1(0.3) | R1060.2,R1061.1,R1062.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input jacks to their comparators | `IN0_JACK` | 10.2 / 1 / 72 | B:3.4(0.3); F:6.8(0.3) | J1000.1,R1000.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN5_TAP` | 10.1 / 0 / 61 | F:10.1(0.3) | R1050.2,R1051.1,R1052.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input jacks to their comparators | `IN4_TAP` | 10.1 / 0 / 61 | F:10.1(0.3) | R1040.2,R1041.1,R1042.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input jacks to their comparators | `IN3_TAP` | 9.6 / 0 / 58 | F:9.6(0.3) | R1030.2,R1031.1,R1032.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input jacks to their comparators | `IN3_JACK` | 7.0 / 0 / 43 | F:7.0(0.3) | J1030.1,R1030.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN2_JACK` | 7.0 / 0 / 43 | F:7.0(0.3) | J1020.1,R1020.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN0_IN` | 4.7 / 1 / 39 | B:1.5(0.1); F:5.6(0.1) | D1000.3,R1002.2,U1000.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN1_IN` | 4.6 / 1 / 38 | B:1.5(0.1); F:5.5(0.1) | D1010.3,R1012.2,U1010.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN6_IN` | 5.8 / 0 / 36 | F:6.1(0.1/0.15) | D1060.3,R1062.2,U1060.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN5_IN` | 5.8 / 0 / 36 | F:6.1(0.1/0.15) | D1050.3,R1052.2,U1050.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN4_IN` | 5.2 / 0 / 32 | F:5.5(0.1/0.15) | D1040.3,R1042.2,U1040.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN3_IN` | 4.8 / 0 / 29 | F:5.1(0.1/0.15) | D1030.3,R1032.2,U1030.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN6_JACK` | 4.3 / 0 / 26 | F:4.3(0.3) | J1060.1,R1060.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN5_JACK` | 4.3 / 0 / 26 | F:4.3(0.3) | J1050.1,R1050.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN4_JACK` | 4.3 / 0 / 26 | F:4.3(0.3) | J1040.1,R1040.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN2_IN` | 3.9 / 0 / 24 | F:3.9(0.1) | D1020.3,R1022.2,U1020.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN1_TAP` | 1.9 / 0 / 12 | B:1.9(0.3) | R1010.2,R1011.1,R1012.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input jacks to their comparators | `IN0_TAP` | 1.9 / 0 / 12 | B:1.9(0.3) | R1000.2,R1001.1,R1002.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input comparators to the FMC (LVDS) | `IN3_N` | 112.9 / 2 / 820 | F:2.3(0.1/0.15); In2:111.9(0.12) | J101.G19,R1038.1,U1030.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN3_P` | 112.9 / 2 / 820 | F:1.2(0.15); In2:111.9(0.12) | J101.G18,U1030.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN6_P` | 94.6 / 2 / 690 | F:1.2(0.15); In2:93.6(0.12) | J101.H37,U1060.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN6_N` | 94.6 / 2 / 690 | F:2.3(0.1/0.15); In2:93.6(0.12) | J101.H38,R1068.1,U1060.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN2_N` | 81.3 / 2 / 596 | F:2.3(0.1/0.15); In2:80.3(0.12) | J101.H20,R1028.1,U1020.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN2_P` | 81.3 / 2 / 596 | F:1.2(0.15); In2:80.3(0.12) | J101.H19,U1020.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN5_N` | 75.4 / 2 / 554 | F:2.3(0.1/0.15); In5:74.4(0.12) | J101.H35,R1058.1,U1050.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN5_P` | 75.4 / 2 / 554 | F:1.2(0.15); In5:74.4(0.12) | J101.H34,U1050.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN4_N` | 61.2 / 2 / 453 | F:2.3(0.1/0.15); In2:60.2(0.12) | J101.G34,R1048.1,U1040.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN4_P` | 61.1 / 2 / 453 | F:1.2(0.15); In2:60.2(0.12) | J101.G33,U1040.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN1_P` | 20.1 / 1 / 133 | B:2.9(0.1); F:17.8(0.15) | J101.C22,U1010.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN1_N` | 20.1 / 1 / 133 | B:2.9(0.1); F:18.9(0.1/0.15) | J101.C23,R1018.1,U1010.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN0_P` | 18.3 / 1 / 121 | B:1.9(0.15); F:16.7(0.15) | J101.D20,U1000.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN0_N` | 18.3 / 1 / 121 | B:1.9(0.15); F:17.8(0.1/0.15) | J101.D21,R1008.1,U1000.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| FMC to the output drivers | `OUT5` | 112.6 / 5 / 809 | B:41.3(0.1); F:0.7(0.1); In2:72.6(0.1) | J101.G37,R1150.1,U1150.3 | O0: FPGA CMOS (40 Ω model); 10 kΩ pull-down + AXC input; no series/far termination |
| FMC to the output drivers | `OUT4` | 99.1 / 4 / 684 | B:1.2(0.1/0.15); F:59.1(0.1); In2:19.6(0.1); In5:20.4(0.1) | J101.G36,R1140.1,U1140.3 | O0: FPGA CMOS (40 Ω model); 10 kΩ pull-down + AXC input; no series/far termination |
| FMC to the output drivers | `OUT3` | 83.0 / 2 / 609 | B:1.4(0.15); In2:83.0(0.1) | J101.C15,R1130.1,U1130.3 | O0: FPGA CMOS (40 Ω model); 10 kΩ pull-down + AXC input; no series/far termination |
| FMC to the output drivers | `OUT2` | 65.9 / 2 / 487 | B:1.4(0.15); In2:65.9(0.1) | J101.C14,R1120.1,U1120.3 | O0: FPGA CMOS (40 Ω model); 10 kΩ pull-down + AXC input; no series/far termination |
| FMC to the output drivers | `OUT1` | 49.2 / 3 / 372 | B:0.7(0.15); F:6.9(0.1); In2:19.7(0.1); In5:22.5(0.1) | J101.C11,R1110.1,U1110.3 | O0: FPGA CMOS (40 Ω model); 10 kΩ pull-down + AXC input; no series/far termination |
| FMC to the output drivers | `OUT0` | 34.5 / 2 / 262 | B:2.6(0.1/0.15); F:2.3(0.1); In5:32.2(0.1) | J101.C10,R1100.1,U1100.3 | O0: FPGA CMOS (40 Ω model); 10 kΩ pull-down + AXC input; no series/far termination |
| FMC to the output drivers | `OUT0_3V3` | 4.1 / 2 / 47 | F:2.5(0.1); In5:2.7(0.1) | R1101.1,U1100.4,U1101.1 | O1: AXC CMOS; 10 kΩ + LMG input; short, unterminated |
| FMC to the output drivers | `OUT1_3V3` | 2.6 / 2 / 36 | B:1.8(0.1/0.15); F:1.0(0.1) | R1111.1,U1110.4,U1111.1 | O1: AXC CMOS; 10 kΩ + LMG input; short, unterminated |
| FMC to the output drivers | `OUT3_3V3` | 1.8 / 2 / 32 | B:0.5(0.1); F:1.3(0.1); In5:1.0(0.1) | R1131.1,U1130.4,U1131.1 | O1: AXC CMOS; 10 kΩ + LMG input; short, unterminated |
| FMC to the output drivers | `OUT2_3V3` | 1.8 / 2 / 32 | B:0.5(0.1); F:1.3(0.1); In5:1.0(0.1) | R1121.1,U1120.4,U1121.1 | O1: AXC CMOS; 10 kΩ + LMG input; short, unterminated |
| FMC to the output drivers | `OUT4_3V3` | 2.3 / 0 / 14 | B:0.8(0.1); F:2.5(0.1/0.15) | R1141.1,U1140.4,U1141.1 | O1: AXC CMOS; 10 kΩ + LMG input; short, unterminated |
| FMC to the output drivers | `OUT5_3V3` | 2.3 / 0 / 14 | B:0.8(0.1); F:2.3(0.1) | R1151.1,U1150.4,U1151.1 | O1: AXC CMOS; 10 kΩ + LMG input; short, unterminated |
| FMC to the output drivers | `OUT0_DRV` | 1.6 / 0 / 9 | F:4.7(0.1/0.25) | R1102.1,U1101.4,U1101.5 | O2: LMG low-Z into its R2; short |
| FMC to the output drivers | `OUT3_DRV` | 1.6 / 0 / 9 | F:2.3(0.1/0.25) | R1132.1,U1131.4,U1131.5 | O2: LMG low-Z into its R2; short |
| FMC to the output drivers | `OUT2_DRV` | 1.6 / 0 / 9 | F:2.3(0.1/0.25) | R1122.1,U1121.4,U1121.5 | O2: LMG low-Z into its R2; short |
| FMC to the output drivers | `OUT1_DRV` | 1.6 / 0 / 9 | F:2.3(0.1/0.25) | R1112.1,U1111.4,U1111.5 | O2: LMG low-Z into its R2; short |
| FMC to the output drivers | `OUT5_DRV` | 0.6 / 0 / 4 | F:5.5(0.1/0.15/0.25) | R1152.1,U1151.4,U1151.5 | O2: LMG low-Z into its R2; short |
| FMC to the output drivers | `OUT4_DRV` | 0.6 / 0 / 4 | F:9.3(0.1/0.15/0.25) | R1142.1,U1141.4,U1141.5 | O2: LMG low-Z into its R2; short |
| output drivers to the jacks | `OUT4_JACK` | 8.1 / 0 / 50 | F:8.1(0.3) | J1140.1,R1142.2 | O3: LMG +2 Ω (not source matched) to SMA/external 50 Ω system |
| output drivers to the jacks | `OUT3_JACK` | 7.5 / 0 / 46 | F:7.5(0.3) | J1130.1,R1132.2 | O3: LMG +2 Ω (not source matched) to SMA/external 50 Ω system |
| output drivers to the jacks | `OUT2_JACK` | 7.5 / 0 / 46 | F:7.5(0.3) | J1120.1,R1122.2 | O3: LMG +2 Ω (not source matched) to SMA/external 50 Ω system |
| output drivers to the jacks | `OUT1_JACK` | 6.4 / 0 / 39 | F:6.4(0.3) | J1110.1,R1112.2 | O3: LMG +2 Ω (not source matched) to SMA/external 50 Ω system |
| output drivers to the jacks | `OUT0_JACK` | 5.9 / 0 / 36 | F:5.9(0.3) | J1100.1,R1102.2 | O3: LMG +2 Ω (not source matched) to SMA/external 50 Ω system |
| output drivers to the jacks | `OUT5_JACK` | 4.8 / 0 / 29 | F:4.8(0.3) | J1150.1,R1152.2 | O3: LMG +2 Ω (not source matched) to SMA/external 50 Ω system |
| FMC transmit pairs into the drive network | `TXQ1_N` | 61.8 / 0 / 377 | B:61.8(0.1/0.15) | J101.C27,RN721.2 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ1_P` | 61.8 / 0 / 377 | B:61.8(0.1/0.15) | J101.C26,RN721.1 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI1_N` | 60.3 / 0 / 368 | B:60.3(0.1/0.15) | J101.D24,RN701.2 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI1_P` | 60.3 / 0 / 368 | B:60.3(0.1/0.15) | J101.D23,RN701.1 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ0_P` | 59.1 / 0 / 361 | B:59.1(0.1/0.15) | J101.D26,RN721.3 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ0_N` | 59.1 / 0 / 361 | B:59.1(0.1/0.15) | J101.D27,RN721.4 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI0_N` | 56.2 / 0 / 343 | B:56.2(0.1/0.15) | J101.G25,RN701.4 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI0_P` | 56.2 / 0 / 343 | B:56.2(0.1/0.15) | J101.G24,RN701.3 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI3_N` | 55.1 / 0 / 336 | B:55.1(0.1/0.15) | J101.G28,RN700.2 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI3_P` | 55.1 / 0 / 336 | B:55.1(0.1/0.15) | J101.G27,RN700.1 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ3_N` | 54.6 / 0 / 333 | B:54.6(0.1/0.15) | J101.G31,RN720.2 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ3_P` | 54.6 / 0 / 333 | B:54.6(0.1/0.15) | J101.G30,RN720.1 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI2_N` | 53.7 / 0 / 328 | B:53.7(0.15) | J101.H29,RN700.4 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI2_P` | 53.7 / 0 / 328 | B:53.7(0.15) | J101.H28,RN700.3 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ2_P` | 53.2 / 0 / 325 | B:53.2(0.15) | J101.H31,RN720.3 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ2_N` | 53.2 / 0 / 325 | B:53.2(0.15) | J101.H32,RN720.4 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| drive network into the modulator | `TXI_JP` | 81.0 / 2 / 593 | B:10.8(0.15); In2:78.3(0.3) | R708.1,RN700.6,RN700.8,RN701.6,RN701.8 | T1: four RN68.1 branches to R174; 0.30 mm inner 35.1 Ω line; distributed, not a lumped node |
| drive network into the modulator | `TXI_JN` | 80.5 / 2 / 589 | B:8.2(0.15); In2:78.4(0.3) | R710.1,RN700.5,RN700.7,RN701.5,RN701.7 | T1: four RN68.1 branches to R174; 0.30 mm inner 35.1 Ω line; distributed, not a lumped node |
| drive network into the modulator | `TXQ_JP` | 75.9 / 2 / 558 | B:3.0(0.15); In5:75.2(0.3) | R728.1,RN720.6,RN720.8,RN721.6,RN721.8 | T1: four RN68.1 branches to R174; 0.30 mm inner 35.1 Ω line; distributed, not a lumped node |
| drive network into the modulator | `TXQ_JN` | 74.5 / 2 / 548 | B:5.6(0.15); In5:73.1(0.3) | R730.1,RN720.5,RN720.7,RN721.5,RN721.7 | T1: four RN68.1 branches to R174; 0.30 mm inner 35.1 Ω line; distributed, not a lumped node |
| drive network into the modulator | `BBQN` | 0.8 / 0 / 5 | B:2.5(0.1); F:3.4(0.1); In2:6.1(0.1) | R730.2,R731.1,R733.2,U740.9 | T2: R174 into ADL5375 +124 Ω||909 Ω and pin capacitance; very short |
| drive network into the modulator | `BBIN` | 0.8 / 0 / 5 | F:3.3(0.1/0.15) | R710.2,R711.1,R713.2,U740.22 | T2: R174 into ADL5375 +124 Ω||909 Ω and pin capacitance; very short |
| drive network into the modulator | `BBIP` | 0.7 / 0 / 4 | F:2.9(0.1/0.15) | R708.2,R709.1,R712.2,U740.21 | T2: R174 into ADL5375 +124 Ω||909 Ω and pin capacitance; very short |
| drive network into the modulator | `BBQP` | 0.7 / 0 / 4 | B:1.6(0.1); F:1.5(0.1/0.15) | R728.2,R729.1,R732.2,U740.10 | T2: R174 into ADL5375 +124 Ω||909 Ω and pin capacitance; very short |
