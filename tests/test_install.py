from pathlib import Path

import pytest

from dotfiles.install import install_modules

MODULES_DIR = Path(__file__).resolve().parent.parent / "modules"


def _write_module(tmp_path, name, module_toml):
    module_dir = tmp_path / "modules" / name
    module_dir.mkdir(parents=True)
    (module_dir / "module.toml").write_text(module_toml)
    return module_dir.parent  # the modules dir containing it


_FAKE_SOFTWARE_TOML = """
id = "fake"
description = "fake module with an OS-varying install command"

[[software]]
name = "FakeTool"
check = "definitely-not-a-real-command-xyz-12345"
macos = "brew install faketool"
windows = "winget install FakeTool"
manual_url = "https://example.invalid/faketool"
"""


class _FakeCompleted:
    def __init__(self, returncode):
        self.returncode = returncode


def _make_fake_run(install_calls, check_ok=False, install_ok=True):
    """subprocess.run fake. install.py calls `check` with capture_output=True and the OS
    install command without it, so that kwarg is what tells the fake which call is which
    — not the command text — matching the real implementation exactly.
    """

    def fake_run(cmd, shell=False, capture_output=False, **kwargs):
        if capture_output:
            return _FakeCompleted(returncode=0 if check_ok else 1)
        install_calls.append(cmd)
        return _FakeCompleted(returncode=0 if install_ok else 1)

    return fake_run


@pytest.mark.parametrize(
    "os_name,expected_cmd",
    [
        ("macos", "brew install faketool"),
        ("windows", "winget install FakeTool"),
    ],
)
def test_install_picks_correct_command_per_os(fake_home, tmp_path, monkeypatch, capsys, os_name, expected_cmd):
    modules_dir = _write_module(tmp_path, "fake", _FAKE_SOFTWARE_TOML)
    monkeypatch.setattr("dotfiles.install.current_os", lambda: os_name)
    install_calls = []
    monkeypatch.setattr("dotfiles.install.subprocess.run", _make_fake_run(install_calls))

    ok = install_modules(modules_dir, ["fake"])
    out = capsys.readouterr().out

    assert ok is True
    assert install_calls == [expected_cmd]
    assert "fake: FakeTool installed" in out


def test_install_with_no_os_command_prints_manual_url_and_skips_subprocess(
    fake_home, tmp_path, monkeypatch, capsys
):
    modules_dir = _write_module(tmp_path, "fake", _FAKE_SOFTWARE_TOML)
    monkeypatch.setattr("dotfiles.install.current_os", lambda: "linux")  # no linux command above
    install_calls = []
    monkeypatch.setattr("dotfiles.install.subprocess.run", _make_fake_run(install_calls))

    ok = install_modules(modules_dir, ["fake"])
    out = capsys.readouterr().out

    assert ok is True
    assert install_calls == []  # never ran an install command for a missing OS entry
    assert "fake: FakeTool has no install command for linux" in out
    assert "manual: https://example.invalid/faketool" in out


def test_install_skips_already_installed_software(fake_home, tmp_path, monkeypatch, capsys):
    modules_dir = _write_module(tmp_path, "fake", _FAKE_SOFTWARE_TOML)
    monkeypatch.setattr("dotfiles.install.current_os", lambda: "macos")
    install_calls = []
    monkeypatch.setattr("dotfiles.install.subprocess.run", _make_fake_run(install_calls, check_ok=True))

    ok = install_modules(modules_dir, ["fake"])
    out = capsys.readouterr().out

    assert ok is True
    assert install_calls == []  # already installed, never attempted an install command
    assert "fake: FakeTool already installed" in out


def test_install_reports_failure_on_nonzero_exit(fake_home, tmp_path, monkeypatch, capsys):
    modules_dir = _write_module(tmp_path, "fake", _FAKE_SOFTWARE_TOML)
    monkeypatch.setattr("dotfiles.install.current_os", lambda: "macos")
    install_calls = []
    monkeypatch.setattr(
        "dotfiles.install.subprocess.run", _make_fake_run(install_calls, install_ok=False)
    )

    ok = install_modules(modules_dir, ["fake"])
    out = capsys.readouterr().out

    assert ok is False
    assert install_calls == ["brew install faketool"]
    assert "fake: FakeTool install failed (exit 1)" in out


@pytest.mark.parametrize("on_path", [False, True])
def test_install_skips_software_whose_required_command_is_missing(
    fake_home, tmp_path, monkeypatch, capsys, on_path
):
    toml = _FAKE_SOFTWARE_TOML + 'requires = "fakehost"\n'
    modules_dir = _write_module(tmp_path, "fake", toml)
    monkeypatch.setattr("dotfiles.install.current_os", lambda: "macos")
    monkeypatch.setattr(
        "dotfiles.install.shutil.which", lambda cmd: f"/bin/{cmd}" if on_path else None
    )
    install_calls = []
    monkeypatch.setattr("dotfiles.install.subprocess.run", _make_fake_run(install_calls))

    ok = install_modules(modules_dir, ["fake"])
    out = capsys.readouterr().out

    assert ok is True
    assert install_calls == (["brew install faketool"] if on_path else [])
    assert ("FakeTool skipped (needs `fakehost` on PATH)" in out) is not on_path
