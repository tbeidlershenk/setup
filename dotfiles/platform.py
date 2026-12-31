"""dotfiles.platform: OS detection and per-OS package-manager dispatch."""
import os
import sys
from pathlib import Path


def current_os() -> str:
    """Detect the current OS as "macos", "linux", or "windows"."""
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("win"):
        return "windows"
    return "linux"


def install_command_for(software, os_name: str | None = None) -> str | None:
    """The install command for a manifest.SoftwareEntry on the given (default: current) OS,
    or None if the manifest has no entry for that OS — callers should fall back to manual_url.
    """
    return software.install_commands.get(os_name or current_os())


def _windows_registry_path() -> list[str]:
    """PATH entries a newly opened Windows shell would get (machine, then user)."""
    import winreg

    entries = []
    for root, key_name in (
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
        (winreg.HKEY_CURRENT_USER, "Environment"),
    ):
        try:
            with winreg.OpenKey(root, key_name) as key:
                value, _ = winreg.QueryValueEx(key, "Path")
        except OSError:
            continue  # no such value
        entries += os.path.expandvars(value).split(os.pathsep)
    return entries


def command_env(home: Path) -> dict[str, str]:
    """The environment for running check and install commands: ours, with PATH extended by the
    places installers put commands, so software installed a moment ago is found without
    opening a new shell.
    """
    extra = [str(home / ".local" / "bin")]
    if current_os() == "macos":
        extra += ["/opt/homebrew/bin", "/usr/local/bin"]
    elif current_os() == "linux":
        extra += ["/snap/bin"]
    elif current_os() == "windows":
        extra += _windows_registry_path()
    path = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    path += [p for p in extra if p and p not in path]
    return {**os.environ, "PATH": os.pathsep.join(path)}
