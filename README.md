# dotfiles

Sets up the command-line tools I use, with their config, on any macOS, Linux (Ubuntu, Debian, Raspberry Pi OS), or Windows machine. Pick modules by name; each one brings its software, settings, and dependencies.

## Set up a machine

You need git and Python 3.11 or newer; if either is missing, the script says how to get it.

macOS and Linux:

```sh
curl -fsSL https://raw.githubusercontent.com/tbeidlershenk/dotfiles/main/bootstrap.sh | bash
```

Windows, in PowerShell:

```powershell
irm https://raw.githubusercontent.com/tbeidlershenk/dotfiles/main/bootstrap.ps1 | iex
```

This clones the repo to `~/dev/dotfiles` and adds the `dotfiles` command. It installs nothing else. Run it again to update.

## Use it

```sh
dotfiles install              # list the modules and choose
dotfiles install git wezterm  # install modules completely: dependencies, software, and config
dotfiles apply git            # copy the config files only
dotfiles doctor               # show what's missing or differs from the repo
```

On macOS, `install` needs [Homebrew](https://brew.sh). Linux uses apt and snap, and Windows uses winget.

Files that would be overwritten are first saved in `~/.dotfiles-backups/`. Settings for one machine go in files this repo never touches: `~/.bashrc.local`, `~/.gitconfig.local`, and `~/.ssh/config.local`.

## Modules

| Module | What it sets up |
|---|---|
| `bash` | Bash, or Git Bash on Windows |
| `claude` | Claude Code and its global settings |
| `docker` | Docker Engine with Compose on Linux, Docker Desktop elsewhere |
| `gh` | GitHub CLI and sign-in, which git then uses |
| `git` | Git |
| `multipass` | Multipass, for Ubuntu VMs |
| `readline` | Line-editing settings for Bash and other tools |
| `scripts` | `bw-backup` and `bw-ssh-key`, with the Bitwarden CLI |
| `ssh` | OpenSSH client |
| `starship` | Starship prompt |
| `vim` | Vim |
| `vscode` | VS Code, its settings, and extensions |
| `wezterm` | WezTerm and its font |

To add one, create `modules/<name>/module.toml` next to its config files; the existing modules show the format.
