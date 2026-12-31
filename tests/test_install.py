from pathlib import Path

import pytest

from setup.apply import apply_modules
from setup.install import install_modules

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
        self.stdout = b""
        self.stderr = b"why it failed"


def _make_fake_run(install_calls, check_ok=False, install_ok=True):
    """subprocess.run fake. install.py calls `check` with capture_output=True and the OS
    install command without it, so that kwarg is what tells the fake which call is which
    — not the command text — matching the real implementation exactly. Once an install
    succeeds, `check` passes.
    """
    state = {"installed": check_ok}

    def fake_run(cmd, shell=False, capture_output=False, **kwargs):
        if capture_output:
            return _FakeCompleted(returncode=0 if state["installed"] else 1)
        install_calls.append(cmd)
        state["installed"] = install_ok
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
    monkeypatch.setattr("setup.install.current_os", lambda: os_name)
    monkeypatch.setattr("setup.install.shutil.which", lambda cmd, path: f"/bin/{cmd}")
    install_calls = []
    monkeypatch.setattr("setup.install.subprocess.run", _make_fake_run(install_calls))

    ok = install_modules(modules_dir, ["fake"])
    out = capsys.readouterr().out

    assert ok is True
    assert install_calls == [expected_cmd]
    assert "fake: FakeTool installed" in out


def test_install_with_no_os_command_prints_manual_url_and_skips_subprocess(
    fake_home, tmp_path, monkeypatch, capsys
):
    modules_dir = _write_module(tmp_path, "fake", _FAKE_SOFTWARE_TOML)
    monkeypatch.setattr("setup.install.current_os", lambda: "linux")  # no linux command above
    install_calls = []
    monkeypatch.setattr("setup.install.subprocess.run", _make_fake_run(install_calls))

    ok = install_modules(modules_dir, ["fake"])
    out = capsys.readouterr().out

    assert ok is False  # not fully installed, so not a success
    assert install_calls == []  # never ran an install command for a missing OS entry
    assert "fake: FakeTool has no install command for linux" in out
    assert "manual: https://example.invalid/faketool" in out


def test_install_skips_already_installed_software(fake_home, tmp_path, monkeypatch, capsys):
    modules_dir = _write_module(tmp_path, "fake", _FAKE_SOFTWARE_TOML)
    monkeypatch.setattr("setup.install.current_os", lambda: "macos")
    install_calls = []
    monkeypatch.setattr("setup.install.subprocess.run", _make_fake_run(install_calls, check_ok=True))

    ok = install_modules(modules_dir, ["fake"])
    out = capsys.readouterr().out

    assert ok is True
    assert install_calls == []  # already installed, never attempted an install command
    assert "fake: FakeTool already installed" in out


def test_install_reports_failure_on_nonzero_exit(fake_home, tmp_path, monkeypatch, capsys):
    modules_dir = _write_module(tmp_path, "fake", _FAKE_SOFTWARE_TOML)
    monkeypatch.setattr("setup.install.shutil.which", lambda cmd, path: f"/bin/{cmd}")
    monkeypatch.setattr("setup.install.current_os", lambda: "macos")
    install_calls = []
    monkeypatch.setattr(
        "setup.install.subprocess.run", _make_fake_run(install_calls, install_ok=False)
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
    monkeypatch.setattr("setup.install.current_os", lambda: "macos")
    monkeypatch.setattr(
        "setup.install.shutil.which", lambda cmd, path: f"/bin/{cmd}" if on_path else None
    )
    install_calls = []
    monkeypatch.setattr("setup.install.subprocess.run", _make_fake_run(install_calls))

    ok = install_modules(modules_dir, ["fake"])
    out = capsys.readouterr().out

    assert ok is on_path
    assert install_calls == (["brew install faketool"] if on_path else [])
    assert ("FakeTool skipped (needs `fakehost` on PATH)" in out) is not on_path


def test_install_detects_software_still_missing_after_a_successful_command(
    fake_home, tmp_path, monkeypatch, capsys
):
    modules_dir = _write_module(tmp_path, "fake", _FAKE_SOFTWARE_TOML)
    monkeypatch.setattr("setup.install.shutil.which", lambda cmd, path: f"/bin/{cmd}")
    monkeypatch.setattr("setup.install.current_os", lambda: "macos")
    monkeypatch.setattr(
        "setup.install.subprocess.run",
        lambda cmd, capture_output=False, **kwargs: _FakeCompleted(1 if capture_output else 0),
    )
    monkeypatch.setattr("setup.install.time.sleep", lambda seconds: None)
    assert install_modules(modules_dir, ["fake"]) is False
    out = capsys.readouterr().out
    assert "still fails" in out and "why it failed" in out
    assert "incomplete: fake: FakeTool" in out


def test_install_includes_dependencies_but_touches_no_files(fake_home, monkeypatch, capsys):
    install_calls = []
    monkeypatch.setattr("setup.install.shutil.which", lambda cmd, path: f"/bin/{cmd}")
    monkeypatch.setattr("setup.install.subprocess.run", _make_fake_run(install_calls))
    assert install_modules(MODULES_DIR, ["starship"]) is True
    out = capsys.readouterr().out
    assert "also installing dependencies: bash" in out
    assert "setup apply bash starship" in out
    assert len(install_calls) == 1  # the fake reports everything installed after the first
    assert list(fake_home.iterdir()) == []


def test_apply_hint_only_names_modules_whose_config_is_not_in_place(fake_home, monkeypatch, capsys):
    monkeypatch.setattr("setup.install.subprocess.run", _make_fake_run([], check_ok=True))
    apply_modules(MODULES_DIR, ["bash"])
    install_modules(MODULES_DIR, ["starship", "docker"])
    assert "setup apply starship\n" in capsys.readouterr().out
    apply_modules(MODULES_DIR, ["starship"])
    capsys.readouterr()
    install_modules(MODULES_DIR, ["starship"])
    out = capsys.readouterr().out
    assert "0 installed, 0 incomplete" in out and "setup apply" not in out


def test_apply_runs_no_commands(fake_home, monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("apply must not run anything")

    monkeypatch.setattr("subprocess.Popen", fail)
    apply_modules(MODULES_DIR)


def test_missing_homebrew_prints_how_to_install_it(fake_home, tmp_path, monkeypatch, capsys):
    modules_dir = _write_module(tmp_path, "fake", _FAKE_SOFTWARE_TOML)
    monkeypatch.setattr("setup.install.current_os", lambda: "macos")
    monkeypatch.setattr("setup.install.shutil.which", lambda cmd, path: None)
    install_calls = []
    monkeypatch.setattr("setup.install.subprocess.run", _make_fake_run(install_calls))
    assert install_modules(modules_dir, ["fake"]) is False
    assert install_calls == []
    assert "needs Homebrew" in capsys.readouterr().out


def test_install_waits_for_software_that_needs_a_moment_to_start(fake_home, tmp_path, monkeypatch):
    modules_dir = _write_module(tmp_path, "fake", _FAKE_SOFTWARE_TOML)
    monkeypatch.setattr("setup.install.current_os", lambda: "windows")
    checks = iter([1, 1, 1, 0])  # before installing, then two failures while it starts
    monkeypatch.setattr(
        "setup.install.subprocess.run",
        lambda cmd, capture_output=False, **kwargs: _FakeCompleted(next(checks) if capture_output else 0),
    )
    sleeps = []
    monkeypatch.setattr("setup.install.time.sleep", sleeps.append)
    assert install_modules(modules_dir, ["fake"]) is True
    assert sleeps == [2, 2]


_LOGIN_TOML = """
[[logins]]
name = "Login"
check = "check-login"
command = "do-login"
"""


def _install_with_login(tmp_path, monkeypatch, answer, tty=True):
    """Install a module that has a login; returns (result, login commands run)."""
    modules_dir = _write_module(tmp_path, "fake", _LOGIN_TOML)
    ran = []
    monkeypatch.setattr("setup.install.subprocess.run", _make_fake_run(ran))
    monkeypatch.setattr("sys.stdin.isatty", lambda: tty, raising=False)

    def fake_input(prompt):
        assert tty, "must not prompt without a terminal"
        if isinstance(answer, type):
            raise answer
        return answer

    monkeypatch.setattr("builtins.input", fake_input)
    return install_modules(modules_dir, ["fake"]), ran


def test_login_runs_when_accepted(fake_home, tmp_path, monkeypatch, capsys):
    assert _install_with_login(tmp_path, monkeypatch, "") == (True, ["do-login"])
    assert "fake: Login: signed in" in capsys.readouterr().out


@pytest.mark.parametrize("answer,tty", [("n", True), (KeyboardInterrupt, True), ("", False)])
def test_login_is_optional(fake_home, tmp_path, monkeypatch, capsys, answer, tty):
    assert _install_with_login(tmp_path, monkeypatch, answer, tty) == (True, [])
    assert "To sign in later: do-login" in capsys.readouterr().out


def test_login_is_not_offered_when_the_software_is_missing(fake_home, tmp_path, monkeypatch, capsys):
    modules_dir = _write_module(tmp_path, "fake", _FAKE_SOFTWARE_TOML + _LOGIN_TOML)
    monkeypatch.setattr("setup.install.current_os", lambda: "linux")  # no linux command
    monkeypatch.setattr("setup.install.subprocess.run", _make_fake_run([]))
    assert install_modules(modules_dir, ["fake"]) is False
    assert "sign" not in capsys.readouterr().out
