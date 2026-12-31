"""dotfiles.manifest: loads modules/*/module.toml and resolves per-OS values.

A `module.toml` value for `src`/`dest`/`check` is either a plain string (used as-is
on every OS) or a table with per-OS keys, e.g. `src.macos = "..."`,
`src.linux = "..."`, `src.windows = "..."` — the key matching the current OS
wins. M1 only has modules with plain strings; the per-OS table support is
written generically now since M2 needs it for `[[dirs]]`/other modules.
"""
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from dotfiles.platform import current_os

_OS_NAMES = ("macos", "linux", "windows")

SCRIPTS_DEST = "~/.local/bin"  # where [[scripts]] go; modules/bash/bashrc puts it on PATH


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
class DirEntry:
    src: Path  # absolute path to the source directory, inside the module's directory
    dest: str  # destination directory path string, may start with "~"


@dataclass
class ScriptEntry:
    name: str  # command name, i.e. the file name in SCRIPTS_DEST
    src: Path  # absolute path to the script, inside the module's directory
    description: str  # one line, shown by apply

    @property
    def dest(self) -> str:
        return f"{SCRIPTS_DEST}/{self.name}"


@dataclass
class SoftwareEntry:
    name: str
    check: str  # shell command string; "installed" if it exits 0
    install_commands: dict[str, str] = field(default_factory=dict)  # os_name -> install command
    manual_url: str | None = None
    requires: str | None = None  # command that must be on PATH before installing


@dataclass
class LoginEntry:
    name: str
    check: str  # shell command string; signed in if it exits 0
    command: str  # the tool's own interactive sign-in


@dataclass
class Module:
    name: str
    files: list[FileEntry]
    description: str = ""
    depends: list[str] = field(default_factory=list)  # modules this one doesn't work without
    dirs: list[DirEntry] = field(default_factory=list)
    software: list[SoftwareEntry] = field(default_factory=list)
    scripts: list[ScriptEntry] = field(default_factory=list)
    logins: list[LoginEntry] = field(default_factory=list)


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
    dirs = [
        DirEntry(
            src=module_dir / resolve_for_os(entry["src"]),
            dest=resolve_for_os(entry["dest"]),
        )
        for entry in data.get("dirs", [])
    ]
    software = [
        SoftwareEntry(
            name=entry["name"],
            check=resolve_for_os(entry["check"]),
            install_commands={os_name: entry[os_name] for os_name in _OS_NAMES if os_name in entry},
            manual_url=entry.get("manual_url"),
            requires=entry.get("requires"),
        )
        for entry in data.get("software", [])
    ]
    scripts = [
        ScriptEntry(
            name=entry["name"],
            src=module_dir / entry["src"],
            description=entry["description"],
        )
        for entry in data.get("scripts", [])
    ]
    logins = [
        LoginEntry(name=entry["name"], check=entry["check"], command=entry["command"])
        for entry in data.get("logins", [])
    ]
    return Module(
        name=module_dir.name,
        files=files,
        description=data.get("description", ""),
        depends=data.get("depends", []),
        dirs=dirs,
        software=software,
        scripts=scripts,
        logins=logins,
    )


def resolved_files(module: Module) -> list[FileEntry]:
    """Flat list of (src, dest) file pairs for a module, covering `[[files]]`,
    `[[scripts]]` and `[[dirs]]` entries — each dir entry expands to one FileEntry per file directly inside
    it (non-recursive). Shared by apply.py and doctor.py so the expansion isn't duplicated.
    """
    entries = list(module.files)
    entries += [FileEntry(src=script.src, dest=script.dest) for script in module.scripts]
    for dir_entry in module.dirs:
        for child in sorted(dir_entry.src.iterdir()):
            if child.is_file():
                entries.append(FileEntry(src=child, dest=f"{dir_entry.dest}/{child.name}"))
    return entries


def load_modules(modules_dir: Path, names: list[str] | None = None) -> list[Module]:
    """Load the named modules (default: every module under modules_dir)."""
    available = sorted(p.name for p in modules_dir.iterdir() if (p / "module.toml").is_file())
    if names is None:
        names = available
    unknown = [name for name in names if name not in available]
    if unknown:
        raise ValueError(f"unknown module: {', '.join(unknown)} (available: {', '.join(available)})")
    return [load_module(modules_dir / name) for name in names]


def load_with_dependencies(modules_dir: Path, names: list[str]) -> list[Module]:
    """Load the named modules and everything they depend on, dependencies first, no repeats."""
    ordered: dict[str, Module] = {}

    def visit(name: str, chain: list[str]) -> None:
        if name in chain:
            raise ValueError(f"circular dependency: {' -> '.join([*chain, name])}")
        if name in ordered:
            return
        [module] = load_modules(modules_dir, [name])
        for dependency in module.depends:
            visit(dependency, [*chain, name])
        ordered[name] = module

    for name in names:
        visit(name, [])
    return list(ordered.values())
