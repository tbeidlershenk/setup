import hashlib
import io
import json
import os
import sys
import tarfile
import zipfile

import pytest

from dotfiles import github_release


def _archive(kind, name="tool", contents=b"binary"):
    buffer = io.BytesIO()
    if kind == "zip":
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(name, contents)
    else:
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            info = tarfile.TarInfo(name)
            info.size = len(contents)
            archive.addfile(info, io.BytesIO(contents))
    return buffer.getvalue()


def _release(tag, assets, prerelease=False):
    return {"tag_name": tag, "draft": False, "prerelease": prerelease, "assets": assets}


def _asset(name, data):
    digest = f"sha256:{hashlib.sha256(data).hexdigest()}"
    return {"name": name, "digest": digest, "browser_download_url": f"https://dl.invalid/{name}"}


def _run(monkeypatch, releases, downloads, machine):
    """Run main() with a fake network and CPU."""

    def fake_fetch(url):
        if url.startswith("https://api.github.com/repos/o/r/releases"):
            return json.dumps(releases).encode()
        return downloads[url]

    monkeypatch.setattr(github_release, "fetch", fake_fetch)
    monkeypatch.setattr(github_release.platform, "machine", lambda: machine)
    argv = ["x", "o/r", "tool", "--x86_64", "tool-x64.*", "--aarch64", "tool-arm.*", "--tag-prefix", "cli-"]
    monkeypatch.setattr(sys, "argv", argv)
    github_release.main()


@pytest.mark.parametrize("kind", ["zip", "tar.gz"])
@pytest.mark.parametrize("machine,asset", [("x86_64", "tool-x64"), ("aarch64", "tool-arm")])
def test_installs_matching_asset_from_newest_stable_release(fake_home, monkeypatch, kind, machine, asset):
    good = _archive(kind, contents=machine.encode())
    name = f"{asset}.{kind}"
    releases = [
        _release("web-9", []),
        _release("cli-3", [], prerelease=True),
        _release("cli-2", [_asset("other.zip", b""), _asset(name, good)]),
        _release("cli-1", []),
    ]
    _run(monkeypatch, releases, {f"https://dl.invalid/{name}": good}, machine)

    dest = fake_home / ".local" / "bin" / "tool"
    assert dest.read_bytes() == machine.encode()
    assert [p.name for p in dest.parent.iterdir()] == ["tool"]
    if os.name == "posix":
        assert dest.stat().st_mode & 0o777 == 0o755


def test_checksum_mismatch_installs_nothing(fake_home, monkeypatch):
    releases = [_release("cli-1", [_asset("tool-x64.zip", b"what was published")])]
    with pytest.raises(SystemExit, match="checksum mismatch"):
        _run(monkeypatch, releases, {"https://dl.invalid/tool-x64.zip": _archive("zip")}, "x86_64")
    assert not (fake_home / ".local").exists()


def test_missing_asset_and_unsupported_cpu_fail(fake_home, monkeypatch):
    with pytest.raises(SystemExit, match="no asset matching"):
        _run(monkeypatch, [_release("cli-1", [])], {}, "x86_64")
    with pytest.raises(SystemExit, match="no tool build for riscv64"):
        _run(monkeypatch, [], {}, "riscv64")
