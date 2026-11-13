import filecmp
from pathlib import Path

from dotfiles.apply import apply_modules

MODULES_DIR = Path(__file__).resolve().parent.parent / "modules"

EXPECTED = {
    ".bashrc": MODULES_DIR / "bash" / "bashrc",
    ".bash_profile": MODULES_DIR / "bash" / "bash_profile",
    ".inputrc": MODULES_DIR / "readline" / "inputrc",
    ".vimrc": MODULES_DIR / "vim" / "vimrc",
}


def _assert_all_applied(fake_home):
    for dest_name, src_path in EXPECTED.items():
        dest_path = fake_home / dest_name
        assert dest_path.is_file(), f"{dest_path} was not created"
        assert filecmp.cmp(dest_path, src_path, shallow=False), f"{dest_path} differs from {src_path}"


def test_apply_default_applies_all_modules(fake_home):
    apply_modules(MODULES_DIR)
    _assert_all_applied(fake_home)


def test_apply_named_modules(fake_home):
    apply_modules(MODULES_DIR, ["bash", "readline", "vim"])
    _assert_all_applied(fake_home)


def test_apply_creates_parent_directories(fake_home, monkeypatch):
    # Home itself doesn't exist yet until apply creates destination parents.
    nested_home = fake_home / "nested" / "home"
    monkeypatch.setenv("DOTFILES_HOME", str(nested_home))
    apply_modules(MODULES_DIR, ["vim"])
    dest = nested_home / ".vimrc"
    assert dest.is_file()
    assert filecmp.cmp(dest, MODULES_DIR / "vim" / "vimrc", shallow=False)
