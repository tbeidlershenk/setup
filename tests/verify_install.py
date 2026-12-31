"""Bootstraps the setup command and installs modules for real, then checks the result. For CI
and throwaway machines: it changes this machine and is not collected by pytest.

Usage: python3 tests/verify_install.py [module ...]   (default: every module)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

# Installers print characters that Windows' default output encoding can't represent.
sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
WINDOWS = os.name == "nt"
SHELL = "/bin/zsh" if sys.platform == "darwin" else "/bin/bash"
BIN = Path.home() / ".local" / "bin"
modules = sys.argv[1:] or sorted(p.parent.name for p in ROOT.glob("modules/*/module.toml"))


def run(title: str, command: list[str], expect: int = 0, **kwargs) -> str:
    """Run a command, showing its output; exit unless it returns the expected code."""
    print(f"\n=== {title}", flush=True)
    process = subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", **kwargs
    )
    lines = []
    for line in process.stdout:
        print(line, end="", flush=True)
        lines.append(line)
    if process.wait() != expect:
        sys.exit(f"FAILED: {title} exited {process.returncode}")
    return "".join(lines)


GIT_BASH = r"C:\Program Files\Git\bin\bash.exe"


def bootstrap(title: str) -> str:
    """Run the bootstrap the way the README does, but from this checkout."""
    # CI machines may have ~/.local/bin on PATH already; a new machine doesn't.
    path = os.pathsep.join(p for p in os.environ["PATH"].split(os.pathsep) if Path(p) != BIN)
    env = {**os.environ, "PATH": path, "SHELL": SHELL, "SETUP_REPO": str(ROOT)}
    if WINDOWS:
        # powershell is Windows' built-in 5.1, the oldest version supported.
        script = f"Get-Content -Raw '{ROOT / 'bootstrap.ps1'}' | Invoke-Expression; setup --help; exit $LASTEXITCODE"
        return run(title, ["powershell", "-NoProfile", "-Command", "$ErrorActionPreference='Stop'; " + script], env=env)
    with open(ROOT / "bootstrap.sh") as script:
        return run(title, ["bash"], stdin=script, env=env)


def new_shell_command() -> list[str]:
    """`setup` as a newly opened shell finds it."""
    if WINDOWS:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            if str(BIN) not in winreg.QueryValueEx(key, "Path")[0].split(";"):
                sys.exit("FAILED: the launcher is not on the user PATH")
        # Git Bash finds the launcher without an extension.
        run("setup in Git Bash", [GIT_BASH, "-c", '"$HOME/.local/bin/setup" --help'])
        return [str(BIN / "setup.cmd")]
    clean_path = "/usr/local/bin:/usr/bin:/bin"
    env = {**os.environ, "PATH": clean_path}
    run("setup in a new shell", [SHELL, "-lic", "command -v setup"], env=env)
    return [str(BIN / "setup")]


if WINDOWS:
    # The curl command in Git Bash, into a folder of its own so the next one also starts fresh.
    with open(ROOT / "bootstrap.sh") as script, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        env = {**os.environ, "SETUP_REPO": str(ROOT), "SETUP_DIR": str(Path(temp) / "clone")}
        run("bootstrap in Git Bash", [GIT_BASH], stdin=script, env=env)
        new_shell_command()
        run("setup in cmd", [str(BIN / "setup.cmd"), "--help"])
bootstrap("bootstrap")
command = new_shell_command()
if "Added" in bootstrap("bootstrap again"):
    sys.exit("FAILED: the second bootstrap changed PATH again")


run("a failure is reported", [*command, "install", "no-such-module"], expect=1)


def setup(subcommand: str) -> str:
    return run(f"{subcommand} {' '.join(modules)}", [*command, subcommand, *modules])


setup("install")
setup("apply")
setup("doctor")
if "0 installed, 0 incomplete" not in setup("install"):
    sys.exit("FAILED: the second install changed something")
if "0 files written" not in setup("apply").splitlines():
    sys.exit("FAILED: the second apply changed something")
setup("remove")
if "0 files removed, 0 failed" not in setup("remove"):
    sys.exit("FAILED: the first remove left files behind")
print("\nOK: bootstrapped, installed, verified, unchanged by a second run, and removed")
