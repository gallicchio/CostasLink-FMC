#!/usr/bin/env python3
"""Apply the patched DNP function and prove only DNP paste changes, using paste-only exports."""
import collections
import importlib.util
import json
import os
import re
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SRC = os.path.join(ROOT, "project")
PATCHED = os.path.join(HERE, "src_dnp")
ORIGINAL = os.path.join(HERE, "board_snapshot.kicad_pcb")
TRANSFORMED = os.path.join(HERE, "board_dnp_no_paste.kicad_pcb")
DNP = ["C775", "C860", "C861", "C862", "C870", "C871", "C872"]
APP = os.path.expanduser("~/.local/kicad10/AppDir/AppRun")


def load_function():
    path = os.path.join(PATCHED, "gen", "board.py")
    spec = importlib.util.spec_from_file_location("patched_board", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.remove_paste


def pads(board):
    return {(fp.GetReference(), pad.GetNumber()): tuple(pad.IsOnLayer(layer) for layer in
            (pcbnew.F_Paste, pcbnew.B_Paste, pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.F_Mask, pcbnew.B_Mask))
            for fp in board.GetFootprints() for pad in fp.Pads()}


def export(board, out):
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)
    subprocess.run([APP, "kicad-cli", "pcb", "export", "gerbers", "--layers", "F.Paste,B.Paste",
                    "--use-drill-file-origin", "-o", out + "/", board], check=True,
                   stdout=subprocess.DEVNULL)
    return {side: open(os.path.join(out, os.path.splitext(os.path.basename(board))[0] + "-%s_Paste.%s" %
                                                         (side, "gtp" if side == "F" else "gbp"))).read()
            for side in ("F", "B")}


def components(text):
    out = {}
    aperture = None
    ref = None
    for line in text.splitlines():
        if re.fullmatch(r"D\d+\*", line):
            aperture = line
        m = re.match(r"%TO\.C,([^*]+)\*%", line)
        if m:
            ref = m.group(1)
            block = [line]
        elif ref and line != "%TD*%":
            block.append(line)
        elif ref and line == "%TD*%":
            block.append(line)
            out[ref] = (aperture, "\n".join(block))
            ref = None
    return out


def main():
    global pcbnew
    import pcbnew
    remove_paste = load_function()
    board = pcbnew.LoadBoard(ORIGINAL)
    before = pads(board)
    for ref in DNP:
        remove_paste(board.FindFootprintByReference(ref))
    after = pads(board)
    for ref in DNP:
        assert not after[(ref, "1")][0] and not after[(ref, "1")][1]
        assert not after[(ref, "2")][0] and not after[(ref, "2")][1]
        assert after[(ref, "1")][2:] == before[(ref, "1")][2:]
        assert after[(ref, "2")][2:] == before[(ref, "2")][2:]
    changed_fitted = []
    for key, value in before.items():
        if key[0] not in DNP and after[key] != value:
            changed_fitted.append(key)
    assert not changed_fitted, changed_fitted
    pcbnew.SaveBoard(TRANSFORMED, board)
    old = export(ORIGINAL, os.path.join(HERE, "dnp_before_export"))
    new = export(TRANSFORMED, os.path.join(HERE, "dnp_after_export"))
    report = {"dnp_refs": DNP, "board_pads": len(before), "changed_fitted_pads": changed_fitted,
              "before": {}, "after": {}, "dnp_absent_after": True,
              "fitted_component_blocks_identical": True}
    for side in ("F", "B"):
        oldc, newc = components(old[side]), components(new[side])
        missing_dnp = [ref for ref in DNP if ref in newc]
        assert not missing_dnp, missing_dnp
        common = set(oldc) & set(newc)
        different = [ref for ref in common if oldc[ref] != newc[ref]]
        only_after = sorted(set(newc) - set(oldc))
        only_before = sorted(set(oldc) - set(newc) - set(DNP))
        assert not different and not only_after and not only_before, (different, only_after, only_before)
        old_flashes = old[side].count("D03*")
        new_flashes = new[side].count("D03*")
        report["before"][side] = {"flashes": old_flashes, "components": len(oldc)}
        report["after"][side] = {"flashes": new_flashes, "components": len(newc)}
        assert old_flashes - new_flashes == (10 if side == "F" else 4)
    old_total = sum(x.count("D03*") for x in old.values())
    new_total = sum(x.count("D03*") for x in new.values())
    assert new_total == old_total - 14
    report["total"] = {"before": old_total, "after": new_total,
                       "expected_fitted_flashes_preserved": new_total}
    report["status"] = "PASS"
    with open(os.path.join(HERE, "dnp_paste_verify.json"), "w") as f:
        json.dump(report, f, indent=1)
    with open(os.path.join(HERE, "dnp_paste_verify.log"), "w") as f:
        f.write("PASS: all 14 DNP pads have no paste after patched remove_paste(); copper/mask unchanged.\n")
        f.write("PASS: every non-DNP pad's paste/copper/mask layer set is unchanged.\n")
        for side in ("F", "B"):
            f.write("%s paste: %d -> %d flashes; all fitted component blocks byte-identical.\n" %
                    (side, report["before"][side]["flashes"], report["after"][side]["flashes"]))
        f.write("Total: %d -> %d flashes; exactly 14 removed, no fitted pad loses paste.\n" % (old_total, new_total))
        f.write("Paste-only exports: dnp_before_export/, dnp_after_export/.\n")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
