"""dotfiles.apply: copy resolved module files to their destinations."""
import os
import shutil
from pathlib import Path

from dotfiles.manifest import load_modules, resolved_files


def resolve_home() -> Path:
    """The home directory to resolve "~" against: $DOTFILES_HOME if set, else Path.home()."""
    override = os.environ.get("DOTFILES_HOME")
    return Path(override) if override else Path.home()


def resolve_dest(dest: str, home: Path) -> Path:
    if dest == "~":
        return home
    if dest.startswith("~/"):
        return home / dest[2:]
    return Path(dest)


def same_content(src: Path, dest: Path) -> bool:
    """True if dest is an existing file whose bytes equal src's (doctor's "ok" check)."""
    return dest.is_file() and dest.read_bytes() == src.read_bytes()


def apply_modules(modules_dir: Path, names: list[str] | None = None) -> None:
    home = resolve_home()
    for module in load_modules(modules_dir, names):
        for file_entry in resolved_files(module):
            dest_path = resolve_dest(file_entry.dest, home)
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            # Replace any existing symlink (e.g. a dangling one left by an older symlinking
            # tool) with a real file, rather than letting copy2 write through it.
            if dest_path.is_symlink():
                dest_path.unlink()
            # Skip identical files: nothing to do, and a running app (e.g. WezTerm holding
            # its fonts memory-mapped on Windows) can make overwriting them fail.
            elif same_content(file_entry.src, dest_path):
                continue
            shutil.copy2(file_entry.src, dest_path)
