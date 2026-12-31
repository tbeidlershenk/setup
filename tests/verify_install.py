"""Installs modules for real and checks the result. For CI and throwaway machines: it changes
this machine and is not collected by pytest.

Usage: python3 tests/verify_install.py [module ...]   (default: every module)
"""
import subprocess
import sys
from pathlib import Path

# Installers print characters that Windows' default output encoding can't represent.
sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
modules = sys.argv[1:] or sorted(p.parent.name for p in ROOT.glob("modules/*/module.toml"))


def dotfiles(command: str) -> str:
    """Run one dotfiles command on the modules, showing its output; exit if it fails."""
    print(f"\n=== {command} {' '.join(modules)}", flush=True)
    process = subprocess.Popen(
        [sys.executable, "dotfiles.py", command, *modules],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
    )
    lines = []
    for line in process.stdout:
        print(line, end="", flush=True)
        lines.append(line)
    if process.wait() != 0:
        sys.exit(f"FAILED: {command} exited {process.returncode}")
    return "".join(lines)


dotfiles("install")
dotfiles("doctor")
if "0 installed, 0 files written, 0 incomplete" not in dotfiles("install"):
    sys.exit("FAILED: the second install changed something")
print("\nOK: installed, verified, and unchanged by a second run")
