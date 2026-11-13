# Status: dotfiles

## Current state
M1 built and verified: `dotfiles.py apply [module ...]`, `dotfiles/manifest.py` (TOML loader + per-OS `src`/`dest` resolution), `dotfiles/apply.py` (copies bytes, resolving `~` against `$DOTFILES_HOME` or the real home), and three plain-copy modules (`bash`, `readline`, `vim`).

## Next steps
- M2 (see PLAN.md): doctor, per-OS variants, `starship`/`wezterm`/`claude` modules.

## Session log
<!-- Newest first. Each entry: ### YYYY-MM-DD, then Done / Next / Blockers. -->

### 2026-11-13
- Done: Built M1 — `dotfiles.py`, `dotfiles/manifest.py`, `dotfiles/apply.py`; `bash` (bashrc/bash_profile ported from terminal-kit, `TERMKIT_USER`→`DOTFILES_USER`, comments repointed at this repo), `readline` (inputrc, ported verbatim apart from the top comment), `vim` (new minimal vimrc) modules; pytest suite (`tests/conftest.py` fake-home fixture via `DOTFILES_HOME`, `test_manifest.py`, `test_apply.py`); `pyproject.toml` (pytest dev dep). Verified: `uv run --directory projects/dotfiles pytest` (8 passed) and `DOTFILES_HOME=$(mktemp -d) uv run --directory projects/dotfiles dotfiles.py apply bash readline vim` exits 0 with all four destination files byte-identical to their `modules/*/` sources. Checked M1 in PLAN.md.
- Next: M2.
- Blockers: None. Note: `.env.example` is locked down by this session's permission settings (can't be read or written from here); it already documents `DOTFILES_HOME` from planning and M1 introduces no new env var, so nothing needed changing.
