"""Offline verification of the existing runtime pins, without installing anything."""
import json
import platform
from importlib.metadata import version
from pathlib import Path

pins = [line.split("==") for line in Path("backend/constraints-docker.txt").read_text().splitlines()
        if line and not line.startswith("#")]
mismatches = [name for name, expected in pins if version(name) != expected]
print(json.dumps({"python": platform.python_version(), "pins_checked": len(pins), "mismatches": mismatches}))
if mismatches:
    raise SystemExit(1)
