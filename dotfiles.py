#!/usr/bin/env python3
"""dotfiles: CLI entry point.

Usage: dotfiles.py apply [module ...]
With no module names, all modules under modules/ are applied.
"""
import argparse
from pathlib import Path

from dotfiles.apply import apply_modules

MODULES_DIR = Path(__file__).resolve().parent / "modules"


def main() -> None:
    parser = argparse.ArgumentParser(prog="dotfiles.py")
    subparsers = parser.add_subparsers(dest="command", required=True)

    apply_parser = subparsers.add_parser("apply", help="copy module files to their destinations")
    apply_parser.add_argument("modules", nargs="*", help="module names to apply (default: all)")

    args = parser.parse_args()

    if args.command == "apply":
        apply_modules(MODULES_DIR, args.modules or None)


if __name__ == "__main__":
    main()
