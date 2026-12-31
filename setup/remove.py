"""setup.remove: deletes modules' config files, after backing each one up. Leaves software alone."""
from pathlib import Path

from setup.apply import back_up, new_backup_dir, resolve_dest, resolve_home
from setup.manifest import load_modules, resolved_files


def remove_modules(modules_dir: Path, names: list[str]) -> bool:
    """Remove the named modules' files, but not those of the modules they depend on. Returns
    True unless a file couldn't be removed.
    """
    home = resolve_home()
    backup_dir = new_backup_dir(home)
    removed = failed = 0
    for module in load_modules(modules_dir, names):
        for file_entry in resolved_files(module):
            dest = resolve_dest(file_entry.dest, home)
            if not dest.is_file() and not dest.is_symlink():
                continue
            try:
                if dest.is_file():  # not a dangling symlink, which has nothing to back up
                    back_up(dest, home, backup_dir)
                dest.unlink()
            except OSError as error:  # e.g. a font that a running WezTerm holds open on Windows
                failed += 1
                print(f"{module.name}: could not remove {file_entry.dest}: {error}")
                continue
            removed += 1
            print(f"{module.name}: removed {file_entry.dest}")

    print(f"{removed} files removed, {failed} failed")
    if removed:
        print("Open a new shell to pick up the changes. If it can't find `setup`, run the bootstrap again.")
    return failed == 0
