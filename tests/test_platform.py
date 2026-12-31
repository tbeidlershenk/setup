import os
import sys
import types

from dotfiles.platform import command_env


def test_command_env_adds_local_bin_once_without_touching_our_path(tmp_path, monkeypatch):
    monkeypatch.setattr("dotfiles.platform.current_os", lambda: "linux")
    local_bin = str(tmp_path / ".local" / "bin")
    monkeypatch.setenv("PATH", "first")
    assert command_env(tmp_path)["PATH"].split(os.pathsep) == ["first", local_bin, "/snap/bin"]
    assert os.environ["PATH"] == "first"
    both = os.pathsep.join([local_bin, "/snap/bin"])
    monkeypatch.setenv("PATH", both)
    assert command_env(tmp_path)["PATH"] == both


def test_command_env_adds_homebrew_on_macos(tmp_path, monkeypatch):
    monkeypatch.setattr("dotfiles.platform.current_os", lambda: "macos")
    monkeypatch.setenv("PATH", "first")
    assert "/opt/homebrew/bin" in command_env(tmp_path)["PATH"]


def test_command_env_adds_registry_path_on_windows(tmp_path, monkeypatch):
    class Key:
        def __init__(self, root, name):
            self.root = root

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

    def query(key, name):
        if key.root == "user":
            raise FileNotFoundError  # a user PATH is optional
        return os.pathsep.join(["first", "machine-dir"]), 2

    fake = types.SimpleNamespace(
        HKEY_LOCAL_MACHINE="machine", HKEY_CURRENT_USER="user", OpenKey=Key, QueryValueEx=query
    )
    monkeypatch.setitem(sys.modules, "winreg", fake)
    monkeypatch.setattr("dotfiles.platform.current_os", lambda: "windows")
    monkeypatch.setenv("PATH", "first")
    path = command_env(tmp_path)["PATH"].split(os.pathsep)
    assert path == ["first", str(tmp_path / ".local" / "bin"), "machine-dir"]
