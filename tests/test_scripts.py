"""Tests for [[scripts]]: deploying them as commands, and the launcher at the top of each."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from setup.apply import apply_modules
from setup.doctor import doctor_modules
from setup.manifest import load_module

MODULES_DIR = Path(__file__).resolve().parent.parent / "modules"
SCRIPTS = load_module(MODULES_DIR / "scripts").scripts
posix_only = pytest.mark.skipif(os.name != "posix", reason="POSIX modes and sh")


@posix_only
def test_apply_makes_scripts_executable_even_when_unchanged(fake_home):
    apply_modules(MODULES_DIR, ["scripts"])
    dests = [fake_home / ".local" / "bin" / script.name for script in SCRIPTS]
    assert dests and all(os.access(dest, os.X_OK) for dest in dests)
    for dest in dests:
        dest.chmod(0o644)
    apply_modules(MODULES_DIR, ["scripts"])
    assert all(os.access(dest, os.X_OK) for dest in dests)


def test_apply_lists_scripts_with_path_hint(fake_home, monkeypatch, capsys):
    monkeypatch.setenv("PATH", "")
    apply_modules(MODULES_DIR)
    out = capsys.readouterr().out
    assert "Scripts on this machine (~/.local/bin):" in out
    for script in SCRIPTS:
        assert script.name in out and script.description in out
    assert "not on this shell's PATH" in out


def test_apply_omits_path_hint_when_on_path(fake_home, monkeypatch, capsys):
    monkeypatch.setenv("PATH", str(fake_home / ".local" / "bin"))
    apply_modules(MODULES_DIR, ["scripts"])
    out = capsys.readouterr().out
    assert "bw-backup" in out
    assert "PATH" not in out


def test_apply_without_scripts_does_not_mention_them(fake_home, capsys):
    apply_modules(MODULES_DIR, ["vim"])
    assert capsys.readouterr().out.splitlines()[0] == "1 files written"


def test_doctor_reports_changed_script_as_drift(fake_home, capsys):
    apply_modules(MODULES_DIR, ["scripts"])
    (fake_home / ".local" / "bin" / "bw-backup").write_text("changed")
    assert doctor_modules(MODULES_DIR, ["scripts"]) is False
    out = capsys.readouterr().out
    assert "scripts: ~/.local/bin/bw-backup drift" in out
    assert "scripts: ~/.local/bin/bw-ssh-key ok" in out


def _stub(path, body):
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)


def _run_with_only(bin_dir, script):
    return subprocess.run(
        [shutil.which("sh"), str(script.src), "--help"],
        env={"PATH": str(bin_dir)}, capture_output=True, text=True,
    )


@posix_only
@pytest.mark.parametrize("script", SCRIPTS, ids=lambda s: s.name)
def test_launcher_skips_unusable_python(tmp_path, script):
    # A stub that fails the version probe, like an old Python or the Microsoft Store alias.
    _stub(tmp_path / "python3", "exit 1")
    _stub(tmp_path / "python", f'exec "{sys.executable}" "$@"')
    result = _run_with_only(tmp_path, script)
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout


@posix_only
@pytest.mark.parametrize("script", SCRIPTS, ids=lambda s: s.name)
def test_launcher_errors_without_python(tmp_path, script):
    result = _run_with_only(tmp_path, script)
    assert result.returncode == 127
    assert "Python 3.11 or newer not found" in result.stderr
