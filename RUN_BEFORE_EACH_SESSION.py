"""Run this before each session (in VS Code: open this file and click Run).

It generates the temperature block CSV for the session set in config/config.yml and saves it in
output/<batch>/<animal_id>/<session>/.

This file only starts the generator through uv (which uses python/.venv), so it works with any
Python selected in VS Code. The generator itself is in python/src/temperature_blocks/.
"""

import shutil
import subprocess
import sys
from pathlib import Path

PYTHON_PROJECT = Path(__file__).resolve().parent / "python"

if shutil.which("uv") is None:
    print("uv was not found. Run Setup.cmd once on this computer (it installs uv), then try again.")
    sys.exit(1)

result = subprocess.run(["uv", "run", "--project", str(PYTHON_PROJECT), "generate-blocks", *sys.argv[1:]])
sys.exit(result.returncode)
