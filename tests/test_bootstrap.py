"""bootstrap.sh in a throwaway home, cloning a small local repo. bootstrap.ps1 runs in CI only
(tests/verify_install.py)."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

BOOTSTRAP = Path(__file__).resolve().parent.parent / "bootstrap.sh"
pytestmark = pytest.mark.skipif(os.name != "posix" or not shutil.which("git"), reason="needs sh and git")


def _git(repo, *args):
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(["git", "-C", str(repo), *identity, *args], check=True, capture_output=True)


@pytest.fixture
def machine(tmp_path):
    """A repo to clone, an empty home, and a PATH holding only what the bootstrap needs."""
    repo, home, tools = tmp_path / "repo", tmp_path / "my home", tmp_path / "tools"
    for directory in (repo, home, tools):
        directory.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    (repo / "main.py").write_text("import sys\nprint('v1', sys.argv[1:])\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "v1")
    for tool in ("sh", "git", "uname", "basename", "grep", "mkdir", "cat", "chmod", "mv"):
        (tools / tool).symlink_to(shutil.which(tool))
    (tools / "python3").write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    (tools / "python3").chmod(0o755)
    return repo, home, tools


def _bootstrap(machine, shell="/bin/zsh", **extra):
    repo, home, tools = machine
    env = {"HOME": str(home), "PATH": str(tools), "SHELL": shell, "SETUP_REPO": str(repo), **extra}
    return subprocess.run(
        [shutil.which("sh")], stdin=BOOTSTRAP.open(), env=env, capture_output=True, text=True
    )


def _files(home):
    return {p: p.read_bytes() for p in home.rglob("*") if p.is_file() and ".git" not in p.parts}


def test_sets_up_a_working_command_and_nothing_else(machine):
    _, home, tools = machine
    result = _bootstrap(machine)
    assert result.returncode == 0, result.stderr
    clone, launcher = home / "dev" / "setup", home / ".local" / "bin" / "setup"
    assert set(_files(home)) == {clone / "main.py", launcher, home / ".zshrc"}
    ran = subprocess.run(
        [str(launcher), "install", "a b"], env={"PATH": str(tools)}, capture_output=True, text=True
    )
    assert ran.stdout == "v1 ['install', 'a b']\n"


def test_running_again_updates_the_clone_and_nothing_else(machine):
    repo, home, _ = machine
    (home / ".zshrc").write_text("# mine\n")
    _bootstrap(machine)
    before = _files(home)
    assert _bootstrap(machine).returncode == 0
    assert _files(home) == before
    assert before[home / ".zshrc"].startswith(b"# mine\n")

    (repo / "main.py").write_text("print('v2')\n")
    _git(repo, "commit", "-qam", "v2")
    assert _bootstrap(machine).returncode == 0
    assert "v2" in (home / "dev" / "setup" / "main.py").read_text()


def test_leaves_startup_files_alone_when_already_on_path(machine):
    _, home, tools = machine
    path = os.pathsep.join([str(tools), str(home / ".local" / "bin")])
    assert _bootstrap(machine, PATH=path).returncode == 0
    assert not (home / ".zshrc").exists()


def test_leaves_the_bash_modules_startup_files_alone(machine):
    _, home, _ = machine
    module = BOOTSTRAP.parent / "modules" / "bash"
    for name in ("bashrc", "bash_profile"):
        shutil.copy(module / name, home / f".{name}")
    assert _bootstrap(machine, shell="/bin/bash").returncode == 0
    for name in ("bashrc", "bash_profile"):
        assert (home / f".{name}").read_bytes() == (module / name).read_bytes()


def test_covers_a_bash_profile_that_does_not_load_bashrc(machine):
    _, home, _ = machine
    (home / ".bash_profile").write_text("# mine\n")
    for _ in range(2):
        assert _bootstrap(machine, shell="/bin/bash").returncode == 0
    for name in (".bashrc", ".bash_profile"):
        assert (home / name).read_text().count(".local/bin") == 1


def test_unknown_shell_gets_instructions(machine):
    result = _bootstrap(machine, shell="/usr/bin/fish")
    assert result.returncode == 0
    assert "to your PATH" in result.stdout


@pytest.mark.parametrize("tool,message", [("git", "git not found"), ("python3", "Python 3.11 or newer")])
def test_missing_requirement_changes_nothing(machine, tool, message):
    _, home, tools = machine
    (tools / tool).unlink()
    result = _bootstrap(machine)
    assert result.returncode == 1
    assert message in result.stderr
    assert list(home.iterdir()) == []


def test_refuses_a_directory_that_is_not_a_clone(machine):
    _, home, _ = machine
    (home / "dev" / "setup").mkdir(parents=True)
    result = _bootstrap(machine)
    assert result.returncode == 1
    assert "not a git clone" in result.stderr
    assert not (home / ".local").exists()


def test_a_download_cut_short_runs_nothing(machine, tmp_path):
    _, home, tools = machine
    text = BOOTSTRAP.read_text()
    partial = text[: text.rindex("main")]
    subprocess.run([shutil.which("sh")], input=partial, text=True, env={"HOME": str(home), "PATH": str(tools)})
    assert list(home.iterdir()) == []


def test_git_bash_hands_over_to_the_powershell_version(machine):
    """On Windows, with fakes for the Windows-only tools. The real thing runs in CI."""
    _, home, tools = machine
    (tools / "uname").unlink()
    for tool, body in {
        "uname": "echo MINGW64_NT-10.0-26100",
        "cygpath": 'echo "win:$2"',
        "powershell.exe": 'echo "dir=$SETUP_DIR"; echo "$@"; exit 3',
    }.items():
        (tools / tool).write_text(f"#!/bin/sh\n{body}\n")
        (tools / tool).chmod(0o755)
    result = _bootstrap(machine)
    assert result.returncode == 3  # PowerShell's failure is ours
    assert f"dir=win:{home}/dev/setup" in result.stdout
    assert "Join-Path $env:SETUP_DIR 'bootstrap.ps1'" in result.stdout
    assert not (home / ".local").exists() and not (home / ".zshrc").exists()
