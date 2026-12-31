"""dotfiles.apt: installs apt packages on Ubuntu and Debian (including Raspberry Pi OS).

module.toml calls it as a [[software]] command:
    python3 -m dotfiles.apt <package> [<package> ...]
For a vendor's own repository, name it and say where it and its signing key are:
    python3 -m dotfiles.apt <package> --repo <name> --uri <url> --key <url> --suite <s> --component <c>

"{id}" (ubuntu or debian) and "{codename}" (e.g. noble) are filled in from /etc/os-release. The
source and key go where Ansible's deb822_repository puts them for the same name, so a machine
that forge also manages has one entry per repository, not two conflicting ones.
"""
import argparse
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

from dotfiles.github_release import fetch

SOURCES_DIR = "/etc/apt/sources.list.d"
KEYRINGS_DIR = "/etc/apt/keyrings"


def sudo(*command: str) -> None:
    prefix = [] if os.geteuid() == 0 else ["sudo"]
    subprocess.run([*prefix, *command], check=True)


def write_as_root(content: bytes, dest: str) -> None:
    with tempfile.NamedTemporaryFile() as temp:
        temp.write(content)
        temp.flush()
        sudo("install", "-D", "-m", "644", temp.name, dest)


def add_repo(name: str, uri: str, key_url: str, suite: str, component: str) -> None:
    release = platform.freedesktop_os_release()
    values = {"id": release["ID"], "codename": release.get("VERSION_CODENAME", "")}
    key = fetch(key_url.format(**values))
    if b"-----BEGIN PGP PUBLIC KEY BLOCK-----" not in key:
        raise ValueError(f"{key_url} is not an armored PGP public key")
    key_path = f"{KEYRINGS_DIR}/{name}.asc"
    write_as_root(key, key_path)
    source = (
        f"Types: deb\nURIs: {uri.format(**values)}\nSuites: {suite.format(**values)}\n"
        f"Components: {component}\nSigned-By: {key_path}\n"
    )
    write_as_root(source.encode(), f"{SOURCES_DIR}/{name}.sources")


def main() -> None:
    parser = argparse.ArgumentParser(prog="dotfiles.apt")
    parser.add_argument("packages", nargs="+")
    parser.add_argument("--repo", help="name for the vendor repository to add first")
    parser.add_argument("--uri")
    parser.add_argument("--key", help="URL of the repository's armored signing key")
    parser.add_argument("--suite")
    parser.add_argument("--component")
    args = parser.parse_args()
    if args.repo and not all((args.uri, args.key, args.suite, args.component)):
        parser.error("--repo needs --uri, --key, --suite, and --component")

    try:
        if args.repo:
            add_repo(args.repo, args.uri, args.key, args.suite, args.component)
        sudo("apt-get", "update", "-q")
        sudo("env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-qy", *args.packages)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
