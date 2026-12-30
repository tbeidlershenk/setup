"""Tests for modules/scripts/bw_ssh_key.py.

Mocks every `bw` subprocess call (login, get item, logout) -- no test
performs a live login or needs real credentials. bw's own native
interactive prompts (master password, 2FA) are delegated entirely to the
real `bw` CLI and are not something this script -- or these tests --
mediate.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import stat
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parent.parent / "modules" / "scripts" / "bw_ssh_key.py"
spec = importlib.util.spec_from_file_location("bw_ssh_key", MODULE_PATH)
bw_ssh_key = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw_ssh_key)

KEY_TEXT = "-----BEGIN OPENSSH PRIVATE KEY-----\nfakekeydata\n-----END OPENSSH PRIVATE KEY-----\n"
SESSION_KEY = "fake-session-key"


PUB_KEY_TEXT = "ssh-ed25519 AAAAFAKEPUBKEYDATA fake@forge\n"

SSH_KEY_TEXT = "-----BEGIN OPENSSH PRIVATE KEY-----\nnativesshkeydata\n-----END OPENSSH PRIVATE KEY-----\n"

_UNSET = object()


def _make_fake_run(calls, *, login_rc=0, login_stdout=SESSION_KEY,
                    item_rc=0, item_notes=KEY_TEXT, item_ssh_key=_UNSET,
                    not_found_on=None,
                    keygen_rc=0, keygen_stdout=PUB_KEY_TEXT, keygen_not_found=False,
                    copy_id_rc=0, copy_id_not_found=False,
                    copy_id_stdout="", copy_id_stderr="",
                    ssh_rc=0, ssh_stderr=""):
    """Build a subprocess.run stand-in that dispatches on the `bw` subcommand.

    `item_ssh_key`, when given, is placed on the fake item's `sshKey` key
    verbatim (so a test can pass `None`, `{}`, or a dict with/without
    `privateKey` to exercise every shape the real `bw get item` JSON can
    take). Left at the `_UNSET` sentinel, the fake item has no `sshKey` key
    at all -- the pre-fix shape, for the notes-only backward-compat tests.
    """

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        if not_found_on is not None and cmd[: len(not_found_on)] == not_found_on:
            raise FileNotFoundError("bw: command not found")
        if cmd[:2] == ["bw", "login"]:
            return subprocess.CompletedProcess(cmd, login_rc, stdout=login_stdout)
        if cmd[:3] == ["bw", "get", "item"]:
            if item_rc != 0:
                return subprocess.CompletedProcess(cmd, item_rc, stdout="", stderr="Not found.")
            fake_item = {"notes": item_notes}
            if item_ssh_key is not _UNSET:
                fake_item["sshKey"] = item_ssh_key
            return subprocess.CompletedProcess(
                cmd, 0, stdout=json.dumps(fake_item), stderr=""
            )
        if cmd[:2] == ["bw", "logout"]:
            return subprocess.CompletedProcess(cmd, 0)
        if cmd[:1] == ["ssh-keygen"]:
            if keygen_not_found:
                raise FileNotFoundError("ssh-keygen: command not found")
            return subprocess.CompletedProcess(
                cmd, keygen_rc, stdout=keygen_stdout if keygen_rc == 0 else "", stderr=""
            )
        if cmd[:1] == ["ssh-copy-id"]:
            if copy_id_not_found:
                raise FileNotFoundError("ssh-copy-id: command not found")
            return subprocess.CompletedProcess(
                cmd, copy_id_rc, stdout=copy_id_stdout.encode(),
                stderr=copy_id_stderr.encode(),
            )
        if cmd[:1] == ["ssh"]:
            return subprocess.CompletedProcess(
                cmd, ssh_rc, stdout=b"", stderr=ssh_stderr.encode()
            )
        raise AssertionError(f"unexpected command: {cmd}")

    return fake_run


def _patch_common(monkeypatch, out_path=None, has_copy_id=True):
    monkeypatch.setattr(sys, "argv", ["bw_ssh_key.py"])
    # Pin whether ssh-copy-id is "on PATH" so tests don't depend on the host.
    monkeypatch.setattr(
        bw_ssh_key.shutil, "which",
        lambda name: "/usr/bin/ssh-copy-id" if has_copy_id and name == "ssh-copy-id" else None,
    )
    if out_path is not None:
        monkeypatch.setattr(bw_ssh_key, "OUT_PATH", out_path)


def test_happy_path_writes_key_with_mode_600(tmp_path, monkeypatch, capsys):
    out_path = tmp_path / "subdir" / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls))

    bw_ssh_key.main()

    # On a fully successful run, nothing beyond the one success line is
    # printed -- no ssh-copy-id output, no filtered-INFO/kept-WARNING noise.
    captured = capsys.readouterr()
    assert captured.out == f"Wrote SSH key to {out_path}\n"
    assert captured.err == ""

    assert out_path.read_text() == KEY_TEXT
    if os.name == "posix":
        mode = stat.S_IMODE(out_path.stat().st_mode)
        assert mode == 0o600

    # Login is a single call to `bw login --raw`: only stdout is captured
    # (to get the session key) -- stdin/stderr are left fully inherited so
    # bw's own native master-password (and 2FA) prompts reach the real
    # terminal untouched. No `env` kwarg is passed at all.
    login_cmd, login_kwargs = calls[0]
    assert login_cmd == ["bw", "login", bw_ssh_key.EMAIL, "--raw"]
    assert login_kwargs.get("stdout") == subprocess.PIPE
    assert "stderr" not in login_kwargs
    assert "env" not in login_kwargs

    item_cmd, _ = calls[1]
    assert SESSION_KEY in item_cmd

    # ssh-keygen derives the public key, which gets written alongside the
    # private key, and ssh-copy-id installs it on the hardcoded target.
    pub_path = out_path.with_name(out_path.name + ".pub")
    assert pub_path.read_text() == PUB_KEY_TEXT
    if os.name == "posix":
        mode = stat.S_IMODE(pub_path.stat().st_mode)
        assert mode == 0o644

    keygen_cmd, _ = calls[2]
    assert keygen_cmd == ["ssh-keygen", "-y", "-f", str(out_path)]

    copy_id_cmd, _ = calls[3]
    assert copy_id_cmd == [
        "ssh-copy-id", "-i", str(pub_path),
        "-o", f"IdentityFile={out_path}", bw_ssh_key.SSH_COPY_TARGET,
    ]

    # Logout always runs.
    assert calls[-1][0] == ["bw", "logout"]


_REAL_RUN = subprocess.run
_KEY_VARIANTS = {
    "lf": lambda t: t,
    "crlf": lambda t: t.replace("\n", "\r\n"),
    "no_trailing_newline": lambda t: t.rstrip("\n"),
}


@pytest.mark.parametrize("variant", list(_KEY_VARIANTS))
def test_key_written_with_lf_endings_and_trailing_newline(tmp_path, monkeypatch, variant):
    # Regression: on Windows, write_text translated "\n" to "\r\n", and
    # OpenSSH then failed to load the key with "error in libcrypto".
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)
    monkeypatch.setattr(subprocess, "run", _make_fake_run(
        [], item_ssh_key={"privateKey": _KEY_VARIANTS[variant](KEY_TEXT)}))

    bw_ssh_key.main()

    assert out_path.read_bytes() == KEY_TEXT.encode()


@pytest.mark.skipif(not shutil.which("ssh-keygen"), reason="ssh-keygen not on PATH")
@pytest.mark.parametrize("variant", list(_KEY_VARIANTS))
def test_written_key_loads_in_real_ssh_keygen(tmp_path, monkeypatch, variant):
    # End-to-end check of the same regression against the real ssh-keygen:
    # only `bw` and `ssh-copy-id` are faked.
    src = tmp_path / "src_key"
    _REAL_RUN(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(src)], check=True)
    key_text = src.read_bytes().decode().replace("\r\n", "\n")
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)
    fake = _make_fake_run([], item_ssh_key={"privateKey": _KEY_VARIANTS[variant](key_text)})
    monkeypatch.setattr(
        subprocess, "run",
        lambda cmd, **kw: _REAL_RUN(cmd, **kw) if cmd[0] == "ssh-keygen" else fake(cmd, **kw),
    )

    bw_ssh_key.main()

    expected = _REAL_RUN(["ssh-keygen", "-y", "-f", str(src)], capture_output=True, text=True)
    assert out_path.with_name("id_ed25519.pub").read_text().strip() == expected.stdout.strip()


def test_login_failure_exits_with_clear_error_and_still_logs_out(tmp_path, monkeypatch, capsys):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls, login_rc=1))

    with pytest.raises(SystemExit) as exc_info:
        bw_ssh_key.main()

    assert exc_info.value.code != 0
    assert not out_path.exists()
    assert calls[-1][0] == ["bw", "logout"]


def test_login_empty_session_exits_with_clear_error(tmp_path, monkeypatch):
    # `bw login --raw` can exit 0 but print nothing (e.g. an aborted
    # interactive prompt) -- that must be treated as a failure too.
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls, login_stdout=""))

    with pytest.raises(SystemExit) as exc_info:
        bw_ssh_key.main()

    assert exc_info.value.code != 0
    assert not out_path.exists()
    assert calls[-1][0] == ["bw", "logout"]


def test_bw_not_installed_exits_cleanly_without_masking_via_logout(tmp_path, monkeypatch):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    # `bw` missing on PATH affects every call, including the best-effort
    # logout in `finally` -- that must not raise past the original error.
    monkeypatch.setattr(
        subprocess, "run", _make_fake_run(calls, not_found_on=["bw", "login"])
    )

    with pytest.raises(SystemExit) as exc_info:
        bw_ssh_key.main()

    assert exc_info.value.code != 0
    assert not out_path.exists()


def test_get_item_failure_exits_nonzero(tmp_path, monkeypatch):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls, item_rc=1))

    with pytest.raises(SystemExit) as exc_info:
        bw_ssh_key.main()

    assert exc_info.value.code != 0
    assert not out_path.exists()
    assert calls[-1][0] == ["bw", "logout"]


def test_empty_notes_field_exits_nonzero(tmp_path, monkeypatch):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls, item_notes=""))

    with pytest.raises(SystemExit):
        bw_ssh_key.main()

    assert not out_path.exists()
    assert calls[-1][0] == ["bw", "logout"]


def test_native_ssh_key_item_prefers_sshkey_privatekey(tmp_path, monkeypatch):
    # An item created with Bitwarden's native "SSH key" item type has a
    # decrypted `sshKey.privateKey` field, structurally separate from
    # `notes`. That content must win, even when notes also has text.
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(
        subprocess,
        "run",
        _make_fake_run(
            calls,
            item_notes="unrelated notes text, not a key",
            item_ssh_key={"privateKey": SSH_KEY_TEXT, "publicKey": "", "keyFingerprint": ""},
        ),
    )

    bw_ssh_key.main()

    assert out_path.read_text() == SSH_KEY_TEXT


def test_native_ssh_key_item_with_no_notes_at_all(tmp_path, monkeypatch):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(
        subprocess,
        "run",
        _make_fake_run(
            calls,
            item_notes=None,
            item_ssh_key={"privateKey": SSH_KEY_TEXT, "publicKey": "", "keyFingerprint": ""},
        ),
    )

    bw_ssh_key.main()

    assert out_path.read_text() == SSH_KEY_TEXT


def test_notes_only_item_with_no_sshkey_key_still_works(tmp_path, monkeypatch):
    # Backward compatibility: an item with no `sshKey` key at all (the
    # pre-fix assumption -- key pasted into notes) must still work exactly
    # as before.
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls, item_notes=KEY_TEXT))

    bw_ssh_key.main()

    assert out_path.read_text() == KEY_TEXT


def test_sshkey_present_but_privatekey_empty_falls_back_to_notes(tmp_path, monkeypatch):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(
        subprocess,
        "run",
        _make_fake_run(
            calls,
            item_notes=KEY_TEXT,
            item_ssh_key={"privateKey": "", "publicKey": "", "keyFingerprint": ""},
        ),
    )

    bw_ssh_key.main()

    assert out_path.read_text() == KEY_TEXT


def test_sshkey_null_falls_back_to_notes(tmp_path, monkeypatch):
    # Some `bw get item` responses may include `sshKey: null` rather than
    # omitting the key entirely -- must not raise on `.get("privateKey")`.
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(
        subprocess, "run", _make_fake_run(calls, item_notes=KEY_TEXT, item_ssh_key=None)
    )

    bw_ssh_key.main()

    assert out_path.read_text() == KEY_TEXT


def test_neither_sshkey_nor_notes_present_fails_clearly(tmp_path, monkeypatch, capsys):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(
        subprocess,
        "run",
        _make_fake_run(
            calls,
            item_notes="",
            item_ssh_key={"privateKey": "", "publicKey": "", "keyFingerprint": ""},
        ),
    )

    with pytest.raises(SystemExit) as exc_info:
        bw_ssh_key.main()

    assert exc_info.value.code != 0
    assert not out_path.exists()
    captured = capsys.readouterr()
    assert "sshKey" in captured.err
    assert "notes" in captured.err
    assert calls[-1][0] == ["bw", "logout"]


def test_ssh_keygen_missing_fails_with_clear_error(tmp_path, monkeypatch, capsys):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls, keygen_not_found=True))

    with pytest.raises(SystemExit) as exc_info:
        bw_ssh_key.main()

    assert exc_info.value.code != 0
    captured = capsys.readouterr()
    assert "ssh-keygen" in captured.err
    assert out_path.exists()  # the private key write already happened
    assert not out_path.with_name(out_path.name + ".pub").exists()
    assert not any(cmd[:1] == ["ssh-copy-id"] for cmd, _ in calls)
    assert calls[-1][0] == ["bw", "logout"]


def test_ssh_keygen_nonzero_fails_with_clear_error(tmp_path, monkeypatch, capsys):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls, keygen_rc=1))

    with pytest.raises(SystemExit) as exc_info:
        bw_ssh_key.main()

    assert exc_info.value.code != 0
    captured = capsys.readouterr()
    assert "ssh-keygen" in captured.err
    assert out_path.exists()
    assert not out_path.with_name(out_path.name + ".pub").exists()
    assert not any(cmd[:1] == ["ssh-copy-id"] for cmd, _ in calls)
    assert calls[-1][0] == ["bw", "logout"]


def test_ssh_copy_id_missing_fails_with_clear_error(tmp_path, monkeypatch, capsys):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls, copy_id_not_found=True))

    with pytest.raises(SystemExit) as exc_info:
        bw_ssh_key.main()

    assert exc_info.value.code != 0
    captured = capsys.readouterr()
    assert "ssh-copy-id" in captured.err
    assert out_path.exists()
    assert out_path.with_name(out_path.name + ".pub").exists()
    assert calls[-1][0] == ["bw", "logout"]


def test_ssh_copy_id_nonzero_fails_with_clear_error(tmp_path, monkeypatch, capsys):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(
        subprocess,
        "run",
        _make_fake_run(calls, copy_id_rc=1, copy_id_stderr="Permission denied.\n"),
    )

    with pytest.raises(SystemExit) as exc_info:
        bw_ssh_key.main()

    assert exc_info.value.code != 0
    captured = capsys.readouterr()
    assert "ssh-copy-id" in captured.err
    assert bw_ssh_key.SSH_COPY_TARGET in captured.err
    assert "Permission denied." in captured.err
    assert out_path.exists()
    assert calls[-1][0] == ["bw", "logout"]


def test_ssh_copy_id_already_installed_prints_nothing_extra(tmp_path, monkeypatch, capsys):
    # ssh-copy-id exits 0 and may print its own INFO:/WARNING: noise (e.g.
    # the "all keys were skipped because they already exist" case) even on
    # success -- none of that is this script's business to show; on success
    # it must print nothing beyond the one "Wrote SSH key to ..." line.
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    noisy_stderr = (
        "/usr/bin/ssh-copy-id: INFO: Source of key(s) to be installed: "
        '"/tmp/fake.pub"\n'
        "/usr/bin/ssh-copy-id: WARNING: All keys were skipped because they "
        "already exist on the remote system\n"
    )

    calls = []
    monkeypatch.setattr(
        subprocess,
        "run",
        _make_fake_run(
            calls, copy_id_rc=0, copy_id_stdout="some stdout\n", copy_id_stderr=noisy_stderr
        ),
    )

    bw_ssh_key.main()  # exit code 0 -- real success, nothing should print

    captured = capsys.readouterr()
    assert captured.out == f"Wrote SSH key to {out_path}\n"
    assert captured.err == ""
    assert out_path.exists()
    assert calls[-1][0] == ["bw", "logout"]


def test_public_key_taken_from_bitwarden_item_without_ssh_keygen(tmp_path, monkeypatch):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(
        calls,
        item_ssh_key={"privateKey": SSH_KEY_TEXT, "publicKey": "ssh-ed25519 AAAABW fromvault\r\n"},
        keygen_not_found=True,  # proves ssh-keygen is never needed
    ))

    bw_ssh_key.main()

    pub_path = out_path.with_name(out_path.name + ".pub")
    assert pub_path.read_bytes() == b"ssh-ed25519 AAAABW fromvault\n"
    assert not any(cmd[:1] == ["ssh-keygen"] for cmd, _ in calls)


@pytest.mark.parametrize("ssh_key", [_UNSET, None, {"privateKey": SSH_KEY_TEXT, "publicKey": ""}])
def test_missing_public_key_falls_back_to_ssh_keygen(tmp_path, monkeypatch, ssh_key):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls, item_ssh_key=ssh_key))

    bw_ssh_key.main()

    assert ["ssh-keygen", "-y", "-f", str(out_path)] in [cmd for cmd, _ in calls]
    assert out_path.with_name(out_path.name + ".pub").read_text() == PUB_KEY_TEXT


def test_without_ssh_copy_id_installs_via_ssh_with_key_on_stdin(tmp_path, monkeypatch, capsys):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path, has_copy_id=False)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(calls))

    bw_ssh_key.main()

    captured = capsys.readouterr()
    assert captured.out == f"Wrote SSH key to {out_path}\n"
    assert captured.err == ""
    assert not any(cmd[:1] == ["ssh-copy-id"] for cmd, _ in calls)
    ssh_cmd, ssh_kwargs = next((c, k) for c, k in calls if c[:1] == ["ssh"])
    # -i offers the freshly written private key for auth (not a default
    # identity name), without IdentitiesOnly so existing access still works.
    assert ssh_cmd == [
        "ssh", "-i", str(out_path), bw_ssh_key.SSH_COPY_TARGET, bw_ssh_key.REMOTE_INSTALL_CMD,
    ]
    assert not any("IdentitiesOnly" in arg for arg in ssh_cmd)
    assert not any("AAAAFAKEPUBKEYDATA" in arg for arg in ssh_cmd)
    # Key goes in as LF-terminated bytes on stdin; no `stdin=` override, and
    # stdin is not text-mode (which would add "\r" on Windows).
    assert ssh_kwargs["input"] == PUB_KEY_TEXT.encode()
    assert "stdin" not in ssh_kwargs and not ssh_kwargs.get("text")
    assert calls[-1][0] == ["bw", "logout"]


def test_ssh_fallback_failure_fails_with_clear_error(tmp_path, monkeypatch, capsys):
    out_path = tmp_path / "id_ed25519"
    _patch_common(monkeypatch, out_path=out_path, has_copy_id=False)

    calls = []
    monkeypatch.setattr(subprocess, "run", _make_fake_run(
        calls, ssh_rc=255, ssh_stderr="Permission denied (publickey).\n"))

    with pytest.raises(SystemExit) as exc_info:
        bw_ssh_key.main()

    assert exc_info.value.code != 0
    err = capsys.readouterr().err
    assert f"ssh to {bw_ssh_key.SSH_COPY_TARGET} failed" in err
    assert "Permission denied (publickey)." in err
    assert calls[-1][0] == ["bw", "logout"]


@pytest.mark.skipif(not shutil.which("sh"), reason="sh not on PATH")
def test_remote_install_cmd_is_idempotent_in_real_sh(tmp_path):
    # Runs the exact remote snippet in a local sh with HOME pointed at a temp
    # dir -- never the real ~/.ssh.
    home = tmp_path / "home"
    home.mkdir()
    env = {**os.environ, "HOME": str(home)}
    ak = home / ".ssh" / "authorized_keys"

    def install(key_line):
        _REAL_RUN(["sh", "-c", bw_ssh_key.REMOTE_INSTALL_CMD],
                  input=key_line.encode(), env=env, check=True)

    install("ssh-ed25519 AAAAONE first\n")
    install("ssh-ed25519 AAAAONE first\n")
    install("ssh-ed25519 AAAAONE other-comment\n")  # same key, new comment
    ak.write_bytes(ak.read_bytes() + b"ssh-rsa AAAAMANUAL no-newline")
    install("ssh-ed25519 AAAATWO second\n")

    assert ak.read_bytes() == (
        b"ssh-ed25519 AAAAONE first\n"
        b"ssh-rsa AAAAMANUAL no-newline\n"
        b"ssh-ed25519 AAAATWO second\n"
    )
    if os.name == "posix":
        assert stat.S_IMODE((home / ".ssh").stat().st_mode) == 0o700
        assert stat.S_IMODE(ak.stat().st_mode) == 0o600
