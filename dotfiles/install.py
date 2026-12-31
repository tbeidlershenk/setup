"""dotfiles.install: installs missing [[software]] entries via the current OS's package
manager. Never shells out to an unreviewed remote script: a software entry with no install
command for the current OS only prints its manual_url, subprocess is never called for it.
"""
import shutil
import subprocess
from pathlib import Path

from dotfiles.manifest import load_modules
from dotfiles.platform import current_os, install_command_for


def install_modules(modules_dir: Path, names: list[str] | None = None) -> bool:
    """Install every missing [[software]] entry for the named modules (default: all).
    Returns True if nothing failed (a missing OS install command falls back to printing
    manual_url, and an entry whose `requires` command isn't on PATH is skipped; neither
    counts as a failure).
    """
    os_name = current_os()
    counts = {"already": 0, "installed": 0, "failed": 0, "manual": 0, "skipped": 0}

    for module in load_modules(modules_dir, names):
        for software in module.software:
            check = subprocess.run(software.check, shell=True, capture_output=True)
            if check.returncode == 0:
                counts["already"] += 1
                print(f"{module.name}: {software.name} already installed")
                continue

            install_cmd = install_command_for(software, os_name)
            if install_cmd is None:
                counts["manual"] += 1
                print(f"{module.name}: {software.name} has no install command for {os_name}")
                if software.manual_url:
                    print(f"  manual: {software.manual_url}")
                continue

            if software.requires and shutil.which(software.requires) is None:
                counts["skipped"] += 1
                print(f"{module.name}: {software.name} skipped (needs `{software.requires}` on PATH)")
                continue

            # flush: the installer writes straight to our stdout, so keep the order when piped
            print(f"{module.name}: installing {software.name}...", flush=True)
            # cwd: the repo root, so `python3 -m dotfiles.github_release` resolves
            result = subprocess.run(install_cmd, shell=True, cwd=modules_dir.parent)
            if result.returncode == 0:
                counts["installed"] += 1
                print(f"{module.name}: {software.name} installed")
            else:
                counts["failed"] += 1
                print(f"{module.name}: {software.name} install failed (exit {result.returncode})")

    print(
        f"{counts['already']} already installed, {counts['installed']} installed, "
        f"{counts['failed']} failed, {counts['manual']} manual, "
        f"{counts['skipped']} skipped"
    )
    return counts["failed"] == 0
