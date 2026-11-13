from pathlib import Path

from dotfiles.apply import apply_modules
from dotfiles.doctor import doctor_modules

MODULES_DIR = Path(__file__).resolve().parent.parent / "modules"


def _write_module(tmp_path, name, module_toml):
    module_dir = tmp_path / "modules" / name
    module_dir.mkdir(parents=True)
    (module_dir / "module.toml").write_text(module_toml)
    return module_dir.parent  # the modules dir containing it


def test_doctor_reports_ok_after_apply(fake_home, capsys):
    apply_modules(MODULES_DIR, ["vim"])
    ok = doctor_modules(MODULES_DIR, ["vim"])
    out = capsys.readouterr().out
    assert ok is True
    assert "vim: ~/.vimrc ok" in out
    assert "0 drift, 0 missing" in out


def test_doctor_reports_missing_when_never_applied(fake_home, capsys):
    ok = doctor_modules(MODULES_DIR, ["vim"])
    out = capsys.readouterr().out
    assert ok is False
    assert "vim: ~/.vimrc missing" in out
    assert "0 ok, 0 drift, 1 missing" in out


def test_doctor_reports_drift_when_destination_bytes_differ(fake_home, capsys):
    apply_modules(MODULES_DIR, ["vim"])
    dest = fake_home / ".vimrc"
    dest.write_text("this is hand-edited and no longer matches the repo\n")

    ok = doctor_modules(MODULES_DIR, ["vim"])
    out = capsys.readouterr().out

    assert ok is False
    assert "vim: ~/.vimrc drift (differs from repo)" in out
    assert "0 ok, 1 drift, 0 missing" in out


def test_doctor_reports_missing_for_software_check_that_does_not_exist(fake_home, capsys, tmp_path):
    modules_dir = _write_module(
        tmp_path,
        "fake",
        """
id = "fake"
description = "fake module with an uncheckable software entry"

[[software]]
name = "DefinitelyNotReal"
check = "definitely-not-a-real-command-xyz-12345"
manual_url = "https://example.invalid/install"
""",
    )

    # Must not raise even though the check command doesn't exist on this machine.
    ok = doctor_modules(modules_dir, ["fake"])
    out = capsys.readouterr().out

    assert ok is False
    assert "fake: DefinitelyNotReal missing" in out
    assert "manual: https://example.invalid/install" in out


def test_doctor_reports_installed_for_software_check_that_succeeds(fake_home, capsys, tmp_path):
    modules_dir = _write_module(
        tmp_path,
        "fake",
        """
id = "fake"
description = "fake module with an always-succeeding software entry"

[[software]]
name = "AlwaysThere"
check = "true"
""",
    )

    ok = doctor_modules(modules_dir, ["fake"])
    out = capsys.readouterr().out

    assert ok is True
    assert "fake: AlwaysThere installed" in out


def test_doctor_expands_dirs_entries_into_individual_files(fake_home, capsys, tmp_path):
    modules_dir = _write_module(
        tmp_path,
        "fontlike",
        """
id = "fontlike"
description = "a dir entry with two files"

[[dirs]]
src = "stuff"
dest = "~/.config/fontlike"
""",
    )
    stuff_dir = modules_dir / "fontlike" / "stuff"
    stuff_dir.mkdir()
    (stuff_dir / "a.txt").write_text("a")
    (stuff_dir / "b.txt").write_text("b")

    # Not applied yet: both should report missing.
    ok = doctor_modules(modules_dir, ["fontlike"])
    out = capsys.readouterr().out
    assert ok is False
    assert "fontlike: ~/.config/fontlike/a.txt missing" in out
    assert "fontlike: ~/.config/fontlike/b.txt missing" in out

    apply_modules(modules_dir, ["fontlike"])
    ok = doctor_modules(modules_dir, ["fontlike"])
    out = capsys.readouterr().out
    assert ok is True
    assert "fontlike: ~/.config/fontlike/a.txt ok" in out
    assert "fontlike: ~/.config/fontlike/b.txt ok" in out
