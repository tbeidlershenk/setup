# Status: dotfiles

## Current state
M1-M5 are checked; M6-M9 (more modules, secrets, bootstrap, CI) are planned in `PLAN.md` and not built.

M5, verified on Linux ARM64: `install <module ...>` sets up a module completely (its dependencies, software, and files), re-checks the result, and exits 1 if anything is incomplete. Files that would be overwritten are first saved under `~/.dotfiles-backups/`. With no names, `install` and `apply` list the modules and ask, instead of selecting everything.

Ten modules: `bash`, `readline`, `vim`, `starship`, `wezterm`, `claude`, `git`, `ssh`, `vscode`, `scripts`. Until M6, some don't install their own program (`git`, `vim`, `ssh`, `claude`), and WezTerm and VS Code have no Linux install command, so installing them there reports "incomplete".

Nothing has been run on real macOS or Windows yet, including M5's Homebrew and Windows registry PATH handling, which is only tested with mocks.

## Next steps
- Start M6 once the user gives the go-ahead.
- On a Mac and a Windows PC: pull, run `python3 dotfiles.py install scripts` (`py dotfiles.py install scripts` on Windows), open a new bash shell, and try `bw-backup --help`.

## History
Session history lives in the git log, not in this file. For what happened and when:

```sh
git log       # the index
git log -p    # with diffs
```

Keep this file to the current state and what's next. The reasoning behind a
decision belongs in PLAN.md's Decision log; open questions belong in its
Risks & open questions.
