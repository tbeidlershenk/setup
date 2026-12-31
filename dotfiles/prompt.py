"""dotfiles.prompt: asks which modules to use when none are named on the command line."""
import sys
from pathlib import Path

from dotfiles.manifest import load_modules


def choose_modules(modules_dir: Path, command: str) -> list[str]:
    """List the modules and ask for names. Exits when there's no terminal or no answer."""
    modules = load_modules(modules_dir)
    width = max(len(module.name) for module in modules)
    print("Modules:")
    for module in modules:
        needs = f" (needs {', '.join(module.depends)})" if module.depends else ""
        print(f"  {module.name:<{width}}  {module.description}{needs}")
    if not sys.stdin.isatty():
        sys.exit(f"Error: name the modules to {command}, e.g. `dotfiles {command} {modules[0].name}`")
    try:
        names = input(f"Modules to {command}, separated by spaces: ").replace(",", " ").split()
    except (EOFError, KeyboardInterrupt):
        print()
        names = []
    if not names:
        sys.exit("No modules chosen, nothing changed.")
    return names
