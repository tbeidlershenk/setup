import filecmp
from pathlib import Path

from dotfiles.apply import apply_modules
from dotfiles.platform import current_os

MODULES_DIR = Path(__file__).resolve().parent.parent / "modules"
_OS = current_os()
_VSCODE_DEST_DIR = {
    "macos": "Library/Application Support/Code/User",
    "linux": ".config/Code/User",
    "windows": "AppData/Roaming/Code/User",
}[_OS]

EXPECTED = {
    ".bashrc": MODULES_DIR / "bash" / "bashrc",
    ".bash_profile": MODULES_DIR / "bash" / "bash_profile",
    ".inputrc": MODULES_DIR / "readline" / "inputrc",
    ".vimrc": MODULES_DIR / "vim" / "vimrc",
}

# Every module's files, including the M2 modules (per-OS-free plain copies) and wezterm's
# [[dirs]] font directory, for the "apply with no module names" test.
ALL_EXPECTED = dict(EXPECTED)
ALL_EXPECTED[".config/starship.toml"] = MODULES_DIR / "starship" / "starship.toml"
ALL_EXPECTED[".claude/settings.json"] = MODULES_DIR / "claude" / "settings.json"
ALL_EXPECTED[".claude/CLAUDE.md"] = MODULES_DIR / "claude" / "CLAUDE.md"
for name in ("wezterm", "appearance", "keys", "shell"):
    ALL_EXPECTED[f".config/wezterm/{name}.lua"] = MODULES_DIR / "wezterm" / f"{name}.lua"
for font_path in (MODULES_DIR / "wezterm" / "fonts").iterdir():
    if font_path.is_file():
        ALL_EXPECTED[f".config/wezterm/fonts/{font_path.name}"] = font_path
ALL_EXPECTED[".gitconfig"] = MODULES_DIR / "git" / f"gitconfig.{_OS}"
ALL_EXPECTED[".ssh/config"] = MODULES_DIR / "ssh" / f"config.{_OS}"
ALL_EXPECTED[f"{_VSCODE_DEST_DIR}/settings.json"] = MODULES_DIR / "vscode" / "settings.json"
ALL_EXPECTED[f"{_VSCODE_DEST_DIR}/keybindings.json"] = MODULES_DIR / "vscode" / "keybindings.json"
ALL_EXPECTED[".local/bin/bw-backup"] = MODULES_DIR / "scripts" / "bw_backup.py"
ALL_EXPECTED[".local/bin/bw-ssh-key"] = MODULES_DIR / "scripts" / "bw_ssh_key.py"


def _assert_applied(fake_home, expected):
    for dest_name, src_path in expected.items():
        dest_path = fake_home / dest_name
        assert dest_path.is_file(), f"{dest_path} was not created"
        assert filecmp.cmp(dest_path, src_path, shallow=False), f"{dest_path} differs from {src_path}"


def _assert_all_applied(fake_home):
    _assert_applied(fake_home, EXPECTED)


def test_apply_default_applies_all_modules(fake_home):
    apply_modules(MODULES_DIR)
    _assert_applied(fake_home, ALL_EXPECTED)


def test_apply_named_modules(fake_home):
    apply_modules(MODULES_DIR, ["bash", "readline", "vim"])
    _assert_all_applied(fake_home)


def test_apply_wezterm_copies_dir_entry_fonts(fake_home):
    apply_modules(MODULES_DIR, ["wezterm"])
    fonts_dir = MODULES_DIR / "wezterm" / "fonts"
    font_names = [p.name for p in fonts_dir.iterdir() if p.is_file()]
    assert font_names  # sanity: there are font files to copy
    for name in font_names:
        dest_path = fake_home / ".config" / "wezterm" / "fonts" / name
        assert dest_path.is_file()
        assert filecmp.cmp(dest_path, fonts_dir / name, shallow=False)


def test_apply_creates_parent_directories(fake_home, monkeypatch):
    # Home itself doesn't exist yet until apply creates destination parents.
    nested_home = fake_home / "nested" / "home"
    monkeypatch.setenv("DOTFILES_HOME", str(nested_home))
    apply_modules(MODULES_DIR, ["vim"])
    dest = nested_home / ".vimrc"
    assert dest.is_file()
    assert filecmp.cmp(dest, MODULES_DIR / "vim" / "vimrc", shallow=False)


def test_apply_replaces_dangling_symlink_with_real_file(fake_home):
    import pytest

    dest = fake_home / ".vimrc"
    try:
        dest.symlink_to(fake_home / "missing" / "vimrc")
    except OSError:
        pytest.skip("symlink creation not permitted on this machine")
    apply_modules(MODULES_DIR, ["vim"])
    assert not dest.is_symlink()
    assert filecmp.cmp(dest, MODULES_DIR / "vim" / "vimrc", shallow=False)


def test_apply_skips_identical_and_copies_differing(fake_home, monkeypatch):
    import shutil

    apply_modules(MODULES_DIR, ["vim", "readline"])
    identical = fake_home / ".vimrc"
    differing = fake_home / ".inputrc"
    differing.write_text("stale\n")

    real_copy2 = shutil.copy2
    copied = []

    def fake_copy2(src, dst, *args, **kwargs):
        if Path(dst) == identical:
            raise OSError("[WinError 1224] user-mapped section open")
        if ".dotfiles-backups" not in Path(dst).parts:
            copied.append(Path(dst))
        return real_copy2(src, dst, *args, **kwargs)

    monkeypatch.setattr(shutil, "copy2", fake_copy2)
    apply_modules(MODULES_DIR, ["vim", "readline"])
    assert copied == [differing]
    assert filecmp.cmp(differing, MODULES_DIR / "readline" / "inputrc", shallow=False)
    assert filecmp.cmp(identical, MODULES_DIR / "vim" / "vimrc", shallow=False)


def _backups(fake_home):
    root = fake_home / ".dotfiles-backups"
    return sorted(p for p in root.rglob("*") if p.is_file())


def test_apply_backs_up_differing_file_every_time(fake_home, capsys):
    dest = fake_home / ".config" / "starship.toml"
    dest.parent.mkdir()
    for text in ("first\n", "second\n"):
        dest.write_text(text)
        apply_modules(MODULES_DIR, ["starship"])
        assert filecmp.cmp(dest, MODULES_DIR / "starship" / "starship.toml", shallow=False)
    backups = _backups(fake_home)
    assert [p.read_text() for p in backups] == ["first\n", "second\n"]
    assert all(p.parts[-2:] == (".config", "starship.toml") for p in backups)
    assert str(backups[0]) in capsys.readouterr().out
    if _OS != "windows":
        assert (fake_home / ".dotfiles-backups").stat().st_mode & 0o777 == 0o700


def test_apply_makes_no_backup_for_new_or_identical_files(fake_home):
    apply_modules(MODULES_DIR, ["vim"])
    apply_modules(MODULES_DIR, ["vim"])
    assert not (fake_home / ".dotfiles-backups").exists()


def test_apply_backs_up_symlinked_contents_and_keeps_target(fake_home):
    import pytest

    target = fake_home / "elsewhere"
    target.write_text("old\n")
    dest = fake_home / ".vimrc"
    try:
        dest.symlink_to(target)
    except OSError:
        pytest.skip("symlink creation not permitted on this machine")
    apply_modules(MODULES_DIR, ["vim"])
    assert not dest.is_symlink()
    assert target.read_text() == "old\n"
    [backup] = _backups(fake_home)
    assert not backup.is_symlink() and backup.read_text() == "old\n"
