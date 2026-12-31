"""dotfiles: CLI entry point, run by the launcher that the bootstrap scripts write.

Usage: dotfiles <apply|install|doctor> [module ...]
With no module names, apply and install ask which ones; doctor checks all of them.

No #! line: Windows' py launcher obeys it, and no single one works on every machine.
"""
import argparse
import sys
from pathlib import Path

from dotfiles.apply import apply_modules
from dotfiles.doctor import doctor_modules
from dotfiles.install import install_modules
from dotfiles.prompt import choose_modules

MODULES_DIR = Path(__file__).resolve().parent / "modules"


def main() -> None:
    parser = argparse.ArgumentParser(prog="dotfiles")
    subparsers = parser.add_subparsers(dest="command", required=True)

    apply_parser = subparsers.add_parser("apply", help="copy module files to their destinations")
    apply_parser.add_argument("modules", nargs="*", help="module names to apply (default: ask)")

    install_parser = subparsers.add_parser(
        "install", help="install modules completely: dependencies, software, and files"
    )
    install_parser.add_argument("modules", nargs="*", help="module names to install (default: ask)")

    doctor_parser = subparsers.add_parser("doctor", help="report file drift and software status")
    doctor_parser.add_argument("modules", nargs="*", help="module names to check (default: all)")

    args = parser.parse_args()

    ok = True
    try:
        if args.command == "apply":
            apply_modules(MODULES_DIR, args.modules or choose_modules(MODULES_DIR, "apply"))
        elif args.command == "install":
            ok = install_modules(MODULES_DIR, args.modules or choose_modules(MODULES_DIR, "install"))
        elif args.command == "doctor":
            ok = doctor_modules(MODULES_DIR, args.modules or None)
    except ValueError as error:  # unknown module or circular dependency
        sys.exit(f"Error: {error}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
