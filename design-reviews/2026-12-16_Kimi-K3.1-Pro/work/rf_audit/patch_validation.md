# Conservative patch follow-up validation

## Patches written

### `patches/RF01-tx-attenuation-doc.patch`

- Changes only `docs/DESIGN_NOTES.md` sections 6.3–6.7.
- Corrects the static-model ADL5375 corner output to **−8.37 to −5.60 dBm at 5.8 GHz** and the +20 dBm attenuator starting range to **5.6 to 8.4 dB**, with self-test calibration on each carrier.
- Removes the two stale “13 dB in hand” statements. No resistor values or hardware definitions changed.

### `patches/RF08-vcxo-clamp-doc.patch`

- Changes only `docs/BRINGUP.md`.
- Requires the actual SPI driver to clamp requested DAC8551 control voltage to **0.3 to 3.0 V inclusive** before code conversion.
- Adds meter and telemetry checks at both rails, both loop modes, out-of-range write attempts, and power transitions. It explicitly does not claim firmware exists.

Both patches carry their scope/qualification in leading descriptions accepted by `git apply`.

## Validation performed

1. Authored in a clean `f66d640` clone under `work/rf_audit/patch_work`, not among unrelated ongoing working-tree edits.
2. `git -C work/rf_audit/patch_work diff --check`: **PASS**.
3. Independently cloned to `work/rf_audit/apply_check`; for each patch, `git apply --check` followed by `git apply`: **PASS**.
4. `git -C work/rf_audit/apply_check diff --check`: **PASS**.
5. `cmp work/rf_audit/source_docs.diff work/rf_audit/applied_docs.diff`: **PASS**, so independent application reproduced the authored changes exactly.
6. Content assertions found the RF01 output/attenuation/calibration text and RF08 clamp/no-firmware-claim text. The only changed paths were `docs/BRINGUP.md` and `docs/DESIGN_NOTES.md`; no `.kicad_pcb` or `.kicad_sch` file changed.
7. RF06 arithmetic is preserved in `work/rf_audit/rf06_check.txt`: exact parallel-resistor calculation gives **2.7625 dB**, correcting the earlier 2.81 dB value in `work/rf_audit.md`. AD8317 Table 1 has only 5.8 GHz inside the 3.9–7.2 GHz cascade band.

The temporary authoring/apply-check clones were removed after these checks. No build, `final_checks`, release generation, installation, network access, or new EM solve was run.

## Omissions and preserved evidence

### RF02 C5 engineering candidate — omitted, no source regeneration

An order-correct population patch was **not** written. Current source, repository history, the release artifacts, and the offline JLC cache do not provide LCSC identifiers for:

- LQW15AN3N3G00D (needed for L811, L831 and L761);
- GJM1555C1H220JB01D (needed for C1350);
- GJM1555C1HR10WB01D (needed for C774).

Only GJM1555C1H2R2WB01D for C1300 was recoverable from history (`C88887`). Guessing the other identifiers or writing an incomplete population would not be conservative. No population source definitions were edited and no `build/board_input.json` regeneration was performed.

The existing candidate evidence is unchanged in `work/rf_audit/c5_selected_verdicts.log` and `work/rf_audit/c5_final_candidates.json`: RX model PASS; TX marginal 4.9–6.0 GHz pass; TX 6.95 GHz failure remains. This is not production qualification. C774 was fitted at baseline 0.3 pF and would remain fitted at 0.1 pF in any later candidate. C775 remains DNP and untouched.

### RF06 detector input model — omitted

`patches/RF06-detector-input-model.patch` was not written. Only one Table 1 frequency row (5.8 GHz) lies inside the cascade band; a wideband model would require an unsupported interpolation. The calculation and omission reason are in `work/rf_audit/rf06_check.txt`.

### Other requested exclusions

No RF04 routing, RF05 extraction, RF07 solver, or RF09 PDN edits were attempted. No board, schematic, resistor-value, or DNP-flag changes were made.
