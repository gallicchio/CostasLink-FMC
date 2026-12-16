# The identity EEPROM: its image, and writing it before the first power-up

A ZCU102 reads an FMC module's EEPROM to choose VADJ and, **with a blank EEPROM, sets VADJ to 0 V** (UG1182;
`docs/research/FMC_FACTS.md` section 3). On this module VADJ powers the level translators' FPGA side, the fast
ADC's outputs and, through CMP_EN, the comparators and the detectors' rails: with VADJ off the radio's fast
path is dark. The ZC706 and the ZedBoard do not read the EEPROM (their VADJ is set by a jumper or fixed).

## The image

`python3 tools/fru_image.py [--serial B-001] [--date 2027-01-15]` writes `hardware/fru/CostasLink-FMC_fru.bin`
(256 bytes, the M24C02's size) and a hex dump beside it; `--check FILE` reads any image back and checks every
checksum. It holds:

| record | content |
|---|---|
| board information | Jason Gallicchio and Claude; CostasLink-FMC; the serial; CostasLink-FMC rev B; the date of manufacture |
| DC load, P1 VADJ (output 0) | 1.80 V nominal, **1.71 to 2.62 V accepted**, up to 100 mA |
| DC load, P1 3P3V (output 1) | not used: 0 mA |
| DC load, P1 12P0V (output 2) | 12.0 V (11.4 to 12.6 V), up to 1 A (893 mA typical; about 0.97 A with a fan on J1400; D+2) |
| VITA 57.1 FMC main definition | single width, LPC on P1, no P2, clocks from the module to the carrier, 68 bank A signals |

From that range a ZCU102 (VADJ 1.2, 1.5 or 1.8 V) can only pick 1.8 V. The module's parts are checked at 1.8 and
2.5 V (`docs/MODEL_CHECKS.md`).

## Writing it

The EEPROM is on the carrier's own I2C bus and its auxiliary 3.3 V (both present with VADJ off), at address 0x50
(GA0 and GA1 grounded on all five carrier sites). Its write-control pin is held low by 10 kohm: it is writable.

1. **First power-up on a ZCU102, before the image is written:** in the ZCU102's System Controller UI (the SCUI
   program on the host, over the board's USB-UART), set VADJ_FMC to 1.8 V by hand. Do this before plugging the
   module in, then power-cycle with the module fitted. (UG1182 says the SCUI can force VADJ; whether its setting
   survives a power cycle is to be found on the bench.)
2. **Write the image from Linux on the carrier** (PetaLinux or the ADI image, with the at24 EEPROM driver bound to
   the FMC slot's EEPROM; the bus number depends on the carrier and the image, here 14 as on Analog Devices' ZCU102
   images):

       ls /sys/bus/i2c/devices/*-0050/eeprom
       cat CostasLink-FMC_fru.bin > /sys/bus/i2c/devices/14-0050/eeprom
       cmp CostasLink-FMC_fru.bin /sys/bus/i2c/devices/14-0050/eeprom && echo written

   Or with `i2c-tools`, one byte at a time: `i2cset -y BUS 0x50 OFFSET VALUE` for each of the 256 bytes, with
   a 5 ms pause after each write (the M24C02's write cycle).
3. Power-cycle the ZCU102 without forcing VADJ. Its system controller should now read the record and set VADJ
   to 1.8 V by itself: measure VADJ at the module (C954 or C400) to confirm.

On a ZC706 or ZedBoard the image is optional; write it all the same, so that the module carries its identity and
works first time on a ZCU102.

## A second reading of the image

`tools/fru_image.py --check` parses the image with the same reading of the specifications that wrote it. As an
independent check, the open-source frugy (MicroTCA Tech Lab, BSD licence; version 0.5.4, 2026-12-01) read
`hardware/fru/CostasLink-FMC_fru.bin` back as intended, and wrote the same content again into an image identical
to this one in all 256 bytes:

    python3 -m venv /tmp/frugy && /tmp/frugy/bin/pip install frugy
    /tmp/frugy/bin/frugy -d hardware/fru/CostasLink-FMC_fru.bin                  # board info, 3 DC loads, the FMC record
    /tmp/frugy/bin/frugy -r hardware/fru/CostasLink-FMC_fru.bin -o fru.yml
    /tmp/frugy/bin/frugy -w fru.yml -o again.bin -e 256 && cmp hardware/fru/CostasLink-FMC_fru.bin again.bin

frugy is not a dependency of the build; run this again whenever `tools/fru_image.py` changes.
