# Status: dotfiles

## Current state
All three milestones are checked — the dotfiles MVP is complete. M3 built and verified: `dotfiles.py install [module ...]` alongside `apply`/`doctor` — for every module's `[[software]]` entry, runs `check` first, skips if already installed, runs the current OS's install command via `subprocess.run` (stdout/stderr passed through) if one exists, otherwise prints `manual_url` without ever calling `subprocess` for a guessed command. Three new OS-varying modules: `git` (shared `[pull]`/`[push]`/`[init]`/`[include]` baseline, per-OS `autocrlf`/`credential.helper`), `ssh` (shared `Host *` keepalive baseline, `UseKeychain yes` only on macOS), `vscode` (per-OS `dest` table for `settings.json`/`keybindings.json`, plus `[[software]]` for the VS Code app and its four implied extensions). Nine modules total now: `bash`, `readline`, `vim`, `starship`, `wezterm`, `claude`, `git`, `ssh`, `vscode`.

## Next steps
None — MVP complete. Future work (new dot-directories, mechanisms the manifest can't express yet) would go through `/new-feature`, not this plan.

## Session log
<!-- Newest first. Each entry: ### YYYY-MM-DD, then Done / Next / Blockers. -->

### 2026-11-17 (fix 8)
- Done: `doctor` output is now color-highlighted: `ok`/`installed` green, `drift (differs from repo)` yellow, `missing` (files and software) red, and the summary's `ok`/`drift`/`missing` words likewise. Plain ANSI codes in `dotfiles/doctor.py` (stdlib only); color only when stdout is a TTY and `NO_COLOR` is unset, with `os.system("")` on Windows to enable VT processing in the classic console. Added `test_doctor_colors_statuses_only_on_tty_without_no_color` (forced TTY: all three colors present; `NO_COLOR` or non-TTY: no escapes). `pytest`: 27 passed. Real `doctor` piped: 0 escape bytes; with a simulated TTY: green ok/installed lines and colored summary; scratch `DOTFILES_HOME` showed yellow drift and red missing; `NO_COLOR=1` stayed plain. Logged in PLAN.md's Decision log.
- Next: None new; MVP remains complete.
- Blockers: None.

### 2026-11-17 (fix 7)
- Done: Fixed invisible mouse selection in native WezTerm sessions. Cause: WezTerm's built-in `rose-pine` scheme has `selection_bg = #191724`, identical to its background (and `selection_fg` = foreground), so a selection changed nothing on screen; Claude Code draws its own highlight, which is why it looked fine there. `modules/wezterm/appearance.lua` now sets `selection_bg = scheme.brights[1]` (#6e6a86, rose-pine's muted grey) and `selection_fg = scheme.foreground` in `config.colors`, which overrides the scheme on WezTerm 20220903+ (installed: 20240203). Loading the repo config and the deployed `~/.config/wezterm` config in `wezterm --config-file <probe> show-keys` gave exit 0, no errors, `selection_bg=#6e6a86 selection_fg=#e0def4`. The `.venv`'s `pytest.exe` launcher was stale ("uv trampoline failed to canonicalize script path"); `uv sync --reinstall-package pytest` regenerated it. `pytest`: 26 passed. Real `apply wezterm` exited 0.
- Next: None new — MVP remains complete.
- Blockers: None.

### 2026-11-17 (fix 6)
- Done: Documented a "without uv" route in CLAUDE.md's Commands (`py dotfiles.py ...`, `py -m pytest` in a venv) for the Windows work machine, where uv can't be installed.
- Next: None new — MVP remains complete.
- Blockers: None.

### 2026-11-17 (fix 5)
- Done: Fixed "Python was not found; run without arguments to install from the Microsoft Store..." on Windows. Cause: `dotfiles.py`'s shebang `#!/usr/bin/env python3` — both `./dotfiles.py` in Git Bash and `py dotfiles.py` (the py launcher honours `/usr/bin/env` shebangs by searching PATH) resolved `python3` to the WindowsApps App Execution Alias stub, which sits ahead of the real Python 3.11 on this machine's PATH. Reproduced both before the fix. Shebang is now `#!/usr/bin/env -S uv run --script` with a PEP 723 `requires-python = ">=3.11"` block: on Unix/Git Bash it runs via uv; the py launcher ignores it and uses the installed Python. After the fix, `py dotfiles.py --help`/`doctor` run on Python 3.11 with no stub message; `./dotfiles.py` in Git Bash now says `uv` is missing instead. No other project file invokes `python`/`python3` (starship's `[python]` module captures its probe output). `pytest` (temporary 3.11 venv, since uv is not installed on this machine): 25 passed, 1 skipped.
- Next: Install uv on this Windows machine (`winget install astral-sh.uv`) so the documented `uv run` commands work. Typing bare `python` in a shell still hits the Store stub until the aliases are turned off in Settings > Apps > Advanced app settings > App execution aliases; that's a machine setting, not something this project controls.
- Blockers: None.

### 2026-11-17 (fix 4)
- Done: Fixed `dotfiles.py apply` crashing on Windows with `OSError: [WinError 1224] ... user-mapped section open` from `shutil.copy2` — a running app (almost certainly WezTerm holding `~/.config/wezterm/fonts/GeistMono-*.ttf` memory-mapped) blocked overwriting a destination that was already identical (`doctor`: 27 ok, 0 drift). `apply.py` now skips the copy when the destination is a regular file (not a symlink) with identical bytes, via a new `same_content(src, dest)` helper that `doctor.py` now also uses for its "ok" check (same comparison, no behavior change there). Added regression test `test_apply_skips_identical_and_copies_differing` (monkeypatches `shutil.copy2` to raise OSError for the identical file; asserts apply succeeds and only the differing file is copied; fails without the fix). `pytest`: 26 passed. Logged in PLAN.md's Decision log.
- Next: Re-run real `apply` on Windows to confirm it exits 0 with WezTerm open.
- Blockers: None.

### 2026-11-17 (fix 3)
- Done: Added a `[user]` section (`name = Tobias Beidler-Shenk`, `email = tbeidlershenk@gmail.com`) to `modules/git/gitconfig.macos/.linux/.windows`, placed before `[include] path = ~/.gitconfig.local` (still last, so a machine-local file can override identity). Updated each file's header comment: identity is tracked here, `~/.gitconfig.local` can override it, never add tokens or credentials. User explicitly approved committing this; supersedes the 2026-11-13 Decision log entry (new line logged in PLAN.md). No test asserted identity absence. `pytest`: 25 passed. `DOTFILES_HOME`-scoped `apply git` exited 0; `git config --file <fakehome>/.gitconfig --get user.name/user.email` returned the two values.
- Next: None new — MVP remains complete.
- Blockers: None.

### 2026-11-17 (fix 2)
- Done: The `claude` module only shipped `settings.json`; added a starter global memory file `modules/claude/CLAUDE.md` (generic template — About me, Communication, Coding style, Tooling & environment, Always, Never — with example bullets, no personal data) deployed to `~/.claude/CLAUDE.md` via a new `[[files]]` entry in `modules/claude/module.toml`. The user will hand-edit it. Added it to `ALL_EXPECTED` in `tests/test_apply.py`. `pytest`: 25 passed. `DOTFILES_HOME`-scoped `apply claude` placed `.claude/CLAUDE.md` and `.claude/settings.json` in the fake home.
- Next: User edits `modules/claude/CLAUDE.md` with their own context.
- Blockers: None.

### 2026-11-17 (fix)
- Done: Fixed `dotfiles.py apply` crashing on Windows with `FileNotFoundError: [WinError 3] The system cannot find the path specified` from `shutil.copy2`. Cause: the real home had dangling symlinks (`~/.bashrc`, `~/.bash_profile`, `~/.inputrc`, `~/.config/starship.toml`, `~/.config/wezterm/*`) left by the old `terminal-kit` installer, pointing into a deleted `dev/claude/projects/terminal-kit/` tree; `copy2` followed them to the missing target. `apply.py` now unlinks an existing symlink at the destination before copying, so it is replaced with a real file. Added regression test `test_apply_replaces_dangling_symlink_with_real_file` (fails without the fix). `pytest`: 25 passed. Real `apply` now exits 0; `doctor` reports 26 ok, 0 drift, 0 missing. Logged in PLAN.md's Decision log.
- Next: None new — MVP remains complete.
- Blockers: None.

### 2026-11-13 (fix 2)
- Done: The `vscode` module had actually been seeded from VS Code's top-level "Default" profile, not the user's real "Personal" profile (VS Code supports multiple named settings profiles; the user confirmed "Personal" is the only one that matters — "Innovative" and "Agents" are stale). Replaced `modules/vscode/settings.json` and `modules/vscode/keybindings.json` with the real, deduplicated Personal profile content, keeping the two project-added terminal default-profile keys. Fixed `module.toml`: removed the wrong `GitHub.copilot` software entry (not installed/enabled in Personal) and added `redhat.vscode-xml` (actually installed, referenced by the `[xml]` formatter setting). `uv run --directory projects/dotfiles pytest` still passes (24 passed), no test changes needed. Logged in PLAN.md's Decision log.
- Next: None new — MVP remains complete.
- Blockers: None.

### 2026-11-13 (fix)
- Done: Fixed `modules/vscode/settings.json` — it had been seeded during planning with an overly-trimmed ~21-key subset of the real machine's VS Code settings, which defeated the module's point of replacing Settings Sync. Replaced it with the real file's ~45 keys (still excluding the two network/host-identifying keys, `security.allowedUNCHosts` and `remote.SSH.remotePlatform`, which stay correctly excluded). `uv run --directory projects/dotfiles pytest` still passes (24 passed) with no test changes needed. Logged in PLAN.md's Decision log.
- Next: None new — MVP remains complete.
- Blockers: None.

### 2026-11-13
- Done: Built M3 — new `dotfiles/install.py` (`install_modules`) wired into `dotfiles.py`'s argparse as the `install` subcommand (same `[module ...]` args as `apply`/`doctor`), exiting non-zero on any install failure. For each `[[software]]` entry: runs `check` (capture_output=True, same probing style as `doctor.py`); already-passing entries are skipped and printed as "already installed"; missing entries look up `install_command_for(software, os_name)` and either run it via `subprocess.run(cmd, shell=True)` with output passed through to the terminal (reporting install/failed by exit code) or, if there's no command for the current OS, print `manual_url` and skip `subprocess` entirely. Ends with a one-line `N already installed, N installed, N failed, N manual` summary. Three new modules: `git` (`gitconfig.macos/.linux/.windows`, per-OS `src` table resolving to `~/.gitconfig`; shared pull/push/init/include baseline; macOS→`osxkeychain`, Linux→`cache --timeout=86400` (no extra package needed), Windows→`manager`), `ssh` (`config.macos/.linux/.windows`, per-OS `src` table resolving to `~/.ssh/config`; shared `Host *` keepalive/compression baseline plus an `Include ~/.ssh/config.local` top line; `UseKeychain yes` only in the macOS variant since that OpenSSH option doesn't exist on Linux/Windows), `vscode` (one `module.toml` with two `[[files]]` entries, each with a per-OS `dest` table — `~/Library/Application Support/Code/User/...` / `~/.config/Code/User/...` / `~/AppData/Roaming/Code/User/...` — same `src` content on every OS; `settings.json`/`keybindings.json` exactly as specified in the milestone brief; five `[[software]]` entries — the VS Code app plus `esbenp.prettier-vscode`, `ms-python.black-formatter`, `GitHub.copilot`, `inferrinizzard.prettier-sql-vscode`, each checked via `code --list-extensions | grep -qx <id>` and installed via `code --install-extension <id>`, identical across OSes). Added `tests/test_install.py` (per-OS command dispatch for one software entry across macOS/Windows, no-command-for-this-OS prints `manual_url` and never calls `subprocess.run` for an install, already-installed skip, and a nonzero-exit failure case — all via a fake `subprocess.run` that distinguishes the `check` call from the install call by the `capture_output` kwarg, matching `install.py`'s real call shape, so no real package manager is ever invoked). Added a doctor sanity test (`test_doctor_resolves_per_os_src_and_dest_on_this_machine` in `tests/test_doctor.py`) applying+doctoring `git`/`ssh`/`vscode` and asserting the OS-resolved file lines report `ok`. Extended `test_apply.py`'s `ALL_EXPECTED` and `test_manifest.py`'s module-set assertion for the three new modules. Verified: `uv run --directory projects/dotfiles pytest` (24 passed); manual `DOTFILES_HOME`-scoped smoke test of `dotfiles.py install --help` and `dotfiles.py install bash` (a module with no `[[software]]` entries) confirmed the CLI wiring and exit code with zero subprocess calls. Checked M3 in PLAN.md.
- Next: None — MVP complete.
- Blockers: None. Note: `.env.example` remains locked down by this session's permission settings; M3 introduces no new env var, so nothing needed changing there.
