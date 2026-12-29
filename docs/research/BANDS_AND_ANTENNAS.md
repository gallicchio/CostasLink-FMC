# Bands and antennas: what is outside 5 to 6 GHz, and what to do about it (2026-11-25)

Jason (prologue B): "be creative here": 5 to 6 GHz was chosen for its cheap, good, directional antennas; other bands
are welcome if they come with a plan for antennas, bought or designed.

Three research agents gathered the facts on 2026-11-25: the FCC rules (from the eCFR issue of 2026-11-18), the chips
(DigiKey prices and stock read that day), and the antennas. Their source lists are long; the ones this document
leans on are at the end. Labels: **measured** (rev A), **rule** (eCFR, as read by the agent, not legal advice),
**price** (read on a seller's page that day), **est** (mine or the agent's inference).

## 1. The short answer

1. **Keep the module's own radio at 3 to 6 GHz.** Its chips (ADL5375, ADL5380, MAX2871) cost about $98 a radio, are
   on JLCPCB's shelf, and work on FR-4. Above 6 GHz the same functions cost $390 to $700 more per radio, need a
   Rogers board that JLCPCB makes only in two layers, and at 10 GHz no demodulator with a DC-coupled baseband was
   found in stock.
2. **Put any other band in a small converter at the mast**, not in the module: a mixer, an oscillator, an LNA, a PA
   and a filter. The module's 3 to 6 GHz port becomes the intermediate frequency. That unit is the same thing as
   the mast amplifier that a long coax run may need anyway (`../ROOF_AND_LAB.md`), so the roof-and-lab split and the
   band are one boundary.
3. **The first band to add that way is 10.0 to 10.5 GHz.** 500 MHz wide, no WiFi, and a 60 cm satellite-TV dish
   with a 10 GHz feed gives about 34 dBi in a 3.4 degree beam for perhaps $60 to $150 (est: amateur practice, no
   priced product found).
4. **The legal route that fits is an FCC Part 5 experimental licence**: written for scientific radio research, $140,
   two years, any allocated frequency if justified. With it the band is a technical choice. Without it the choices
   are the amateur bands, with a real question about work done for an employer, and the unlicensed bands.
5. **Not 24 GHz** (250 MHz wide: no more spectrum than 5.8 GHz, at five times the cost). **Not 60 GHz yet**: 14 GHz
   of free spectrum, but the receiver chip is AC-coupled, which this radio's always-on carrier cannot use as it is,
   and an evaluation pair is $3,200.
6. **Buy dishes; do not design patch arrays** below 24 GHz.
7. **The two directions do not need the same band.** The challenges need width. The answers do not (section 2).

## 2. What a band has to give

* **Width sets the edge.** A band-pass of width B passes a step in about 0.7 / B: 250 MHz for 3 ns, 125 MHz for 6 ns.
* **The challenge needs it; the answer needs much less.** A challenge with many levels is decided when its edge
  passes its last threshold, 0.6 of the edge for a 5 x 5 grid. An answer has two or three messages, each decided at
  its first crossing of a low threshold, about a twentieth of the edge at this link's signal-to-noise. So a 6 ns
  answer edge costs a few tenths of a nanosecond where a 6 ns challenge edge costs 3 to 4 ns. **Three wide challenge
  links and three narrow answer links** is the shape to find spectrum for.
* **A station's transmitter must be far in frequency from its receiver**: 600 MHz worked on rev A and 200 MHz did not
  (measured, REVB row 70). Two bands an octave apart would make that easy.
* **Three links of one direction share a band** and are told apart by the antennas. Narrow beams and low side lobes
  are worth more here than a few dB of gain.

## 3. The rules, in brief

| route | what it gives | the catch |
|---|---|---|
| **Part 5 experimental licence** (conventional) | any allocated frequency if justified; $140; 2 years, renewable | non-interference, shut down on request, a call sign every 30 minutes unless exempted. No current processing time found; an old FCC page said 8 to 12 weeks |
| Part 5 program licence | 5 years, many experiments | only for a college with an ABET-accredited graduate engineering program, on ground it controls; excludes the Part 15 restricted bands below 38.6 GHz |
| Part 97, amateur | 5.650 to 5.925 GHz (275 MHz), 10.0 to 10.5 GHz (500 MHz), 24.0 to 24.25 GHz, and more above; 1.5 kW; no bandwidth limit on these bands; a one-way point-to-point link may run automatically | no communications "on behalf of an employer"; nothing encoded to obscure meaning (telemetry and test emissions are allowed; no ruling found on random data); identify every 10 minutes |
| Part 15, home-built (15.23) | no authorisation needed for five or fewer devices "for personal use" | the band's technical limits still apply; "personal use" and six transmitters at one site are both doubtful for a research group |

Band by band (rule):

| band | width | who may transmit there, and how |
|---|---|---|
| 2.4 GHz | 83.5 MHz | unlicensed; narrow, and full of WiFi |
| 3.3 to 3.45 GHz | 150 MHz | amateur, by a footnote only, secondary, and can be ordered off at any time |
| 3.55 to 3.7 GHz | 150 MHz | **this is the "lightly licensed" band, and it is gone**: the 3650 to 3700 MHz service was folded into CBRS, which needs certified equipment under a database's control |
| 3.7 to 5.0 GHz | | auctioned 5G, federal, and public safety. 3.6 to 4.4 and 4.5 to 5.15 GHz are Part 15 restricted bands. Only by experimental licence |
| 5.15 to 5.895 GHz | | unlicensed WiFi. In 5.725 to 5.85 GHz a fixed point-to-point link may use 1 W with any antenna gain |
| 5.650 to 5.925 GHz | 275 MHz | amateur, secondary to radar |
| 5.925 to 7.125 GHz | 1,200 MHz | unlicensed, but **no outdoor fixed link without an automated frequency coordination system**. Only by experimental licence |
| **10.0 to 10.5 GHz** | **500 MHz** | amateur, secondary to federal radar; no pulse emissions. No reallocation proceeding found |
| 24.0 to 24.25 GHz | 250 MHz | unlicensed point-to-point needs a 33 dBi antenna or better; amateur |
| **57 to 71 GHz** | **14 GHz** | unlicensed: 40 dBm average radiated, more with antennas over 32 dBi; no protocol or bandwidth rule. Oxygen absorbs about 15 dB/km at 60 GHz |
| 71 to 76, 81 to 86 GHz | 10 GHz | a nationwide licence and a fee per link, but the transmitters must be authorised equipment and the antennas 38 dBi or more |
| ultra-wideband, 3.1 to 10.6 GHz | | not legal outdoors on fixed equipment, and about -14 dBm in 500 MHz in any case |

Rev A's bench carriers ran from 4.4 to 5.5 GHz. Whatever band the experiment uses outdoors is for the licence
conversation with the university (`../TO_FETCH.md` item 8).

## 4. The chips

| band | transmit | receive | synthesizer | added parts cost per radio | the hard part |
|---|---|---|---|---|---|
| 0.4 to 6 GHz (rev A) | ADL5375 | ADL5380 | MAX2871 | 0 (about $98 of core parts) | none new |
| 5.9 to 9 GHz | ADRF6780, $173 | LTC5594, $49, noise figure 21 to 29 dB | LMX2592 | about +$390 | 30 dB of low-noise gain ahead of the demodulator; no narrow filter found; Rogers |
| 10 to 10.5 GHz | ADRF6780 | a passive I/Q mixer and a DC-coupled baseband amplifier (the one active part, HMC908A, has no stock until April 2027) | ADF5356 or LMX2595, $146 to $185 | +$540 to +$700 | stock; the mixer's +18 dBm oscillator drive |
| 24 GHz | ADMV1013, $219, no stock until March 2027 | ADMV1014, $213 | LMX2592 | +$660 to +$920 | routing at 24 GHz; JLCPCB assembly doubtful |
| 57 to 64 GHz | HMC6300, on a $1,588 evaluation board | HMC6301, $1,588: **its baseband is AC-coupled, 45 kHz at the lowest** | on the chips | about $3,200 a radio in evaluation boards | the always-on carrier sits at DC after the receiver and would be blocked |
| 71 to 86 GHz | evaluation boards only, about $5,200 a radio; the chips are discontinued at DigiKey | | | | availability |

(Prices: DigiKey, quantity 1, 2026-11-25.)

**A mast converter needs far less than a whole radio at the new band.** The module still does the I/Q work at
3 to 6 GHz. For 10 GHz the unit is a plain mixer, a MAX2871 as the oscillator near 4.6 GHz (10.25 = 5.65 + 4.6, with
the image far away at 1 GHz), an LNA (HMC903, $70, or a satellite-receiver transistor), a PA of a quarter watt
(HMC1082, $104), and an LTCC filter (BFCN-1052+, 9.7 to 11.95 GHz, $7.78). It adds a mixer's and a wide filter's
delay, about a nanosecond (est). Its oscillator is locked to the module's reference, sent up the same coax, so the
link still carries one station's frequency to another. Not designed; a second small board after the module works.

## 5. The antennas

| band | buy first | gain, beam | isolation | price | fallback |
|---|---|---|---|---|---|
| 5 to 6 GHz | the grids already in hand | sold as 24 dBi, **measured 19 to 22** (`sim/concept/NOTES.md` section 10), about 10 degrees | | | |
| 5 to 6.4 GHz, for three links at one site | RF Elements UltraHorn TP 5-24: a horn sold for crowded towers | 24 dBi, 11 degrees | front-to-back 40 dB, "no side lobes" (no figure published), two polarizations | $299 before tax; needs the maker's waveguide-to-coax adaptor | |
| 5 to 7 GHz, one dish for both directions | a two-port dish: Ubiquiti UISP Dish (5.15 to 6.875 GHz) or KP Performance KP-6PDN-2 (4.95 to 7.125 GHz) | 30 dBi, 5 to 6 degrees | two polarizations; 20 dB between ports (Ubiquiti), 35 dB front-to-back (KP's sibling) | $159; about $230 each in a pair | |
| 3.3 to 3.8 GHz | Ubiquiti RD-3G26, if still stocked | 26 dBi, 7 degrees | front-to-back 33 dB, 35 dB between polarizations | $229 list | Laird $298, L-com $438. **Nothing cheap was found** |
| **10 to 10.5 GHz** | **a 60 cm offset satellite-TV dish with a 10 GHz feed** (a WR-90 waveguide-to-SMA transition and a small horn where the LNB sat) | about 34 dBi, 3.4 degrees (est; 63 % efficiency was measured on a 46 cm dish by W1GHZ) | no feed in the beam's way | $60 to $150 (est) | a 20 dBi horn with SMA, $356 on eBay; Jirous 68 cm dish, 33.6 dBi, about $250 plus a $109 adaptor, but only from 10.3 GHz |
| 24 GHz | Jirous JRMC-400-24/26 | 37.4 dBi, 2.0 degrees | front-to-back 64 dB | $359 | 20 dBi horns, $600 to $700 |
| 57 to 71 GHz | a WR-15 horn | 25 dBi | | $190 (eBay, option unconfirmed) to $999 | |

* **Antenna bandwidth only matters below 10 GHz.** A 250 to 500 MHz signal is 4 to 9 % of 5.8 GHz and under 5 % of
  10 GHz. Dishes and horns pass that with flat delay. A series-fed patch array would ring.
* **A home-made patch array loses to a bought dish.** JLCPCB's Rogers boards are two-layer, with track width good to
  20 %. A 16 x 16 corporate-fed array at 10 GHz is a 350 mm board that gives about 28 dBi after 4 dB of feed loss
  (est), against 34 dBi from a $100 dish, and takes weeks and a test range. Arrays earn their place at 24 GHz, or
  flat on a wall where 24 dBi is enough.
* **For the prover's three links at one site**, the horn sold for co-location (second row) is the thing to try
  before anything else: its claim is exactly the isolation test 6 of `NEXT_BOARD_PLAN.md` section 10 would measure.
* AliExpress would not be read by a program, so no price there is confirmed (`../TO_FETCH.md` item 9).

## 6. What I would do

1. **Now**: the module at 3 to 6 GHz, as planned. Ask the university about a Part 5 licence, and for which
   frequencies. Rev A's own survey found WiFi only above 5120 MHz in the lecture hall (measured, BRINGUP_LOG 4.96):
   the cleanest spectrum this radio can already reach is below that.
2. **For the prover's site**: buy one UltraHorn and one two-port dish and measure the isolation between co-sited
   links with rev A boards.
3. **When the module works**: the mast unit, first as a plain amplifier if a cable run needs it, then with a mixer
   for 10 GHz. Buy a 60 cm offset dish and a WR-90 feed early: they are cheap, and rev A can drive a borrowed
   10 GHz mixer on the bench to see what the band is like.
4. **Later, if spectrum is still the limit**: 60 GHz, with a receiver that keeps the carrier off DC.

## Not verified

* The rules were read by a research agent from the eCFR; none of this is legal advice, and an experimental licence's
  conditions are set case by case.
* The 10 GHz dish's gain and price are from amateur practice, not from a product page.
* The mast converter is a parts list, not a design: no gain, noise or spurious budget has been done.
* The UltraHorn's side lobes: the maker publishes patterns, not a number.
* Whether JLCPCB assembles parts onto its Rogers boards.

## Sources

* FCC rules: [47 CFR Part 5](https://www.ecfr.gov/current/title-47/part-5),
  [Part 15](https://www.ecfr.gov/current/title-47/part-15) (15.23, 15.205, 15.249, 15.255, 15.407),
  [Part 97](https://www.ecfr.gov/current/title-47/part-97) (97.113, 97.201, 97.301 to 97.313),
  [Part 96](https://www.ecfr.gov/current/title-47/part-96);
  ARRL on [the 3 GHz band](https://www.arrl.org/3-ghz-band).
* Chips: DigiKey product pages of 2026-11-25 for [LTC5594](https://www.digikey.com/en/products/detail/analog-devices-inc/LTC5594IUH-PBF/8346511),
  [ADRF6780](https://www.digikey.com/en/products/detail/analog-devices-inc/ADRF6780ACPZN/9485491),
  [HMC908A](https://www.digikey.com/en/products/detail/analog-devices-inc/HMC908ALC5/10270886),
  [ADMV1014](https://www.digikey.com/en/products/detail/analog-devices-inc/ADMV1014ACCZ/9739521),
  [HMC6301](https://www.digikey.com/en/products/detail/analog-devices-inc/HMC6301BG46TR/24613257).
* Antennas: [RF Elements UltraHorn](https://rfelements.com/products/ultrahorn/ultrahorn-directional-antennas/overview),
  [Ubiquiti UISP Dish](https://store.ui.com/us/en/category/wireless-antennas/products/uisp-dish),
  [KP-6PDN-2-NF](https://www.ispsupplies.com/KP-Performance-Antennas-KP-6PDN-2-NF),
  [Jirous JRMC-400-24/26](https://www.ispsupplies.com/Jirous-JRMC-400-24-26),
  W1GHZ's [antenna book](https://www.w1ghz.org/antbook/contents.htm) (offset dishes, chapter 5; feeds, chapter 6),
  RadCom's [10 GHz dish feed](https://www.microwavers.org/files/10GHz/44_45_46_radcom_aug07.pdf).
* Printed antennas: JLCPCB's [high-frequency boards](https://jlcpcb.com/pcb-fabrication/high-frequency-pcb).
