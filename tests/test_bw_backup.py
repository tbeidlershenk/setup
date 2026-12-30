"""Tests for modules/scripts/bw_backup.py.

Mocks every `bw` subprocess call (login, unlock, export, logout) and the
getpass prompt -- no test performs a live login, a live export, or touches a
real output path outside a temp directory.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parent.parent / "modules" / "scripts" / "bw_backup.py"
spec = importlib.util.spec_from_file_location("bw_backup", MODULE_PATH)
bw_backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw_backup)

SESSION_KEY = "fake-session-key"
PASSWORD = "fake-master-password"


def _make_fake_run(calls, *, login_rc=0, unlock_rc=0, unlock_stdout=SESSION_KEY,
                    export_rc=0, not_found_on=None):
    """Build a subprocess.run stand-in that dispatches on the `bw` subcommand."""

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        if not_found_on is not None and cmd[: len(not_found_on)] == not_found_on:
            raise FileNotFoundError("bw: command not found")
        if cmd[:3] == ["bw", "--quiet", "login"]:
            return subprocess.CompletedProcess(cmd, login_rc)
        if cmd[:2] == ["bw", "unlock"]:
            return subprocess.CompletedProcess(cmd, unlock_rc, stdout=unlock_stdout)
        if cmd[:2] == ["bw", "export"]:
            return subprocess.CompletedProcess(cmd, export_rc)
        if cmd[:2] == ["bw", "logout"]:
            return subprocess.CompletedProcess(cmd, 0)
        raise AssertionError(f"unexpected command: {cmd}")

    return fake_run


def _patch_common(monkeypatch, output_path):
    monkeypatch.setattr(bw_backup.getpass, "getpass", lambda *a, **k: PASSWORD)
    monkeypatch.setattr(sys, "argv", ["bw_backup.py", "--output", str(output_path)])


def test_happy_path_runs_export_with_expected_argv(tmp_path, monkeypatch):
    output_path = tmp_path / "vault_backup.json"
    _patch_common(monkeypatch, output_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls))

    bw_backup.main()

    login_cmd, login_kwargs = calls[0]
    assert login_cmd == ["bw", "--quiet", "login", bw_backup.EMAIL, "--passwordenv", "BW_PASSWORD"]
    assert PASSWORD not in login_cmd
    assert login_kwargs["env"]["BW_PASSWORD"] == PASSWORD
    assert "stdout" not in login_kwargs and "stderr" not in login_kwargs

    unlock_cmd, unlock_kwargs = calls[1]
    assert unlock_cmd == ["bw", "unlock", "--passwordenv", "BW_PASSWORD", "--raw"]
    assert unlock_kwargs.get("stdout") == subprocess.PIPE
    assert "stderr" not in unlock_kwargs

    export_cmd, export_kwargs = calls[2]
    assert export_cmd == [
        "bw",
        "export",
        "--session",
        SESSION_KEY,
        "--format",
        "encrypted_json",
        "--password",
        "--output",
        str(output_path),
    ]
    # `--password` has no following value (it's a boolean flag, immediately
    # followed by `--output`), and the master password never appears in argv
    # (so it never shows up in `ps`) -- instead it's piped in via `input=` as
    # the answer to bw's own export-password prompt, so the user is only
    # asked once.
    assert export_cmd[export_cmd.index("--password") + 1] == "--output"
    assert PASSWORD not in export_cmd
    assert export_kwargs.get("input") == f"{PASSWORD}\n"
    assert export_kwargs.get("text") is True
    assert "stdout" not in export_kwargs and "stderr" not in export_kwargs

    assert calls[-1][0] == ["bw", "logout"]


def test_login_failure_exits_nonzero_and_still_logs_out(tmp_path, monkeypatch):
    output_path = tmp_path / "vault_backup.json"
    _patch_common(monkeypatch, output_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls, login_rc=1))

    with pytest.raises(SystemExit) as exc_info:
        bw_backup.main()

    assert exc_info.value.code != 0
    assert not output_path.exists()
    assert calls[-1][0] == ["bw", "logout"]
    assert not any(cmd[:2] == ["bw", "export"] for cmd, _ in calls)


def test_unlock_failure_exits_nonzero_and_still_logs_out(tmp_path, monkeypatch):
    output_path = tmp_path / "vault_backup.json"
    _patch_common(monkeypatch, output_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls, unlock_rc=1, unlock_stdout=""))

    with pytest.raises(SystemExit) as exc_info:
        bw_backup.main()

    assert exc_info.value.code != 0
    assert calls[-1][0] == ["bw", "logout"]
    assert not any(cmd[:2] == ["bw", "export"] for cmd, _ in calls)


def test_bw_not_installed_exits_cleanly_without_masking_via_logout(tmp_path, monkeypatch):
    output_path = tmp_path / "vault_backup.json"
    _patch_common(monkeypatch, output_path)

    calls = []
    monkeypatch.setattr(
        subprocess, "run", _make_fake_run(calls, not_found_on=["bw", "--quiet", "login"])
    )

    with pytest.raises(SystemExit) as exc_info:
        bw_backup.main()

    assert exc_info.value.code != 0


def test_export_failure_exits_nonzero_with_clear_error_and_still_logs_out(tmp_path, monkeypatch, capsys):
    output_path = tmp_path / "vault_backup.json"
    _patch_common(monkeypatch, output_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls, export_rc=1))

    with pytest.raises(SystemExit) as exc_info:
        bw_backup.main()

    assert exc_info.value.code != 0
    captured = capsys.readouterr()
    assert "Error" in captured.err
    assert calls[-1][0] == ["bw", "logout"]
