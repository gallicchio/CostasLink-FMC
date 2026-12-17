#!/usr/bin/env python3
"""Mocked fault injection for the release hard failures and monitored project-rule step."""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHED = os.path.join(HERE, "src_e6")
sys.path[:0] = [os.path.join(PATCHED, "mfg"), os.path.join(PATCHED, "gen"), os.path.join(PATCHED, "tools")]
import make_release as MR
import final_checks as FC

ORIGINAL_STEP = FC.step


def release_case(name, code, nbad):
    out = os.path.join(HERE, "e6_mock", name, "release")
    if os.path.exists(os.path.dirname(out)):
        shutil.rmtree(os.path.dirname(out))
    os.makedirs(out)
    MR.OUT = out
    part = {"R1": dict(value="1k", fp="Lib:R_0402_1005Metric", lcsc=code, mpn="MOCK-MPN", dnp=False)}
    MR.parts = lambda: part
    MR.RC.code_check = lambda rows, P: ([], [], [])
    MR.RC.predictions = lambda fitted, fps, fits: {}
    MR.RC.datum_shift = lambda fp, fit: (0.0, 0.0)
    MR.RC.simulate = lambda fitted, fps, fits, rows, aux: ([], [])
    MR.FC.report = lambda *args, **kwargs: (nbad, [])
    MR.FC.read_board_full = lambda path: {"fps": [], "aux": (0, 0)}
    MR.FC.FITS = {}
    MR.jlc_rotation.VIEWER_HALF_TURN = set()
    MR.jlc_rotation.ROTATION_NA = set()
    MR.jlc_rotation.verify_bottom_convention = lambda path: ("top-bottom", "mock")
    MR.jlc_rotation.cpl_rotation = lambda *args, **kwargs: 0.0
    MR.jlc_rotation.checked = lambda *args: True
    MR.jlc_rotation.correction = lambda *args: (0, "sure", "mock")

    def run_cli(args, **kwargs):
        if "pos" in args:
            dest = args[args.index("-o") + 1]
            with open(dest, "w") as f:
                f.write("Ref,Val,Package,PosX,PosY,Rot,Side\n")

    MR.kienv.run_cli = run_cli
    rc = MR.main()
    return {"case": name, "returncode": rc, "release_dir": os.path.relpath(out, HERE)}


def monitored_step_case():
    calls = []

    class StopHere(Exception):
        pass

    def fake_step(name, cmd, env=None, tail=14):
        calls.append(name)
        if any(str(x).endswith("gen/project.py") for x in cmd):
            assert name == "the project's design rules", name
            raise StopHere
        return 0

    def forbidden_run(*args, **kwargs):
        raise AssertionError("gen/project.py reached an unmonitored subprocess.run")

    FC.step = fake_step
    FC.subprocess.run = forbidden_run
    old_argv = sys.argv
    sys.argv = ["final_checks.py"]
    try:
        FC.main()
    except StopHere:
        pass
    finally:
        sys.argv = old_argv
    assert calls[-1] == "the project's design rules", calls
    source = open(os.path.join(PATCHED, "tools", "final_checks.py")).read()
    assert "return 1 if NOT_MET else 0" in source
    assert "sys.exit(main())" in source
    return {"case": "monitored gen/project.py", "calls": calls, "not_met_exit_patch_preserved": True}


def step_failure_case():
    class Result:
        returncode = 1
        stdout = ""
        stderr = ""

    FC.subprocess.run = lambda *args, **kwargs: Result()
    FC.NOT_MET[:] = []
    rc = ORIGINAL_STEP("injected failure", ["mock-command"])
    assert rc == 1 and FC.NOT_MET and FC.NOT_MET[-1][0] == "injected failure"
    return {"case": "step records nonzero exit", "returncode": rc, "not_met": FC.NOT_MET[-1]}


def main():
    results = []
    baseline = release_case("baseline_valid", "C_MOCK", 0)
    assert baseline["returncode"] == 0, baseline
    results.append(baseline)
    missing = release_case("missing_lcsc", "", 0)
    assert missing["returncode"] == 1, missing
    results.append(missing)
    footprint = release_case("footprint_nbad", "C_MOCK", 1)
    assert footprint["returncode"] == 1, footprint
    results.append(footprint)
    results.append(monitored_step_case())
    results.append(step_failure_case())
    result = {"status": "PASS", "results": results}
    with open(os.path.join(HERE, "e6_failure_gates_verify.json"), "w") as f:
        json.dump(result, f, indent=1)
    with open(os.path.join(HERE, "e6_failure_gates_verify.log"), "w") as f:
        f.write("PASS: valid mocked release returns 0.\n")
        f.write("PASS: missing fitted LCSC code returns 1 even with no other failure.\n")
        f.write("PASS: footprint-check nbad=1 returns 1 even with no other failure.\n")
        f.write("PASS: gen/project.py is called by monitored step; concurrent NOT_MET exit-status patch preserved.\n")
        f.write("PASS: monitored step records an injected nonzero exit in NOT_MET.\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
