# setup

A generic, copy-not-symlink provisioner for command-line tools and their config: `install` installs modules' software and dependencies, `apply` deploys their config files (neither ever does the other's job), `remove` deletes them (keeping the software), `doctor` reports what's missing or drifted — all driven by a per-module `module.toml` manifest, identical across macOS, Ubuntu/Linux, and Windows.

## Stack
Python 3.11+, stdlib only (`argparse`, `tomllib`, `shutil`, `pathlib`, `subprocess`). `uv` for environment management; `pytest` is the only dev dependency.

## Commands
- Setup: `uv sync`
- Run: `python3 main.py` from the checkout, or the `setup` command that `bootstrap.sh`/`bootstrap.ps1` set up (it runs `~/dev/setup`): `setup <install|apply|remove|doctor> [module ...]` (no names: all but `doctor` ask, `doctor` checks all)
- Test / verify: `uv run pytest`. Real installs: `tests/verify_in_container.sh <image> [module ...]` locally on Linux; `.github/workflows/test.yml` does all OSes on push
- Without uv (e.g. a locked-down Windows machine): the CLI is stdlib-only, so run it with the `py` launcher — `py main.py <apply|install|doctor> [module ...]`. Bare `python`/`python3` may hit the Microsoft Store alias stub unless App execution aliases are turned off in Settings. Tests: `py -m venv .venv`, install `pytest` into it, then run `py -m pytest` with that venv active.

## Layout
- `bootstrap.sh`, `bootstrap.ps1` — fetched with `curl`/`irm` on a new machine; clone the repo and add the `setup` command, installing nothing.
- `main.py` — CLI entry point.
- `setup/` — `platform.py` (OS detection + package-manager dispatch), `manifest.py` (TOML loader, per-OS resolution), `apply.py`, `doctor.py`, `install.py`, `remove.py`, `prompt.py` (module chooser), `apt.py` and `github_release.py` (Linux installs from apt, including vendor repositories, and from GitHub releases).
- `modules/<name>/module.toml` + its real config files — the extension point. Add a new dot-directory by adding a folder here; no code changes needed for a plain copy, optionally varying by OS. List modules it can't work without in a top-level `depends = [...]`.
- `modules/scripts/` — standalone scripts, deployed as commands to `~/.local/bin` via `[[scripts]]` entries.
- `tests/` — fake-`$HOME` test suite via `SETUP_HOME`; never points at the real home directory.

## Adding a script
Add `modules/scripts/<name>.py` and a `[[scripts]]` entry (`name`, `src`, `description`) in that module's `module.toml`; no other code changes. Each script:
- Works on macOS, Linux, and Windows, is self-contained (stdlib only, no imports from other scripts), and runs on plain Python 3.11+, never `uv`. Start it with the same `sh` launcher lines as the existing scripts.
- Takes inputs as `argparse` flags, except secrets, which it prompts for. Never print, hardcode, or write a secret to disk unless that is the script's purpose, and never pass one as a command-line argument if the wrapped tool allows another way.
- Lists any external CLI it needs as `[[software]]`.
- Has a `tests/test_<name>.py` that mocks every external command, and is added to `ALL_EXPECTED` in `tests/test_apply.py`.

## Working protocol
These rules apply to every session in this project.

1. **Start:** Read `STATUS.md`, then `PLAN.md`. Tell the user the current state and name the next unchecked milestone.
2. **One milestone at a time.** Work only on that milestone's Deliverable. Build it the simplest way that works, and don't add features, options, or dependencies the plan doesn't call for.
3. **Verify before checking off.** Run the milestone's `Verify:` step and show the result. Check the box in `PLAN.md` only if it passes.
4. **Pause after each milestone.** Update `STATUS.md`, summarize what changed, then stop and wait for the user's go-ahead before starting the next one.
5. **No silent deviations.** If the plan needs to change, say so. Log the decision in `PLAN.md`'s Decision log and update the affected sections.
6. **Blockers:** If a question blocks progress, add it to Risks & open questions as `[blocking]` and ask the user.
7. **Secrets: this repo is public. Never put a secret in it**, in any file, commit message, test, doc, or CI log: no tokens, passwords, API keys, private keys, or recovery codes, not even briefly or in a branch, because git history and forks keep it. Check the diff before every commit. If one gets in, tell the user at once so they can revoke it; removing the commit is not enough. Tests use obviously fake values. Add every new env var name, without a value, to `.env.example`.
8. **End of session:** Update `STATUS.md`, tick verified milestones in `PLAN.md`, then commit and push. Never force-push.

## Conventions
- **Minimalism:** Build what was asked, the simplest way that works. Prefer fewer files and dependencies; add a dependency only when `PLAN.md` records why.
- **Cross-platform:** Everything runs on Windows, macOS, and Linux. Write scripts in Python, use `pathlib`, never hardcode path separators or home directories, and detect the OS explicitly where behavior differs.
- **Personal data:** The repo is public. The git identity in `modules/git/` is tracked on purpose; keep other personal data out, including private host names, IP addresses, and anything about an employer. Machine-specific settings go in the untracked `*.local` files.
