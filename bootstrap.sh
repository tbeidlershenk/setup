#!/bin/sh
# Sets up the `dotfiles` command on macOS and Linux:
#   curl -fsSL https://raw.githubusercontent.com/tbeidlershenk/dotfiles/main/bootstrap.sh | bash
# It clones the repo (or updates the clone), writes a launcher to ~/.local/bin, and puts that
# directory on PATH. It installs no software and applies no config. Safe to run again.
# DOTFILES_DIR changes where the clone goes; DOTFILES_REPO changes where it comes from.
set -eu

fail() {
  echo "Error: $1" >&2
  exit 1
}

how_to_install() {
  if [ "$(uname)" = Darwin ]; then
    echo "Install Homebrew (https://brew.sh), then run: brew install git python"
  elif command -v apt-get >/dev/null 2>&1; then
    echo "Run: sudo apt-get update && sudo apt-get install -y git python3"
  else
    echo "Install git and Python 3.11 or newer with your package manager."
  fi
}

have_python() {
  for py in python3 python; do
    if "$py" -c "import sys; sys.exit(sys.version_info < (3, 11))" >/dev/null 2>&1; then
      return 0
    fi
  done
  return 1
}

write_launcher() {
  mkdir -p "$bin"
  cat >"$bin/dotfiles.partial" <<LAUNCHER
#!/bin/sh
# Written by the dotfiles bootstrap. Runs the clone with the first Python 3.11+ found.
for py in python3 python py; do
  if "\$py" -c "import sys; sys.exit(sys.version_info < (3, 11))" >/dev/null 2>&1; then
    exec "\$py" "$dir/dotfiles.py" "\$@"
  fi
done
echo "Error: Python 3.11 or newer not found on PATH." >&2
exit 127
LAUNCHER
  chmod 755 "$bin/dotfiles.partial"
  mv "$bin/dotfiles.partial" "$bin/dotfiles"
}

# Prints the startup file that a new terminal's shell reads, or nothing for an unknown shell.
startup_file() {
  case "$(basename "${SHELL:-}")" in
    zsh) echo "${ZDOTDIR:-$HOME}/.zshrc" ;;
    bash) if [ "$(uname)" = Darwin ]; then echo "$HOME/.bash_profile"; else echo "$HOME/.bashrc"; fi ;;
  esac
}

add_to_path() {
  case ":$PATH:" in *":$bin:"*) return ;; esac
  rc=$(startup_file)
  if [ -z "$rc" ]; then
    echo "Add $bin to your PATH, then open a new shell."
    return
  fi
  # Already there, just not in this shell yet: from an earlier run, or the bash module's bashrc.
  case "$rc" in
    *bash*) set -- "$rc" "$HOME/.bashrc" ;;
    *) set -- "$rc" ;;
  esac
  if grep -qsF '.local/bin' "$@"; then
    echo "Open a new shell to use the dotfiles command."
    return
  fi
  # shellcheck disable=SC2016  # $HOME and $PATH are for the startup file to expand
  line='export PATH="$HOME/.local/bin:$PATH"  # added by the dotfiles bootstrap'
  printf '\n%s\n' "$line" >>"$rc"
  echo "Added ~/.local/bin to PATH in $rc"
  echo "Open a new shell to use the dotfiles command."
}

main() {
  repo=${DOTFILES_REPO:-https://github.com/tbeidlershenk/dotfiles.git}
  dir=${DOTFILES_DIR:-$HOME/dev/dotfiles}
  bin=$HOME/.local/bin

  # `git --version`, not `command -v`: macOS has a git stub that only offers to install it.
  git --version >/dev/null 2>&1 || fail "git not found. $(how_to_install)"
  have_python || fail "Python 3.11 or newer not found. $(how_to_install)"

  if [ -e "$dir/.git" ]; then
    echo "Updating $dir"
    git -C "$dir" pull --quiet --ff-only || fail "could not update $dir (see above)"
  elif [ -e "$dir" ]; then
    fail "$dir exists but is not a git clone. Move it, or set DOTFILES_DIR."
  else
    echo "Cloning into $dir"
    git clone --quiet "$repo" "$dir" || fail "could not clone $repo (see above)"
  fi

  write_launcher
  add_to_path
  echo "Then run: dotfiles install"
}

# Last line, so a download cut short runs nothing.
main
