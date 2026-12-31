"""setup.install: installs modules' software, and that of the modules they depend on. Never touches
config files; that is `apply`.

Never shells out to an unreviewed remote script: a software entry with no install command for
the current OS only prints its manual_url, subprocess is never called for it.
"""
import shutil
import subprocess
import sys
import time
from pathlib import Path

from setup.apply import resolve_dest, resolve_home, same_content
from setup.manifest import LoginEntry, Module, SoftwareEntry, load_with_dependencies, resolved_files
from setup.platform import command_env, current_os, install_command_for


CHECK_RETRIES = 15  # after an install, 2 seconds apart

HOMEBREW_INSTALL = (
    '/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
)


def needs_homebrew(install_cmd: str, home: Path) -> bool:
    return install_cmd.startswith("brew ") and not shutil.which("brew", path=command_env(home)["PATH"])


def run_check(software: SoftwareEntry | LoginEntry, home: Path) -> subprocess.CompletedProcess:
    return subprocess.run(software.check, shell=True, capture_output=True, env=command_env(home))


def install_software(label: str, software: SoftwareEntry, home: Path, repo_dir: Path) -> str:
    """Install one entry if it's missing. Returns "already", "installed", or "incomplete"."""
    if run_check(software, home).returncode == 0:
        print(f"{label} already installed")
        return "already"

    os_name = current_os()
    install_cmd = install_command_for(software, os_name)
    if install_cmd is None:
        print(f"{label} has no install command for {os_name}")
        if software.manual_url:
            print(f"  manual: {software.manual_url}")
        return "incomplete"

    if software.requires and shutil.which(software.requires, path=command_env(home)["PATH"]) is None:
        print(f"{label} skipped (needs `{software.requires}` on PATH)")
        return "incomplete"

    if needs_homebrew(install_cmd, home):
        print(f"{label} needs Homebrew. Install it, then run this again:\n  {HOMEBREW_INSTALL}")
        return "incomplete"

    # flush: the installer writes straight to our stdout, so keep the order when piped
    print(f"{label} installing...", flush=True)
    # cwd: the repo root, so `python3 -m setup.github_release` resolves
    result = subprocess.run(install_cmd, shell=True, cwd=repo_dir, env=command_env(home))
    check = run_check(software, home)
    # Some software isn't usable until a service it installs has started (e.g. Multipass).
    for _ in range(CHECK_RETRIES if result.returncode == 0 else 0):
        if check.returncode == 0:
            break
        time.sleep(2)
        check = run_check(software, home)
    if check.returncode == 0:
        print(f"{label} installed")
        return "installed"
    if result.returncode != 0:
        print(f"{label} install failed (exit {result.returncode})")
    else:
        print(f"{label} install command succeeded, but `{software.check}` still fails (exit {check.returncode})")
        print((check.stdout + check.stderr).decode(errors="replace").strip())
    return "incomplete"


def offer_login(label: str, login: LoginEntry, home: Path) -> None:
    """If not signed in, offer to run the tool's own sign-in. Optional, so never a failure."""
    if run_check(login, home).returncode == 0:
        return
    if sys.stdin.isatty():
        try:
            if input(f"{label}: sign in now? [Y/n] ").strip().lower() in ("", "y", "yes"):
                subprocess.run(login.command, shell=True, env=command_env(home))
        except (EOFError, KeyboardInterrupt):
            print()
        if run_check(login, home).returncode == 0:
            print(f"{label}: signed in")
            return
    print(f"{label}: not signed in. To sign in later: {login.command}")


def config_in_place(module: Module, home: Path) -> bool:
    return all(same_content(f.src, resolve_dest(f.dest, home)) for f in resolved_files(module))


def install_modules(modules_dir: Path, names: list[str]) -> bool:
    """Install the software of the named modules and their dependencies. A problem with one piece
    doesn't stop the rest. Returns True if all of it is now installed.
    """
    home = resolve_home()
    modules = load_with_dependencies(modules_dir, names)
    added = [module.name for module in modules if module.name not in names]
    if added:
        print(f"also installing dependencies: {', '.join(added)}")

    installed = 0
    incomplete = []
    for module in modules:
        for software in module.software:
            label = f"{module.name}: {software.name}"
            status = install_software(label, software, home, modules_dir.parent)
            if status == "installed":
                installed += 1
            elif status == "incomplete":
                incomplete.append(label)

    failed = {label.partition(":")[0] for label in incomplete}
    for module in modules:
        if module.name not in failed:
            for login in module.logins:
                offer_login(f"{module.name}: {login.name}", login, home)
    print(f"{installed} installed, {len(incomplete)} incomplete")
    for label in incomplete:
        print(f"  incomplete: {label}")
    if installed:
        print("Open a new shell to pick up the changes.")
    unapplied = [module.name for module in modules if not config_in_place(module, home)]
    if unapplied:
        print(f"Config not in place yet. To copy it: setup apply {' '.join(unapplied)}")
    return not incomplete
