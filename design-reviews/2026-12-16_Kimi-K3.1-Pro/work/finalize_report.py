#!/usr/bin/env python3
"""Finalize REPORT.md's patch index and enforce completeness/provenance checks."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "REPORT.md"
LOG = ROOT / "work" / "final_report_validation.log"

PATCH_INFO = [
    ("P3-mast-ovlo.patch", "Share `OV_JACK` with both mast feeds and propagate overridden parent rails truthfully."),
    ("P6-startup-out-off.patch", "Include `5V0_OUT` in the startup-off state."),
    ("P9-jack-uvlo-doc-model.patch", "Align the low-voltage jack model/note with the safe labeled 11 V minimum."),
    ("P10-ads7953-supply.patch", "Tie ADS7953 +VBD and its bypass to `3V3_A`."),
    ("RF01-tx-attenuation-doc.patch", "Correct TX drive/attenuation arithmetic and require self-test calibration."),
    ("RF02-c5-engineering-candidate.patch", "Optional A/B C5 population only; not production-qualified and TX 6.95 GHz remains open."),
    ("RF06-detector-input-model.patch", "Use the supported AD8317 frequency-dependent input model, if full-band data permitted this patch."),
    ("RF08-vcxo-clamp-doc.patch", "Document the mandatory 0.3–3.0 V VCXO software clamp and rail tests."),
    ("IO-documentation-init-trim.patch", "Correct trim/DNP-pole/stale notes and specify AD9251/DAC60508 initialization."),
    ("PP02-zedboard-vadj-doc.patch", "Require 2.5 V for ZC706/ZedBoard HR constraints and ZedBoard J18."),
    ("DNP-remove-paste.patch", "Remove paste from all DNP pads while preserving fitted paste."),
    ("E4-stack-metadata.patch", "Write the actual JLC08161H-7628 physical stack for Gerber-job export."),
    ("E5-fiducial-doc.patch", "Correct the third back-fiducial preview coordinate only."),
    ("E6-final-checks-exit-status.patch", "Return nonzero whenever any final gate is unmet."),
    ("E6-release-failure-gates.patch", "Fail missing codes/footprint mismatches and monitor DRC-rule generation."),
    ("G1-rail-drop-comment.patch", "Correct the shortest-path resistance bound comment."),
    ("G3-thermal-finite-guard.patch", "Use the real outline and reject missing/outside/non-finite thermal inputs/results."),
    ("MC-assembly-pg-doc.patch", "Require both-face end-launch solder/inspection and correct PG_C2M documentation."),
    ("B4-pockels-safety-doc.patch", "Add the HV lockout warning and required trigger/HV sequence; no interlock is claimed."),
    ("B4-sync-equation-doc.patch", "Correct one-way delay to Δ/2 in the synchronization documents."),
]


def patch_index() -> str:
    lines = ["### Review patches", "",
             "Every patch is a `git diff` made in a review clone. From this review's `project/` directory, use `git apply ../patches/<name>`. **Apply `RF01-tx-attenuation-doc.patch` before `IO-documentation-init-trim.patch`** because they touch the same sentence; other patches are order-independent. They are proposals, not changes to the main tree.", ""]
    present = {path.name for path in (ROOT / "patches").glob("*.patch")}
    for name, description in PATCH_INFO:
        if name in present:
            lines.append(f"- `patches/{name}` — {description}")
    lines += [
        "",
        "**No patch is offered as a drop-in fix for P1/P2, the external jack/driver protection redesigns, carrier mechanical fit, RF routing/model uncertainties, HV interlock firmware, PA thermal hardware, or the SNR/isolation system requirements.** Those need coordinated circuit/layout/firmware changes and the measurements listed in their findings. In particular, RF-02 is an engineering A/B option, not a release fix.",
        "",
        "### Validation and audit reproduction",
        "",
        "The baseline commands above were run first. The seven specialist audits then ran independently; their exact commands and machine-readable outputs are preserved in:",
        "",
        "- `work/power_audit.md` §8 and `work/power_audit/`: 100 devices, 212 supply pins, all eight states and maker-page queries.",
        "- `work/pair_polarity.md` reproduction section and `work/pair_polarity/`: placed-board traces, carrier/XDC checks and report-coverage validation.",
        "- `work/mechanical_connectors.md` reproduction section and `work/mechanical_connectors/`: committed-board geometry, mounting, launch and 160-pad FMC audits.",
        "- `work/io_baseband.md` reproduction section and `work/io_baseband/`: equation/netlist audit and all 843-component/2,766-pin comparison.",
        "- `work/system_budget.md` reproduction section and `work/system_budget/`: loop, budget, copper, island, synchronization, self-test and thermal analyses.",
        "- `work/dnp_layout_order.md` reproduction section and `work/dnp_layout_order/`: DNP states, 164 repair operations, 121 latency nets, release/BOM/CPL/geometry checks and patch tests.",
        "- `work/rf_audit.md` reproduction section and `work/rf_audit/`: independent FEM, layout, device sensitivity and the C5 candidate evaluation.",
        "",
        "Final validation commands were:",
        "",
        "```sh",
        "python3 work/test_final_checks_status.py > work/test_final_checks_status.log 2>&1",
        "(cd project && python3 tests/test_model.py) > work/test_model_patched.log 2>&1",
        "python3 work/validate_all_patches.py",
        "python3 work/assemble_review.py",
        "python3 work/finalize_report.py",
        "```",
        "",
        "`work/patch_validation.log` records the combined clean-clone apply, whitespace and AST checks. `work/test_model_patched.log` retains 13/13 wired-fault catches. `work/system_budget/thermal_guard_tests.txt` records seven thermal guard tests; `work/dnp_layout_order/` retains the 14-pad paste, physical-stack and release fault-injection tests. `work/rf_audit/` retains the selected-candidate RX pass and residual TX 6.95 GHz failure. No full build/release was rerun after the proposal patches; the report distinguishes original-board evidence from patched-source validation.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    text = REPORT.read_text()
    text = text.replace("Reviewed commit: `f66d640`. This report is in progress; provisional statements are replaced as evidence is gathered.",
                        "Reviewed commit: `f66d640`. Independent outside review, completed 2026-12-16. All measurements are calculations/scripts unless explicitly called estimates; no hardware was built.")
    text = text.replace(" when generated", "")
    text = text.replace("No literal `/home/...` or `/Users/...` paths were found by the tracked-tree scan.",
                        "No literal absolute home-directory paths were found by the tracked-tree scan.")
    marker = "### Review patches\n"
    text = text[:text.index(marker)] + patch_index()

    # Normalize confidence cells in the findings table while retaining method detail in each finding.
    start = text.index("## 2. Findings table")
    end = text.index("## 3. Findings in full")
    table = text[start:end].splitlines()
    ids = []
    for i, line in enumerate(table):
        if not line.startswith("|") or line.startswith("|---") or line.startswith("| ID "):
            continue
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) != 8:
            raise AssertionError(f"Malformed finding row: {line}")
        finding_id = cells[1]
        ids.append(finding_id)
        confidence = cells[3].lower()
        cells[3] = "suspected" if "suspected" in confidence else "likely" if "likely" in confidence else "verified"
        table[i] = "| " + " | ".join(cells[1:-1]) + " |"
    assert len(ids) == len(set(ids)), "duplicate finding ID"
    text = text[:start] + "\n".join(table) + "\n\n" + text[end:]

    # Every table finding has a full entry, and every referenced patch exists.
    findings = text[text.index("## 3. Findings in full"):text.index("## 4. Section 7 questions")]
    missing_full = [finding_id for finding_id in ids if not re.search(r"^### " + re.escape(finding_id) + r"\b", findings, re.M)]
    assert not missing_full, f"findings without full entries: {missing_full}"
    references = set(re.findall(r"patches/[A-Za-z0-9_.-]+\.patch", text))
    missing_patches = [ref for ref in sorted(references) if not (ROOT / ref).is_file()]
    assert not missing_patches, f"missing patch references: {missing_patches}"

    required = ["## 1. Verdict", "## 2. Findings table", "## 3. Findings in full",
                "## 4. Section 7 questions answered by number", "## 5. Mandatory audits",
                "## 6. Checked and found right", "## 7. Could not check, and why",
                "## 8. Publishing concerns", "## 9. Patches and reproduction"]
    assert all(text.count(heading) == 1 for heading in required)
    for group, letters in [("A", 7), ("B", 4), ("C", 6), ("D", 4), ("E", 6), ("F", 4), ("G", 4)]:
        for number in range(1, letters + 1):
            assert re.search(r"^#### " + group + str(number) + r"\b", text, re.M), f"missing {group}{number}"
    for audit in ("5.1", "5.2", "5.3", "5.4"):
        assert f"### {audit} " in text
    for stale in ("This report is in progress", "Three most important findings: pending",
                  "Most likely dead-on-arrival causes and mitigations: pending",
                  "when generated", "after integration", "Additional audit-specific scripts"):
        assert stale not in text, stale
    assert "/home/" not in text and "/tmp/" not in text

    verdict = text[text.index("## 1. Verdict"):text.index("## 2. Findings table")]
    assert len([line for line in verdict.splitlines() if line.strip()]) <= 11  # heading plus at most ten content lines
    REPORT.write_text(text)
    results = [f"PASS: {len(ids)} unique findings, all with full entries",
               f"PASS: {len(references)} referenced patch files exist; {len(list((ROOT / 'patches').glob('*.patch')))} total patch files",
               "PASS: sections 1-9, A1-G4 and audits 5.1-5.4 are complete",
               "PASS: no provisional paths/placeholders; verdict is within ten content lines"]
    LOG.write_text("\n".join(results) + "\n")
    print("\n".join(results))


if __name__ == "__main__":
    main()
