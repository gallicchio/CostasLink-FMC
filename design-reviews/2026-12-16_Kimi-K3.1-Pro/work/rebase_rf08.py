#!/usr/bin/env python3
"""Generate RF08's documentation diff after the IO and PP02 bring-up patches."""
from pathlib import Path
import difflib

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / "project" / "docs" / "BRINGUP.md"
before = path.read_text()
needle = "- **The fan** (J1400): on from power-up; writing GPIO0 low turns it off (DESIGN_NOTES.md 19.5).\n"
addition = """- **VCXO control and rails**: the SPI driver must clamp the requested DAC8551 control voltage to **0.3 to 3.0 V,
  inclusive**, before converting it to a code; the 3.3 V full-scale output is not a licence to use the ends of that
  range. This is a driver requirement, not a claim that the firmware exists. Test the minimum and maximum settings
  with a meter on VCXO_VC (telemetry channel 0 reads half), including attempts below 0.3 V and above 3.0 V, and
  repeat with 3V3_A and 3V3_PLL_RX at their low and high rail limits. Confirm the TS5A3159 selection in both loop
  modes. With the oscillators powered, the control must stay inside 0.3 to 3.0 V; power-up, shutdown and loop hold
  must not overshoot 3.0 V or back-drive an off rail.
"""
assert before.count(needle) == 1
assert "VCXO control and rails" not in before
after = before.replace(needle, addition + needle, 1)
header = """RF08: VCXO SPI-driver clamp and rail-test requirement

Documentation only. Require the actual SPI driver to clamp DAC8551 control requests to 0.3 to 3.0 V inclusive and test those limits at both rails and in both loop modes. No firmware implementation is claimed and no hardware definitions change. Apply after IO-documentation-init-trim.patch and PP02-zedboard-vadj-doc.patch.
"""
diff = "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                   fromfile="a/docs/BRINGUP.md", tofile="b/docs/BRINGUP.md", n=3))
(ROOT / "patches" / "RF08-vcxo-clamp-doc.patch").write_text(header + diff)
