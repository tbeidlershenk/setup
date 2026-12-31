import sys

import pytest

from dotfiles import apt

KEY = b"-----BEGIN PGP PUBLIC KEY BLOCK-----\nfake\n"
REPO_ARGS = [
    "tool", "--repo", "vendor", "--uri", "https://example.invalid/{id}",
    "--key", "https://example.invalid/{id}/gpg", "--suite", "{codename}", "--component", "stable",
]


def _run(monkeypatch, args, key=KEY):
    """Run main() with a fake OS, network, and sudo; return commands run and files written."""
    commands, files = [], {}

    def fake_sudo(*command):
        commands.append(command)
        if command[0] == "install":
            with open(command[-2], "rb") as f:
                files[command[-1]] = f.read().decode()

    monkeypatch.setattr(apt, "sudo", fake_sudo)
    monkeypatch.setattr(apt, "fetch", lambda url: key)
    monkeypatch.setattr(
        apt.platform, "freedesktop_os_release", lambda: {"ID": "debian", "VERSION_CODENAME": "trixie"}
    )
    monkeypatch.setattr(sys, "argv", ["apt", *args])
    apt.main()
    return commands, files


pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="apt is Linux-only")


def test_plain_packages_refresh_lists_then_install(monkeypatch):
    commands, files = _run(monkeypatch, ["git", "vim"])
    assert files == {}
    assert commands[0][:2] == ("apt-get", "update")
    assert commands[1][-2:] == ("git", "vim")


def test_vendor_repo_is_written_before_the_install(monkeypatch):
    commands, files = _run(monkeypatch, REPO_ARGS)
    assert files["/etc/apt/keyrings/vendor.asc"] == KEY.decode()
    assert files["/etc/apt/sources.list.d/vendor.sources"] == (
        "Types: deb\nURIs: https://example.invalid/debian\nSuites: trixie\n"
        "Components: stable\nSigned-By: /etc/apt/keyrings/vendor.asc\n"
    )
    assert commands[-1][-1] == "tool"


def test_bad_key_stops_before_changing_anything(monkeypatch):
    with pytest.raises(SystemExit, match="not an armored PGP public key"):
        _run(monkeypatch, REPO_ARGS, key=b"<html>")


def test_incomplete_repo_arguments_are_rejected(monkeypatch):
    with pytest.raises(SystemExit):
        _run(monkeypatch, ["tool", "--repo", "vendor"])
