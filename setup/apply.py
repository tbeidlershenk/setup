"""setup.apply: copy resolved module files to their destinations."""
import os
import shutil
from datetime import datetime
from pathlib import Path

from setup.manifest import SCRIPTS_DEST, ScriptEntry, load_modules, resolved_files

BACKUPS_DIR = ".setup-backups"  # under home; one timestamped directory per run


def resolve_home() -> Path:
    """The home directory to resolve "~" against: $SETUP_HOME if set, else Path.home()."""
    override = os.environ.get("SETUP_HOME")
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


def new_backup_dir(home: Path) -> Path:
    """Where this run's backups go. Microseconds, so two quick runs can't share a directory."""
    return home / BACKUPS_DIR / datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")


def back_up(dest: Path, home: Path, backup_dir: Path) -> None:
    """Copy an existing file into this run's backup directory, keeping its path under home."""
    root = home if dest.is_relative_to(home) else Path(dest.anchor)
    copy = backup_dir / dest.relative_to(root)
    # Private: the files backed up may hold tokens or host names.
    (home / BACKUPS_DIR).mkdir(mode=0o700, parents=True, exist_ok=True)
    copy.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(dest, copy)
    print(f"backed up {dest} to {copy}")


def apply_modules(modules_dir: Path, names: list[str] | None = None) -> None:
    """Copy the named modules' files into place, backing up any existing file whose contents
    differ. Never installs software; that is `install`.
    """
    home = resolve_home()
    backup_dir = new_backup_dir(home)
    written = 0
    scripts = []
    for module in load_modules(modules_dir, names):
        for file_entry in resolved_files(module):
            dest_path = resolve_dest(file_entry.dest, home)
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            same = same_content(file_entry.src, dest_path)
            if dest_path.is_file() and not same:
                back_up(dest_path, home, backup_dir)
            # Replace any existing symlink (e.g. a dangling one left by an older symlinking
            # tool) with a real file, rather than letting copy2 write through it.
            if dest_path.is_symlink():
                dest_path.unlink()
            # Skip identical files: nothing to do, and a running app (e.g. WezTerm holding
            # its fonts memory-mapped on Windows) can make overwriting them fail.
            elif same:
                continue
            shutil.copy2(file_entry.src, dest_path)
            written += 1
        for script in module.scripts:
            # Always set, even on an unchanged file: Windows and network-mounted checkouts
            # can lose the executable bit.
            resolve_dest(script.dest, home).chmod(0o755)
        scripts += module.scripts
    if scripts:
        print_scripts(scripts, home)
    print(f"{written} files written")
    if written:
        print("Open a new shell to pick up the changes.")


def print_scripts(scripts: list[ScriptEntry], home: Path) -> None:
    """List the scripts just applied, and say so if their directory isn't on PATH yet."""
    print(f"Scripts on this machine ({SCRIPTS_DEST}):")
    width = max(len(script.name) for script in scripts)
    for script in scripts:
        print(f"  {script.name:<{width}}  {script.description}")
    path_dirs = [Path(p) for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    if resolve_dest(SCRIPTS_DEST, home) not in path_dirs:
        print(f"{SCRIPTS_DEST} is not on this shell's PATH: open a new bash shell to use them.")
