"""setup: CLI entry point, run by the launcher that the bootstrap scripts write.

Usage: setup <install|apply|remove|doctor> [module ...]
With no module names, install, apply, and remove ask which ones; doctor checks all of them.

No #! line: Windows' py launcher obeys it, and no single one works on every machine.
"""
import argparse
import sys
from pathlib import Path

from setup.apply import apply_modules
from setup.doctor import doctor_modules
from setup.install import install_modules
from setup.prompt import choose_modules
from setup.remove import remove_modules

MODULES_DIR = Path(__file__).resolve().parent / "modules"


def main() -> None:
    parser = argparse.ArgumentParser(prog="setup")
    subparsers = parser.add_subparsers(dest="command", required=True)

    apply_parser = subparsers.add_parser(
        "apply", help="copy modules' config files into place, installing nothing"
    )
    apply_parser.add_argument("modules", nargs="*", help="module names to apply (default: ask)")

    install_parser = subparsers.add_parser(
        "install", help="install modules' software and dependencies, leaving config alone"
    )
    install_parser.add_argument("modules", nargs="*", help="module names to install (default: ask)")

    remove_parser = subparsers.add_parser(
        "remove", help="back up and delete modules' config files, keeping the software"
    )
    remove_parser.add_argument("modules", nargs="*", help="module names to remove (default: ask)")

    doctor_parser = subparsers.add_parser("doctor", help="report file drift and software status")
    doctor_parser.add_argument("modules", nargs="*", help="module names to check (default: all)")

    args = parser.parse_args()

    ok = True
    try:
        if args.command == "apply":
            apply_modules(MODULES_DIR, args.modules or choose_modules(MODULES_DIR, "apply"))
        elif args.command == "install":
            ok = install_modules(MODULES_DIR, args.modules or choose_modules(MODULES_DIR, "install"))
        elif args.command == "remove":
            ok = remove_modules(MODULES_DIR, args.modules or choose_modules(MODULES_DIR, "remove"))
        elif args.command == "doctor":
            ok = doctor_modules(MODULES_DIR, args.modules or None)
    except ValueError as error:  # unknown module or circular dependency
        sys.exit(f"Error: {error}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
