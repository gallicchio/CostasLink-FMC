#!/usr/bin/env python3
"""Assemble the numbered answers and mandatory tables from independent audit fragments.

Sections 1-3 and 6-9 are curated in REPORT.md. This script replaces only sections 4 and 5.
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
REPORT = ROOT / "REPORT.md"


def fragment(name: str) -> list[str]:
    return (WORK / name).read_text().splitlines()


def extract(name: str, start: str, end: str, demote: int = 0) -> str:
    """Return the body after a heading up to the next named heading, demoting inner headings."""
    lines = fragment(name)
    try:
        first = next(i for i, line in enumerate(lines) if line.startswith(start))
        last = next(i for i in range(first + 1, len(lines)) if lines[i].startswith(end))
    except (StopIteration, IndexError) as exc:
        raise RuntimeError(f"Cannot extract {name}: {start!r} through {end!r}") from exc
    body = []
    for line in lines[first + 1:last]:
        match = re.match(r"^(#+) ", line)
        if match and demote:
            line = "#" * demote + line
        body.append(line)
    return "\n".join(body).strip()


def answer(title: str, *bodies: str) -> str:
    text = "\n\n".join(body for body in bodies if body)
    return f"#### {title}\n\n{text}"


def rf_answer(title: str) -> str:
    ranges = {
        "C1": ("C1 — RF and LO", "### C1 ", "### C3 "),
        "C3": ("C3 — Clocks", "### C3 ", "### F1 "),
        "F1": ("F1 — 50-ohm cross-section", "### F1 ", "### F2 "),
        "F2": ("F2 — End launch", "### F2 ", "### F3 "),
        "F3": ("F3 — As-laid extraction, cascade and C5", "### F3 ", "### F4 "),
        "F4": ("F4 — RF layout rules", "### F4 ", "### G2 "),
        "G2": ("G2 — Buck harmonics and ferrites", "### G2 ", "### G4 "),
        "G4": ("G4 — TX to RX supply and pour isolation", "### G4 ", "## Known C5"),
    }
    if title not in ranges:
        raise RuntimeError(f"Unknown RF answer {title}")
    heading, start, end = ranges[title]
    bodies = [extract("rf_audit.md", start, end, 1)]
    if title == "F3":
        bodies.append(extract("rf_audit.md", "## Known C5", "## Checked and found right", 1))
    return answer(heading, *bodies)


def build_answers() -> str:
    sections = ["## 4. Section 7 questions answered by number", "### A. New since the last outside look"]
    sections += [
        answer("A1 — Overhang, fit and support", extract("mechanical_connectors.md", "## A1 ", "## D1 ", 2)),
        answer("A2 — Inputs", extract("io_baseband.md", "### A2 ", "### A3 ", 1)),
        answer("A3 — Outputs", extract("io_baseband.md", "### A3 ", "### C2 ", 1)),
        answer("A4 — Hand repairs", extract("dnp_layout_order.md", "## A4:", "## A5:", 2)),
        answer("A5 — Corrected rail and pair gates",
               extract("system_budget.md", "### A5 ", "### A6 ", 1),
               extract("dnp_layout_order.md", "## A5:", "## E1:", 2)),
        answer("A6 — Loop filters at 5%", extract("system_budget.md", "### A6 ", "### A7 ", 1)),
        answer("A7 — Maximum 12 V budget and carrier supplies", extract("system_budget.md", "### A7 ", "### B1 ", 1)),
        "### B. The concept and its numbers",
        answer("B1 — Turnaround", extract("system_budget.md", "### B1 ", "### B2 ", 1)),
        answer("B2 — Link budget and false events", extract("system_budget.md", "### B2 ", "### B3 ", 1)),
        answer("B3 — Transmitter leakage into the local receiver", extract("system_budget.md", "### B3 ", "### B4 ", 1)),
        answer("B4 — Experiment setup and synchronization", extract("system_budget.md", "### B4 ", "### G1 ", 1)),
        "### C. The circuit against the data sheets",
        rf_answer("C1"),
        answer("C2 — Baseband", extract("io_baseband.md", "### C2 ", "### C5 ", 1)),
        rf_answer("C3"),
        answer("C4 — Power architecture", extract("power_audit.md", "## 4. C4 ", "## 5. C5 ", 2),
               "**Review reconciliation:** the labeled 11 V minimum is above the worst calculated UVLO threshold; P9 is therefore minor and applies to the lower 10/10.5 V model/note, not an 11 V startup failure."),
        answer("C5 — Interfaces",
               extract("io_baseband.md", "### C5 ", "### C6 ", 1),
               extract("power_audit.md", "## 5. C5 ", "## 6. Additional", 2)),
        answer("C6 — Equations and values against the netlist", extract("io_baseband.md", "### C6 ", "## Group rules", 1)),
        "### D. The FMC side and the connectors",
        answer("D1 — Pinout and carriers", extract("pair_polarity.md", "## D1 ", "## Missing checks", 2)),
        answer("D2 — FMC land pattern and stencil", extract("mechanical_connectors.md", "## D2 ", "## D3 ", 2)),
        answer("D3 — End-launch SMAs", extract("mechanical_connectors.md", "## D3 ", "## D4 ", 2)),
        answer("D4 — Vertical SMAs and DC jack", extract("mechanical_connectors.md", "## D4 ", "## Mandatory connector", 2)),
        "### E. Layout, DRC and the order package",
        answer("E1 — DRC rules and exclusions", extract("dnp_layout_order.md", "## E1:", "## E2:", 2)),
        answer("E2 — Latency nets, one by one", extract("dnp_layout_order.md", "## E2:", "## E3:", 2)),
        answer("E3 — Functional placement", extract("dnp_layout_order.md", "## E3:", "## E4/E5:", 2)),
        answer("E4 — Order package", extract("dnp_layout_order.md", "## E4/E5:", "### Order-page", 2)),
        answer("E5 — Silkscreen, fiducials and human inspection", extract("dnp_layout_order.md", "### Order-page", "## E6:", 2)),
        answer("E6 — Blind and omitted gates",
               extract("dnp_layout_order.md", "## E6:", "## Checked-right", 2),
               "Additionally, the unmodified `tools/final_checks.py` returned shell status 0 with three unmet gates (E6-1); the review patch returns nonzero whenever `NOT_MET` is nonempty."),
        "### F. RF layout and the simulations",
        rf_answer("F1"), rf_answer("F2"), rf_answer("F3"), rf_answer("F4"),
        "### G. Power, thermal and isolation",
        answer("G1 — Rail resistance and drop", extract("system_budget.md", "### G1 ", "### G3 ", 1)),
        rf_answer("G2"),
        answer("G3 — Worst-ambient dissipation", extract("system_budget.md", "### G3 ", "## Checked and found right", 1)),
        rf_answer("G4"),
    ]
    return "\n\n".join(sections)


def build_audits() -> str:
    return "\n\n".join([
        "## 5. Mandatory audits",
        "### 5.1 Every IC power pin, by voltage",
        extract("power_audit.md", "## 2. State definitions", "## 4. C4 ", 2),
        "### 5.2 Every differential-pair polarity, connector to chip",
        extract("pair_polarity.md", "## Method and evidence codes", "## D1 ", 2),
        "### 5.3 Connector geometry against makers' drawings and VITA 57.1",
        extract("mechanical_connectors.md", "## D2 ", "## Checked and found right", 2),
        "### 5.4 DNP parts, fitted and omitted",
        extract("dnp_layout_order.md", "## Mandatory audit 4:", "## A4:", 2),
    ])


def main() -> None:
    text = REPORT.read_text()
    start = text.index("## 4. Section 7 questions answered by number")
    middle = text.index("## 5. Mandatory audits")
    end = text.index("## 6. Checked and found right")
    updated = text[:start] + build_answers() + "\n\n" + build_audits() + "\n\n" + text[end:]
    REPORT.write_text(updated)


if __name__ == "__main__":
    main()
