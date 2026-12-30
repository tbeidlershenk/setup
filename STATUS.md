# Status: dotfiles

## Current state
All three milestones are checked — the dotfiles MVP is complete. M3 built and verified: `dotfiles.py install [module ...]` alongside `apply`/`doctor` — for every module's `[[software]]` entry, runs `check` first, skips if already installed, runs the current OS's install command via `subprocess.run` (stdout/stderr passed through) if one exists, otherwise prints `manual_url` without ever calling `subprocess` for a guessed command. Three new OS-varying modules: `git` (shared `[pull]`/`[push]`/`[init]`/`[include]` baseline, per-OS `autocrlf`/`credential.helper`), `ssh` (shared `Host *` keepalive baseline, `UseKeychain yes` only on macOS), `vscode` (per-OS `dest` table for `settings.json`/`keybindings.json`, plus `[[software]]` for the VS Code app and its four implied extensions). Nine modules total now: `bash`, `readline`, `vim`, `starship`, `wezterm`, `claude`, `git`, `ssh`, `vscode`.

## Next steps
None — MVP complete. Future work (new dot-directories, mechanisms the manifest can't express yet) would be planned as new milestones in `PLAN.md`.

## History
Session history lives in the git log, not in this file. For what happened and when:

```sh
git log       # the index
git log -p    # with diffs
```

Keep this file to the current state and what's next. The reasoning behind a
decision belongs in PLAN.md's Decision log; open questions belong in its
Risks & open questions.
