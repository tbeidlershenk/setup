from pathlib import Path

import pytest

from dotfiles.prompt import choose_modules

MODULES_DIR = Path(__file__).resolve().parent.parent / "modules"


def _terminal(monkeypatch, answer):
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda prompt: answer)


def test_lists_modules_and_returns_the_chosen_ones(monkeypatch, capsys):
    _terminal(monkeypatch, "git, vim  bash")
    assert choose_modules(MODULES_DIR, "install") == ["git", "vim", "bash"]
    out = capsys.readouterr().out
    assert "starship" in out and "(needs bash)" in out


def test_empty_answer_changes_nothing(monkeypatch):
    _terminal(monkeypatch, "  ")
    with pytest.raises(SystemExit, match="nothing changed"):
        choose_modules(MODULES_DIR, "install")


def test_without_a_terminal_lists_modules_and_exits(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    with pytest.raises(SystemExit, match="name the modules to apply"):
        choose_modules(MODULES_DIR, "apply")
    assert "starship" in capsys.readouterr().out
