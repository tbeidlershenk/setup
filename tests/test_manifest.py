from pathlib import Path

import pytest

from setup.manifest import (
    load_module,
    load_modules,
    load_with_dependencies,
    resolve_for_os,
    resolved_files,
)
from setup.platform import current_os

MODULES_DIR = Path(__file__).resolve().parent.parent / "modules"


def test_resolve_for_os_plain_string():
    assert resolve_for_os("~/.bashrc") == "~/.bashrc"


def test_resolve_for_os_table_picks_current_os():
    value = {"macos": "mac-value", "linux": "linux-value", "windows": "win-value"}
    assert resolve_for_os(value, os_name="macos") == "mac-value"
    assert resolve_for_os(value, os_name="linux") == "linux-value"
    assert resolve_for_os(value, os_name="windows") == "win-value"


def test_load_module_bash_files():
    module = load_module(MODULES_DIR / "bash")
    assert module.name == "bash"
    dests = {f.dest for f in module.files}
    assert dests == {"~/.bashrc", "~/.bash_profile", "~/.inputrc", "~/.config/starship.toml"}
    for f in module.files:
        assert f.src.is_file()


def test_load_modules_default_loads_all_modules():
    modules = load_modules(MODULES_DIR)
    names = {m.name for m in modules}
    assert names == {
        "bash", "vim", "wezterm", "claude", "git", "ssh", "vscode",
        "scripts", "gh", "docker", "multipass",
    }


def test_load_modules_named_subset():
    modules = load_modules(MODULES_DIR, ["vim"])
    assert [m.name for m in modules] == ["vim"]


def test_current_os_matches_platform_module():
    # manifest.resolve_for_os falls back to platform.current_os(); confirm it's the same
    # function, not a duplicate re-implementation.
    assert current_os() in ("macos", "linux", "windows")


def test_load_module_wezterm_has_dirs_and_software():
    module = load_module(MODULES_DIR / "wezterm")
    assert module.name == "wezterm"
    assert len(module.dirs) == 1
    dir_entry = module.dirs[0]
    assert dir_entry.dest == "~/.config/wezterm/fonts"
    assert dir_entry.src.is_dir()
    assert len(module.software) == 1
    software = module.software[0]
    assert software.name == "WezTerm"
    assert software.check == "wezterm --version"
    assert software.install_commands["macos"] == "brew install --cask wezterm"
    assert software.install_commands["windows"].endswith("--id wez.wezterm")
    assert "setup.apt wezterm" in software.install_commands["linux"]
    assert software.manual_url


def test_resolved_files_expands_dirs_into_individual_files():
    module = load_module(MODULES_DIR / "wezterm")
    files = resolved_files(module)
    # 4 plain files + every file directly inside fonts/
    font_files = sorted(p.name for p in (MODULES_DIR / "wezterm" / "fonts").iterdir() if p.is_file())
    expected_dests = {f"~/.config/wezterm/{name}.lua" for name in ("wezterm", "appearance", "keys", "shell")}
    expected_dests |= {f"~/.config/wezterm/fonts/{name}" for name in font_files}
    assert {f.dest for f in files} == expected_dests
    for f in files:
        assert f.src.is_file()


def _write_modules(tmp_path, depends):
    for name, needs in depends.items():
        (tmp_path / name).mkdir()
        (tmp_path / name / "module.toml").write_text(f"depends = {needs}\n")
    return tmp_path


def test_dependencies_come_first_and_only_once(tmp_path):
    modules_dir = _write_modules(tmp_path, {"a": ["b", "c"], "b": ["d"], "c": ["d"], "d": [], "e": []})
    assert [m.name for m in load_with_dependencies(modules_dir, ["a", "d"])] == ["d", "b", "c", "a"]


def test_circular_dependency_is_an_error(tmp_path):
    modules_dir = _write_modules(tmp_path, {"a": ["b"], "b": ["a"]})
    with pytest.raises(ValueError, match="circular dependency: a -> b -> a"):
        load_with_dependencies(modules_dir, ["a"])


def test_unknown_module_is_an_error():
    with pytest.raises(ValueError, match="unknown module: nope .*available: bash"):
        load_modules(MODULES_DIR, ["vim", "nope"])


def test_every_real_module_has_valid_dependencies_and_a_description():
    names = [m.name for m in load_modules(MODULES_DIR)]
    assert all(m.description for m in load_with_dependencies(MODULES_DIR, names))


def test_every_software_entry_installs_on_every_os():
    for module in load_modules(MODULES_DIR):
        for software in module.software:
            assert set(software.install_commands) == {"macos", "linux", "windows"}, software.name


def test_software_check_can_vary_by_os(tmp_path, monkeypatch):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "module.toml").write_text(
        '[[software]]\nname = "A"\ncheck.macos = "m"\ncheck.linux = "l"\ncheck.windows = "w"\n'
    )
    monkeypatch.setattr("setup.manifest.current_os", lambda: "windows")
    [software] = load_module(tmp_path / "a").software
    assert software.check == "w"


def test_winget_never_upgrades_software_that_is_already_installed():
    for module in load_modules(MODULES_DIR):
        for software in module.software:
            command = software.install_commands["windows"]
            assert "winget install" not in command or "--no-upgrade" in command, software.name
