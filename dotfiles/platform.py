"""dotfiles.platform: OS detection and per-OS package-manager dispatch."""
import sys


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
