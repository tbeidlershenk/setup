#!/bin/sh
''':'
# Launcher: sh runs these lines, Python sees them as a string. Runs this file with the first
# Python 3.11+ found, skipping stubs (Microsoft Store) and old versions (macOS's own python3).
for py in python3 python py; do
  if "$py" -c "import sys; sys.exit(sys.version_info < (3, 11))" >/dev/null 2>&1; then
    exec "$py" "$0" "$@"
  fi
done
echo "Error: Python 3.11 or newer not found on PATH." >&2
exit 127
'''
"""Export a full Bitwarden vault backup, encrypted and re-importable.

Usage:
    bw-backup --output <path>

Requires the Bitwarden CLI (`bw`) installed and on PATH. The script owns the
full `bw` session lifecycle itself: it prompts for the master password
(hidden input), logs in and unlocks the vault, runs `bw export` to write an
encrypted, re-importable backup to the given path, and always logs out
afterward. No `.env` file or pre-existing session variable is needed on the
host. The export file's encryption password is never read a second time --
the master password captured above is piped in as the answer to `bw`'s own
export-password prompt.
"""

import argparse
import getpass
import os
import subprocess
import sys
from pathlib import Path

EMAIL = "tbeidlershenk@gmail.com"


def fail(message: str) -> None:
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export a full Bitwarden vault backup (encrypted_json "
        "format, re-importable into Bitwarden/Vaultwarden) to the given path."
    )
    parser.add_argument(
        "--output", required=True, help="Path to write the encrypted export file to."
    )
    args = parser.parse_args()
    output_path = Path(args.output)

    password = getpass.getpass(f"? Bitwarden master password for {EMAIL}: ")
    # Scoped only to the subprocess calls below -- never written to
    # os.environ itself, never written to disk, never logged.
    env_with_password = {**os.environ, "BW_PASSWORD": password}

    try:
        # `bw login`/`bw unlock` inherit the terminal's stdin/stdout/stderr
        # (not captured) so that if the account has 2FA enabled, `bw`'s own
        # verification-code prompt reaches the user directly.
        try:
            login_result = subprocess.run(
                ["bw", "--quiet", "login", EMAIL, "--passwordenv", "BW_PASSWORD"],
                env=env_with_password,
            )
        except FileNotFoundError:
            fail("Bitwarden CLI (`bw`) not found on PATH. Install it and try again.")
            return

        if login_result.returncode != 0:
            fail("`bw login` failed (see output above).")
            return

        # `bw unlock --raw` prints only the session key to stdout on success,
        # so stdout is captured for that -- stdin/stderr stay inherited so an
        # interactive 2FA prompt is still visible and answerable.
        unlock_result = subprocess.run(
            ["bw", "unlock", "--passwordenv", "BW_PASSWORD", "--raw"],
            env=env_with_password,
            stdout=subprocess.PIPE,
            text=True,
        )

        session = (unlock_result.stdout or "").strip()
        if unlock_result.returncode != 0 or not session:
            fail("`bw unlock` failed (see output above).")
            return

        # The bare `--password` flag (no value) makes `bw` itself prompt
        # interactively (its own masked inquirer prompt, which reads one
        # line from stdin) for the export file's own encryption password.
        # Rather than let that prompt hit the real terminal a second time,
        # the master password captured above is piped in via `input=` as
        # the answer to that prompt -- so the user is only asked once, and
        # the password still never appears in argv (so never shows up in
        # `ps`). `--output` stays immediately after `--password` in argv so
        # `--password` still parses as a boolean flag, not a value-taking one.
        export_result = subprocess.run(
            [
                "bw",
                "export",
                "--session",
                session,
                "--format",
                "encrypted_json",
                "--password",
                "--output",
                str(output_path),
            ],
            input=f"{password}\n",
            text=True,
        )

        if export_result.returncode != 0:
            fail("`bw export` failed (see output above).")
            return

        print(f"Wrote encrypted vault backup to {output_path}")
    finally:
        # Best-effort: never let a logout failure mask an earlier error.
        try:
            subprocess.run(["bw", "logout"], capture_output=True)
        except Exception:
            pass


if __name__ == "__main__":
    main()
