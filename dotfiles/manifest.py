"""dotfiles.manifest: loads modules/*/module.toml and resolves per-OS values.

A `module.toml` value for `src`/`dest` is either a plain string (used as-is
on every OS) or a table with per-OS keys, e.g. `src.macos = "..."`,
`src.linux = "..."`, `src.windows = "..."` — the key matching the current OS
wins. M1 only has modules with plain strings; the per-OS table support is
written generically now since M2 needs it for `[[dirs]]`/other modules.
"""
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path


def current_os() -> str:
    """Detect the current OS as "macos", "linux", or "windows"."""
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("win"):
        return "windows"
    return "linux"


def resolve_for_os(value: str | dict, os_name: str | None = None) -> str:
    """Resolve a module.toml src/dest value for the given (default: current) OS."""
    if isinstance(value, str):
        return value
    return value[os_name or current_os()]


@dataclass
class FileEntry:
    src: Path  # absolute path to the source file, inside the module's directory
    dest: str  # destination path string, may start with "~"


@dataclass
class Module:
    name: str
    files: list[FileEntry]


def load_module(module_dir: Path) -> Module:
    with (module_dir / "module.toml").open("rb") as f:
        data = tomllib.load(f)

    files = [
        FileEntry(
            src=module_dir / resolve_for_os(entry["src"]),
            dest=resolve_for_os(entry["dest"]),
        )
        for entry in data.get("files", [])
    ]
    return Module(name=module_dir.name, files=files)


def load_modules(modules_dir: Path, names: list[str] | None = None) -> list[Module]:
    """Load the named modules (default: every module under modules_dir)."""
    if names is None:
        names = sorted(p.name for p in modules_dir.iterdir() if (p / "module.toml").is_file())
    return [load_module(modules_dir / name) for name in names]
