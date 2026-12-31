"""dotfiles.doctor: file-drift and software-status reporting."""
import os
import subprocess
import sys
from pathlib import Path

from dotfiles.apply import resolve_dest, resolve_home, same_content
from dotfiles.manifest import load_modules, resolved_files
from dotfiles.platform import command_env, current_os, install_command_for

COLORS = {"ok": "32", "drift": "33", "missing": "31"}  # ANSI green / yellow / red


def _use_color() -> bool:
    """Color only on a TTY, and never when NO_COLOR is set (https://no-color.org)."""
    if os.environ.get("NO_COLOR") or not sys.stdout.isatty():
        return False
    if sys.platform == "win32":
        os.system("")  # enables ANSI (VT) processing in the classic Windows console
    return True


def doctor_modules(modules_dir: Path, names: list[str] | None = None) -> bool:
    """Print a file-drift and software-status report for the named modules (default: all).
    Returns True if everything is ok/installed, False if anything drifted, is missing, or
    is not installed.
    """
    home = resolve_home()
    os_name = current_os()
    counts = {"ok": 0, "drift": 0, "missing": 0}
    color = _use_color()

    def paint(status: str, text: str) -> str:
        return f"\033[{COLORS[status]}m{text}\033[0m" if color else text

    for module in load_modules(modules_dir, names):
        for file_entry in resolved_files(module):
            dest_path = resolve_dest(file_entry.dest, home)
            if not dest_path.is_file():
                status, label = "missing", "missing"
            elif same_content(file_entry.src, dest_path):
                status, label = "ok", "ok"
            else:
                status, label = "drift", "drift (differs from repo)"
            counts[status] += 1
            print(f"{module.name}: {file_entry.dest} {paint(status, label)}")

        for software in module.software:
            result = subprocess.run(
                software.check, shell=True, capture_output=True, env=command_env(home)
            )
            if result.returncode == 0:
                counts["ok"] += 1
                print(f"{module.name}: {software.name} {paint('ok', 'installed')}")
            else:
                counts["missing"] += 1
                print(f"{module.name}: {software.name} {paint('missing', 'missing')}")
                install_cmd = install_command_for(software, os_name)
                if install_cmd:
                    print(f"  install: {install_cmd}")
                if software.manual_url:
                    print(f"  manual: {software.manual_url}")

        for login in module.logins:
            result = subprocess.run(
                login.check, shell=True, capture_output=True, env=command_env(home)
            )
            # Signing in is optional, so it isn't counted.
            if result.returncode == 0:
                print(f"{module.name}: {login.name} {paint('ok', 'signed in')}")
            else:
                print(f"{module.name}: {login.name} {paint('drift', 'not signed in')}")
                print(f"  sign in: {login.command}")

    print(", ".join(f"{counts[s]} {paint(s, s)}" for s in COLORS))
    return counts["drift"] == 0 and counts["missing"] == 0
