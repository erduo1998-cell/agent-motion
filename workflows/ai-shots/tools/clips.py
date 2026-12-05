"""Run the current ai-shots command from scripts written for v2.0.0-rc.1."""
import os
import sys
from pathlib import Path

legacy = Path(__file__).resolve().parents[1]
current = legacy.parents[1] / "03-AI镜头生成"
args = sys.argv[1:]
if len(args) >= 2 and args[0] == "compile":
    source = Path(args[1])
    if not source.exists() and source.resolve() == legacy / "examples/paper-bridge/storyboard.json":
        args[1] = str(current / "examples/paper-bridge/storyboard.json")
os.execv(sys.executable, [sys.executable, str(current / "tools" / "clips.py"), *args])
