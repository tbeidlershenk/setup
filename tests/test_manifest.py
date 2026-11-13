from pathlib import Path

from dotfiles.manifest import load_module, load_modules, resolve_for_os

MODULES_DIR = Path(__file__).resolve().parent.parent / "modules"


def test_resolve_for_os_plain_string():
    assert resolve_for_os("~/.bashrc") == "~/.bashrc"


def test_resolve_for_os_table_picks_current_os():
    value = {"macos": "mac-value", "linux": "linux-value", "windows": "win-value"}
    assert resolve_for_os(value, os_name="macos") == "mac-value"
    assert resolve_for_os(value, os_name="linux") == "linux-value"
    assert resolve_for_os(value, os_name="windows") == "win-value"


def test_load_module_bash_has_two_files():
    module = load_module(MODULES_DIR / "bash")
    assert module.name == "bash"
    dests = {f.dest for f in module.files}
    assert dests == {"~/.bashrc", "~/.bash_profile"}
    for f in module.files:
        assert f.src.is_file()


def test_load_modules_default_loads_all_three():
    modules = load_modules(MODULES_DIR)
    names = {m.name for m in modules}
    assert names == {"bash", "readline", "vim"}


def test_load_modules_named_subset():
    modules = load_modules(MODULES_DIR, ["vim"])
    assert [m.name for m in modules] == ["vim"]
