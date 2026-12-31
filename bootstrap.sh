#!/bin/sh
# Sets up the `setup` command on macOS, Linux, and Windows (in Git Bash):
#   curl -fsSL https://raw.githubusercontent.com/tbeidlershenk/setup/main/bootstrap.sh | bash
# It clones the repo (or updates the clone), writes a launcher to ~/.local/bin, and puts that
# directory on PATH. It installs no software and applies no config. Safe to run again.
# SETUP_DIR changes where the clone goes; SETUP_REPO changes where it comes from.
set -eu

fail() {
  echo "Error: $1" >&2
  exit 1
}

on_windows() {
  case "$(uname)" in MINGW* | MSYS*) return 0 ;; esac
  return 1
}

how_to_install() {
  if [ "$(uname)" = Darwin ]; then
    echo "Install Homebrew (https://brew.sh), then run: brew install git python"
  elif on_windows; then
    echo "Run: winget install --exact --id Python.Python.3.13   then open a new window and try again."
  elif command -v apt-get >/dev/null 2>&1; then
    echo "Run: sudo apt-get update && sudo apt-get install -y git python3"
  else
    echo "Install git and Python 3.11 or newer with your package manager."
  fi
}

have_python() {
  for py in python3 python py; do
    if "$py" -c "import sys; sys.exit(sys.version_info < (3, 11))" >/dev/null 2>&1; then
      return 0
    fi
  done
  return 1
}

write_launcher() {
  mkdir -p "$bin"
  cat >"$bin/setup.partial" <<LAUNCHER
#!/bin/sh
# Written by the setup bootstrap. Runs the clone with the first Python 3.11+ found.
for py in python3 python py; do
  if "\$py" -c "import sys; sys.exit(sys.version_info < (3, 11))" >/dev/null 2>&1; then
    exec "\$py" "$dir/main.py" "\$@"
  fi
done
echo "Error: Python 3.11 or newer not found on PATH." >&2
exit 127
LAUNCHER
  chmod 755 "$bin/setup.partial"
  mv "$bin/setup.partial" "$bin/setup"
}

# Adds the PATH line to a startup file, unless the file already deals with ~/.local/bin (from an
# earlier run, or because it is the bash module's bashrc).
add_line() {
  if ! grep -qsF '.local/bin' "$1"; then
    # shellcheck disable=SC2016  # $HOME and $PATH are for the startup file to expand
    printf '\n%s\n' 'export PATH="$HOME/.local/bin:$PATH"  # added by the setup bootstrap' >>"$1"
    echo "Added ~/.local/bin to PATH in $1"
  fi
}

add_to_path() {
  case ":$PATH:" in *":$bin:"*) return ;; esac
  case "$(basename "${SHELL:-}")" in
    zsh) add_line "${ZDOTDIR:-$HOME}/.zshrc" ;;
    bash)
      add_line "$HOME/.bashrc"
      # Login shells (SSH, macOS terminals) read this instead, and it may not load .bashrc.
      profile=$HOME/.bash_profile
      if [ -e "$profile" ] || [ "$(uname)" = Darwin ]; then
        grep -qsF bashrc "$profile" || add_line "$profile"
      fi
      ;;
    *)
      echo "Add $bin to your PATH, then open a new shell."
      return
      ;;
  esac
  echo "Open a new shell to use the setup command."
}

main() {
  repo=${SETUP_REPO:-https://github.com/tbeidlershenk/setup.git}
  dir=${SETUP_DIR:-$HOME/dev/setup}
  bin=$HOME/.local/bin

  # `git --version`, not `command -v`: macOS has a git stub that only offers to install it.
  git --version >/dev/null 2>&1 || fail "git not found. $(how_to_install)"
  have_python || fail "Python 3.11 or newer not found. $(how_to_install)"

  if [ -e "$dir/.git" ]; then
    echo "Updating $dir"
    git -C "$dir" pull --quiet --ff-only || fail "could not update $dir (see above)"
  elif [ -e "$dir" ]; then
    fail "$dir exists but is not a git clone. Move it, or set SETUP_DIR."
  else
    echo "Cloning into $dir"
    git clone --quiet "$repo" "$dir" || fail "could not clone $repo (see above)"
  fi

  if on_windows; then
    # The PowerShell version does the rest, so that the command works in every Windows shell.
    # Run as a command, not a file, which Windows may be set to refuse.
    SETUP_DIR=$(cygpath -w "$dir") powershell.exe -NoProfile -Command \
      "\$ErrorActionPreference = 'Stop'; Get-Content -Raw (Join-Path \$env:SETUP_DIR 'bootstrap.ps1') | Invoke-Expression" \
      </dev/null
    return
  fi

  write_launcher
  add_to_path
  echo "Then run: setup install (software) and setup apply (config)"
}

# Last line, so a download cut short runs nothing.
main
