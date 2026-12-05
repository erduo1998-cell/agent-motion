"""Run the current template-library command from scripts written for v2.0.0-rc.1."""
import os
import sys
from pathlib import Path

legacy = Path(__file__).resolve().parents[1]
current = legacy.parents[1] / "01-拆片建库"
args = sys.argv[1:]
if len(args) >= 2 and args[0] == "add":
    source = Path(args[1])
    if not source.exists() and source.resolve() == legacy / "examples/pulse-card":
        args[1] = str(current / "examples/pulse-card")
os.execv(sys.executable, [sys.executable, str(current / "tools" / "template.py"), *args])
