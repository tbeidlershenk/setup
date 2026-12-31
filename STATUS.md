# Status: dotfiles

## Current state
M1-M4 are checked. M5-M9 (full module installs, more modules, secrets, bootstrap, CI) are drafted in `PLAN.md` and await the user's review; nothing in them is built. M4 built and verified on Linux: the `scripts` module ships `bw-backup` and `bw-ssh-key` to `~/.local/bin` via the new `[[scripts]]` manifest table, and `apply` lists them. They need only Python 3.11+ and the Bitwarden CLI, not `uv`.

M3 built and verified: `dotfiles.py install [module ...]` alongside `apply`/`doctor` — for every module's `[[software]]` entry, runs `check` first, skips if already installed, runs the current OS's install command via `subprocess.run` (stdout/stderr passed through) if one exists, otherwise prints `manual_url` without ever calling `subprocess` for a guessed command. Three new OS-varying modules: `git` (shared `[pull]`/`[push]`/`[init]`/`[include]` baseline, per-OS `autocrlf`/`credential.helper`), `ssh` (shared `Host *` keepalive baseline, `UseKeychain yes` only on macOS), `vscode` (per-OS `dest` table for `settings.json`/`keybindings.json`, plus `[[software]]` for the VS Code app and its four implied extensions). Ten modules total now: `bash`, `readline`, `vim`, `starship`, `wezterm`, `claude`, `git`, `ssh`, `vscode`, `scripts`.

On Linux, `install` now installs Starship and the Bitwarden CLI from verified GitHub releases (run for real on ARM64), and skips VS Code extensions when `code` is missing. WezTerm and VS Code remain manual there.

## Next steps
- On each device: pull, run `python3 dotfiles.py apply` (`py dotfiles.py apply` on Windows), open a new bash shell, and try `bw-backup --help`. Not yet run on real macOS or Windows.
- Get the user's go-ahead on M5-M9 in `PLAN.md`, then start M5.

## History
Session history lives in the git log, not in this file. For what happened and when:

```sh
git log       # the index
git log -p    # with diffs
```

Keep this file to the current state and what's next. The reasoning behind a
decision belongs in PLAN.md's Decision log; open questions belong in its
Risks & open questions.
