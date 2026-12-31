"""The grid's verdicts do not depend on who started it (skeletor#25).

`./skel` exports `PYTHONPATH` and `PYTHONSAFEPATH`, so a grid started under it
handed this checkout's `scripts/` to every tree it scaffolded.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

from scripts.paths import PROJECT_ROOT

pytestmark = [pytest.mark.unit]

VERIFY = PROJECT_ROOT / "bin" / "skeletor-verify"

#: Runs the real `main()` up to its first step, which is replaced by a report of
#: what a child sees: spawned bare, through `run()`, and through `run()` with a
#: gate's own PYTHONPATH.
DRIVER = """
import importlib.machinery, importlib.util, json, subprocess, sys
from pathlib import Path

loader = importlib.machinery.SourceFileLoader("verify_under_test", sys.argv[1])
verify = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
sys.modules[loader.name] = verify
loader.exec_module(verify)
ask = [sys.executable, "-c",
       "import json, os; print(json.dumps({k: os.environ.get(k) for k in ('PYTHONPATH', 'PYTHONSAFEPATH', 'KEPT')}))"]

def report():
    here = Path.cwd()
    seen = {
        "bare": json.loads(subprocess.run(ask, capture_output=True, text=True, check=True).stdout),
        "run": json.loads(verify.run(ask, cwd=here)[1]),
        "gate": json.loads(verify.run(ask, cwd=here, env_extra={"PYTHONPATH": "/the/tree"})[1]),
    }
    print(json.dumps(seen))
    raise SystemExit(0)

verify.load_scaffolder = report
sys.argv = [sys.argv[1]]
verify.main()
"""


def test_a_grid_started_under_the_wrapper_hands_its_children_no_python_path(tmp_path):
    env = {**os.environ, "PYTHONPATH": str(PROJECT_ROOT), "PYTHONSAFEPATH": "1", "KEPT": "yes"}
    done = subprocess.run(
        [sys.executable, "-B", "-c", DRIVER, str(VERIFY)], cwd=tmp_path, env=env, capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr
    clean = {"PYTHONPATH": None, "PYTHONSAFEPATH": None, "KEPT": "yes"}
    assert json.loads(done.stdout) == {
        "bare": clean,
        "run": clean,
        "gate": {**clean, "PYTHONPATH": "/the/tree"},
    }
