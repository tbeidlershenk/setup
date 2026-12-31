# setup

Sets up the command-line tools I use, with their config, on any macOS, Linux (Ubuntu, Debian, Raspberry Pi OS), or Windows machine. Pick modules by name; each one brings its software, settings, and dependencies.

## Set up a machine

You need git and Python 3.11 or newer; if either is missing, the script says how to get it.

macOS, Linux, and Git Bash on Windows:

```sh
curl -fsSL https://raw.githubusercontent.com/tbeidlershenk/setup/main/bootstrap.sh | bash
```

PowerShell on Windows, with the same result:

```powershell
irm https://raw.githubusercontent.com/tbeidlershenk/setup/main/bootstrap.ps1 | iex
```

This clones the repo to `~/dev/setup` and adds the `setup` command. It installs nothing else. Run it again to update.

## Use it

```sh
setup install              # list the modules and choose
setup install git wezterm  # install modules completely: dependencies, software, and config
setup apply git            # copy the config files only
setup remove git           # delete the config files, but keep the software
setup doctor               # show what's missing or differs from the repo
```

`install` leaves software that is already there alone, however it was installed: it never upgrades or replaces it. On a machine where software must come from somewhere else, use `apply`, which never installs anything.

On macOS, `install` needs [Homebrew](https://brew.sh). Linux uses apt and snap, and Windows uses winget.

Files that would be overwritten or removed are first saved in `~/.setup-backups/`. Settings for one machine go in files this repo never touches: `~/.bashrc.local`, `~/.gitconfig.local`, and `~/.ssh/config.local`.

## Modules

| Module | What it sets up |
|---|---|
| `bash` | Bash, or Git Bash on Windows, with prompt, history, and line-editing settings |
| `claude` | Claude Code and its global settings |
| `docker` | Docker Engine with Compose on Linux, Docker Desktop elsewhere |
| `gh` | GitHub CLI and sign-in, which git then uses |
| `git` | Git |
| `multipass` | Multipass, for Ubuntu VMs |
| `scripts` | `bw-backup` and `bw-ssh-key`, with the Bitwarden CLI |
| `ssh` | OpenSSH client |
| `starship` | Starship prompt |
| `vim` | Vim |
| `vscode` | VS Code, its settings, and extensions |
| `wezterm` | WezTerm and its font |

To add one, create `modules/<name>/module.toml` next to its config files; the existing modules show the format.
