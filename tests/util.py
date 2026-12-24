import os
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
ROOT = SRC.parent


def run_cli(*args, env=None, cwd=None, input=None):
    full_env = dict(os.environ if env is None else env)
    full_env["PYTHONPATH"] = str(SRC) + (os.pathsep + full_env["PYTHONPATH"] if full_env.get("PYTHONPATH") else "")
    return subprocess.run(
        [sys.executable, "-m", "hookenv", *args],
        capture_output=True,
        text=True,
        cwd=cwd,
        env=full_env,
        input=input,
        encoding="utf-8",
        errors="replace",
    )
