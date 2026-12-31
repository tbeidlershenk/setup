# Status: dotfiles

## Current state
M1-M7 are checked. M8 (bootstrap) is built and tested in CI from the checkout; its last check, fetching it with `curl`, needs the repo to be public. M9 (CI) covers the bootstrap too.

Thirteen modules: `bash`, `claude`, `docker`, `gh`, `git`, `multipass`, `readline`, `scripts`, `ssh`, `starship`, `vim`, `vscode`, `wezterm`. `install <module ...>` sets each up completely, on every OS, through apt/snap, brew, or winget.

`install gh` offers to run `gh auth login`, and git then uses that login for GitHub. A complete sign-in through the prompt hasn't been done yet, only up to the device code.

GitHub Actions installs every module for real on each push, on clean Ubuntu 24.04 and Debian 13 containers, macOS, and Windows, then checks that `doctor` is clean and a second install changes nothing. Gaps are listed in `PLAN.md` under M9 and Risks & open questions. The user's own machines haven't been tried yet.

## Next steps
- The user makes the repo public. Then run the README's one-liner on a clean machine, and check off M8 and M9.

## History
Session history lives in the git log, not in this file. For what happened and when:

```sh
git log       # the index
git log -p    # with diffs
```

Keep this file to the current state and what's next. The reasoning behind a
decision belongs in PLAN.md's Decision log; open questions belong in its
Risks & open questions.
