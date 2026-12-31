# Status: setup

## Current state
All milestones (M1-M9) are checked. The repo is public, and the README's one-liner was run for real in clean Ubuntu and Debian containers. The PowerShell one is tested in CI from the checkout, not yet fetched with `irm`.

Twelve modules: `bash`, `claude`, `docker`, `gh`, `git`, `multipass`, `scripts`, `ssh`, `starship`, `vim`, `vscode`, `wezterm`. `install <module ...>` installs their software on every OS through apt/snap, brew, or winget; `apply <module ...>` copies their config; `remove` deletes it. `install` and `apply` never do each other's job.

`install gh` offers to run `gh auth login`, and git then uses that login for GitHub. A complete sign-in through the prompt hasn't been done yet, only up to the device code.

GitHub Actions installs every module for real on each push, on clean Ubuntu 24.04 and Debian 13 containers, macOS, and Windows, then checks that `doctor` is clean and a second install changes nothing. Gaps are listed in `PLAN.md` under M9 and Risks & open questions. The user's own machines haven't been tried yet.

## Next steps
- The user runs the bootstrap on their own machines; fix what that turns up. Most likely gaps: Vim on Windows, and Multipass on macOS (see Risks & open questions and M9 in `PLAN.md`).
- No further milestones are planned.

## History
Session history lives in the git log, not in this file. For what happened and when:

```sh
git log       # the index
git log -p    # with diffs
```

Keep this file to the current state and what's next. The reasoning behind a
decision belongs in PLAN.md's Decision log; open questions belong in its
Risks & open questions.
