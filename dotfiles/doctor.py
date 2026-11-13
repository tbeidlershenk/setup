"""dotfiles.doctor: file-drift and software-status reporting."""
import subprocess
from pathlib import Path

from dotfiles.apply import resolve_dest, resolve_home
from dotfiles.manifest import load_modules, resolved_files
from dotfiles.platform import current_os, install_command_for


def doctor_modules(modules_dir: Path, names: list[str] | None = None) -> bool:
    """Print a file-drift and software-status report for the named modules (default: all).
    Returns True if everything is ok/installed, False if anything drifted, is missing, or
    is not installed.
    """
    home = resolve_home()
    os_name = current_os()
    counts = {"ok": 0, "drift": 0, "missing": 0}

    for module in load_modules(modules_dir, names):
        for file_entry in resolved_files(module):
            dest_path = resolve_dest(file_entry.dest, home)
            if not dest_path.is_file():
                status, label = "missing", "missing"
            elif dest_path.read_bytes() == file_entry.src.read_bytes():
                status, label = "ok", "ok"
            else:
                status, label = "drift", "drift (differs from repo)"
            counts[status] += 1
            print(f"{module.name}: {file_entry.dest} {label}")

        for software in module.software:
            result = subprocess.run(software.check, shell=True, capture_output=True)
            if result.returncode == 0:
                counts["ok"] += 1
                print(f"{module.name}: {software.name} installed")
            else:
                counts["missing"] += 1
                print(f"{module.name}: {software.name} missing")
                install_cmd = install_command_for(software, os_name)
                if install_cmd:
                    print(f"  install: {install_cmd}")
                if software.manual_url:
                    print(f"  manual: {software.manual_url}")

    print(f"{counts['ok']} ok, {counts['drift']} drift, {counts['missing']} missing")
    return counts["drift"] == 0 and counts["missing"] == 0
