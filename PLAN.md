# setup

Archetypes: config, tool

## Problem
Configuration for the terminal, editor, shell, git, and ssh is currently copy-pasted by hand (or missing entirely) across six+ machines: a home Ubuntu 24.04 server, a personal M1 Mac, two Windows PCs, Linux VMs, and future Linux boxes. There's no single source of truth, no fast way to bring a new or wiped machine up to a known state, and no way to tell on a given machine exactly what's missing versus what's merely different. `projects/terminal-kit` already solved this for WezTerm/bash/readline/starship alone; it needs to become one generic system that covers everything, not just the terminal.

"Done" for the MVP: one command brings any of the listed dotfiles up to date on any of the three OSes by copying files (never symlinking), one command reports exactly what approved/installable software is missing (with a manual-install pointer when the OS package manager can't be trusted or doesn't have it), and adding a brand-new dotfile/dot-directory requires adding a folder, not touching the installer's code.

## Success criteria
- [ ] A new dot-directory (e.g. a 10th module) can be added by creating `modules/<name>/module.toml` plus its files — no changes to `main.py` or the `setup/` package are required for the common case (plain file copy, optionally varying by OS).
- [ ] `apply` copies (never symlinks) every selected module's files to their real destinations on macOS, Linux, and Windows, creating parent directories as needed.
- [ ] `doctor` reports, per module: which files are missing or differ from the repo (drift), and which required software is installed vs. missing — and for anything it can't or shouldn't auto-install (no reliable package-manager entry), it prints a manual-install pointer (URL or package name) instead of failing silently.
- [ ] `install` installs missing required software through the current OS's package manager (brew / winget / apt) where a manifest entry exists for it, and never shells out to an unreviewed remote script.
- [ ] All three command surfaces (`apply`, `install`, `doctor`) run unmodified on macOS, Linux, and Windows by dispatching on the detected OS, and tests exercise all three OS branches without touching the real `$HOME` (via a `SETUP_HOME` override).
- [ ] Modules exist for: wezterm, bash, readline, starship, claude, vscode, ssh, git, vim — covering every dot-directory the user listed.
- [ ] No real secret (the leaked GitHub token found in the current `~/.gitconfig` during planning, any SSH private key, any API key) is ever written into this repo.

## Scope
### Goals
- A generic module system: one manifest format (`module.toml`) that declares files to copy (optionally with per-OS source and/or destination) and software the module needs (checked and, where possible, installed per-OS).
- Three CLI commands: `apply` (copy files), `install` (install modules' software and dependencies), `doctor` (report file drift + software status, with manual-install pointers for anything unavailable).
- Modules for all nine dot-directories the user asked for: wezterm (+ bundled Geist Mono font, merged in from `terminal-kit`), bash, readline, starship, `.claude` (global settings), `.vscode` (user settings/keybindings), `.ssh` (shareable config only), `.gitconfig` (+ fixing credential caching per OS), `.vim`.
- A standard, declarative way to express "this needs software X" once per module, resolved to the right command on brew/winget/apt (or a manual pointer) — this *is* the "package manager standardization" the user asked about; it does not need its own module.
- A convention for machine-specific differences that doesn't require installer code: text configs the target app itself parses (bash, ssh, git) get an `include`/`source` line baked into the tracked file, pointing at an untracked sibling (`~/.bashrc.local`, `~/.ssh/config.local`, `~/.gitconfig.local`) that `apply` never touches. `.claude/settings.json` uses Claude Code's own native `settings.local.json`.

### Non-goals
- Symlinks. Explicitly ruled out by the user; `apply` always copies.
- A restore command. From M5, `apply` and `install` save any file they are about to overwrite under `~/.setup-backups/`; restoring is copying it back by hand.
- Piping third-party remote scripts into a shell. This repo's own bootstrap script (M8) is fetched with `curl` but installs no software. Homebrew is installed by the user, from the command the tool prints when `brew` is missing. Starship and the Bitwarden CLI on Linux are installed from checksum-verified GitHub release binaries.
- Syncing SSH private keys, `known_hosts`, or `authorized_keys`. Only the shareable parts of `~/.ssh/config` (a `Host *` baseline) are managed; keys and host identities stay machine-local and out of git entirely.
- Deep-merging JSON settings per machine. `.claude/settings.json` gets this for free via Claude Code's native `settings.local.json`; `.vscode/settings.json` has no equivalent, so purely machine-specific VS Code settings (e.g. a `security.allowedUNCHosts` entry) are added by hand after `apply`, not tracked by this repo.
- Translating VS Code keybindings per OS (`cmd` vs `ctrl`). Copied as-is; `cmd`-based bindings are simply inert on Windows/Linux.
- Syncing full VS Code Settings Sync parity (profiles, UI state, every installed extension). Only settings.json, keybindings.json, and a short, explicitly-listed set of extensions implied by those settings are covered.
- A `list`/`status` subcommand, `--dry-run`, or `--force` flags. Not asked for; `doctor` already gives a preview, and `apply` is cheap enough to just re-run.

- Profiles or a remembered module list. Modules are always chosen by name (user decision, 2026-12-31).
- Services, firewall, users, Tailscale, and anything else `forge` (Ansible) or `tailframe` (`setup.sh`) provisions. This repo stops at command-line tools and their config.
- OS settings normally changed in a GUI, cloning project repos, and scheduled or automatic updates.

## External services & data
None. Everything is local file copying and local OS package managers (brew/winget/apt) or printed manual-install URLs. No API keys, no caching needed. The only network calls the tool makes itself are `github_release.py`'s, to GitHub's public releases API and downloads.

## Runtime & environments
Runs on demand only, invoked by the user from a terminal: `setup apply|install|doctor [module ...]`. Targets, per the user's machine list:
- Ubuntu 24.04 LTS home server → `linux` branch (apt, or manual pointer).
- Personal M1 MacBook → `macos` branch (brew).
- Two Windows PCs → `windows` branch (winget).
- Linux VMs and future Linux boxes → same `linux` branch; no VM-specific behavior needed.
No component is always-on or scheduled.

## Security & secrets
- No secrets are read, stored, or templated by this tool. The only "secret-shaped" thing it touches is `~/.gitconfig`, and the design actively removes a secret from it: the user's real `~/.gitconfig` currently has a plaintext GitHub token under `[user] token = ...` (found during planning). The module's tracked `gitconfig.*` files never contain identity or tokens — those live in the untracked, git-ignored `~/.gitconfig.local`, included via `[include] path = ~/.gitconfig.local`. First-time setup on each machine: move personal name/email into `~/.gitconfig.local` *before* running `apply` for the `git` module, and separately revoke/rotate the leaked token in GitHub settings — that cleanup is outside this tool's job.
- `~/.ssh/config` sharing is scoped to non-sensitive `Host *` defaults (keepalive, `AddKeysToAgent`, compression). Private keys, `known_hosts`, and any `Host` block naming a real server/username are never read or written by this tool; they stay in the untracked `~/.ssh/config.local`.
- Nothing here listens on a network port or accepts remote connections.

## Stack
- Python 3.11+, stdlib only (`argparse` for the CLI, `tomllib` for manifests, `shutil`/`pathlib` for file ops, `subprocess` for package-manager calls) — matches the hub's Python default and needs no runtime dependency.
- `uv` for environment/dependency management per `PROFILE.md`; `pytest` as the only dev dependency (for the fake-`$HOME` test suite).
- TOML for the module manifest format — readable, stdlib-parseable (read-only, which is all a manifest needs), and a natural fit for "declare files + software, no code."

## Design
```
setup/ (repo)
  main.py              # CLI entry point: apply / install / doctor
  setup/
    __init__.py
    platform.py            # current_os() -> "macos"|"linux"|"windows"; package-manager dispatch
    manifest.py            # loads modules/*/module.toml, resolves per-OS src/dest for the current OS
    apply.py                # copy resolved files to their destinations
    doctor.py               # file-drift report + software-status report
    install.py              # runs the resolved per-OS install command for missing software
    github_release.py       # installs a verified binary from a GitHub release (Linux)
  modules/
    bash/module.toml, bashrc, bash_profile
    readline/module.toml, inputrc
    vim/module.toml, vimrc
    starship/module.toml, starship.toml
    wezterm/module.toml, wezterm.lua, appearance.lua, keys.lua, shell.lua, fonts/*.ttf, fonts/OFL.txt
    claude/module.toml, settings.json
    git/module.toml, gitconfig.macos, gitconfig.linux, gitconfig.windows
    ssh/module.toml, config.macos, config.linux, config.windows
    vscode/module.toml, settings.json, keybindings.json
    scripts/module.toml, bw_backup.py, bw_ssh_key.py
  tests/
    conftest.py            # fake $HOME fixture (tmp_path + SETUP_HOME env var), never the real home
    test_manifest.py, test_apply.py, test_doctor.py, test_install.py, test_scripts.py
    test_bw_backup.py, test_bw_ssh_key.py
  pyproject.toml
```

**Module manifest (`module.toml`)** — the whole extension point. Example (`modules/wezterm/module.toml`):
```toml
id = "wezterm"
description = "WezTerm terminal config"

[[files]]
src = "wezterm.lua"
dest = "~/.config/wezterm/wezterm.lua"   # same on macOS/Linux/Windows

[[dirs]]
src = "fonts"
dest = "~/.config/wezterm/fonts"          # copies every file in the directory

[[software]]
name = "WezTerm"
check = "wezterm --version"
macos = "brew install --cask wezterm"
windows = "winget install wez.wezterm"
manual_url = "https://wezfurlong.org/wezterm/installation.html"   # no reliable apt entry
```
A file (or software command) may instead be a per-OS table — `src.macos = "..."`, `dest.windows = "..."` — for cases where the *content* or the *destination path* genuinely differs by OS (used by `git`, `ssh`, and `vscode`). `[[software]]` entries without an entry for the current OS fall back to `manual_url`; `install` never runs a bare `curl | sh`.

**Scripts (`[[scripts]]`)** — a standalone script shipped as a command. `name` is the command, `src` the file, `description` the line `apply` prints:
```toml
[[scripts]]
name = "bw-backup"
src = "bw_backup.py"
description = "Export an encrypted, re-importable Bitwarden vault backup"
```
Each is copied to `~/.local/bin/<name>` (put on PATH by the `bash` module) and made executable. Scripts start with a few `sh` lines that run the file with the first Python 3.11+ found among `python3`, `python` and `py`.

**`apply [module...]`** resolves each file/dir for the current OS, creates parent directories, backs up any existing file that differs to `~/.setup-backups/<timestamp>/`, and copies bytes from the repo to the destination. Identical files are skipped, so re-running changes nothing. With no names, `apply` and `install` list the modules and ask.

**`doctor [module...]`**: for every resolved file, reports `ok` (bytes match the repo), `drift` (destination exists and differs — shown so you can look before the next `apply` replaces it), or `missing`. For every `[[software]]` entry, runs `check`; reports `installed` or `missing`, and for `missing` always prints the manual pointer alongside whatever OS install command would be used, so it's useful even on a machine where `install` isn't allowed to run anything.

**`install [module...]`** resolves `depends`, then for every `[[software]]` entry runs `check` and, if missing, that OS's install command, and re-runs `check` to confirm. It never touches config files: if any aren't in place, it prints the `apply` command to run. Software with no command for this OS (prints `manual_url`), with its `requires` command missing from `PATH`, or that fails to install is reported as incomplete; the rest still goes ahead, and the exit code is 1. Checks run with `~/.local/bin`, Homebrew, and the Windows registry's PATH included, so new software is found without a new shell.

**`remove [module...]`** backs up and then deletes the named modules' files, whether or not they were edited. It leaves software, logins, untracked `*.local` files, and the modules they depend on alone. With no names, it asks.

**Logins (`[[logins]]`)** — an optional sign-in a module's tool runs itself, e.g. `gh auth login`. `install` offers it last, only on a terminal and only if the module's software is in place. This repo never sees the credentials.

**Machine-specific overrides** (the one feature that's genuinely cross-cutting, not per-module):
- `bash`, `ssh`, `git` tracked files each source/include an untracked sibling (`~/.bashrc.local`, `~/.ssh/config.local`, `~/.gitconfig.local`) — baked into the file content itself, so `apply` needs no special-case code and the sibling file is never touched by this tool.
- `.claude/settings.json` relies on Claude Code's own native `settings.local.json` merge.
- Everything else (OS-level, not machine-level, variance: git's `autocrlf`/`credential.helper`, ssh's `UseKeychain`, vscode's settings destination) is handled by the manifest's per-OS `src`/`dest` tables above.

## Interface
`setup <apply|install|doctor> [module ...]`, the launcher written by the bootstrap scripts. With no module names, `doctor` checks all modules; `apply` and `install` list them and ask. Example invocations:
- `main.py doctor` — report file drift and software status for every module.
- `main.py apply git ssh` — copy only the `git` and `ssh` modules' files to their real destinations.
- `main.py install starship` — install Starship, its config, and the `bash` module it depends on.

## Algorithm
1. `platform.py` detects the current OS (`platform.system()` mapped to `macos`/`linux`/`windows`).
2. `manifest.py` loads every `modules/*/module.toml` (or just the named ones), and for each `[[files]]`/`[[dirs]]`/`[[software]]` entry resolves the current-OS value: a per-OS table (`src.macos`, `dest.windows`, ...) wins when present, otherwise the plain key is used.
3. `apply`: for each resolved file, create destination parent directories, back up a differing existing file, and copy bytes from the repo (`shutil.copy2`) — no merge.
4. `doctor`: for each resolved file, compare destination bytes to source bytes → `ok` / `drift` / `missing`. For each resolved software entry, run its `check` command and classify `installed`/`missing`.
5. `install`: order the modules dependencies-first, install and re-check missing software, then offer sign-ins.

## Output
`apply` lists the scripts it deployed under `Scripts on this machine (~/.local/bin):`, with a hint if that directory isn't on the current PATH; it prints one line per file it backs up, and otherwise nothing for modules without scripts.

`doctor` prints plain text to stdout, one line per file/software entry, grouped by module, e.g. `wezterm: wezterm.lua ok`, `git: ~/.gitconfig drift (differs from repo)`, `starship: Starship missing — manual: https://...`. `doctor` ends with a one-line summary count (`N ok, N drift, N missing`). Exit code is non-zero if `doctor` finds anything other than `ok`/`installed`, so it's scriptable.

## Install targets
| Module | Destination (same on all 3 OSes unless noted) |
|---|---|
| bash | `~/.bashrc`, `~/.bash_profile` |
| readline | `~/.inputrc` |
| vim | `~/.vimrc` |
| starship | `~/.config/starship.toml` |
| wezterm | `~/.config/wezterm/{wezterm,appearance,keys,shell}.lua`, `~/.config/wezterm/fonts/*` |
| claude | `~/.claude/settings.json` |
| git | `~/.gitconfig` (content varies: `gitconfig.macos`/`.linux`/`.windows`) |
| ssh | `~/.ssh/config` (content varies: `config.macos`/`.linux`/`.windows`) |
| vscode | macOS: `~/Library/Application Support/Code/User/{settings,keybindings}.json`; Linux: `~/.config/Code/User/{...}`; Windows: `%APPDATA%/Code/User/{...}` |
| scripts | `~/.local/bin/{bw-backup,bw-ssh-key}` (mode 755) |

All copies, no symlinks, per the user's explicit requirement.

## Idempotency
`apply` is a deterministic copy from a tracked source to a fixed destination, with no merging, so running it twice gives byte-identical results and the second run writes and backs up nothing. Drift (a destination edited directly) isn't prevented, only detected: `doctor` reports it, and `apply` backs the edited file up before replacing it.

## Rollback
No restore command. Every existing file that `apply` or `install` replaces is first copied to `~/.setup-backups/<timestamp>/<path relative to home>` (directory mode 700); copy it back by hand to undo. Backups are never deleted automatically.

## Machine-specific overrides
Two different axes, two different mechanisms:
- **OS-level** (every Mac should get it, every Windows box should get it): expressed in the manifest itself via per-OS `src`/`dest` tables (git's credential helper and `autocrlf`, ssh's `UseKeychain`, vscode's destination path).
- **Machine-level** (this one server, this one laptop): expressed as an untracked sibling file that the deployed config itself loads — `~/.bashrc.local`, `~/.ssh/config.local`, `~/.gitconfig.local` (via `[include]`), or Claude Code's native `~/.claude/settings.local.json`. `apply` never creates, reads, or overwrites these; they're the user's own, by convention, forever outside git.
- VS Code has no native include mechanism for `settings.json`, so machine-only VS Code settings are a documented manual step (see Non-goals), not a mechanism this tool builds.

## Milestones
- [x] M1: Walking skeleton — manifest + apply, three plain-copy modules
  - Deliverable: `dotfiles.py apply` with `dotfiles/manifest.py` (TOML loader resolving per-OS `src`/`dest`, falling back to the plain key when there's no per-OS table) and `dotfiles/apply.py`. Three real modules with no per-OS variants: `bash` (bashrc + bash_profile ported from `terminal-kit`, trimmed of its `termkit`-specific comments), `readline` (inputrc, same port), `vim` (a new, minimal `.vimrc`: line numbers, syntax on, 2-space expandtab, incsearch/hlsearch, `nocompatible`). `DOTFILES_HOME` env var overrides the home directory the CLI resolves `~` against, so tests and this milestone's Verify never touch the real `$HOME`.
  - Verify: `uv run --directory projects/dotfiles pytest` passes, plus `DOTFILES_HOME=$(mktemp -d) uv run --directory projects/dotfiles dotfiles.py apply bash readline vim` exits 0 and leaves `$DOTFILES_HOME/.bashrc`, `.bash_profile`, `.inputrc`, `.vimrc` byte-identical to their `modules/*/` sources.
- [x] M2: Doctor, per-OS variants, and the rest of the plain-copy modules
  - Deliverable: `dotfiles/doctor.py` (file-drift + software-status reporting, OS detection in `dotfiles/platform.py`) and manifest support for per-OS `src`/`dest` tables and `[[dirs]]`. Modules: `starship`, `wezterm` (lua files + `fonts/` ported from `terminal-kit`, generic `[[dirs]]` entry for the font directory), `claude` (a portable subset of the real global `~/.claude/settings.json` — theme plus the relative, machine-independent permission-deny patterns only; the machine-specific absolute-path deny rules found on this Mac are dropped, documented as belonging in `~/.claude/settings.local.json` instead).
  - Verify: `uv run --directory projects/dotfiles pytest` passes, including a test asserting `doctor` reports `missing` (not a crash) for a software `check` command that doesn't exist on the test machine, and reports `drift` when a destination file's bytes don't match the repo.
- [x] M3: Install, OS-varying content modules, and VS Code
  - Deliverable: `dotfiles/install.py` (dispatches each missing software entry's OS-specific command via `subprocess`, or prints `manual_url` when there's no entry for the current OS — never a bare remote-script pipe). Modules: `git` (per-OS `gitconfig.macos/.linux/.windows`: shared `[pull]`/`[push]`/`[init]` baseline, OS-correct `core.autocrlf` and `credential.helper`, `[include] path = ~/.gitconfig.local` for identity — no token, no name/email tracked), `ssh` (per-OS `config.macos/.linux/.windows`: shared `Host *` keepalive/agent baseline, `UseKeychain yes` only in the macOS variant, `Include ~/.ssh/config.local` at the top), `vscode` (per-OS destination paths; `settings.json`/`keybindings.json` seeded from this machine's real files with the two network/host-identifying entries removed; `[[software]]` for the VS Code app itself plus the handful of extensions its own settings already imply — `esbenp.prettier-vscode`, `ms-python.black-formatter`, `GitHub.copilot`, `inferrinizzard.prettier-sql-vscode` — installed via `code --install-extension <id>`, the same command on every OS).
  - Verify: `uv run --directory projects/dotfiles pytest` passes, including a test that mocks `subprocess.run` and asserts `install` picks the correct command string for each of macOS/Linux/Windows (patching the detected OS) for at least one software entry, and that a module with no entry for the current OS prints its `manual_url` instead of calling `subprocess.run` at all.
- [x] M4: Ship cross-platform scripts
  - Deliverable: a `scripts` module holding `bw_backup.py` and `bw_ssh_key.py` (from the projects hub's `scripts` project), deployed as `bw-backup` and `bw-ssh-key` through a new `[[scripts]]` manifest table; `apply` lists them. They run on plain Python 3.11+, without `uv`.
  - Verify: `uv run pytest` passes; with `DOTFILES_HOME` set to a temp folder, `python3 dotfiles.py apply` prints the scripts section, both commands answer `--help` by name with `uv` off PATH, and `doctor scripts` reports both files `ok`.

- [x] M5: `install` installs a module completely
  - Deliverable: `install <module ...>` resolves dependencies, installs missing software, copies files, then re-checks and reports anything incomplete (non-zero exit). A new top-level `depends = ["bash"]` in `module.toml` names modules that must be installed first; only hard dependencies are listed. With no names, `install` and `apply` list the modules and prompt for a choice (exit with the list when there is no terminal) instead of selecting everything. `apply` stays files-only. Any existing file that differs is first copied to `~/.dotfiles-backups/<timestamp>/<path relative to home>` (directory mode 700). After each install, PATH is refreshed (`~/.local/bin`, Homebrew, the Windows registry) so later steps find new commands.
  - Verify: `uv run pytest` passes, covering dependency order, cycles, unknown names, backups, and the no-names prompt; `install starship` with a temporary `DOTFILES_HOME` also deploys `bash`, and a second run changes nothing and creates no backup.
- [x] M6: Every module owns its software
  - Deliverable: add the missing `[[software]]` entries: Git (Git for Windows also supplies Git Bash, so it belongs to `bash` there), Vim, the OpenSSH client, and Claude Code. New modules: `docker`, `gh`, `multipass`. Dependencies: `starship`, `wezterm`, `scripts` -> `bash`; `gh` -> `git`. Every module installs the same way on every OS, through the preferred package manager: apt or snap on Linux, brew on macOS, winget on Windows. Linux targets Ubuntu and Debian/Raspberry Pi OS (64-bit): the distro's own apt package where it is good enough (Git, Vim, OpenSSH, `gh`), the vendor's signed apt repository for Docker, WezTerm, VS Code, and Claude Code (one small shared helper adds a repository and its key), and snap for Multipass. Starship and the Bitwarden CLI stay on verified GitHub releases on Linux, because neither has an apt package on Ubuntu 24.04 or an ARM64 snap. Docker's repository uses the same source and keyring paths as forge's Ansible role, so the two can't conflict. `winget` commands run without prompts. On macOS without `brew`, print Homebrew's own install command instead of failing on each entry. Fix the VS Code extension checks, which pipe to `grep` and so can't work under Windows' `cmd`.
  - Verify: `uv run pytest` passes, including a test that every software entry has an install command on all three OSes; the GitHub Actions workflow installs every module on Ubuntu, Debian, macOS, and Windows (exceptions listed under M9), with `doctor` clean and a second install changing nothing.
- [x] M7: GitHub login
  - Deliverable: a `[[logins]]` table (`name`, `check`, `command`). After copying files, `install` offers to run the tool's own sign-in when `check` fails and there is a terminal; declining is never a failure, and `doctor` reports the state without counting it. First use: `gh auth login` in the `gh` module. The tracked git configs use `gh` as GitHub's credential helper when it is installed and signed in, and the OS's helper otherwise, so signing in never edits `~/.gitconfig`.
  - Verify: `uv run pytest` passes, including the tracked git configs run through real git; with a throwaway home, `install gh` on a terminal offers the sign-in, and `~/.gitconfig` still matches the repo afterwards; `git ls-remote` on a private repo works with only the tracked config and an existing `gh` login.
- [x] M8: One-line bootstrap for the `dotfiles` command, public repo
  - Deliverable: `bootstrap.sh` (macOS/Linux) and `bootstrap.ps1` (Windows). Each clones the repo to `~/dev/dotfiles` (or fast-forwards an existing clone), writes a small `dotfiles` launcher to `~/.local/bin` that runs that clone's `dotfiles.py` with the first Python 3.11+ found, and puts `~/.local/bin` on PATH if it isn't already (shell startup file for bash and zsh; user PATH on Windows, where the launcher works from PowerShell, cmd, and Git Bash). It then prints the next command to run. It installs no software and applies no modules: if git or Python 3.11+ is missing, it stops and prints the command to install it. A short `README.md` gives the one-liners, commands, and module list. Audit the full git history with a secret scanner; the user then makes the repo public.
  - Verify: in clean Ubuntu 24.04 and Debian 13 containers, `curl -fsSL https://raw.githubusercontent.com/tbeidlershenk/setup/main/bootstrap.sh | bash` changes only the clone, the launcher, and PATH; in a new shell, `setup install bash git vim` succeeds and `setup doctor bash git vim` is clean; running the bootstrap again changes nothing.
- [x] M9: Clean-machine CI
  - Deliverable: `.github/workflows/test.yml` runs `pytest` on all three OSes and `tests/verify_install.py` (install, doctor, install again) on clean Ubuntu 24.04 and Debian 13 containers (Debian stands in for Raspberry Pi OS), macOS, and Windows. Built early, with M6; runs the bootstrap (M8) twice first, from the commit under test. Not covered: Multipass on macOS, whose installer refuses to run on GitHub's virtual Macs, and forge's `docker` role after ours.
  - Verify: the workflow passes on all four, with the second run changing nothing.

## Risks & open questions
- [non-blocking] The scripts' Bitwarden and SSH calls are only tested with mocks, and the launcher has only been run on Linux. Run each once on a real macOS and Windows machine.
- [non-blocking] Scripts are runnable by name in bash only (including Git Bash), since PATH is set in `~/.bashrc`; not in PowerShell, cmd, or macOS's default zsh.
- [resolved] Whether to merge `terminal-kit`'s wezterm/bash/readline/starship config as its own subsystem or split it into this project's generic module shape — resolved: split into four separate modules (`wezterm`, `bash`, `readline`, `starship`), each a plain TOML manifest + its real config files, so the module system stays uniform and the terminal-only pieces aren't special-cased.
- [resolved] A real plaintext GitHub token was found in the current `~/.gitconfig` (`[user] token = ghp_...`) during planning — resolved: never read into or written by this repo; flagged to the user directly; the `git` module's design actively moves identity out of the tracked file and into `~/.gitconfig.local` so this can't recur. The user confirmed on 2026-12-30 that the token has been dealt with; nothing further to do here.
- [non-blocking] `apt` package availability for WezTerm/Starship/VS Code varies by distro and release; the manifest's `linux` install command is best-effort, and `doctor`/`install` always have a `manual_url` fallback regardless.
- [non-blocking] VS Code's `code` CLI shim wasn't on `PATH` on the Mac this was planned on (VS Code.app is installed, but "Shell Command: Install 'code' command in PATH" hadn't been run) — `doctor`'s VS Code software check will report this accurately rather than assuming the CLI exists; worth running that VS Code command manually on each machine once.
- [non-blocking] If a tenth dot-directory needs something the manifest shape can't express (e.g. a destination that depends on an installed app's version, or a merge instead of a copy), that's a `/new-feature` later, not an MVP blocker — the three existing mechanisms (plain copy, per-OS src/dest, app-native include files) cover everything the user listed today.

- [non-blocking] macOS and Windows CI runners come with many tools preinstalled, so they are weaker clean-machine tests than the Linux containers. Docker and Multipass themselves can't be fully tested in a container.
- [non-blocking] Ubuntu 22.04 ships Python 3.10, which is too old; the bootstrap stops with a clear message there.

- [non-blocking] Git, `gh`, OpenSSH, and Vim come preinstalled on the macOS and Windows CI runners, and Docker on Windows, so their install commands there have never run. Vim on Windows is the likeliest to need a fix: its installer may not put `vim` on PATH.

## Decision log
- 2026-11-13: Project named `dotfiles`; archetypes `config` (deploying files across machines is the core job) + `tool` (apply/install/doctor are on-demand CLI commands, needing Interface/Algorithm/Output).
- 2026-11-13: Copy, never symlink — explicit user requirement.
- 2026-11-13: No backup/rollback mechanism in MVP — explicit user requirement; `doctor`'s drift report is the stand-in safety net.
- 2026-11-13: `terminal-kit`'s WezTerm/bash/readline/starship *config content* is ported in; its installer *architecture* (manifest/doctor/install Python code) is not reused — this project's module system is designed generically from the dot-directories actually requested (including non-terminal ones like `.vscode`, `.ssh`, `.claude`) rather than adapted from a terminal-only tool.
- 2026-11-13: Module manifest format is TOML (`module.toml`), parsed with stdlib `tomllib` — no new dependency, and declarative enough that most new modules need zero Python code.
- 2026-11-13: "Package manager standardization" (user's ask #7) is implemented as a cross-cutting manifest feature (`[[software]]`, resolved per-OS to brew/winget/apt or a `manual_url`), not a standalone module — nothing to apply/copy for "a package", only software to check/install.
- 2026-11-13: `.ssh` module is scoped to a shareable `Host *` baseline in `~/.ssh/config` only. Private keys, `known_hosts`, and real `Host` entries (server names, usernames) are never read or written by this tool.
- 2026-11-13: `.gitconfig` module never tracks identity (`user.name`/`user.email`) or any token; those move to untracked `~/.gitconfig.local` via `[include]`. This also fixes the user's git-credential-caching annoyance: the tracked file sets the correct native credential helper per OS (`osxkeychain` / Windows' bundled Git Credential Manager / `cache --timeout=86400` on Linux, chosen specifically because it needs no extra package install).
- 2026-11-13: `.vscode` module seeds `settings.json`/`keybindings.json` from this planning machine's real files, with two network/host-identifying entries (`security.allowedUNCHosts`, `remote.SSH.remotePlatform`) removed since they name one specific work network and don't belong in a config meant to be identical across all machines.
- 2026-11-13: `.claude` module seeds from this machine's real global `settings.json` but drops every absolute-path permission rule (they hardcode this machine's home directory/username and wouldn't be portable to, e.g., the work Windows PC); only the theme and the already-relative `.env` deny patterns are kept.
- 2026-11-13 (M1): `manifest.resolve_for_os` was written generically now (plain string used as-is, or a per-OS table keyed by `macos`/`linux`/`windows`) even though M1's three modules only use plain strings — it's just as simple as a files-only special case, and M2 needs the same helper for its per-OS `src`/`dest` tables, so no rework later.
- 2026-11-13 (M2): `current_os()` (which M1 had placed directly in `manifest.py`) moved to the new `dotfiles/platform.py` per the plan's Design layout, with `manifest.py` importing it — no duplicate implementation. `platform.py` also gained `install_command_for(software, os_name=None)`, the per-OS package-manager dispatch for `[[software]]` entries (a plain dict lookup on `SoftwareEntry.install_commands`, which `load_module` builds from whichever of the bare `macos`/`linux`/`windows` keys are present on a `[[software]]` table — not nested, matching the Design section's example literally).
- 2026-11-13 (M2): `manifest.py` exposes `resolved_files(module)`, a single function returning a flat list of `FileEntry(src, dest)` pairs that expands `[[dirs]]` entries (one entry per file directly inside the source directory, non-recursive, sorted for determinism) alongside plain `[[files]]` entries. Both `apply.py` and the new `doctor.py` call this one function instead of each re-implementing directory expansion.
- 2026-11-13 (M2): `doctor`'s output for a missing software entry prints the status line, then (on their own indented lines) the current-OS install command if the manifest has one and the `manual_url` if present — chosen over cramming everything onto one line since a module can have both an install command and a manual URL, and separate lines are simpler to grep/test than parsing a combined string.
- 2026-11-13 (M2): `starship`/`wezterm` top-of-file comments and the one `wezterm.log_warn` string referencing `terminal-kit`/`termkit.py` were repointed at this repo (`dotfiles`/`dotfiles.py`); `TERMKIT_USER` in `starship.toml` renamed to `DOTFILES_USER` to match the bashrc env var M1 already renamed. No other Lua/TOML logic changed.
- 2026-11-13 (M2): `claude` module's `settings.json` is exactly the portable subset specified in this milestone's brief (`theme: "dark"` plus the four relative `.env` deny patterns) — written fresh rather than derived from any real machine's `~/.claude/settings.json`, which was never read.
- 2026-11-13 (M3): `install.py`'s `check` subprocess call uses `capture_output=True` (matching `doctor.py`'s existing pattern) so a module's own stdout isn't polluted by probing for presence; the OS install command itself is run *without* `capture_output` so the real package manager's progress output passes straight through to the terminal, per the brief.
- 2026-11-13 (M3): `install_modules`'s one-line summary uses four counters — already installed / installed / failed / manual (no-command-for-this-OS) — since the plan only said "end with a one-line summary" and didn't specify a shape; this mirrors `doctor`'s existing `ok/drift/missing` counter style.
- 2026-11-13 (M3): `git`/`ssh`'s per-OS content files and `vscode`'s settings/keybindings are plain git-config/ssh-config/JSON text, matching the exact content specified in this milestone's brief verbatim — none of it was derived from any real file on this machine, which was never read.
- 2026-11-13 (M3): Extended `test_apply.py`'s `ALL_EXPECTED` and `test_manifest.py`'s full-module-set assertion to cover the three new modules, and added a doctor sanity test (`test_doctor_resolves_per_os_src_and_dest_on_this_machine`) that applies+doctors `git`/`ssh`/`vscode` and checks the OS-specific file lines report `ok` — it doesn't assert doctor's overall pass/fail, since vscode's `[[software]]` entries (the app, extensions) may legitimately be absent on the machine running the test, which is orthogonal to per-OS file resolution.
- 2026-11-13 (fix): The `vscode` module's `settings.json` had been seeded during planning with an overly-trimmed ~21-key subset of the real machine's settings, defeating this module's stated purpose of replacing VS Code's Settings Sync. The user caught this; expanded `modules/vscode/settings.json` to near-full parity with the real file (~45 keys), keeping only the two previously-and-correctly-excluded network/host-identifying keys (`security.allowedUNCHosts`, `remote.SSH.remotePlatform`) out. No code or test changes needed — `pytest` (24 passed) confirmed existing tests already compare destination bytes against this source file dynamically.
- 2026-11-13 (fix): Discovered the `vscode` module's `settings.json`/`keybindings.json` had actually been seeded from VS Code's top-level "Default" profile (the one active before selecting a named profile), not from the user's real daily profile. VS Code supports multiple named profiles with independent settings/keybindings/extensions; the user clarified only "Personal" (`profiles/4db53514/`) matters — "Innovative" and "Agents" are stale and irrelevant. Re-sourced both files from the real, deduplicated Personal profile content (no network/host-identifying entries needed exclusion this time) and kept the two project-specific additions (`terminal.integrated.defaultProfile.linux`/`.windows`) for cross-OS bash/wezterm consistency. This also corrected `module.toml`'s software list: removed `GitHub.copilot` (not installed, and `github.copilot.enable` is all-false in the real Personal settings — a prior assumption, not reality) and added `redhat.vscode-xml` (actually installed in Personal, and referenced by the `[xml]` `editor.defaultFormatter` setting). `pytest` (24 passed) — no test changes needed.
- 2026-11-17 (fix): `apply` now replaces an existing symlink at a destination with a real copied file (unlinks it first) instead of writing through it — dangling symlinks left by `terminal-kit` made `shutil.copy2` crash on Windows, and writing through a live symlink would contradict copy-never-symlink.
- 2026-11-17 (fix 3): Git identity (`user.name = Tobias Beidler-Shenk`, `user.email = tbeidlershenk@gmail.com`) is now tracked in the `git` module's `gitconfig.*` files at the user's explicit request, so all their commits come under their name — supersedes the 2026-11-13 entry that kept identity out of the tracked file. Tokens/credentials remain excluded; `[user]` sits before `[include] path = ~/.gitconfig.local`, which stays last so a machine-local file can still override identity (e.g. a work email).
- 2026-11-17 (fix 4): `apply` skips copying a destination that is already a regular file with identical bytes (same check `doctor` uses for "ok") — avoids WinError 1224 when a running app (e.g. WezTerm) holds an unchanged file memory-mapped.
- 2026-11-17 (fix 8): `doctor` colors status words with plain ANSI codes (ok/installed green, drift yellow, missing red, summary counts too), only when stdout is a TTY and `NO_COLOR` is unset, so piped output and tests stay plain text; on Windows `os.system("")` enables VT processing.
- 2026-12-13 (fix 9): `claude` module's `settings.json` carves the `.env.example` exception into the `deny` array itself, via `!`-negation patterns placed right after each broader `.env`/`.env.*` pattern, instead of a separate `allow` list — Claude Code's permission engine evaluates deny before allow regardless of rule specificity, so a same-target `allow` entry can never override a `deny` match.
- 2026-12-30 (M4): The hub's `scripts` project moved here as the `scripts` module so its scripts reach every device through `apply`. This repo's copy is the one to edit; the hub's copy was left untouched at the user's request.
- 2026-12-30 (M4): Scripts must not need `uv` (user request: limit third-party dependencies). A plain `python3` shebang isn't enough: it is often missing or the Microsoft Store stub on Windows, and can be 3.9 on macOS. Hence the `sh` launcher lines at the top of each script. `uv` remains a development tool only.
- 2026-12-30 (M4): `.gitattributes` forces LF for `modules/scripts/`, because the Windows gitconfig's `autocrlf = true` would otherwise break the launcher lines.
- 2026-12-30 (M4): `bw_ssh_key.py` names a real server and username (`tbeidlershenk@forge`), an exception to the rule that keeps those out of the `ssh` module. Revisit before making this repo public.
- 2026-12-30 (fix): `[[software]]` entries can set `requires = "<command>"`; `install` skips the entry when that command is not on `PATH`. Without it, a machine lacking VS Code reported four failed extension installs and exited 1. Skips are counted separately and are not failures, like the `manual_url` fallback.
- 2026-12-30: Linux installs for Starship and the Bitwarden CLI (user request) use `dotfiles/github_release.py`: latest stable GitHub release, x86_64 or ARM64, checked against GitHub's published SHA-256, extracted to `~/.local/bin`. No `sudo`, Node, or `curl | sh`. apt has neither on Ubuntu 24.04, and its Node is too old for the npm package. Uses Bitwarden's `bw-oss` (fully open source) build. `install` does not upgrade software that is already present. WezTerm and VS Code stay manual on Linux.
- 2026-12-31: Scope widened from dotfiles to provisioning command-line tools on any of the user's machines (M5-M9). No profiles: the user picks modules by name, and installing a module installs its software, config, and dependencies.
- 2026-12-31: `install` is extended rather than adding a `provision` command: one command that fully installs a module is simpler than two that overlap.
- 2026-12-31: Back up every differing file before overwriting it, not just the first time: no state to track, and nothing is lost. Reverses the earlier no-backup decision, at the user's direction.
- 2026-12-31: Secrets are prompted for in the terminal, not pulled from Bitwarden, for now (user decision).
- 2026-12-31: The repo will become public so the bootstrap can be fetched with `curl` (user decision). A pattern scan of all 20 commits found only fake keys in a test. `bw_ssh_key.py` naming `tbeidlershenk@forge` is accepted: it is a private hostname and grants no access.
- 2026-12-31: The bootstrap only clones the repo and puts a `dotfiles` command on PATH; it never installs software or applies modules (user decision). The command is a launcher script rather than a symlink, so it works the same on Windows.
- 2026-12-31: Preferred package managers are apt/snap on Linux, brew on macOS, winget on Windows (user decision). No module is special-cased per machine: WezTerm and VS Code become installable on Linux too, and the user simply doesn't install modules a machine doesn't need.
- 2026-12-31 (M6): The CI install tests moved from M9 to M6 (user request). They replace M6's Multipass VM check, which can't run from the development VM.
- 2026-12-31 (M6): All apt installs go through one helper, `dotfiles/apt.py`, which can also add a vendor's repository. `check` in `[[software]]` can now vary by OS, like `src` and `dest`: `grep` doesn't exist in Windows' `cmd`, and bash comes from Git for Windows there.
- 2026-12-31 (M6): After a successful install command, `install` retries `check` for up to 30 seconds, because Multipass isn't usable until its service has started; if it still fails, the check's output is shown.
- 2026-12-31 (M7): Shrunk from a general secrets feature to the GitHub login (user decision). No module has a secret to prompt for: `gh` and Claude Code sign in themselves, and access to forge is not something every machine with `ssh` needs. `bw-ssh-key` in `scripts` stays the way to fetch that key.
- 2026-12-31 (M7): The git configs' GitHub helper must start with `!gh`: that is how `gh auth login` recognizes itself and skips writing to `~/.gitconfig`.
- 2026-12-31 (M8): `dotfiles.py` has no `#!` line. Windows' `py` launcher obeys it, so the old `uv` one broke `py dotfiles.py` on machines without `uv`.
- 2026-12-31 (M8): A gitleaks scan of all history found only the fake key in `tests/test_bw_ssh_key.py`.
- 2026-12-31: Renamed from `dotfiles` to `setup` (user decision): the repo, command, clone folder (`~/dev/setup`), Python package, `SETUP_*` variables, and backup folder (`~/.setup-backups`). The entry point is `main.py`, because Python tools treat a top-level `setup.py` as a package build script. Milestones and log entries above keep the old names.
- 2026-12-31: Added `remove` (user request). It clears config only, not software: programs may be used by other things, and the package managers already uninstall them.
- 2026-12-31: On Windows, `bootstrap.sh` run in Git Bash hands over to `bootstrap.ps1`, so both one-liners set up every Windows shell.
- 2026-12-31: Merged `readline` into `bash` (user decision): nobody wants one without the other.
- 2026-12-31: `winget install` runs with `--no-upgrade`. Without it, winget upgrades a program that is already installed, which could change software a work machine manages itself whenever our `check` can't see it.
- 2026-12-31: `install` and `apply` are strictly separate (user decision, reversing M5): `install` only installs software, `apply` only copies config. The extra step is wanted. It also makes `apply` safe where software must come from elsewhere.
- 2026-12-31: Merged `starship` into `bash` (user decision), not `wezterm`: the prompt runs in the shell on whichever machine is being used, including headless ones reached over SSH.
