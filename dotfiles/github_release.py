"""dotfiles.github_release: installs one binary from a project's latest GitHub release.

For Linux software that apt doesn't carry. module.toml calls it as a [[software]] command:
    python3 -m dotfiles.github_release <owner/repo> <binary> --x86_64 <glob> --aarch64 <glob>

The globs name the release asset (.tar.gz or .zip) for each CPU. The download must match the
SHA-256 digest GitHub publishes for it, and only <binary> is extracted, to ~/.local/bin.
"""
import argparse
import hashlib
import io
import json
import os
import platform
import sys
import tarfile
import urllib.request
import zipfile
from fnmatch import fnmatch
from pathlib import Path

from dotfiles.apply import resolve_dest, resolve_home
from dotfiles.manifest import SCRIPTS_DEST

ARCHES = {"x86_64": "x86_64", "amd64": "x86_64", "aarch64": "aarch64", "arm64": "aarch64"}


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url)
    # Optional: CI runners share addresses, so they run into GitHub's anonymous rate limit.
    if (token := os.environ.get("GITHUB_TOKEN")) and url.startswith("https://api.github.com/"):
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def find_asset(releases: list[dict], tag_prefix: str, pattern: str) -> dict:
    """The matching asset of the newest stable release whose tag starts with tag_prefix."""
    for release in releases:
        if release["draft"] or release["prerelease"] or not release["tag_name"].startswith(tag_prefix):
            continue
        for asset in release["assets"]:
            if fnmatch(asset["name"], pattern):
                return asset
        raise ValueError(f"{release['tag_name']} has no asset matching {pattern}")
    raise ValueError(f"no stable release tagged {tag_prefix}*")


def verify(data: bytes, digest: str | None) -> None:
    if digest != f"sha256:{hashlib.sha256(data).hexdigest()}":
        raise ValueError(f"checksum mismatch (expected {digest})")


def extract(data: bytes, asset_name: str, binary: str) -> bytes:
    """The contents of the file called `binary` at the top level of the archive."""
    if asset_name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return archive.read(binary)
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        return archive.extractfile(binary).read()


def install(repo: str, binary: str, pattern: str, tag_prefix: str = "") -> Path:
    releases = json.loads(fetch(f"https://api.github.com/repos/{repo}/releases?per_page=100"))
    asset = find_asset(releases, tag_prefix, pattern)
    print(f"downloading {asset['name']}", flush=True)
    data = fetch(asset["browser_download_url"])
    verify(data, asset.get("digest"))
    contents = extract(data, asset["name"], binary)

    dest = resolve_dest(f"{SCRIPTS_DEST}/{binary}", resolve_home())
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(f".{binary}.partial")
    partial.write_bytes(contents)
    partial.chmod(0o755)
    partial.replace(dest)  # atomic, and works even while an old copy is running
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(prog="dotfiles.github_release")
    parser.add_argument("repo", help="GitHub owner/repo")
    parser.add_argument("binary", help="file to extract, also the command name")
    parser.add_argument("--x86_64", required=True, help="asset name glob for x86_64")
    parser.add_argument("--aarch64", required=True, help="asset name glob for aarch64")
    parser.add_argument("--tag-prefix", default="", help="only consider tags starting with this")
    args = parser.parse_args()

    arch = ARCHES.get(platform.machine().lower())
    if arch is None:
        sys.exit(f"Error: no {args.binary} build for {platform.machine()}")
    try:
        dest = install(args.repo, args.binary, getattr(args, arch), args.tag_prefix)
    except (OSError, ValueError, KeyError, tarfile.TarError, zipfile.BadZipFile) as error:
        sys.exit(f"Error: {error}")
    print(f"installed {dest}")
    if str(dest.parent) not in os.environ.get("PATH", "").split(os.pathsep):
        print(f"note: {dest.parent} is not on PATH; open a new shell after `apply bash`")


if __name__ == "__main__":
    main()
