from pathlib import Path

import pytest

from setup.apply import apply_modules
from setup.remove import remove_modules

MODULES_DIR = Path(__file__).resolve().parent.parent / "modules"


def _files(home):
    return {p.relative_to(home).as_posix(): p.read_bytes() for p in home.rglob("*") if p.is_file()}


def test_remove_backs_up_everything_it_deletes_and_nothing_else_changes(fake_home, capsys):
    apply_modules(MODULES_DIR, ["bash", "scripts", "wezterm"])
    (fake_home / ".bashrc.local").write_text("mine\n")
    (fake_home / ".config" / "wezterm" / "keys.lua").write_bytes(b"edited by hand\n")
    before = _files(fake_home)

    assert remove_modules(MODULES_DIR, ["scripts", "wezterm"]) is True

    after = _files(fake_home)
    [backup_dir] = (fake_home / ".setup-backups").iterdir()
    prefix = f".setup-backups/{backup_dir.name}/"
    kept = {name: data for name, data in after.items() if not name.startswith(prefix)}
    backed_up = {name.removeprefix(prefix): data for name, data in after.items() if name.startswith(prefix)}
    # bash is a dependency of both, and stays.
    assert set(kept) == {
        ".bashrc", ".bash_profile", ".inputrc", ".config/starship.toml", ".bashrc.local",
    }
    assert kept | backed_up == before
    assert backed_up[".config/wezterm/keys.lua"] == b"edited by hand\n"
    assert f"{len(backed_up)} files removed, 0 failed" in capsys.readouterr().out


def test_removing_again_does_nothing(fake_home, capsys):
    assert remove_modules(MODULES_DIR, ["vim", "docker"]) is True
    assert "0 files removed" in capsys.readouterr().out
    assert list(fake_home.iterdir()) == []


def test_file_stays_if_it_cannot_be_backed_up(fake_home, monkeypatch, capsys):
    apply_modules(MODULES_DIR, ["vim", "bash"])

    def fail_for_vim(dest, home, backup_dir):
        if dest.name == ".vimrc":
            raise OSError("disk full")

    monkeypatch.setattr("setup.remove.back_up", fail_for_vim)
    assert remove_modules(MODULES_DIR, ["vim", "bash"]) is False
    assert (fake_home / ".vimrc").is_file()
    assert not (fake_home / ".inputrc").exists()
    assert "could not remove ~/.vimrc: disk full" in capsys.readouterr().out


def test_symlink_is_removed_but_not_its_target(fake_home):
    target = fake_home / "elsewhere"
    target.write_text("keep\n")
    try:
        (fake_home / ".vimrc").symlink_to(target)
        (fake_home / ".inputrc").symlink_to(fake_home / "missing")
    except OSError:
        pytest.skip("symlink creation not permitted on this machine")
    assert remove_modules(MODULES_DIR, ["vim", "bash"]) is True
    assert target.read_text() == "keep\n"
    assert not (fake_home / ".vimrc").is_symlink() and not (fake_home / ".inputrc").is_symlink()
    [backup] = (p for p in (fake_home / ".setup-backups").rglob("*") if p.is_file())
    assert backup.name == ".vimrc" and backup.read_text() == "keep\n"
