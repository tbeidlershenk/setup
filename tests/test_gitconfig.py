"""The tracked git configs, run through real git with a fake gh."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

GIT_MODULE = Path(__file__).resolve().parent.parent / "modules" / "git"
pytestmark = pytest.mark.skipif(os.name != "posix" or not shutil.which("git"), reason="needs sh and git")


def _fill(tmp_path, os_name, gh_body=None):
    """Ask git for GitHub credentials; the only general helper is a fake that always answers."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for tool in ("git", "sh"):
        (bin_dir / tool).symlink_to(shutil.which(tool))
    if gh_body is not None:
        (bin_dir / "gh").write_text(f"#!/bin/sh\n{gh_body}\n")
        (bin_dir / "gh").chmod(0o755)
    config = tmp_path / "config"
    text = (GIT_MODULE / f"gitconfig.{os_name}").read_text()
    general = text.index("\n[credential]\n") + len("\n[credential]\n")
    end = text.index("\n", general)
    config.write_text(f"{text[:general]}\thelper = \"!echo username=other; echo password=other; :\"{text[end:]}")
    return subprocess.run(
        ["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n",
        env={"PATH": str(bin_dir), "HOME": str(tmp_path), "GIT_CONFIG_GLOBAL": str(config),
             "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"},
        cwd=tmp_path, capture_output=True, text=True,
    )


@pytest.mark.parametrize("os_name", ["linux", "macos", "windows"])
@pytest.mark.parametrize(
    "gh_body,expected",
    [
        ("echo username=from-gh; echo password=from-gh", "from-gh"),
        ("echo not signed in >&2; exit 1", "other"),
        (None, "other"),  # gh not installed
    ],
)
def test_github_uses_gh_then_falls_back_quietly(tmp_path, os_name, gh_body, expected):
    result = _fill(tmp_path, os_name, gh_body)
    assert f"password={expected}" in result.stdout
    assert result.stderr == ""
