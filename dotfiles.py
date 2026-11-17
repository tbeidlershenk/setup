#!/usr/bin/env -S uv run --script
# Not `env python3`: on Windows that resolves to the Microsoft Store alias stub ("Python was
# not found"). The py launcher ignores this line and uses the installed Python instead.
# /// script
# requires-python = ">=3.11"
# ///
"""dotfiles: CLI entry point.

Usage: dotfiles.py <apply|install|doctor> [module ...]
With no module names, all modules under modules/ are selected.
"""
import argparse
import sys
from pathlib import Path

from dotfiles.apply import apply_modules
from dotfiles.doctor import doctor_modules
from dotfiles.install import install_modules

MODULES_DIR = Path(__file__).resolve().parent / "modules"


def main() -> None:
    parser = argparse.ArgumentParser(prog="dotfiles.py")
    subparsers = parser.add_subparsers(dest="command", required=True)

    apply_parser = subparsers.add_parser("apply", help="copy module files to their destinations")
    apply_parser.add_argument("modules", nargs="*", help="module names to apply (default: all)")

    install_parser = subparsers.add_parser("install", help="install missing software")
    install_parser.add_argument("modules", nargs="*", help="module names to install for (default: all)")

    doctor_parser = subparsers.add_parser("doctor", help="report file drift and software status")
    doctor_parser.add_argument("modules", nargs="*", help="module names to check (default: all)")

    args = parser.parse_args()

    if args.command == "apply":
        apply_modules(MODULES_DIR, args.modules or None)
    elif args.command == "install":
        ok = install_modules(MODULES_DIR, args.modules or None)
        sys.exit(0 if ok else 1)
    elif args.command == "doctor":
        ok = doctor_modules(MODULES_DIR, args.modules or None)
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
