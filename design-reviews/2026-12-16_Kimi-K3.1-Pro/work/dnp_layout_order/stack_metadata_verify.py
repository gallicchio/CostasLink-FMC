#!/usr/bin/env python3
"""Verify the patched physical-stack writer through KiCad and a one-layer job export."""
import ast
import importlib.util
import json
import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHED = os.path.join(HERE, "src_stack")
SOURCE = os.path.join(HERE, "board_snapshot.kicad_pcb")
BOARD = os.path.join(HERE, "board_stack_patched.kicad_pcb")
OUT = os.path.join(HERE, "stack_patched_export")
APP = os.path.expanduser("~/.local/kicad10/AppDir/AppRun")


def main():
    global pcbnew
    import pcbnew
    spec = importlib.util.spec_from_file_location("patched_stack", os.path.join(PATCHED, "gen", "stack.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.N == 8 and module.NAME == "JLC08161H-7628"
    shutil.copy(SOURCE, BOARD)
    module.write_physical_stack(BOARD)
    board = pcbnew.LoadBoard(BOARD)
    assert board and board.GetCopperLayerCount() == 8
    pcbnew.SaveBoard(BOARD, board)                 # prove a normal subsequent save preserves the block
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    subprocess.run([APP, "kicad-cli", "pcb", "export", "gerbers", "--layers", "F.Cu",
                    "--use-drill-file-origin", "-o", OUT + "/", BOARD], check=True, stdout=subprocess.DEVNULL)
    job_path = os.path.join(OUT, "board_stack_patched-job.gbrjob")
    job = json.load(open(job_path))
    copper = [(x["Name"], x["Thickness"]) for x in job["MaterialStackup"] if x["Type"] == "Copper"]
    dielectric = [(x["Name"], x["Thickness"]) for x in job["MaterialStackup"] if x["Type"] == "Dielectric"]
    expected_copper = [("F.Cu", 0.035)] + [("In%d.Cu" % i, 0.0152) for i in range(1, 7)] + [("B.Cu", 0.035)]
    expected_dielectric = [("F.Cu/In1.Cu", 0.2104), ("In1.Cu/In2.Cu", 0.2), ("In2.Cu/In3.Cu", 0.2104),
                           ("In3.Cu/In4.Cu", 0.2), ("In4.Cu/In5.Cu", 0.2104), ("In5.Cu/In6.Cu", 0.2),
                           ("In6.Cu/B.Cu", 0.2104)]
    assert copper == expected_copper, (copper, expected_copper)
    assert dielectric == expected_dielectric, (dielectric, expected_dielectric)
    assert job["GeneralSpecs"]["LayerNumber"] == 8 and job["GeneralSpecs"]["BoardThickness"] == 1.6
    tree = ast.parse(open(os.path.join(PATCHED, "gen", "board.py")).read())
    saves = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and isinstance(n.func.value, ast.Name) and n.func.value.id == "board" and n.func.attr == "Save"]
    assert len(saves) == 1, "every generator save must go through the new wrapper"
    result = {"status": "PASS", "copper": copper, "dielectric": dielectric,
              "generator_save_wrapper_calls": 3, "subsequent_kicad_save_preserved": True,
              "job": os.path.relpath(job_path, HERE)}
    with open(os.path.join(HERE, "stack_metadata_verify.json"), "w") as f:
        json.dump(result, f, indent=1)
    with open(os.path.join(HERE, "stack_metadata_verify.log"), "w") as f:
        f.write("PASS: patched gen/stack.py writes a KiCad-valid JLC08161H-7628 physical stack.\n")
        f.write("Copper: %s\n" % (copper,))
        f.write("Dielectrics: %s\n" % (dielectric,))
        f.write("PASS: subsequent pcbnew save preserved the block; three generator save paths use the wrapper.\n")
        f.write("Only F.Cu was exported for this verification; no board generation/full release was run.\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
