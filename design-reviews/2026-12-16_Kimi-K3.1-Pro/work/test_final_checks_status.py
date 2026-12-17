#!/usr/bin/env python3
"""Exercise final_checks.main's exit status with all expensive operations mocked."""
import contextlib
import importlib.util
import io
from pathlib import Path
from types import SimpleNamespace

root = Path(__file__).resolve().parents[1] / "project"
spec = importlib.util.spec_from_file_location("final_checks", root / "tools" / "final_checks.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.subprocess.run = lambda *args, **kwargs: SimpleNamespace(returncode=0)
module.os.path.exists = lambda path: False
module.shutil.copy = lambda *args, **kwargs: None


def run_with_step(step):
    module.NOT_MET.clear()
    module.step = step
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        status = module.main()
    return status, output.getvalue()


def passing_step(name, cmd, env=None, tail=14):
    return 0


def failing_step(name, cmd, env=None, tail=14):
    if not module.NOT_MET:
        module.NOT_MET.append(("synthetic gate", "FAIL"))
    return 1


status, output = run_with_step(passing_step)
assert status == 0 and "every gate met" in output
print("all gates mocked as passing: main() -> 0")
status, output = run_with_step(failing_step)
assert status == 1 and "1 gates not met" in output
print("one gate mocked as failing: main() -> 1")
