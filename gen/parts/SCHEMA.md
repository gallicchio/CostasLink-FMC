# A part definition, transcribed from its data sheet

One JSON file per part: `gen/parts/a/<key>.json` from the first transcription, `gen/parts/b/<key>.json` from a
second, independent one (docs/METHOD.md 2.3). `tools/check_part.py` validates a file and confirms each citation
against the data sheet's text; `tools/compare_parts.py` compares a against b. Only a definition that both checks
pass is used to build the board.

**Edit only `a/` and `b/`.** What lies beside this file, `gen/parts/<key>.json`, is a copy of `a/` that `compare_parts.py` writes
in every build; it stops on a copy that somebody edited.

**Rules for the transcriber**

* Read the data sheet itself: the PDF saved under `datasheets/<maker>/`, and its text made with
  `pdftotext -layout FILE.pdf datasheets/txt/<key>.txt`. Cite the text file's line numbers.
* **Never fill a field from memory.** A value that the data sheet does not give is `null`, and the field's `cite`
  says "not in the data sheet" or where you looked.
* A citation is `"L<line>: <words copied exactly from that line>"`, for example
  `"L412: VCCI Supply voltage 1.65 5.5 V"`. Several lines: a list of such strings. The checker fails a citation
  whose words are not on that line (within two lines) of the text file.
* Transcribe the pin table of **the package named in `package.name`**, the one the `mpn` and the JLCPCB code are.
  If the data sheet has several packages, their pin numbers differ: say which table you used.
* Voltages in volts, currents in milliamps, as numbers.

**The file**

```json
{
  "key": "tca6408a",
  "value": "TCA6408A",
  "mpn": "TCA6408ARGTR",
  "maker": "Texas Instruments",
  "lcsc": "C181499",
  "datasheet": {"file": "datasheets/ti/tca6408a.pdf", "text": "datasheets/txt/tca6408a.txt",
                "doc": "SCPS192E", "date": "2021-03", "url": "https://..."},
  "package": {"name": "RGT, VQFN-16, 3 x 3 mm, 0.5 mm pitch", "pins": 16, "exposed_pad": "GND, or leave open",
              "kicad_footprint": "Package_DFN_QFN:QFN-16-1EP_3x3mm_P0.5mm_EP1.68x1.68mm",
              "cite": "L88: ..."},
  "pins": [
    {"num": "1", "name": "VCCI", "kind": "pwr", "domain": null, "cite": "L140: ..."},
    {"num": "2", "name": "ADDR", "kind": "in", "domain": "VCCI", "cite": "L141: ..."}
  ],
  "supplies": {
    "VCCI": {"vmin": 1.65, "vmax": 5.5, "absmax": 6.5, "cite": ["L210: ...", "L190: ..."]}
  },
  "logic": [
    {"pins": ["SCL", "SDA", "ADDR", "RESET"], "domain": "VCCI",
     "vih": {"frac": 0.7}, "vil": {"frac": 0.3}, "voh": null, "vol": {"v": 0.4},
     "abs_v": 6.5, "above_rail": null, "off_state": "high impedance with the supply at 0 V",
     "clamp_ma": 20, "cite": ["L225: ...", "L192: ..."]}
  ],
  "current": {"VCCP": {"typ_ma": 0.02, "max_ma": 0.1, "cond": "all inputs static", "cite": "L260: ..."}},
  "defaults": "after power-up every port is an input; cite",
  "sequencing": "any order; cite, or null",
  "traps": ["anything that would damage the part or surprise a designer, each with its citation"],
  "figures": {"free-form name": {"value": 0, "unit": "", "cond": "", "cite": ""}},
  "notes": ""
}
```

**Fields**

* `pins[].kind`: `pwr` (a supply pin), `gnd`, `in`, `out` (push-pull), `io`, `od` (open drain or open collector),
  `ana` (analog or RF, no logic level), `pas`, `nc` (the data sheet says not connected), `lvds_in`, `lvds_out`.
  The exposed pad is a pin with `num` "EP".
* `pins[].domain`: the name of the supply pin that powers this pin's logic; `null` for supplies, grounds, analog.
* `supplies`: every supply pin name once. `vmin` and `vmax` are the recommended operating range; `absmax` the
  absolute maximum.
* `logic`: one entry per group of pins that share thresholds. A level is `{"frac": f}` (f times the domain's
  supply), `{"below": d}` (the supply minus d volts), or `{"v": x}` (a fixed voltage). `abs_v` is an absolute
  maximum that does not depend on the supply; `above_rail` is how far above its supply the pin may go, when the
  maximum is written that way. `off_state` says what the data sheet says about the pin when its supply is at 0 V
  (partial power-down, I-off, "inputs may be driven with the supply off"), or "not stated". `clamp_ma` is the
  rated input clamp current, if given.
* `current`: typical and maximum supply current per supply pin, with the conditions.
* `figures`: whatever the brief asks for about this part (gain, noise figure, delay, bandwidth...), each a number
  with its unit, its conditions and its citation.
