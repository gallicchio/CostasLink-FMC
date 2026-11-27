# JLCPCB's 8-layer, 1.6 mm stack-ups (read 2026-11-26)

**Source.** JLCPCB publishes its 4- and 6-layer stack-ups as text on jlcpcb.com/impedance and serves the 8-layer ones
only through its impedance calculator, whose page loads them by script. A public project,
https://github.com/kornilovvp/jlcpcb-altium-stackup, stores that calculator's response for every 8-layer 1.6 mm
template with 1 oz outer and 0.5 oz inner copper (`data/jlc_8L_1.6mm_outer1oz_inner0.5oz_templates.json`, which its
README dates 2026-10 and says was checked layer by layer). The figures below are from that file, read through a fetch
on 2026-11-26; each template's layers sum to the total the file gives. JLCPCB's server was not asked. **Before the
order: select 8 layers, 1.6 mm, impedance control, JLC08161H-7628 on JLCPCB's order page and compare its Layer
Stackup dialog with this table** (JLCPCB changes templates from time to time).

## JLC08161H-7628: the one this board uses (total 1.6028 mm without mask)

| layer | KiCad | thickness, mm | this board |
|---|---|---:|---|
| copper L1 | F.Cu | 0.035 | parts, the 50 ohm lines, short routes |
| prepreg 7628 x 1 | | 0.2104 | **the same as the 6-layer JLC06161H-7628's top dielectric** |
| copper L2 | In1.Cu | 0.0152 | ground |
| core | | 0.2 | |
| copper L3 | In2.Cu | 0.0152 | signals |
| prepreg 7628 x 1 | | 0.2104 | |
| copper L4 | In3.Cu | 0.0152 | ground |
| core | | 0.2 | |
| copper L5 | In4.Cu | 0.0152 | the supplies |
| prepreg 7628 x 1 | | 0.2104 | |
| copper L6 | In5.Cu | 0.0152 | signals |
| core | | 0.2 | |
| copper L7 | In6.Cu | 0.0152 | ground |
| prepreg 7628 x 1 | | 0.2104 | |
| copper L8 | B.Cu | 0.035 | parts, short routes |

The file's fee fields for this template are 330.00 fixed and 55.00 as a coefficient (the project's README: "Surcharge at
JLCPCB"; the currency and the coefficient's unit are not stated). Dielectric constants are not in the file; JLCPCB's
impedance page gives 7628 prepreg 4.4 and core 4.6.

## The others in the same file (not used)

| name | total, mm | under the top copper | fee fields |
|---|---:|---|---|
| JLC08161H-2116 (JLCPCB's default) | 1.5996 | 2116, 0.1164 mm | 0 / 0 |
| JLC08161H-2313 | 1.5236 | 2313, 0.0964 mm | 0 / 0 |
| JLC08161H-3313 | 1.5736 | 3313, 0.0994 mm | 0 / 0 |
| JLC08161H-1080 | 1.6348 | 1080, 0.0764 mm | 330 / 55 |
| JLC08161H-2116A | 1.6096 | 2116, 0.1164 mm | 550 / 110 |
| JLC08161H-2116B | 1.5716 | 2116, 0.1164 mm | 0 / 0 |
| JLC08161H-2116C | 1.5216 | 2116, 0.1194 mm | 0 / 0 |
| JLC08161H-2313A | 1.5356 | 2313, 0.0964 mm | 0 / 0 |
| JLC08161H-1080A | 1.6236 | 1080, 0.0764 mm | 550 / 110 |
| JLC08161H-1080B | 1.6456 | 1080 x 2, 0.1604 mm | 0 / 0 |
| JLC08161H-1080C | 1.5486 | 1080, 0.0764 mm | 0 / 0 |

Only the 7628 template keeps the 0.2104 mm under the top copper that every 50 ohm width, relief window and launch on
this board was solved for.
