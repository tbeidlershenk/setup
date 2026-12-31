from pathlib import Path

import pytest

from setup.apply import apply_modules
from setup.doctor import doctor_modules
from setup.platform import current_os

MODULES_DIR = Path(__file__).resolve().parent.parent / "modules"


def _write_module(tmp_path, name, module_toml):
    module_dir = tmp_path / "modules" / name
    module_dir.mkdir(parents=True)
    (module_dir / "module.toml").write_text(module_toml)
    return module_dir.parent  # the modules dir containing it


@pytest.fixture
def files_only(tmp_path):
    """A modules directory with one module that has a file and no software."""
    modules_dir = _write_module(tmp_path, "notes", '[[files]]\nsrc = "notes"\ndest = "~/.notes"\n')
    (modules_dir / "notes" / "notes").write_text("notes\n")
    return modules_dir


def test_doctor_reports_ok_after_apply(fake_home, files_only, capsys):
    apply_modules(files_only, ["notes"])
    ok = doctor_modules(files_only, ["notes"])
    out = capsys.readouterr().out
    assert ok is True
    assert "notes: ~/.notes ok" in out
    assert "0 drift, 0 missing" in out


def test_doctor_reports_missing_when_never_applied(fake_home, files_only, capsys):
    ok = doctor_modules(files_only, ["notes"])
    out = capsys.readouterr().out
    assert ok is False
    assert "notes: ~/.notes missing" in out
    assert "0 ok, 0 drift, 1 missing" in out


def test_doctor_reports_drift_when_destination_bytes_differ(fake_home, files_only, capsys):
    apply_modules(files_only, ["notes"])
    dest = fake_home / ".notes"
    dest.write_text("this is hand-edited and no longer matches the repo\n")

    ok = doctor_modules(files_only, ["notes"])
    out = capsys.readouterr().out

    assert ok is False
    assert "notes: ~/.notes drift (differs from repo)" in out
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


def test_doctor_resolves_per_os_src_and_dest_on_this_machine(fake_home, capsys):
    """Sanity check for M3: git/ssh have per-OS `src` tables, vscode has a per-OS `dest`
    table. doctor should resolve all three to this machine's actual OS and report `ok`
    after apply, proving resolve_for_os picks the right branch rather than crashing or
    silently comparing against the wrong file.
    """
    os_name = current_os()
    apply_modules(MODULES_DIR, ["git", "ssh", "vscode"])
    # `ok` itself isn't asserted here: vscode's [[software]] entries (the app, the
    # extensions) may legitimately be missing on the machine running this test — that's
    # orthogonal to what this sanity check cares about, which is file resolution only.
    doctor_modules(MODULES_DIR, ["git", "ssh", "vscode"])
    out = capsys.readouterr().out

    assert "git: ~/.gitconfig ok" in out
    assert "ssh: ~/.ssh/config ok" in out

    vscode_dir = {
        "macos": "~/Library/Application Support/Code/User",
        "linux": "~/.config/Code/User",
        "windows": "~/AppData/Roaming/Code/User",
    }[os_name]
    assert f"vscode: {vscode_dir}/settings.json ok" in out
    assert f"vscode: {vscode_dir}/keybindings.json ok" in out

    # The macOS gitconfig/ssh-config variants are the only ones with OS-specific lines;
    # confirm the *content* doctor compared against really is this OS's variant.
    if os_name == "macos":
        assert "osxkeychain" in (MODULES_DIR / "git" / "gitconfig.macos").read_text()
        assert "UseKeychain" in (MODULES_DIR / "ssh" / "config.macos").read_text()


def test_doctor_colors_statuses_only_on_tty_without_no_color(fake_home, capsys, monkeypatch):
    apply_modules(MODULES_DIR, ["bash"])
    (fake_home / ".bashrc").write_text("hand-edited\n")
    (fake_home / ".bash_profile").unlink()
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)

    doctor_modules(MODULES_DIR, ["bash"])
    out = capsys.readouterr().out
    assert "bash: ~/.inputrc \033[32mok\033[0m" in out
    assert "bash: ~/.bashrc \033[33mdrift (differs from repo)\033[0m" in out
    assert "bash: ~/.bash_profile \033[31mmissing\033[0m" in out

    monkeypatch.setenv("NO_COLOR", "1")
    doctor_modules(MODULES_DIR, ["bash"])
    assert "\033[" not in capsys.readouterr().out

    monkeypatch.delenv("NO_COLOR")
    monkeypatch.setattr("sys.stdout.isatty", lambda: False)
    doctor_modules(MODULES_DIR, ["bash"])
    assert "\033[" not in capsys.readouterr().out


def test_doctor_reports_login_without_counting_it(fake_home, tmp_path, capsys):
    toml = '[[logins]]\nname = "Login"\ncheck = "exit 1"\ncommand = "do-login"\n'
    modules_dir = _write_module(tmp_path, "fake", toml)
    assert doctor_modules(modules_dir, ["fake"]) is True
    out = capsys.readouterr().out
    assert "fake: Login not signed in" in out and "sign in: do-login" in out
    assert "0 ok, 0 drift, 0 missing" in out
